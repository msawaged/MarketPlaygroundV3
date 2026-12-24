"""
Practice options: buy or sell a multi-leg options trade with practice money, value it as the stock moves, close it.

Prices are estimates (Black-Scholes on the stock's live price and its 60-day volatility, a put never below what
exercising it pays: strategy.option_value); the app says so. Trades opened from 2026-12-11 on are priced, and marked,
allowing for the cash dividends expected before each leg's expiry when it opened (each option leg's "divs", the idea
card's way: strategy.price_with_dividends), and their stock legs are paid the dividends declared while held
(stock_dividends). Older trades carry no "divs" and keep pricing without dividends, so nothing jumps. Implied vols
read from the quote feed leave dividends out, so they are converted (strategy.vol_with_dividends) before pricing with
them; per-strike legs opened that way carry "vol_div" and are re-marked the same way (mark_legs). The server
re-prices every leg itself, so the client only chooses which contracts, never what they cost.

Money: opening sets aside the trade's worst case (or its cost, whichever is larger) from practice cash.
Closing returns that amount plus the trade's gain or loss:  cash back = set_aside + (value_now - value_at_open).
At expiration a trade settles automatically at what it's worth at that day's official close (the stock's closing
price on expiration day, not whatever it trades at when someone next opens the app).
"""
from __future__ import annotations

import json
import math
import os
import uuid
from datetime import date, datetime, time, timezone
from decimal import Decimal
from typing import Optional

from . import library, market
from .strategy import (RISK_FREE, bs_price, call_floored, dividend_schedule, leg_div, option_value, put_floored,
                       vol_with_dividends)

MAX_LEGS = 4
MAX_CONTRACTS = 1000


class PracticeError(Exception):
    pass


def _engine():
    from backend.paper_trading import paper_engine
    return paper_engine


def init(conn) -> None:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS option_positions (
            position_id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            ticker TEXT NOT NULL,
            structure TEXT NOT NULL,
            legs TEXT NOT NULL,
            contracts INTEGER NOT NULL,
            entry_value REAL NOT NULL,
            set_aside REAL NOT NULL,
            vol REAL NOT NULL,
            belief TEXT,
            status TEXT NOT NULL,
            opened_at TEXT NOT NULL,
            closed_at TEXT,
            close_value REAL
        )""")
    # The stock's official close a trade settled at on expiration day (NULL for trades closed by hand, and for
    # trades that expired before this column existed until closed() looks them up once).
    cols = {c[1] for c in conn.execute("PRAGMA table_info(option_positions)").fetchall()}
    if "settle_price" not in cols:
        conn.execute("ALTER TABLE option_positions ADD COLUMN settle_price REAL")
    # The stock price the trade was priced at when it opened (NULL for trades opened before this column existed),
    # so the S&P comparison can size the trade by the shares it acted like at the start (benchmark.py).
    if "open_spot" not in cols:
        conn.execute("ALTER TABLE option_positions ADD COLUMN open_spot REAL")
    # Stock splits already applied to the trade (JSON list, see apply_split), so each is applied once.
    if "splits" not in cols:
        conn.execute("ALTER TABLE option_positions ADD COLUMN splits TEXT")
    # SPY's live price the moment the trade opened (2026-12-14, Polish; NULL before): the S&P comparison starts there,
    # from the same live price it ends at, so a brand-new trade starts level with the S&P. Rebuilding SPY's price at
    # that moment (a 5-minute bar's open up to 5 minutes earlier, or the last close outside regular hours, while the
    # trade itself opened at the live price, in pre-market or after-hours too) showed a trade "behind the S&P"
    # before it could move.
    if "open_spy" not in cols:
        conn.execute("ALTER TABLE option_positions ADD COLUMN open_spy REAL")


def _clean_legs(raw: list, ticker: str, keep_leg_vols: bool = False) -> list[dict]:
    if not isinstance(raw, list) or not 1 <= len(raw) <= MAX_LEGS:
        raise PracticeError("That trade doesn't look right. Try building it again.")
    today = market.today()
    legs = []
    for l in raw:
        if not isinstance(l, dict):
            raise PracticeError("That trade doesn't look right.")
        action = "Buy" if str(l.get("action", "")).lower().startswith("buy") else "Sell" if str(l.get("action", "")).lower().startswith("sell") else None
        if not action:
            raise PracticeError("That trade doesn't look right.")
        qty = int(l.get("quantity") or 1)
        if str(l.get("instrument")) == "stock":
            if qty not in (100,):
                qty = 100
            legs.append({"action": action, "ticker": ticker, "instrument": "stock", "quantity": qty})
            continue
        kind = str(l.get("option_type") or "").lower()
        k = float(l.get("strike_price") or 0)
        try:
            exp = date.fromisoformat(str(l.get("expiration"))[:10])
        except ValueError:
            raise PracticeError("That trade is missing an expiration date.")
        if kind not in ("call", "put") or k <= 0 or not 1 <= qty <= 2 or not (today < exp <= date(today.year + 3, 12, 31)):
            raise PracticeError("That trade doesn't look right. Try building it again.")
        leg = {"action": action, "ticker": ticker, "instrument": "option", "option_type": kind.capitalize(),
               "strike_price": round(k, 2), "expiration": exp.isoformat(), "quantity": qty}
        # A leg's own volatility (each strike at its own implied vol, "sticky strike"): only from server code
        # (Close Call), never from a request, so nobody can price their own practice trade.
        lv = l.get("vol") if keep_leg_vols else None
        if isinstance(lv, (int, float)) and math.isfinite(lv) and 0.05 <= lv <= 1.5:
            leg["vol"] = round(float(lv), 4)
        if keep_leg_vols and l.get("whole_cents") is True:  # Close Call: round the spread, not each leg (unit_value)
            leg["whole_cents"] = True
            # ... and the dividends its odds were read with (yesno.dividends_before), server code only
            if isinstance(l.get("divs"), list):
                leg["divs"] = [{"ex_date": str(d["ex_date"])[:10], "rate": float(d["rate"])} for d in l["divs"][:8]
                               if isinstance(d, dict) and d.get("ex_date") and isinstance(d.get("rate"), (int, float))
                               and 0 < float(d["rate"]) < 1e4]
        legs.append(leg)
    if not any(l["instrument"] == "option" for l in legs):
        raise PracticeError("Use the regular trade button for shares.")
    return legs


def _vol(ticker: str) -> float:
    try:
        v = float(market.features(ticker)["vol60"])
    except Exception:
        v = 0.4
    return min(1.5, max(0.1, v if math.isfinite(v) else 0.4))


def unit_value(legs: list[dict], spot: float, vol: float, on: Optional[date] = None) -> float:
    """What one unit of the trade is worth now in dollars (bought legs +, sold legs -)."""
    on = on or market.today()
    # Close Call's YES / NO spreads (legs marked "whole_cents", server code only) round the whole trade to the
    # cent instead of each leg: rounding each leg moved a $250 spread by up to $1, so YES + NO could cost $251
    # for a $250 payout (buy both, lose $1 for sure). Rounded once, YES + NO = the discounted payout to the cent.
    whole = any(l.get("whole_cents") for l in legs)
    total = 0.0
    for l in legs:
        sign = 1 if l["action"] == "Buy" else -1
        if l["instrument"] == "stock":
            total += sign * spot * l["quantity"]
            continue
        t = max(0, (date.fromisoformat(l["expiration"]) - on).days) / 365.0
        # Option prices are quoted in whole cents, the same way the idea card shows them, so a spread the card
        # prices at $3.44 - $0.99 = $245 costs $245 here too (not $246 from unrounded model prices).
        # Listed options are American: a put never marks below what exercising it pays (strategy.option_value).
        # Close Call's spreads (whole_cents) settle at the close on expiry, so they keep plain Black-Scholes (no
        # early-exercise floor) and YES + NO still adds up to the discounted payout; since 2026-12-11 on the price
        # less the dividends due before expiry when the leg carries them (yesno.dividends_before), none before.
        kind = l["option_type"].lower()
        if whole:
            px = bs_price(spot, l["strike_price"], t, l.get("vol") or vol, kind, leg_div(l, on))
        else:  # with the dividends it was priced with that are still to come (none for older trades)
            px = round(option_value(spot, l["strike_price"], t, l.get("vol") or vol, kind, leg_div(l, on)), 2)
        total += sign * px * 100 * l["quantity"]
    return round(total, 2) if whole else total


def unit_delta(legs: list[dict], spot: float, vol: float, on: Optional[date] = None) -> float:
    """How many shares one unit of the trade acts like right now (Black-Scholes delta, options x100, bought legs +,
    sold legs -), at the same spot, vols and per-leg expiry `unit_value` prices with. A leg at or past its expiry
    counts as its payoff's slope: 100 shares in the money, 0 out of it; so does a put marked at its exercise value."""
    on = on or market.today()
    total = 0.0
    for l in legs:
        sign = 1 if l["action"] == "Buy" else -1
        if l["instrument"] == "stock":
            total += sign * l["quantity"]
            continue
        k = float(l["strike_price"])
        call = l["option_type"].lower() == "call"
        t = max(0, (date.fromisoformat(l["expiration"]) - on).days) / 365.0
        lv = float(l.get("vol") or vol)
        dv = leg_div(l, on)
        s = spot - dv if 0 < dv < spot else spot  # escrowed dividends, as unit_value prices it
        if t <= 0 or lv <= 0 or spot <= 0 or k <= 0:
            d = (1.0 if spot > k else 0.0) if call else (-1.0 if spot < k else 0.0)
        elif not call and not l.get("whole_cents") and put_floored(spot, k, t, lv, dv):
            d = -1.0  # marked at its exercise value (unit_value), which moves 1:1 with the stock
        elif call and not l.get("whole_cents") and call_floored(spot, k, t, lv, dv):
            d = 1.0
        else:
            d1 = (math.log(s / k) + (RISK_FREE + 0.5 * lv * lv) * t) / (lv * math.sqrt(t))
            n = 0.5 * (1.0 + math.erf(d1 / math.sqrt(2.0)))
            d = n if call else n - 1.0
        total += sign * d * 100 * l["quantity"]
    return total


def floored_puts(legs: list[dict], spot: float, vol: float, on: Optional[date] = None) -> list[dict]:
    """The put legs unit_value marks at their exercise value (strike - stock price) because Black-Scholes would put
    them below it: [{"action", "strike", "exercise_value"}] (exercise value a share). Close Call legs never are."""
    on = on or market.today()
    out = []
    for l in legs:
        if l["instrument"] != "option" or l["option_type"].lower() != "put" or l.get("whole_cents"):
            continue
        t = max(0, (date.fromisoformat(l["expiration"]) - on).days) / 365.0
        k = float(l["strike_price"])
        if t > 0 and put_floored(spot, k, t, float(l.get("vol") or vol), leg_div(l, on)):
            out.append({"action": l["action"], "strike": k, "exercise_value": round(k - spot, 2)})
    return out


def _priced(legs: list[dict], spot: float, vol: float) -> list[dict]:
    on = market.today()
    out = []
    for l in legs:
        if l["instrument"] == "option":
            t = max(1, (date.fromisoformat(l["expiration"]) - on).days) / 365.0
            kind = l["option_type"].lower()
            px = (bs_price(spot, l["strike_price"], t, l.get("vol") or vol, kind, leg_div(l, on)) if l.get("whole_cents") else
                  option_value(spot, l["strike_price"], t, l.get("vol") or vol, kind, leg_div(l, on)))
            l = dict(l, est_premium=round(px, 2))
        out.append(l)
    return out


def _listed_iv(ticker: str, leg: dict, spot: float) -> Optional[float]:
    """One option leg's strike's listed implied vol, read the idea card's way: the out-of-the-money side's vol (puts
    below the stock price, calls at or above it), listed strike within 1% and expiry within 3 days, 5%-150%. None
    when there's no such quote."""
    k = float(leg["strike_price"])
    exp = date.fromisoformat(leg["expiration"])
    try:
        row = market.option_iv_row(ticker, "put" if k < spot else "call", k, exp)
    except Exception:
        row = None
    if not row or abs(float(row[1]) - k) > 0.01 * k or abs((row[0] - exp).days) > 3:
        return None
    iv = float(row[2])
    return round(iv, 4) if 0.05 <= iv <= 1.5 else None


def _strike_vols(ticker: str, legs: list[dict], spot: float, base: float) -> dict:
    """{leg index: its strike's listed implied vol} (_listed_iv), each within half to twice the base vol. All option
    legs or none ({}), so a trade is never priced half one way, half the other."""
    out = {}
    for i, l in enumerate(legs):
        if l["instrument"] != "option":
            continue
        iv = _listed_iv(ticker, l, spot)
        if iv is None or not (0.5 * base <= iv <= 2.0 * base):
            return {}
        out[i] = iv
    return out


# Marking open trades (2026-12-08): a trade opened with each strike at its own implied vol is re-marked at each
# strike's implied vol TODAY, the way a desk marks a book, so a change in volatility shows in the gain (vega P&L).
# Before this, marks kept the opening vols forever: only the stock's move and time moved the value. All option legs or
# none, each new vol within half to twice that leg's opening vol (a stray quote can't swing the mark); otherwise the
# opening vols. Trades opened at one vol for every leg (no listed vol per strike then) keep that vol: re-marking them
# at per-strike vols would book the skew as a gain or loss that never happened. Close Call's spreads (whole_cents)
# keep theirs too: two strikes a step apart read from noisy quotes would swing a digital's mark far more than the
# market did, and they settle on the close. Expired legs need no vol (worth what exercising pays).
MARK_BUDGET = 4.0  # seconds of implied-vol lookups per Portfolio load (market caches each chain 30 min)


def mark_legs(ticker: str, legs: list[dict], spot: float, on: Optional[date] = None,
              lookup: bool = True) -> tuple[list[dict], str]:
    """(legs to mark with, source): 'today' = each option leg at its strike's listed implied vol now; 'opened' = the
    per-strike vols it opened at (no usable quote for every strike); 'one_vol' = one vol for every leg, as opened;
    'close_call' = a Close Call spread, at the vols it opened at."""
    opts = [l for l in legs if l.get("instrument") == "option"]
    if any(l.get("whole_cents") for l in opts):
        return legs, "close_call"
    if not opts or not all(l.get("vol") for l in opts):
        return legs, "one_vol"
    on = on or market.today()
    if not lookup or all(date.fromisoformat(l["expiration"]) <= on for l in opts):
        return legs, "opened"
    out = []
    for l in legs:
        if l.get("instrument") != "option":
            out.append(l)
            continue
        iv = _listed_iv(ticker, l, spot)
        if iv is not None and l.get("vol_div"):  # opened allowing for dividends: read today's vol the same way
            k = float(l["strike_price"])
            t = max(1, (date.fromisoformat(l["expiration"]) - on).days) / 365.0
            iv = vol_with_dividends(iv, "put" if k < spot else "call", spot, k, t, leg_div(l, on))
        if iv is None or not (0.5 * float(l["vol"]) <= iv <= 2.0 * float(l["vol"])):
            return legs, "opened"
        out.append(dict(l, vol=iv))
    return out, "today"


def _marks_out(legs: list[dict], marked: list[dict], source: str) -> dict:
    """What the Portfolio says about a trade's marks: the source and, per option leg, the vol now and when opened."""
    rows = [{"strike": l["strike_price"], "type": l["option_type"], "vol": m.get("vol"), "open_vol": l.get("vol"),
             **({"div": True} if l.get("vol_div") and l.get("listed_vol") != l.get("vol") else {})}
            for l, m in zip(legs, marked) if l.get("instrument") == "option"]
    return {"source": source, "legs": rows}


def _divs(ticker: str) -> Optional[list]:
    """market.cash_dividends, or None (price without dividends) with no market-data key (tests, offline dev)."""
    import os
    if not os.getenv("ALPACA_API_KEY"):
        return None
    try:
        return market.cash_dividends(ticker)
    except Exception:
        return None


def with_divs(legs: list[dict], divs: Optional[list], on: date) -> list[dict]:
    """Pure: the legs with the dividends a trade opened `on` is priced with. Each option leg gets "divs", the cash
    dividends expected after `on` and on or before its expiry (strategy.dividend_schedule: declared ex-dates, later
    ones projected; the idea card reads the same ones), [] when none are due; each stock leg gets "div_from" (the
    open day), from which it is paid the dividends declared while held (stock_dividends). No data (divs None): the
    legs come back as they are and the trade prices without dividends, as before."""
    if divs is None:
        return legs
    out = []
    for l in legs:
        if l.get("instrument") == "option":
            exp = date.fromisoformat(l["expiration"])
            sch = dividend_schedule(divs, on, exp)
            l = dict(l, divs=[{"ex_date": d["ex_date"].isoformat(), "rate": round(float(d["rate"]), 4)}
                              for d in sch["before"]] if sch["pays"] else [])
        elif l.get("instrument") == "stock":
            l = dict(l, div_from=on.isoformat())
        out.append(l)
    return out


def stock_dividends(legs: list[dict], divs: Optional[list], on: date) -> float:
    """Pure: dollars one unit of the trade has been paid (bought shares) or charged (sold shares) in cash dividends on
    its stock legs: every dividend in `divs` (market.cash_dividends, actual ones) with an ex-date after the leg's
    "div_from" and on or before `on`, the way practice shares are paid (paper_trading). Legs without "div_from"
    (trades opened before 2026-12-11) get none, as before. Owed from the ex-date on: counted in the trade's value
    from then, though a real broker pays on the pay date."""
    total = 0.0
    for l in legs:
        if l.get("instrument") != "stock" or not l.get("div_from") or not divs:
            continue
        frm = date.fromisoformat(str(l["div_from"])[:10])
        paid = sum(float(d["rate"]) for d in divs if frm < d["ex_date"] <= on)
        total += (1 if l["action"] == "Buy" else -1) * float(l.get("quantity", 100)) * paid
    return total


def _stock_divs(ticker: str, legs: list[dict], on: date) -> float:
    if not any(l.get("instrument") == "stock" and l.get("div_from") for l in legs):
        return 0.0
    return stock_dividends(legs, _divs(ticker), on)


def _div_words(legs: list[dict]) -> str:
    n = len({d["ex_date"] for l in legs if l.get("instrument") == "option" for d in (l.get("divs") or [])})
    if not n:
        return ""
    return (" It allows for the dividend expected before it expires." if n == 1 else
            f" It allows for the {n} dividends expected before it expires.")


def _divs_ahead(legs: list[dict], on: date) -> list[dict]:
    """The dividends the trade's option prices allow for that are still to come: [{"ex_date", "rate"}] by date."""
    seen = {}
    for l in legs:
        for d in (l.get("divs") or []) if l.get("instrument") == "option" else []:
            if d.get("ex_date", "") > on.isoformat():
                seen[d["ex_date"]] = d
    return [seen[k] for k in sorted(seen)]


def quote(ticker: str, legs_in: list, vol_override: Optional[float] = None, keep_leg_vols: bool = False) -> dict:
    ticker = (ticker or "").upper().strip()
    if not ticker or not market.asset_info(ticker):
        raise PracticeError("That isn't a stock we can trade.")
    legs = _clean_legs(legs_in, ticker, keep_leg_vols)
    spot = float(market.latest_price(ticker))
    vol, vol_source = _vol(ticker), "estimate"
    on = market.today()
    # Close Call's spreads keep no dividends (they settle on the close); other trades allow for them (with_divs)
    divs = None if any(l.get("whole_cents") for l in legs) else _divs(ticker)
    dl = with_divs(legs, divs, on)

    def div_vol(iv: float, kind: str, i: int) -> float:
        # the feed's implied vols leave dividends out: convert, so the dividend isn't counted twice (the card's way)
        l = legs[i]
        t = max(1, (date.fromisoformat(l["expiration"]) - on).days) / 365.0
        return vol_with_dividends(iv, kind, spot, float(l["strike_price"]), t, leg_div(dl[i], on))

    ivs = []
    for i, l in enumerate(legs):  # price with the market's implied volatility when available (captures smile and skew)
        if l["instrument"] == "option":
            try:
                iv = market.option_iv(ticker, l["option_type"], l["strike_price"], date.fromisoformat(l["expiration"]))
            except Exception:
                iv = None
            if iv:
                ivs.append(div_vol(float(iv), l["option_type"].lower(), i))
    if ivs:
        vol, vol_source = min(1.5, max(0.05, sum(ivs) / len(ivs))), "market"
    if not keep_leg_vols and not vol_override and not any(l.get("vol") for l in legs):
        # Same rule as the idea card (strategy.price_at_strike_vols): each strike at its own listed implied vol, so
        # the trade opens at the debit the card showed, not at one average vol (which drops the skew).
        sv = _strike_vols(ticker, legs, spot, vol)
        if sv:
            new = []
            for i, l in enumerate(legs):
                if i in sv:
                    side = "put" if float(l["strike_price"]) < spot else "call"
                    l = dict(l, vol=div_vol(sv[i], side, i))
                    if divs is not None:  # marked the same way later (mark_legs); trades without it keep the old way
                        l.update(listed_vol=sv[i], vol_div=True)
                new.append(l)
            legs = new
            vol_source = "strike"
    if vol_override:  # one volatility for every leg (Yes / No prices YES and NO alike, so they add up to the payout)
        vol, vol_source = min(1.5, max(0.05, float(vol_override))), "market"
    legs = with_divs(legs, divs, on)
    entry = unit_value(legs, spot, vol)
    worst = float(library.economics(_priced(legs, spot, vol), spot)["max_loss"])
    set_aside = max(entry, worst, 1.0)
    return {"ticker": ticker, "legs": legs, "spot": spot, "vol": vol, "vol_source": vol_source,
            "unit_value": entry, "unit_set_aside": set_aside}


def open_trade(user_id: str, ticker: str, structure: str, legs_in: list, contracts: int, belief: str = "",
               vol_override: Optional[float] = None, keep_leg_vols: bool = False) -> dict:
    contracts = int(contracts or 1)
    if not 1 <= contracts <= MAX_CONTRACTS:
        raise PracticeError(f"Choose between 1 and {MAX_CONTRACTS} contracts.")
    q = quote(ticker, legs_in, vol_override, keep_leg_vols)
    need = q["unit_set_aside"] * contracts
    try:  # SPY at the same moment and from the same live price as the S&P comparison's "now" (benchmark.py)
        spy = float(market.latest_price("SPY"))
        spy = spy if spy > 0 else None
    except Exception:
        spy = None
    eng = _engine()
    with eng._lock:
        eng._initialize_user(user_id)
        with eng._get_db_connection() as conn:
            init(conn)
            cash = float(conn.execute("SELECT cash_balance FROM users WHERE user_id = ?", (user_id,)).fetchone()["cash_balance"])
            if need > cash + 1e-6:
                raise PracticeError(f"This needs about ${need:,.0f} and your practice account has ${cash:,.0f}.")
            pid = f"opt-{uuid.uuid4().hex[:12]}"
            conn.execute("UPDATE users SET cash_balance = cash_balance - ?, buying_power = buying_power - ? WHERE user_id = ?",
                         (Decimal(str(round(need, 2))), Decimal(str(round(need, 2))), user_id))
            conn.execute("""INSERT INTO option_positions (position_id, user_id, ticker, structure, legs, contracts, entry_value,
                            set_aside, vol, belief, status, opened_at, open_spot, open_spy)
                            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                         (pid, user_id, q["ticker"], (structure or "Options")[:40], json.dumps(q["legs"]), contracts,
                          q["unit_value"], q["unit_set_aside"], q["vol"], (belief or "")[:300], "open",
                          _now_utc(), q["spot"], spy))
    try:  # practice options open right away, even when the market is closed (unlike practice shares): say so
        closed = not market.clock().get("is_open", True)
    except Exception:
        closed = False
    return {"status": "success", "position_id": pid, "set_aside": round(need, 2), "market_closed": closed,
            "message": f"Opened {contracts} {q['ticker']} {structure or 'options'} contract{'s' if contracts > 1 else ''} "
                       f"with practice money (about ${need:,.0f} set aside). "
                       + ("Each strike priced at its own implied volatility from the latest listed options." if q.get("vol_source") == "strike"
                          else "Priced with the market's implied volatility." if q.get("vol_source") == "market" else "Prices are estimates.")
                       + _div_words(q["legs"])
                       + (f" Options trade only in regular hours ({market.regular_hours_text()}), so it opened now at an estimate from the last prices; it doesn't wait for the open."
                          if closed else "")}


# Stock splits on practice options, the way the options exchange (OCC) adjusts listed contracts: a whole-number split
# (2-for-1, 10-for-1) turns each contract into `ratio` contracts at strike / ratio; any other split (3-for-2, or a
# reverse 1-for-10) keeps the contract count and changes what each contract delivers (150 shares, or 10), which at
# per-share terms is the strike / ratio on 100 x ratio shares. Either way the trade is worth exactly what it was the
# moment before (the stock's price is divided by the same ratio), so a split is no gain or loss. Without this, a
# 2-for-1 halved the stock price against the old strikes and a call read as nearly worthless.
SPLIT_BUDGET = 3.0  # seconds of lookups per load (market caches each stock's splits 12 h)


def _ratio_is_whole(ratio: float) -> bool:
    return ratio > 1 and abs(ratio - round(ratio)) < 1e-9


def apply_split(legs: list[dict], contracts: int, entry_value: float, set_aside: float, ratio: float) -> dict:
    """Pure: the trade after a `ratio`-for-1 split (2.0 = 2-for-1, 0.1 = 1-for-10). Returns {"legs", "contracts",
    "entry_value", "set_aside"} (the last two per contract, as stored). Totals (contracts x per-contract values) and
    what the trade is worth at the new price don't change."""
    ratio = float(ratio)
    whole = _ratio_is_whole(ratio)
    out = []
    for l in legs:
        l = dict(l)
        if l["instrument"] == "stock":
            if not whole:  # a whole-number split multiplies contracts instead (each still holds 100 shares)
                l["quantity"] = round(float(l["quantity"]) * ratio, 4)
        else:
            l["strike_price"] = round(float(l["strike_price"]) / ratio, 3)  # OCC rounds adjusted strikes to $0.001
            if l.get("divs"):  # dividends expected a share, on the new share count
                l["divs"] = [dict(d, rate=round(float(d["rate"]) / ratio, 6)) for d in l["divs"]]
            if not whole:  # each contract now delivers 100 x ratio shares
                l["quantity"] = round(float(l.get("quantity") or 1) * ratio, 4)
        out.append(l)
    if whole:
        r = int(round(ratio))
        return {"legs": out, "contracts": int(contracts) * r, "entry_value": float(entry_value) / r,
                "set_aside": float(set_aside) / r}
    return {"legs": out, "contracts": int(contracts), "entry_value": float(entry_value), "set_aside": float(set_aside)}


def _split_list(r) -> list[dict]:
    try:
        return json.loads(r["splits"] or "[]")
    except (IndexError, KeyError, TypeError, ValueError):
        return []


def _apply_splits(conn, rows: list) -> list:
    """Applies every split whose ex-date has come (after the trade opened, on or before its expiration) to these open
    trades, once each, and returns the rows as they now stand (dicts). Never raises; without market-data keys (tests,
    offline dev) there are no splits."""
    import time as _t
    from backend.paper_trading import _PLAIN_TICKER, _ny_day, _splits
    out = [dict(r) for r in rows]
    found: dict = {}
    t0 = _t.time()
    for tk in dict.fromkeys(r["ticker"] for r in out):
        if not _PLAIN_TICKER.match(str(tk or "")):
            continue
        if found and _t.time() - t0 > SPLIT_BUDGET:  # slow feed: the rest on a later load
            break
        try:
            found[tk] = [x for x in (_splits(tk) or []) if x.get("ex_date") and float(x.get("ratio") or 0) > 0
                         and abs(float(x["ratio"]) - 1) > 1e-9]
        except Exception as e:
            print(f"[practice_options] splits {tk}: {e}")
    today = market.today()
    for r in out:
        sp = found.get(r["ticker"])
        if not sp:
            continue
        legs = json.loads(r["legs"])
        exps = [l["expiration"] for l in legs if l["instrument"] == "option"]
        opened = _ny_day(r["opened_at"])
        done = _split_list(r)
        have = {d.get("ex_date") for d in done}
        changed = False
        for x in sorted(sp, key=lambda x: x["ex_date"]):
            ex = x["ex_date"]
            if (ex.isoformat() in have or opened is None or not exps or not opened < ex <= today
                    or ex > date.fromisoformat(max(exps))):
                continue  # opened on or after the ex-date (already at the new price), expired first, or done
            ratio = float(x["ratio"])
            new = apply_split(legs, r["contracts"], r["entry_value"], r["set_aside"], ratio)
            done.append({"ex_date": ex.isoformat(), "ratio": ratio,
                         "contracts_before": int(r["contracts"]), "contracts_after": new["contracts"],
                         "strikes_before": [l.get("strike_price") for l in legs if l["instrument"] == "option"],
                         "strikes_after": [l.get("strike_price") for l in new["legs"] if l["instrument"] == "option"],
                         "shares_each": round(100 * ratio, 4) if not _ratio_is_whole(ratio) else 100})
            legs = new["legs"]
            r.update(contracts=new["contracts"], entry_value=new["entry_value"], set_aside=new["set_aside"])
            if r.get("open_spot"):
                r["open_spot"] = float(r["open_spot"]) / ratio  # the opening price on the new scale
            changed = True
        if changed:
            r["legs"], r["splits"] = json.dumps(legs), json.dumps(done)
            conn.execute("UPDATE option_positions SET legs = ?, contracts = ?, entry_value = ?, set_aside = ?, "
                         "open_spot = ?, splits = ? WHERE position_id = ? AND status = 'open'",
                         (r["legs"], r["contracts"], r["entry_value"], r["set_aside"], r.get("open_spot"),
                          r["splits"], r["position_id"]))
    return out


def _open_spot(r, col: str = "open_spot") -> Optional[float]:
    try:
        v = r[col]
    except (IndexError, KeyError):
        return None
    return float(v) if v else None


def _now_utc() -> str:
    """Stored with its UTC offset: a bare server time read as the phone's local time put evening US closes on the next day."""
    return datetime.now(timezone.utc).isoformat()


def _expiry_close(exp: date) -> datetime:
    """The close on expiration day (New York), when an expiring trade settles: 4pm, or 1pm on an early-close day
    (market.NYSE_EARLY_CLOSE). Options stop trading at that close, so on Thu 2026-12-24 a 4pm cut-off would have let a
    trade expiring that day be closed by hand from 1pm to 4pm at after-hours prices, after its settlement price was set."""
    return datetime.combine(exp, time(13 if exp.isoformat() in market.NYSE_EARLY_CLOSE else 16),
                            tzinfo=market.NY or timezone.utc)


def _aware(ts) -> Optional[datetime]:
    """A stored time as an aware datetime. Older rows have no offset: an expiry settle was written as 'T16:00:00'
    (meant New York), everything else was the server clock (UTC)."""
    if not ts:
        return None
    try:
        d = datetime.fromisoformat(str(ts).replace("Z", "+00:00").replace(" ", "T"))
    except ValueError:
        return None
    if d.tzinfo:
        return d
    if d.time() == time(16):
        return d.replace(tzinfo=market.NY or timezone.utc)
    return d.replace(tzinfo=timezone.utc)


def _settle(conn, row, value_now: float, when: Optional[str] = None, settle_price: Optional[float] = None) -> float:
    back = row["set_aside"] * row["contracts"] + (value_now - row["entry_value"]) * row["contracts"]
    back = max(0.0, back)
    conn.execute("UPDATE users SET cash_balance = cash_balance + ?, buying_power = buying_power + ? WHERE user_id = ?",
                 (Decimal(str(round(back, 2))), Decimal(str(round(back, 2))), row["user_id"]))
    conn.execute("UPDATE option_positions SET status = 'closed', closed_at = ?, close_value = ?, settle_price = ? "
                 "WHERE position_id = ?", (when or _now_utc(), value_now, settle_price, row["position_id"]))
    return back


def _expired(legs: list[dict]) -> Optional[date]:
    exps = [date.fromisoformat(l["expiration"]) for l in legs if l["instrument"] == "option"]
    last = max(exps) if exps else None
    return last if last and last <= market.today() else None


def _past_expiry(legs: list[dict]) -> Optional[date]:
    """The expiration date once its New York close (4pm, 1pm on an early close) has passed (the trade can no longer be
    closed by hand)."""
    exp = _expired(legs)
    if exp and (exp < market.today() or market.now_ny() >= _expiry_close(exp)):
        return exp
    return None


def _settle_price(ticker: str, exp: date) -> Optional[float]:
    """The stock's official close on expiration day (or the last session before it, for a holiday expiry). None
    until that day is over and its bar is in: the trade waits rather than settling at a later price."""
    try:
        got = market.session_close_on(ticker, exp)
    except Exception:
        got = None
    return float(got[1]) if got else None


def _odds(legs: list[dict], entry_value: float, spot: float, vol: float, contracts: int) -> Optional[dict]:
    try:
        from .strategy import position_odds
        return position_odds(legs, float(entry_value), spot, float(vol), market.today(), contracts)
    except Exception:
        return None


def _greeks(legs: list[dict], spot: float, vol: float, contracts: int) -> Optional[dict]:
    """Greeks of the whole trade today (strategy.position_greeks x contracts), at the same spot, vols (each strike's
    mark when it has one), dividends and expiry its marks use, so delta and theta match how the shown value moves.
    Close Call's spreads (whole_cents) are marked with plain Black-Scholes, so their Greeks skip the exercise floor."""
    try:
        from .strategy import position_greeks
        g = position_greeks(legs, spot, float(vol), market.today(), units=int(contracts or 1),
                             floor=not any(l.get("whole_cents") for l in legs))
    except Exception:
        return None
    if not g:
        return None
    return {"delta": g["delta"], "gamma": g["gamma"], "theta": g["theta"], "vega": g["vega"], "days": g["days"], "rate": g["rate"],
            "per_leg_vols": all(l.get("vol") for l in legs if l.get("instrument") == "option")}


# "Where the gain came from" (2026-12-15): a desk explains a book's P&L by what moved. The gain since the open is
# re-priced in steps with the same unit_value the marks use, each step changing one thing: (1) time passes to today at
# the opening price and opening vols; (2) the stock moves from its opening price to now; (3) the vols move to today's
# marks (zero unless marks are re-read from quotes, mark source 'today'); then dividends paid on the trade's shares.
# Exact by construction: the steps add up to the shown gain, and anything left (the opening price vs the model at the
# open, e.g. cent rounding) is "the rest". The split depends on the order (with a big move, time decay itself depends
# on where the stock is), which the Portfolio says. Display only: values and gains are unchanged.
def pnl_explain(open_legs: list[dict], marked_legs: list[dict], entry_value: float, open_spot: Optional[float],
                spot: float, vol: float, opened_on: Optional[date], on: date, contracts: int,
                stock_divs: float = 0.0) -> Optional[dict]:
    """Pure: the trade's gain since it opened (all contracts, $) split into time, the stock's move, volatility,
    dividends on its shares and the rest. None without the opening price or day (trades opened before Dec 5, 2026
    stored no opening price)."""
    try:
        open_spot = float(open_spot or 0)
        spot = float(spot or 0)
    except (TypeError, ValueError):
        return None
    if open_spot <= 0 or spot <= 0 or opened_on is None or opened_on > on:
        return None
    n = int(contracts or 1)
    v0 = unit_value(open_legs, open_spot, vol, on=opened_on)
    v1 = unit_value(open_legs, open_spot, vol, on=on)
    v2 = unit_value(open_legs, spot, vol, on=on)
    v3 = unit_value(marked_legs, spot, vol, on=on)
    total = round((v3 + stock_divs - float(entry_value)) * n, 2)
    parts = {"time": round((v1 - v0) * n, 2), "stock": round((v2 - v1) * n, 2), "vol": round((v3 - v2) * n, 2),
             "dividends": round(stock_divs * n, 2)}
    rest = round(total - sum(parts.values()), 2)
    return {**parts, "rest": rest, "total": total, "days": (on - opened_on).days,
            "open_spot": round(open_spot, 2), "spot": round(spot, 2)}


# "What if" (2026-12-15): Greeks are slopes at today's price, so they say little about a big move on a trade with
# curvature (a short put, a condor). A desk reads a scenario grid instead: the whole trade re-priced, not
# approximated, at a few stock prices, now and at expiration. Same unit_value as the marks, so the "now" row at 0%
# is the gain the Portfolio shows. Moves are sized to the trade's own volatility (about half, one and two standard
# deviations of the stock to expiration, rounded to a plain percent), so a one-week SPY spread isn't shown a 20%
# crash and a long-dated NVDA call isn't shown only 5%. Volatilities stay at each strike's mark (sticky strike).
# Display only: values, marks and gains are unchanged.
NICE_MOVES = (0.01, 0.02, 0.03, 0.05, 0.075, 0.10, 0.15, 0.20, 0.30, 0.40, 0.50)
VOL_SHIFT = 0.05  # +/- 5 volatility points, on every strike at once


def scenario_moves(sd: float) -> list[float]:
    """Pure: three plain stock moves (fractions), near 0.5, 1 and 2 standard deviations `sd`, each larger than
    the last, from NICE_MOVES."""
    out = []
    for target in (0.5 * sd, sd, 2 * sd):
        pool = [m for m in NICE_MOVES if not out or m > out[-1]]
        if not pool:
            break
        out.append(min(pool, key=lambda m: abs(math.log(m / max(target, 1e-4)))))
    return out


def _future_stock_divs(legs: list[dict], on: date, until: date) -> float:
    """Dollars one unit's stock legs would still be paid (bought) or charged (sold) in the dividends its option legs
    are priced with, ex-date after `on` and on or before `until`. Only legs paid dividends (div_from) count."""
    if not any(l.get("instrument") == "stock" and l.get("div_from") for l in legs):
        return 0.0
    ahead = {}
    for l in legs:
        for d in (l.get("divs") or []) if l.get("instrument") == "option" else []:
            if on.isoformat() < str(d.get("ex_date", "")) <= until.isoformat():
                ahead[d["ex_date"]] = float(d.get("rate") or 0)
    per_share = sum(ahead.values())
    return sum((1 if l["action"] == "Buy" else -1) * float(l.get("quantity", 100)) * per_share
               for l in legs if l.get("instrument") == "stock" and l.get("div_from"))


def scenarios(marked_legs: list[dict], entry_value: float, spot: float, vol: float, on: date, contracts: int,
              stock_divs: float = 0.0) -> Optional[dict]:
    """Pure: the trade's gain since it opened (all contracts, $) if the stock were at each of a few prices, re-priced
    with unit_value: "now" (today, at today's marks' vols) and at the first option expiration (each option worth
    what exercising pays, plus the dividends its shares would still be paid by then). Also the gain now if every
    strike's volatility rose or fell VOL_SHIFT. None if the trade has no option legs left or no price."""
    opts = [l for l in marked_legs if l.get("instrument") == "option"]
    try:
        spot = float(spot or 0)
        vol = float(vol or 0)
    except (TypeError, ValueError):
        return None
    if not opts or spot <= 0 or vol <= 0:
        return None
    exp = min(date.fromisoformat(str(l["expiration"])[:10]) for l in opts)
    days = (exp - on).days
    if days <= 0:
        return None
    n = int(contracts or 1)
    entry = float(entry_value)
    vols = [float(l.get("vol") or vol) for l in opts]
    sd = (sum(vols) / len(vols)) * math.sqrt(days / 365.0)
    moves = scenario_moves(sd)
    later = _future_stock_divs(marked_legs, on, exp)

    def gain(legs, s, when, extra=0.0):
        return round((unit_value(legs, s, vol, on=when) + stock_divs + extra - entry) * n, 2)

    rows = []
    for m in [-x for x in reversed(moves)] + [0.0] + moves:
        s = spot * (1 + m)
        rows.append({"move": m, "price": round(s, 2), "now": gain(marked_legs, s, on), "expiry": gain(marked_legs, s, exp, later)})

    def shifted(dv):
        return [dict(l, vol=max(0.01, float(l.get("vol") or vol) + dv)) if l.get("instrument") == "option" else l
                for l in marked_legs]

    now = gain(marked_legs, spot, on)
    return {"rows": rows, "expiration": exp.isoformat(), "days": days, "sd": round(sd, 4),
            "now": now, "vol_shift": VOL_SHIFT,
            "vol_up": round(gain(shifted(VOL_SHIFT), spot, on) - now, 2),
            "vol_down": round(gain(shifted(-VOL_SHIFT), spot, on) - now, 2),
            "mixed_expiry": len({l["expiration"] for l in opts}) > 1,
            "later_divs": round(later * n, 2)}


def _scenarios(r, mlegs: list[dict], spot: float, sdiv: float) -> Optional[dict]:
    try:
        return scenarios(mlegs, r["entry_value"], spot, float(r["vol"]), market.today(), r["contracts"], sdiv)
    except Exception as e:
        print(f"[practice_options] scenarios {r['position_id']}: {e}")
        return None


def _explain(r, legs: list[dict], mlegs: list[dict], spot: float, on: date, sdiv: float) -> Optional[dict]:
    try:
        from backend.paper_trading import _ny_day
        return pnl_explain(legs, mlegs, r["entry_value"], _open_spot(r), spot, float(r["vol"]), _ny_day(r["opened_at"]),
                           on, r["contracts"], sdiv)
    except Exception as e:
        print(f"[practice_options] explain {r['position_id']}: {e}")
        return None


def positions(user_id: str) -> list[dict]:
    """Open option trades with what they're worth now. Trades past expiration settle here, at the expiration-day
    close; until that close is in, they show as 'settling' at their value at today's price."""
    import time as _t
    eng = _engine()
    out = []
    t0 = _t.monotonic()
    with eng._lock:
        with eng._get_db_connection() as conn:
            init(conn)
            rows = conn.execute("SELECT * FROM option_positions WHERE user_id = ? AND status = 'open' ORDER BY opened_at DESC",
                                (user_id,)).fetchall()
            rows = _apply_splits(conn, rows)  # before settling: an expiration-day close is on the new scale
            for r in rows:
                legs = json.loads(r["legs"])
                exp = _expired(legs)
                done = _past_expiry(legs)
                if done and done < market.today():
                    px = _settle_price(r["ticker"], done)
                    if px is not None:  # settled at what it was worth at the expiration-day close
                        _settle(conn, r, unit_value(legs, px, r["vol"], on=done) + _stock_divs(r["ticker"], legs, done),
                                when=_expiry_close(done).isoformat(), settle_price=px)
                        continue
                try:
                    spot = float(market.latest_price(r["ticker"]))
                except Exception:
                    spot = None
                if spot is None:
                    continue
                # past expiry, or out of lookup time this load: the opening vols (expired legs need none)
                mlegs, msrc = mark_legs(r["ticker"], legs, spot, on=exp,
                                        lookup=not done and _t.monotonic() - t0 <= MARK_BUDGET)
                v = unit_value(mlegs, spot, r["vol"], on=exp) if exp else unit_value(mlegs, spot, r["vol"])
                sdiv = _stock_divs(r["ticker"], legs, exp or market.today())  # dividends paid on its shares
                v += sdiv
                pnl = (v - r["entry_value"]) * r["contracts"]
                out.append({
                    "position_id": r["position_id"], "ticker": r["ticker"], "structure": r["structure"],
                    "contracts": r["contracts"], "legs": mlegs, "spot": spot, "belief": r["belief"],
                    # the legs as opened (their opening vols), for the S&P comparison sized at the open (benchmark.py)
                    "open_legs": legs, "marks": _marks_out(legs, mlegs, msrc),
                    "stock_dividends": round(sdiv * r["contracts"], 2),
                    # the dividends its option prices allow for, still to come (none for trades opened before Dec 11)
                    "divs_ahead": _divs_ahead(legs, exp or market.today()),
                    "set_aside": round(r["set_aside"] * r["contracts"], 2),
                    "value": round(r["set_aside"] * r["contracts"] + pnl, 2),
                    "pnl": round(pnl, 2), "pnl_pct": round(pnl / max(1.0, r["set_aside"] * r["contracts"]) * 100, 2),
                    "expiration": max(l["expiration"] for l in legs if l["instrument"] == "option"),
                    "opened_at": r["opened_at"], "estimated": True, "settling": bool(done),
                    # for the risk card: the shares the trade acts like today, and the vol its marks use
                    "delta": round(unit_delta(mlegs, spot, r["vol"], on=exp) * r["contracts"], 1),
                    "pricing_vol": r["vol"], "open_spot": _open_spot(r), "open_spy": _open_spot(r, "open_spy"),
                    "splits": _split_list(r),
                    "floored_puts": [] if done else floored_puts(mlegs, spot, r["vol"]),
                    # risk-neutral chances from here to expiration, on the same vols as the marks (display only)
                    "odds": None if done else _odds(mlegs, r["entry_value"], spot, r["vol"], r["contracts"]),
                    # Greeks of the whole trade today, on the marks' own vols (display only)
                    "greeks": None if done else _greeks(mlegs, spot, r["vol"], r["contracts"]),
                    # the gain since the open split into time, the stock's move, volatility and dividends (display only)
                    "explain": None if done else _explain(r, legs, mlegs, spot, exp or market.today(), sdiv),
                    # the gain if the stock were at a few prices, now and at expiration, fully re-priced (display only)
                    "scenarios": None if done else _scenarios(r, mlegs, spot, sdiv),
                })
    return out


def close(user_id: str, position_id: str) -> dict:
    eng = _engine()
    with eng._lock:
        with eng._get_db_connection() as conn:
            init(conn)
            r = conn.execute("SELECT * FROM option_positions WHERE position_id = ? AND user_id = ? AND status = 'open'",
                             (position_id, user_id)).fetchone()
            if not r:
                raise PracticeError("That trade is already closed.")
            r = _apply_splits(conn, [r])[0]
            if _past_expiry(json.loads(r["legs"])):
                raise PracticeError("This trade has expired. It settles at the closing price on expiration day, "
                                    "and the cash comes back once that price is in.")
            spot = float(market.latest_price(r["ticker"]))
            mlegs, _src = mark_legs(r["ticker"], json.loads(r["legs"]), spot)  # the Portfolio's marks (cached vols)
            v = unit_value(mlegs, spot, r["vol"]) + _stock_divs(r["ticker"], mlegs, market.today())
            back = _settle(conn, r, v)
            pnl = (v - r["entry_value"]) * r["contracts"]
    return {"status": "success", "cash_back": round(back, 2), "pnl": round(pnl, 2),
            "message": f"Closed. {'Gain' if pnl >= 0 else 'Loss'} of ${abs(pnl):,.0f} (estimated)."}


def outcomes(user_id: str, ids: list[str]) -> dict:
    """What became of these trades (Close Call links its answers to them): money set aside, and once closed or
    settled, the gain on the same cash numbers as the Portfolio's closed list. Read only; settling happens in
    positions(). {position_id: {"cost", "status": "open" | "closed", "pnl", "expired"}}."""
    ids = [i for i in dict.fromkeys(ids or []) if i]
    if not ids:
        return {}
    out = {}
    eng = _engine()
    with eng._get_db_connection() as conn:
        init(conn)
        marks = ",".join("?" for _ in ids)
        rows = conn.execute(f"SELECT * FROM option_positions WHERE user_id = ? AND position_id IN ({marks})",
                            (user_id, *ids)).fetchall()
        for r in rows:
            held = r["set_aside"] * r["contracts"]
            o = {"cost": round(held, 2), "status": r["status"], "pnl": None, "expired": False}
            if r["status"] == "closed":
                back = max(0.0, held + ((r["close_value"] or 0.0) - r["entry_value"]) * r["contracts"])
                o["pnl"] = round(back - held, 2)
                exps = [l["expiration"] for l in json.loads(r["legs"]) if l.get("instrument") == "option"]
                shut = _aware(r["closed_at"])
                o["expired"] = bool(exps and shut and shut >= _expiry_close(date.fromisoformat(max(exps))))
            out[r["position_id"]] = o
    return out


def closed(user_id: str, limit: int = 50) -> list[dict]:
    """Closed or expired option trades, newest first. The gain is the cash that came back minus the cash set aside,
    the same numbers that moved the practice account (so a trade that settled at zero shows its whole set-aside lost).
    An expired trade carries the stock's expiration-day close it settled at (`settle_price`), so the row can say why
    it paid what it paid."""
    eng = _engine()
    out = []
    lookups = 0
    with eng._get_db_connection() as conn:
        init(conn)
        rows = conn.execute("SELECT * FROM option_positions WHERE user_id = ? AND status = 'closed' "
                            "ORDER BY closed_at DESC LIMIT ?", (user_id, limit)).fetchall()
        for r in rows:
            legs = json.loads(r["legs"])
            held = r["set_aside"] * r["contracts"]
            back = max(0.0, held + ((r["close_value"] or 0.0) - r["entry_value"]) * r["contracts"])
            exps = [l["expiration"] for l in legs if l.get("instrument") == "option"]
            exp = max(exps) if exps else None
            shut, opened = _aware(r["closed_at"]), _aware(r["opened_at"])
            # expired = settled at (or after) the close on expiration day (4pm, 1pm early); a close earlier that day is normal
            expired = bool(exp and shut and shut >= _expiry_close(date.fromisoformat(exp)))
            settle = r["settle_price"] if expired else None
            if expired and settle is None and lookups < 5:  # settled before the price was stored: look it up once
                lookups += 1
                settle = _settle_price(r["ticker"], date.fromisoformat(exp))
                if settle is not None:
                    conn.execute("UPDATE option_positions SET settle_price = ? WHERE position_id = ?",
                                 (settle, r["position_id"]))
            out.append({
                "kind": "options", "id": r["position_id"], "ticker": r["ticker"], "structure": r["structure"],
                "contracts": r["contracts"], "legs": legs, "belief": r["belief"] or None,
                "cost": round(held, 2), "proceeds": round(back, 2), "pnl": round(back - held, 2),
                "pnl_pct": round((back - held) / max(1.0, held) * 100, 2),
                "expiration": exp, "expired": expired,
                "settle_price": round(float(settle), 2) if settle is not None else None,
                "opened_at": opened.isoformat() if opened else r["opened_at"],
                "closed_at": shut.isoformat() if shut else r["closed_at"], "estimated": True,
                "pricing_vol": r["vol"], "open_spot": _open_spot(r), "open_spy": _open_spot(r, "open_spy"),
                    "splits": _split_list(r),
            })
    return out


# Closing for real (2026-12-12, Builder). Practice trades close at the model's mark with no bid/ask cost ("What this
# leaves out" on /methods). A finance reviewer will ask what the same trade would fetch on the listed quotes, so the
# Portfolio's Close button shows it beside the practice estimate: each leg you own sold at its listed bid, each leg
# you're short bought back at its ask (the "natural" price), and the middle of the two. Information only: the practice
# close still pays the mark, and nothing here changes how trades are priced, marked or settled.
WIDE_LEG = 0.5   # a leg whose bid/ask gap is over half its mid (or has no bid) is too wide to read as a price


def exit_from_chain(legs: list[dict], chain: list[dict], spot: float, contracts: int, mark_unit: float,
                    entry_unit: float, set_aside_unit: float, cash_unit: float = 0.0) -> Optional[dict]:
    """Pure: what closing `contracts` units of this trade would get on the listed quotes in `chain`
    (market.option_chain_near rows: type, strike, expiration, bid, ask). Per leg: a long option is sold at its bid, a
    short one bought back at its ask (natural), or both at the middle (mid); shares at `spot`. Totals are in dollars
    for the whole trade, beside the practice mark. The gain counts the cash that would come back the way the practice
    close does (never below losing what was set aside). `cash_unit` = dividends already paid on the trade's shares
    (in the mark too, so they count the same either way). None when an option leg has no listed contract or no ask."""
    rows, nat, mid = [], float(cash_unit), float(cash_unit)
    wide = False
    for l in legs:
        sign = 1 if l["action"] == "Buy" else -1
        q = int(l.get("quantity") or 1)
        if l["instrument"] == "stock":
            nat += sign * spot * q
            mid += sign * spot * q
            continue
        exp = date.fromisoformat(l["expiration"])
        kind = l["option_type"].lower()
        k = float(l["strike_price"])
        r = next((c for c in chain if c["type"] == kind and abs(float(c["strike"]) - k) < 0.005
                  and c["expiration"] == exp), None)
        if not r or float(r["ask"]) <= 0:
            return None
        bid, ask = float(r["bid"]), float(r["ask"])
        m = (bid + ask) / 2 if bid > 0 else ask / 2
        leg_wide = bid <= 0 or (ask - bid) > WIDE_LEG * m
        wide = wide or leg_wide
        nat += (bid if sign > 0 else -ask) * 100 * q
        mid += sign * m * 100 * q
        rows.append({"action": l["action"], "type": kind, "strike": k, "expiration": l["expiration"], "quantity": q,
                     "bid": round(bid, 2), "ask": round(ask, 2), "wide": leg_wide})
    if not rows:
        return None
    held = set_aside_unit * contracts

    def gain(unit: float) -> float:
        return round(max(-held, (unit - entry_unit) * contracts), 2)
    return {"legs": rows, "contracts": contracts,
            "natural": round(nat * contracts, 2), "mid": round(mid * contracts, 2), "mark": round(mark_unit * contracts, 2),
            "gain_natural": gain(nat), "gain_mid": gain(mid), "gain_mark": gain(mark_unit),
            "cost": round((mark_unit - nat) * contracts, 2), "wide": wide}


def exit_quote(user_id: str, position_id: str) -> dict:
    """The listed-quote side of closing one open practice options trade (exit_from_chain), at the Portfolio's marks.
    {'available': False, 'why': ...} when it can't be read (expired, a leg not listed, the quote feed unavailable)."""
    eng = _engine()
    with eng._get_db_connection() as conn:
        init(conn)
        r = conn.execute("SELECT * FROM option_positions WHERE position_id = ? AND user_id = ? AND status = 'open'",
                         (position_id, user_id)).fetchone()
        if not r:
            return {"available": False, "why": "That trade is already closed."}
        r = _apply_splits(conn, [r])[0]
    legs = json.loads(r["legs"])
    if _past_expiry(legs):
        return {"available": False, "why": "It has expired: it settles at the expiration-day close, not on quotes."}
    try:
        spot = float(market.latest_price(r["ticker"]))
    except Exception:
        return {"available": False, "why": "Live prices didn't load just now."}
    mlegs, _src = mark_legs(r["ticker"], legs, spot)
    sdiv = _stock_divs(r["ticker"], mlegs, market.today())
    mark = unit_value(mlegs, spot, r["vol"]) + sdiv
    opts = [l for l in legs if l["instrument"] == "option"]
    chain: list[dict] = []
    try:
        for exp in sorted({l["expiration"] for l in opts}):
            ks = [float(l["strike_price"]) for l in opts if l["expiration"] == exp]
            mid_k = (min(ks) + max(ks)) / 2
            band = max(abs(k / mid_k - 1) for k in ks) + 0.01
            chain += market.option_chain_near(r["ticker"], mid_k, date.fromisoformat(exp), days=0, band=band)
    except Exception:
        chain = []
    got = exit_from_chain(legs, chain, spot, r["contracts"], mark, r["entry_value"], r["set_aside"], sdiv)
    if not got:
        return {"available": False, "why": "Not every strike in this trade has a listed quote right now."}
    try:
        regular = market.is_open()
    except Exception:
        regular = None
    # Which option feed the quotes came from: the free "indicative" one can lag and differ a little from the real
    # exchanges' best bid/ask, and the Portfolio says so (polish 2026-12-12).
    feed = os.getenv("ALPACA_OPTIONS_FEED", "indicative")
    return {"available": True, "ticker": r["ticker"], "spot": spot, "market_open": regular, "feed": feed, **got}
