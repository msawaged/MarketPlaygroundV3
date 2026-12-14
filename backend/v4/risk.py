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
               "_w": 0.0, "_t": None}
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
        "vol": None, "spy_vol": None, "vol_days": 0,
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

    for r in rows:
        r.pop("_w", None)
        r.pop("_t", None)
    out["rows"] = rows
    return out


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
