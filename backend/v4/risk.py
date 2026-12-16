"""
"How much risk you hold": the practice account's market exposure and concentration, measured the way a portfolio
manager would, from each holding's own past year.

Why: a gain or a beat of the S&P (benchmark.py) says nothing about how much risk was taken to get it. Two standard
measures do:
- beta (Sharpe 1964, the CAPM): how much a stock has tended to move when the S&P 500 moves 1%. An account's beta is
  the value-weighted sum of its holdings' betas (cash counts as 0), so "when the S&P moves 1%, this account has tended
  to move about b%", and a 10% fall in the S&P maps to roughly b x 10% of the account. Stocks also move on their own
  news, which beta doesn't capture, so it is a guide, not a forecast.
- concentration: the largest holding's share of the account, and the "effective number of holdings" (the inverse of
  the Herfindahl index of position sizes): 4 positions where one is 85% of the money behave like ~1.4 equal-sized ones.
- volatility: today's mix replayed over the past year's daily returns (weights held fixed, cash earning 0), annualized,
  next to the S&P 500 over the same days. That includes how the holdings move together, which beta alone doesn't.
- bad days (2026-12-15): the same replay in dollars, read the way a bank's risk desk reads it (historical simulation):
  the one-day 95% value at risk (the k-th worst of the n days, k = ceil(5% of n): 13th of 252) and the 97.5% expected
  shortfall (the average of the worst ceil(2.5% of n) days, 7 of 252; 97.5% is Basel FRTB's level, though banks measure it over 10+ days on a stressed period). Shares move
  by their own return that day; practice options are repriced in full at that day's move (same vols, same day, as for
  the 10% fall), not by delta, so a spread's capped loss and a short option's curve show. Only the past year: a
  calm year understates the tail, and vols that jump on a bad day are not modelled.
- past market falls (2026-12-16): the answer to "a calm year understates the tail". Today's holdings put through the
  S&P 500's three big falls of the past five years (STRESS_PERIODS, fixed peak and trough dates), all at once: each stock at
  its own move over that period, options repriced in full at it (same vols, so a volatility spike is not in it).

How it's measured (daily closes only, no look-ahead: everything is backward-looking from today's holdings):
- beta and volatility use the last 252 sessions of daily returns matched to SPY's dates; under 120 matched returns
  the stock is "not measured" (never a made-up 1.0);
- shorts count with a minus sign (a short gains when the stock falls);
- practice options count in concentration at their value, and in beta and volatility at the stock exposure they act
  like today: their delta in shares x the stock price (the "delta-adjusted" exposure a risk desk uses), times the
  stock's own beta. That exposure changes as the stock moves and time passes (gamma, theta), so for the 10% fall the
  options are not scaled by beta: each trade is repriced with the same Black-Scholes marks the Portfolio uses, at the
  stock price a beta-sized move would give (stock x (1 + its beta x -10%)), nothing else changed. A spread can't lose
  more than it can lose; a straight-line delta estimate could say it does. Trades past expiry that are waiting for
  their settlement close count at 0 exposure (their value is set by that close).

Information only: it never feeds ranking, research, grading or anything that trades. No advice to buy or sell.
"""
from __future__ import annotations

import math
from typing import Callable, Optional

from . import market

SYMBOL = "SPY"
WINDOW = 252        # sessions of daily returns (about a year)
MIN_RETURNS = 120   # matched daily returns needed before a stock's beta / volatility is shown (about 6 months)
MAX_TICKERS = 20    # distinct stocks looked up per portfolio load (each is one cached daily-bars request)
SHOCK = -0.10       # "if the S&P 500 fell 10%"
VAR_LEVEL = 0.95    # one-day value at risk: the loss beaten on 1 day in 20
ES_LEVEL = 0.975    # expected shortfall: the average of the worst 1 day in 40 (Basel FRTB's level; banks use 10+ days, stressed)
# Past market falls replayed on today's holdings (historical stress scenarios, 2026-12-16). Fixed in code, before
# looking at any account: the S&P 500's closing peak and trough of three big falls inside our 5 years of daily prices
# (2022: 4,796.56 to 3,577.03; 2023: 4,588.96 to 4,117.37; 2025: 6,144.15 to 4,982.77). A period our data doesn't
# reach is skipped, never guessed. `index_pct` is the index's own price fall between those closes (fixed, from the
# closes above); the card's S&P column is SPY on our adjusted closes (dividends in), a little smaller, so the note says
# both (2026-12-16 polish: a bare "-24.x%" under "S&P 500" for 2022 read as a wrong number to anyone who knows -25.4%).
STRESS_PERIODS = (
    {"key": "tariffs-2025", "label": "2025 tariff sell-off", "start": "2025-02-19", "end": "2025-04-08", "index_pct": -18.9},
    {"key": "rates-2023", "label": "2023 rate scare", "start": "2023-07-31", "end": "2023-10-27", "index_pct": -10.3},
    {"key": "bear-2022", "label": "2022 bear market", "start": "2022-01-03", "end": "2022-10-12", "index_pct": -25.4},
)
STRESS_MIN_FALL = -0.05   # sanity check on our own data: a "fall" where SPY's adjusted closes didn't drop 5% is skipped


def _returns(dates: list[str], closes: list[float], window: int = WINDOW) -> dict[str, float]:
    """{date: close-to-close return} for the last `window` sessions."""
    out: dict[str, float] = {}
    lo = max(1, len(closes) - window)
    for k in range(lo, len(closes)):
        a, b = closes[k - 1], closes[k]
        if a and a > 0 and b and b > 0:
            out[dates[k]] = b / a - 1.0
    return out


def _sd(xs: list[float]) -> float:
    n = len(xs)
    m = sum(xs) / n
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))


def stats(stock: dict[str, float], spy: dict[str, float]) -> Optional[dict]:
    """Beta vs SPY and annualized volatility from matched daily returns; None under MIN_RETURNS matches."""
    days = [d for d in stock if d in spy]
    if len(days) < MIN_RETURNS:
        return None
    rs = [stock[d] for d in days]
    ms = [spy[d] for d in days]
    n = len(days)
    mr, mm = sum(rs) / n, sum(ms) / n
    var_m = sum((y - mm) ** 2 for y in ms) / (n - 1)
    if var_m <= 1e-12:
        return None
    cov = sum((x - mr) * (y - mm) for x, y in zip(rs, ms)) / (n - 1)
    return {"beta": round(cov / var_m, 2), "vol": round(_sd(rs) * math.sqrt(252) * 100, 1), "days": n}


def measure(portfolio: dict, bars: Optional[Callable] = None) -> Optional[dict]:
    bars = bars or market.daily_closes
    acc = portfolio.get("account") or {}
    total = float(acc.get("total_value") or 0)
    stocks = [p for p in portfolio.get("positions") or [] if float(p.get("market_value") or 0) > 0]
    opts = [o for o in portfolio.get("option_positions") or [] if float(o.get("value") or 0) > 0]
    if total <= 0 or not (stocks or opts):
        return None
    try:
        spy = _returns(*bars(SYMBOL))
    except Exception:
        spy = {}

    series: dict[str, Optional[dict]] = {}
    rows = []
    for p in sorted(stocks, key=lambda p: -float(p["market_value"])):
        t = str(p.get("ticker") or "").upper()
        if t not in series:
            series[t] = None
            if spy and len(series) <= MAX_TICKERS:
                try:
                    series[t] = _returns(*bars(t))
                except Exception:
                    series[t] = None
        st = stats(series[t], spy) if series[t] else None
        sign = -1.0 if p.get("position_type") == "short" else 1.0
        w = sign * float(p["market_value"]) / total
        rows.append({"ticker": t, "kind": "short" if sign < 0 else "long", "value": round(float(p["market_value"]), 2),
                     "weight": round(w * 100, 1), "beta": st["beta"] if st else None,
                     "vol": st["vol"] if st else None, "_w": w, "_t": t})
    for o in opts:
        t = str(o.get("ticker") or "").upper()
        row = {"ticker": t, "kind": "options", "structure": o.get("structure"),
               "value": round(float(o["value"]), 2), "weight": round(float(o["value"]) / total * 100, 1),
               "beta": None, "vol": None, "delta": None, "exposure": None, "exposure_pct": None, "shock_usd": None,
               "_w": 0.0, "_t": None, "_o": o}
        rows.append(row)
        try:
            delta = 0.0 if o.get("settling") else float(o["delta"])
            spot = float(o["spot"])
        except (KeyError, TypeError, ValueError):
            continue  # no delta on this trade: counted in size only
        if not (math.isfinite(delta) and spot > 0):
            continue
        if t not in series:
            series[t] = None
            if spy and len(series) <= MAX_TICKERS:
                try:
                    series[t] = _returns(*bars(t))
                except Exception:
                    series[t] = None
        st = stats(series[t], spy) if series[t] else None
        exp_usd = delta * spot
        row.update({"delta": round(delta, 1), "exposure": round(exp_usd, 2),
                    "exposure_pct": round(exp_usd / total * 100, 1)})
        if not st:
            continue
        row.update({"beta": st["beta"], "_w": exp_usd / total, "_t": t})
        try:
            row["shock_usd"] = 0.0 if o.get("settling") else _option_shock(o, spot, st["beta"])
        except Exception:
            row.update({"beta": None, "_w": 0.0, "_t": None})  # can't reprice it: counted in size only

    sizes = [abs(r["value"]) for r in rows]
    s = sum(sizes)
    top = max(rows, key=lambda r: abs(r["value"]))
    measured = [r for r in rows if r["beta"] is not None and (r["kind"] != "options" or r["shock_usd"] is not None)]
    m_stocks = [r for r in measured if r["kind"] != "options"]
    m_opts = [r for r in measured if r["kind"] == "options"]
    unmeasured = [r["ticker"] for r in rows if r["kind"] != "options" and r["beta"] is None]
    in_m = {id(r) for r in m_opts}
    unmeasured_opts = sorted({r["ticker"] for r in rows if r["kind"] == "options" and id(r) not in in_m})

    # from the weights and betas as shown (and rounded as shown), so the table adds up to the headline and
    # "beta 0.70" and "about -$7,000 on a $100,000 account" add up on screen; options at the exposure they act like
    def _contrib(r):
        return (r["exposure_pct"] if r["kind"] == "options" else r["weight"]) / 100 * r["beta"]

    beta = round(sum(_contrib(r) for r in measured) + 0.0, 2) if measured else None
    stock_beta = round(sum(_contrib(r) for r in m_stocks) + 0.0, 2) if m_stocks else 0.0
    opt_shock = round(sum(r["shock_usd"] for r in m_opts)) if m_opts else 0
    # the straight-line delta estimate from each row's dollar exposure and beta as shown ("Acts like about 115 shares
    # ($4,362)" x beta 1.15): from the rounded 0.1%-of-account weights it read -$621 beside rows that add to -$612
    opt_linear = round(sum(r["exposure"] * r["beta"] for r in m_opts) * SHOCK) if m_opts else 0
    for r in m_opts:
        r["shock_usd"] = round(r["shock_usd"])
    out = {
        "symbol": SYMBOL, "account": round(total, 2),
        "cash_pct": round(float(acc.get("cash_balance") or 0) / total * 100, 1),
        "holdings": len(rows),
        "largest": {"ticker": top["ticker"], "kind": top["kind"], "pct": round(abs(top["value"]) / total * 100, 1),
                    **({"structure": top.get("structure")} if top["kind"] == "options" else {})},
        "effective_n": round(s * s / sum(x * x for x in sizes), 1) if s > 0 else None,
        "beta": round(beta, 2) if beta is not None else None,
        "shock_pct": round(SHOCK * 100),
        # stocks: beta x -10% x their share of the account; options: repriced (see the docstring)
        "shock_usd": round(stock_beta * SHOCK * total) + opt_shock if beta is not None else None,
        "shock_stocks_usd": round(stock_beta * SHOCK * total) if beta is not None else None,
        "shock_options_usd": opt_shock if m_opts else None,
        "shock_options_linear_usd": opt_linear if m_opts else None,
        "measured_pct": round(sum(abs(r["value"]) for r in measured) / total * 100, 1),
        "unmeasured": unmeasured,
        "unmeasured_options": unmeasured_opts,
        "options_measured": len(m_opts),
        "options_pct": round(sum(r["value"] for r in rows if r["kind"] == "options") / total * 100, 1),
        "options_unmeasured_pct": round(sum(r["value"] for r in rows if r["kind"] == "options" and id(r) not in in_m)
                                        / total * 100, 1),
        "vol": None, "spy_vol": None, "vol_days": 0, "bad_days": None,
        "window": WINDOW, "min_returns": MIN_RETURNS,
    }

    # today's mix replayed: only days every measured holding has a return, cash at 0, options at today's delta
    if measured:
        days = sorted(d for d in spy if all(d in series[r["_t"]] for r in measured))
        if len(days) >= MIN_RETURNS:
            port = [sum(r["_w"] * series[r["_t"]][d] for r in measured) for d in days]
            out["vol"] = round(_sd(port) * math.sqrt(252) * 100, 1)
            out["spy_vol"] = round(_sd([spy[d] for d in days]) * math.sqrt(252) * 100, 1)
            out["vol_days"] = len(days)
            try:
                out["bad_days"] = bad_days(_replay_usd(measured, series, days, total), days, total)
            except Exception as e:  # never let the tail numbers break the card
                print(f"[risk] bad days: {e}")
                out["bad_days"] = None
    out["stress"] = []
    if measured:
        try:
            out["stress"] = stress(measured, bars, total)
        except Exception as e:  # never let the scenarios break the card
            print(f"[risk] stress: {e}")

    for r in rows:
        r.pop("_w", None)
        r.pop("_t", None)
        r.pop("_o", None)
    out["rows"] = rows
    return out


def _replay_usd(measured: list[dict], series: dict, days: list[str], total: float) -> list[float]:
    """Dollar gain or loss of today's measured holdings on each past day: shares (signed) x that day's return; each
    practice options trade repriced in full at its stock's price moved by that day's return (the Portfolio's marks,
    same vols, same day), so its curve and caps count. Trades waiting for their settlement close move by 0."""
    from .practice_options import unit_value
    on = market.today()
    out = [0.0] * len(days)
    for r in measured:
        rets = series[r["_t"]]
        o = r.get("_o")
        if o is None:  # shares: the signed dollars held
            usd = r["_w"] * total
            for i, d in enumerate(days):
                out[i] += usd * rets[d]
            continue
        if o.get("settling"):
            continue
        legs, n = o.get("legs") or [], float(o.get("contracts") or 0)
        vol, spot = float(o.get("pricing_vol") or 0), float(o["spot"])
        if not legs or n <= 0 or vol <= 0:
            continue
        base = unit_value(legs, spot, vol, on=on)
        for i, d in enumerate(days):
            out[i] += (unit_value(legs, spot * max(0.01, 1.0 + rets[d]), vol, on=on) - base) * n
    return out


def _close_on(dates: list[str], closes: list[float], day: str) -> Optional[float]:
    """The close on exactly `day` (no nearest-day guess: a period starts and ends on its own sessions)."""
    try:
        c = closes[dates.index(day)]
    except (ValueError, IndexError):
        return None
    return float(c) if c and c > 0 else None


def stress(measured: list[dict], bars: Callable, total: float, periods=None) -> list[dict]:
    """Past market falls replayed on today's measured holdings, all at once (an instantaneous historical scenario, the
    way a risk desk runs one): each holding moves by its own stock's close-to-close move over the period (adjusted
    closes, so dividends count); a stock that didn't trade then moves by its beta x the S&P's move and is named.
    Practice options are repriced in full at the moved stock price (same marks, same vols, same day), like the 10% fall
    and bad days. Trades waiting for their settlement close move by 0. A period SPY's data doesn't cover, or where SPY's adjusted closes didn't fall at least 5% (bad data), is skipped."""
    from .practice_options import unit_value
    on = market.today()
    periods = STRESS_PERIODS if periods is None else periods
    sd, sc = bars(SYMBOL)
    own: dict[str, tuple] = {}
    out = []
    for p in periods:
        a, b = _close_on(sd, sc, p["start"]), _close_on(sd, sc, p["end"])
        if not (a and b):
            continue
        spy_move = b / a - 1.0
        if spy_move > STRESS_MIN_FALL:   # the data disagrees with the history the period was fixed from: don't show it
            print(f"[risk] stress {p['key']}: SPY moved {spy_move:+.1%} in our data; skipped")
            continue
        usd = opt_usd = 0.0
        by_beta: list[str] = []
        for r in measured:
            t = r["_t"]
            if t not in own:
                try:
                    own[t] = bars(t)
                except Exception:
                    own[t] = ([], [])
            a1, b1 = _close_on(*own[t], p["start"]), _close_on(*own[t], p["end"])
            if a1 and b1:
                move = b1 / a1 - 1.0
            else:
                move = r["beta"] * spy_move
                if t not in by_beta:
                    by_beta.append(t)
            o = r.get("_o")
            if o is None:
                usd += r["_w"] * total * move
                continue
            if o.get("settling"):
                continue
            legs, n = o.get("legs") or [], float(o.get("contracts") or 0)
            vol, spot = float(o.get("pricing_vol") or 0), float(o["spot"])
            if not legs or n <= 0 or vol <= 0:
                continue
            d = (unit_value(legs, spot * max(0.01, 1.0 + move), vol, on=on) - unit_value(legs, spot, vol, on=on)) * n
            usd += d
            opt_usd += d
        out.append({"key": p["key"], "label": p["label"], "start": p["start"], "end": p["end"],
                    "spy_pct": round(spy_move * 100, 1), "index_pct": p.get("index_pct"), "usd": round(usd), "pct": round(usd / total * 100, 1),
                    "options_usd": round(opt_usd), "by_beta": sorted(by_beta)})
    return out


def bad_days(pnl: list[float], days: list[str], total: float) -> Optional[dict]:
    """Historical-simulation tail of a replayed P&L: one-day VaR at VAR_LEVEL (the k-th worst day, k = ceil((1 - level)
    x n), a loss as a positive number) and expected shortfall at ES_LEVEL (the mean of the worst ceil((1 - level) x n)
    days), plus the single worst day. None under MIN_RETURNS days."""
    n = len(pnl)
    if n < MIN_RETURNS or n != len(days) or total <= 0:
        return None
    order = sorted(range(n), key=lambda i: pnl[i])
    k = max(1, math.ceil(round((1 - VAR_LEVEL) * n, 9)))
    m = max(1, math.ceil(round((1 - ES_LEVEL) * n, 9)))
    var = -pnl[order[k - 1]]
    es = -sum(pnl[i] for i in order[:m]) / m
    w = order[0]
    return {"days": n, "var_level": VAR_LEVEL, "var_rank": k, "var_usd": round(var), "var_pct": round(var / total * 100, 2),
            "es_level": ES_LEVEL, "es_n": m, "es_usd": round(es), "es_pct": round(es / total * 100, 2),
            "worst_usd": round(-pnl[w]), "worst_day": days[w], "first_day": days[0], "last_day": days[-1]}


def _option_shock(o: dict, spot: float, beta: float) -> float:
    """Dollar change in one practice options trade if its stock moved beta x SHOCK, repriced with the Portfolio's
    own marks (same vols, same day; only the stock price changes)."""
    from .practice_options import unit_value
    legs, n = o.get("legs") or [], float(o.get("contracts") or 0)
    vol = float(o.get("pricing_vol") or 0)
    if not legs or n <= 0 or vol <= 0:
        return 0.0
    moved = spot * max(0.01, 1.0 + beta * SHOCK)
    return (unit_value(legs, moved, vol) - unit_value(legs, spot, vol)) * n


def attach(portfolio: dict, bars: Optional[Callable] = None) -> dict:
    portfolio["risk"] = measure(portfolio, bars)
    return portfolio
