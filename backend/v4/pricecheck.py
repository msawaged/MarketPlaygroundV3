"""
Option "Price check" (2026-11-10): is this option fairly priced, cheap or expensive, and what does it cost to trade?

Three honest checks, no "free money" claims:
  1. Put-call parity. For the same strike and expiration, C - P should be close to S - K*exp(-rT) (the European
     relationship; US stock options are American, so dividends, borrow costs and early exercise legitimately pull
     C - P below it). We say whether the gap is inside the bid-ask spread, and what it usually means when it isn't.
     Parity gaps on listed options are not an arbitrage for retail traders: market makers close real ones in
     microseconds, and the spreads on three legs cost more than the gap.
  2. Implied vs realized volatility. Implied volatility (the move the price assumes) vs how much the stock has
     actually moved over 20 and 60 trading days. Implied usually runs a little above realized (the variance risk
     premium), so "normal" reaches above 1x. With 20+ days of our own daily log we also show where today's
     at-the-money IV sits in its recent range.
  3. Trading cost: the bid-ask spread as a share of the price (what an immediate round trip costs).

Every check made for a pick is written to feature_log at the moment it is made (point in time), so the brain can
later test whether "cheap" options really did better, without look-ahead. The daily at-the-money IV log
(option_vol_daily) builds the history that test needs.
"""
from __future__ import annotations

import json
import math
import os
import time
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from . import db, market

_cache: dict = {}
CACHE_SECONDS = 600


def risk_free() -> float:
    """Annual risk-free rate: the same one the cards, practice marks and Close Call price with (strategy.RISK_FREE,
    4%; the 3-month T-bill was about 3.8% in Nov 2026), so a parity check and a card's price never disagree on it.
    MP_RISK_FREE overrides here only."""
    from .strategy import RISK_FREE
    v = os.getenv("MP_RISK_FREE")
    return float(v) if v else RISK_FREE


def _closest(rows: list[dict], kind: str, strike: float, expiration: date) -> Optional[dict]:
    rows = [r for r in rows if r["type"] == kind]
    if not rows:
        return None
    return min(rows, key=lambda r: abs((r["expiration"] - expiration).days) / 30.0 + abs(r["strike"] - strike) / max(strike, 1.0) * 10)


def _mid(r: Optional[dict]) -> Optional[float]:
    if not r or r["bid"] <= 0 or r["ask"] <= 0 or r["ask"] < r["bid"]:
        return None
    return (r["bid"] + r["ask"]) / 2


def parity(call: dict, put: dict, spot: float, rate: float, today: Optional[date] = None) -> Optional[dict]:
    """Pure: the parity gap for a call/put pair at the same strike and expiration."""
    cm, pm = _mid(call), _mid(put)
    if cm is None or pm is None or spot <= 0:
        return None
    t = max(1, (call["expiration"] - (today or date.today())).days) / 365.0
    k = call["strike"]
    lhs = cm - pm
    rhs = spot - k * math.exp(-rate * t)
    gap = lhs - rhs
    tol = (call["ask"] - call["bid"]) / 2 + (put["ask"] - put["bid"]) / 2 + 0.01
    return {"call_minus_put": round(lhs, 4), "parity_value": round(rhs, 4), "gap": round(gap, 4),
            "spread_cost": round(tol, 4), "within_spread": abs(gap) <= tol, "years": round(t, 4)}


def parity_text(p: Optional[dict], u: str) -> str:
    if not p:
        return "Couldn't compare with the matching put/call right now (no two-sided quotes)."
    if p["within_spread"]:
        return (f"Calls and puts at this strike agree with each other: put-call parity holds within the bid-ask spread "
                f"(gap ${abs(p['gap']):.2f} vs ${p['spread_cost']:.2f} of spread).")
    if p["gap"] < 0:
        return (f"Calls are about ${-p['gap']:.2f} a share cheaper than parity with the put says. That usually means the market "
                f"expects {u} dividends before expiration, the stock is costly to borrow, or the put carries early-exercise value. "
                f"Not free money: trading the three pieces costs about ${p['spread_cost']:.2f} in spreads, and big firms close real gaps instantly.")
    return (f"Calls are about ${p['gap']:.2f} a share richer than parity with the put says. That's rare and usually a stale or "
            f"one-sided quote, not a riskless gain: after spreads (about ${p['spread_cost']:.2f}) there's little or nothing left.")


def _pct_text(x: float) -> str:
    """A small share as plain words: 0.3% stays 0.3%, never rounds to 0%."""
    pct = x * 100
    if pct < 0.1:
        return "less than 0.1%"
    return f"{pct:.1f}%" if pct < 10 else f"{pct:.0f}%"


def vol_verdict(iv: Optional[float], rv60: Optional[float]) -> tuple[str, Optional[float]]:
    if not iv or not rv60:
        return "unknown", None
    ratio = iv / rv60
    if ratio < 0.9:
        return "cheap", ratio
    if ratio > 1.35:
        return "expensive", ratio
    return "normal", ratio


def _vol_text(verdict: str, iv: Optional[float], rv20: Optional[float], rv60: Optional[float], ratio: Optional[float],
              who: str = "At-the-money options on this stock") -> str:
    if verdict == "unknown":
        if iv:   # an implied vol but too little price history to compare it with
            return (f"{who} {'is' if who.startswith('This') else 'are'} priced for {iv * 100:.0f}% yearly volatility. "
                    "There isn't enough price history yet to compare that with how much the stock actually moves.")
        return "No implied volatility for this contract right now."
    swings = f"{rv60 * 100:.0f}% a year over the last 60 trading days"
    if rv20:
        swings += f" ({rv20 * 100:.0f}% over the last 20)"
    base = (f"{who} {'is' if who.startswith('This') else 'are'} priced for {iv * 100:.0f}% yearly volatility. The stock's actual daily swings work out to "
            f"{swings}, so implied is {ratio:.2f}x realized.")
    if verdict == "cheap":
        return base + " That's cheap: options on this stock are priced for less movement than it has been showing."
    if verdict == "expensive":
        return base + " That's expensive: the stock has to move more than it has been for options to pay off. Often it's an earnings date or other news, or the whole market is nervous."
    if ratio < 1.0:
        return base + " That's normal, at the low end: options here are priced for a little less movement than the stock has shown."
    if ratio > 1.2:
        return base + (" That's normal, at the high end: implied usually runs above realized, and here it runs well above, "
                       "so a buyer needs bigger moves than the stock has been making.")
    return base + " That's normal: implied usually runs a little above realized."


def _history(u: str, atm_iv: Optional[float]) -> Optional[dict]:
    if not atm_iv:
        return None
    since = (date.today() - timedelta(days=370)).isoformat()
    rows = [r["atm_iv"] for r in db.query("SELECT atm_iv FROM option_vol_daily WHERE underlying = ? AND day >= ? AND atm_iv IS NOT NULL",
                                          (u, since))]
    if len(rows) < 20:
        return {"days": len(rows), "percentile": None}
    below = sum(1 for v in rows if v < atm_iv)
    return {"days": len(rows), "percentile": round(below / len(rows), 3)}


def _atm(chain: list[dict], spot: float, target: date,
         years_fn=None) -> tuple[Optional[float], Optional[int], Optional[float]]:
    """At-the-money IV (avg of call and put nearest the spot, expiration nearest target), its days, and put-call skew.

    With years_fn (expiration -> market.quote_years), the IVs are read off the call and put quotes themselves on the
    quote clock, so a weekend or holiday doesn't inflate them; the feed's IV is the fallback."""
    if not chain:
        return None, None, None
    exp = min({r["expiration"] for r in chain}, key=lambda e: abs((e - target).days))
    if years_fn:
        from . import yesno
        own = yesno.atm_quote_iv([r for r in chain if r["expiration"] == exp], spot, years_fn(exp))
        if own and abs(own[1] / spot - 1) <= 0.03:
            return own[0], (exp - date.today()).days, own[2]
    same = [r for r in chain if r["expiration"] == exp and r["iv"]]
    if not same:
        return None, None, None
    k = min({r["strike"] for r in same}, key=lambda s: abs(s - spot))
    c = next((r["iv"] for r in same if r["strike"] == k and r["type"] == "call"), None)
    p = next((r["iv"] for r in same if r["strike"] == k and r["type"] == "put"), None)
    ivs = [v for v in (c, p) if v]
    return (sum(ivs) / len(ivs) if ivs else None), (exp - date.today()).days, (p - c if c and p else None)


def check(underlying: str, option_type: str, strike: float, expiration: str, pick_id: Optional[str] = None,
          card: Optional[dict] = None) -> dict:
    u = underlying.upper().strip()
    kind = (option_type or "").lower()
    if kind not in ("call", "put"):
        return {"available": False, "reason": "Price check is for calls and puts."}
    try:
        exp = date.fromisoformat(str(expiration)[:10])
    except ValueError:
        return {"available": False, "reason": "That idea has no expiration date."}
    key = (u, kind, round(float(strike), 2), exp.isoformat())
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < CACHE_SECONDS:
        res = hit[1]
    else:
        res = _compute(u, kind, float(strike), exp)
        _cache[key] = (time.time(), res)
    if pick_id and res.get("available"):
        try:
            db.execute("INSERT INTO feature_log (id, feature, subject, pick_id, as_of, value, created_at) VALUES (?,?,?,?,?,?,?)",
                       (f"fl-{uuid.uuid4().hex[:16]}", "price_check", res["contract"], pick_id, res["as_of"],
                        json.dumps({k: res[k] for k in ("iv", "rv20", "rv60", "iv_rv", "vol_verdict", "spread_pct", "parity")}),
                        datetime.now(timezone.utc).isoformat()))
        except Exception:
            pass
    if card and res.get("available"):  # per request, never cached or logged: the card's own estimate vs the quote
        try:
            cmp_ = card_vs_listed(res, card.get("premium"), strike, expiration, card.get("vol"), card.get("vol_source"),
                                  card.get("spot"))
        except Exception:
            cmp_ = None
        if cmp_:
            res = dict(res, card=cmp_)
    return res


def _compute(u: str, kind: str, strike: float, exp: date) -> dict:
    chain = market.option_chain_near(u, strike, exp)
    c = _closest(chain, kind, strike, exp)
    if not c:
        return {"available": False, "reason": f"No live option prices for {u} near that strike and date right now."}
    twin = next((r for r in chain if r["type"] != kind and r["strike"] == c["strike"] and r["expiration"] == c["expiration"]), None)
    try:
        spot = market.latest_price(u)
        dates, closes = market.daily_closes(u)
        rv20 = market.realized_vol(closes, len(closes) - 1, 20) if len(closes) > 25 else None
        rv60 = market.realized_vol(closes, len(closes) - 1, 60) if len(closes) > 65 else None
    except Exception:
        return {"available": False, "reason": f"No stock price for {u} right now."}
    call, put = (c, twin) if kind == "call" else (twin, c)
    is_open = market.is_open()
    # Outside market hours the stock's last trade and the options' last quotes come from different moments, which
    # makes fake parity gaps. Only judge parity while the market is open.
    par = parity(call, put, spot, risk_free()) if twin and is_open else None
    mid = _mid(c)
    spread_pct = round((c["ask"] - c["bid"]) / mid, 4) if mid else None
    atm_chain = chain if abs(c["strike"] / spot - 1) < 0.08 else market.option_chain_near(u, spot, c["expiration"], band=0.05)
    from . import yesno
    atm_iv, atm_days, skew = _atm(atm_chain, spot, c["expiration"], market.quote_years)
    # The contract's own vol on the same quote clock (the feed's number mixes clocks off-hours: on Sunday Nov 22
    # 2026 it read SPY's $695 Nov 27 call at 47% and the put at 37%).
    own_iv = yesno.quote_iv(c, spot, market.quote_years(c["expiration"]))
    if own_iv:
        c = dict(c, iv=own_iv)
    # Cheap/expensive is judged on AT-THE-MONEY implied vol vs realized vol. Far-from-the-money strikes carry extra
    # implied vol from the volatility smile/skew (normal, not "expensive"), and deep in-the-money ones often have no IV
    # in the feed. The contract's own IV is reported beside it.
    iv = atm_iv or c["iv"]
    iv_src = "at-the-money options" if atm_iv else "this contract"
    verdict, ratio = vol_verdict(iv, rv60)
    moneyness = c["strike"] / spot - 1 if spot else 0
    smile_text = None
    # Only when the strike's own IV really differs (2+ vol points); "48% vs 48%" is no smile to explain.
    if c["iv"] and atm_iv and abs(moneyness) > 0.07 and abs(c["iv"] - atm_iv) >= 0.02:
        smile_text = (f"This strike is {abs(moneyness) * 100:.0f}% {'above' if moneyness > 0 else 'below'} the stock price; its own volatility is "
                      f"{c['iv'] * 100:.0f}% vs {atm_iv * 100:.0f}% at the money. That difference (the volatility smile) is normal for "
                      "strikes far from the price, not a sign of a bad deal.")
    hist = _history(u, atm_iv)
    clock_text = None
    if not is_open and (own_iv or atm_iv):
        lc = market.last_close_dt()
        clock_text = (f"Options trade only in regular hours ({market.regular_hours_text()}): these are the {lc.strftime('%a %b')} {lc.day} closing quotes, so volatility "
                      "is measured from that close to the expiration (counting from now would make the same prices "
                      "look more volatile).")
    cost_text = ("No two-sided quote right now, so the trading cost is unknown." if spread_pct is None else
                 f"Buyers pay ${c['ask']:.2f}, sellers get ${c['bid']:.2f}: buying and selling right away would cost about "
                 f"{_pct_text(spread_pct)} of the price." + (" That's a wide spread; use a limit order." if spread_pct > 0.1 else ""))
    hist_text = None
    if hist and hist["percentile"] is not None:
        hist_text = f"Today's at-the-money volatility is higher than on {hist['percentile'] * 100:.0f}% of the last {hist['days']} days we logged."
    elif hist:
        hist_text = f"We've logged {hist['days']} day{'s' if hist['days'] != 1 else ''} of {u} option volatility so far; a range comparison starts at 20."
    headline = {"cheap": "Cheap vs how much the stock moves", "expensive": "Expensive vs how much the stock moves",
                "normal": "Normal price vs how much the stock moves", "unknown": "Partly checked"}[verdict]
    if par and not par["within_spread"] and verdict == "normal":
        headline = "Normal price vs the stock's moves, with a parity gap"
    return {
        "available": True, "as_of": datetime.now(timezone.utc).isoformat(), "underlying": u, "contract": c["symbol"],
        "type": kind, "strike": c["strike"], "expiration": c["expiration"].isoformat(), "spot": round(spot, 2),
        "bid": c["bid"], "ask": c["ask"], "mid": round(mid, 4) if mid else None, "spread_pct": spread_pct,
        "iv": round(iv, 4) if iv else None, "rv20": round(rv20, 4) if rv20 else None, "rv60": round(rv60, 4) if rv60 else None,
        "iv_rv": round(ratio, 3) if ratio else None, "vol_verdict": verdict, "parity": par, "risk_free": risk_free(),
        "atm_iv": round(atm_iv, 4) if atm_iv else None, "history": hist, "headline": headline,
        "iv_source": iv_src if iv else None,
        "contract_iv": round(c["iv"], 4) if c["iv"] else None,
        "lines": [l for l in (_vol_text(verdict, iv, rv20, rv60, ratio, "At-the-money options on this stock" if atm_iv else "This option"), smile_text, (parity_text(par, u) if is_open else "Put-call parity is checked while the market is open (overnight, stock and option prices come from different moments)."),
                              cost_text, hist_text, clock_text) if l],
        "note": ("Prices come from a free data feed that can lag a little. Realized volatility is the standard deviation of "
                 "daily closing moves (log returns), annualized. " + (f"Parity uses mid prices and a {risk_free() * 100:.1f}% risk-free rate; "
                 "US stock options are American-style, so dividends and early exercise can explain a gap. " if par else "")
                 + "A guide, not a guarantee."),
    }


def _usd(x: float) -> str:
    return f"${x:,.2f}"


def _strike(x: float) -> str:
    """A strike as the card prints it: $225, $197.50 (not $197.5)."""
    return f"${x:,.0f}" if abs(x - round(x)) < 0.005 else f"${x:,.2f}"


def _date(d) -> str:
    """'2027-06-17' -> 'Jun 17, 2027', as the card prints its dates."""
    x = date.fromisoformat(str(d)[:10])
    return f"{x:%b} {x.day}, {x.year}"


def card_vs_listed(res: dict, card_premium: Optional[float], card_strike: Optional[float] = None,
                   card_expiration: Optional[str] = None, card_vol: Optional[float] = None,
                   card_vol_source: Optional[str] = None, card_spot: Optional[float] = None) -> Optional[dict]:
    """Pure: the idea card's own option price next to the listed quote this check found (2026-11-18).

    A card prices every leg with Black-Scholes at ONE volatility (the at-the-money implied vol near its expiry, or the
    stock's past volatility when no listed implied vol was available), so strikes away from the money miss the skew; since 2026-11-18 a live
    card whose every leg is listed prices each leg at its own strike's implied vol ('implied_strike', card_vol is then
    that leg's vol), so a remaining gap is quote drift or time. The card is priced
    when it is built (cached up to a day). A reviewer comparing with his own screen should see both numbers and why
    they differ. Information only: the card, its payoff and grading are unchanged. None without a card price."""
    if not res or not res.get("available") or card_premium is None or card_premium <= 0:
        return None
    same = (card_strike is None or abs(float(res["strike"]) - float(card_strike)) < 0.005) and \
           (not card_expiration or str(card_expiration)[:10] == res["expiration"])
    mid, bid, ask = res.get("mid"), res.get("bid"), res.get("ask")
    vol_txt = ""
    if card_vol and card_vol_source == "implied_strike":
        vol_txt = f" at {card_vol * 100:.0f}% volatility (this strike's own listed implied volatility when the card was built)"
    elif card_vol:
        why = {"implied": "the market's at-the-money implied volatility, ",
               "historical": "the stock's past volatility, since no implied volatility from listed options was available when the card was built; "}.get(card_vol_source or "", "")
        vol_txt = f" at {card_vol * 100:.0f}% volatility ({why}one number for every strike)"
    out = {"premium": round(float(card_premium), 2), "same_contract": same, "mid": mid, "diff": None, "diff_pct": None,
           "in_spread": None}
    lines = [f"This card prices it at {_usd(card_premium)} a share{vol_txt}."]
    if not same:
        k = float(card_strike) if card_strike is not None else float(res["strike"])
        k_txt = f"{_strike(k)} strike" + (f", {_date(card_expiration)}" if card_expiration else "")
        lines.append(f"The card's contract ({k_txt}) isn't listed, so this check uses the closest listed one "
                     f"({_strike(float(res['strike']))} strike, {_date(res['expiration'])}): a different "
                     "contract, so its price isn't comparable one for one. A real order would use a listed contract.")
    elif not mid:
        lines.append("There's no two-sided listed quote right now to compare it with.")
    else:
        diff = float(card_premium) - float(mid)
        half = (float(ask) - float(bid)) / 2
        out.update(diff=round(diff, 2), diff_pct=round(diff / mid, 4), in_spread=abs(diff) <= half + 0.005)
        quote = f"{_usd(mid)} ({_usd(bid)} bid / {_usd(ask)} ask)"
        if out["in_spread"]:
            lines.append(f"The listed mid is {quote}, so the card's price is inside the bid-ask spread: in line with the market.")
        else:
            lines.append(f"The listed mid is {quote}, so the card is {_usd(abs(diff))} {'higher' if diff > 0 else 'lower'} "
                         f"({abs(diff / mid) * 100:.0f}%). A real buy pays near the ask, a real sale gets near the bid.")
            moved = card_spot and res.get("spot") and abs(float(res["spot"]) / float(card_spot) - 1) >= 0.01
            if moved:
                lines.append(f"Part of the gap is time: the card was priced with {res['underlying']} at {_usd(float(card_spot))}; "
                             f"it's {_usd(float(res['spot']))} now.")
            elif card_vol and res.get("contract_iv") and abs(float(res["contract_iv"]) - float(card_vol)) >= 0.02 \
                    and (diff > 0) == (float(card_vol) > float(res["contract_iv"])):  # a lower vol can't explain a higher price
                lines.append(f"Most of the gap is volatility: this strike trades at {float(res['contract_iv']) * 100:.0f}% implied "
                         f"volatility {'now ' if card_vol_source == 'implied_strike' else ''}vs the card's {card_vol * 100:.0f}%.")
    out["text"] = " ".join(lines)
    return out


def log_daily(limit: int = 60, force: bool = False) -> dict:
    """Once a trading day after the close: at-the-money IV, realized vol and skew for SPY, QQQ and recently shown tickers."""
    now = market.now_ny()
    day = now.date().isoformat()
    if not force:
        if now.weekday() >= 5 or (now.hour, now.minute) < (16, 15):
            return {"skipped": "not after today's close"}
        if db.query_one("SELECT v FROM kv_cache WHERE k = 'optvol:day'") == {"v": day}:
            return {"skipped": "already logged today"}
    since = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat()
    rows = db.query("SELECT p.ticker, COUNT(*) n FROM picks p JOIN beliefs b ON b.id = p.belief_id "
                    "WHERE p.shown = 1 AND b.created_at >= ? GROUP BY p.ticker ORDER BY n DESC", (since,))
    tickers = ["SPY", "QQQ"] + [r["ticker"] for r in rows if r["ticker"] not in ("SPY", "QQQ")]
    done = 0
    for u in tickers[:limit]:
        try:
            spot = market.latest_price(u)
            chain = market.option_chain_near(u, spot, date.today() + timedelta(days=30), days=20, band=0.06)
            atm_iv, atm_days, skew = _atm(chain, spot, date.today() + timedelta(days=30), market.quote_years)
            if atm_iv is None:
                continue
            dates, closes = market.daily_closes(u)
            rv20 = market.realized_vol(closes, len(closes) - 1, 20) if len(closes) > 25 else None
            rv60 = market.realized_vol(closes, len(closes) - 1, 60) if len(closes) > 65 else None
            db.execute("DELETE FROM option_vol_daily WHERE day = ? AND underlying = ?", (day, u))
            db.execute("INSERT INTO option_vol_daily (day, underlying, spot, atm_iv, atm_days, rv20, rv60, put_call_skew, created_at) "
                       "VALUES (?,?,?,?,?,?,?,?,?)", (day, u, spot, atm_iv, atm_days, rv20, rv60, skew, datetime.now(timezone.utc).isoformat()))
            done += 1
        except Exception:
            continue
    db.execute("DELETE FROM kv_cache WHERE k = 'optvol:day'")
    db.execute("INSERT INTO kv_cache (k, v, created_at) VALUES (?,?,?)", ("optvol:day", day, datetime.now(timezone.utc).isoformat()))
    return {"logged": done, "day": day}
