"""
Rule-based trade structure for v4.

Claude decides WHAT the belief means and WHICH tickers express it. Plain,
predictable rules decide HOW to trade it (structure, strikes, expiry). The
rules are nudged over time by graded results across all users
(see learning.structure_stats), not by guesswork.

Option premiums here are Black-Scholes estimates from realized volatility —
good enough to grade structures consistently. Live quotes should be checked
before placing a real order.
"""
from __future__ import annotations

import math
from datetime import date, timedelta
from typing import Optional

from . import library

STRUCTURES = tuple(library.LIB)  # the full library: see library.py
BULLISH = {n for n, m in library.LIB.items() if "bullish" in m["dirs"]}
BEARISH = {n for n, m in library.LIB.items() if "bearish" in m["dirs"]}
VOLATILE = {n for n, m in library.LIB.items() if "volatile" in m["dirs"] and m["family"] == "options"}
RISK_FREE = 0.04  # a year, the one rate every option price in the app uses (cards, practice marks, Close Call, Price check)


def horizon_bucket(days: int) -> str:
    if days <= 45:
        return "short"
    if days <= 180:
        return "medium"
    return "long"


def default_structure(direction: str, horizon_days: int, conviction: str, risk_profile: str) -> str:
    risk = (risk_profile or "moderate").lower()
    bucket = horizon_bucket(horizon_days)
    if direction == "bullish":
        if risk == "conservative" or bucket == "long":
            return "Buy Stock"
        if risk == "aggressive" and conviction == "high" and bucket == "medium":
            return "Long Call"
        return "Bull Call Spread"
    if direction == "bearish":
        if risk == "conservative":
            return "Sell / Avoid"
        if risk == "aggressive" and conviction == "high":
            return "Long Put"
        return "Bear Put Spread"
    if direction == "volatile":
        if risk == "conservative":
            return "Sell / Avoid"  # buying volatility costs a lot if the move doesn't come; careful = sit it out
        return "Long Straddle" if risk == "aggressive" else "Long Strangle"
    # neutral
    if risk == "conservative":
        return "Sell / Avoid"
    return "Iron Condor"


OPTION_STRUCTURES = {"Long Call", "Bull Call Spread", "Long Put", "Bear Put Spread", "Iron Condor", "Long Straddle", "Long Strangle"}


def vary_structure(structure: str, direction: str, risk_profile: str, rank: int, is_etf: bool, price: float) -> tuple[str, str]:
    """
    Give each belief a mix of ways to trade it instead of three copies of one structure.
    - Cheap stocks (< $10) get shares: their options are usually thin and costly to trade.
    - Balanced (moderate), bullish: funds and the 2nd idea are shares, so there's always a simple
      share-based option next to the options spreads. Bold stays all-options; Careful is all shares already.
    """
    risk = (risk_profile or "moderate").lower()
    if structure in OPTION_STRUCTURES and price < 10:
        return ("Buy Stock" if direction == "bullish" else "Sell / Avoid"), "low price: options are thin"
    if risk == "moderate" and direction == "bullish" and structure in OPTION_STRUCTURES and (is_etf or rank == 1):
        return "Buy Stock", "mix: a simple share-based idea"
    return structure, ""


def choose_structure(
    direction: str,
    horizon_days: int,
    conviction: str,
    risk_profile: str,
    stats: Optional[dict] = None,
    min_samples: int = 40,
    min_edge: float = 0.02,
) -> tuple[str, str]:
    """
    Returns (structure, reason). `stats` maps structure -> {"n": int, "mean": float}
    of graded structure returns for this direction + horizon bucket across ALL users.
    A rule default is only overridden when another structure that fits the same
    direction has enough samples and a clear edge.
    """
    base = default_structure(direction, horizon_days, conviction, risk_profile)
    if not stats:
        return base, "rule"
    allowed = (BULLISH if direction == "bullish" else BEARISH if direction == "bearish"
               else VOLATILE if direction == "volatile" else {"Iron Condor", "Sell / Avoid"})
    if (risk_profile or "").lower() == "conservative":
        allowed = {s for s in allowed if s in ("Buy Stock", "Bear Put Spread", "Sell / Avoid")}
    base_mean = (stats.get(base) or {}).get("mean")
    best, best_mean = base, base_mean if base_mean is not None else -1e9
    for s in allowed:
        st = stats.get(s) or {}
        if st.get("n", 0) >= min_samples and st.get("mean") is not None and st["mean"] > best_mean + min_edge:
            best, best_mean = s, st["mean"]
    if best != base:
        return best, f"learned: {best} has outperformed {base} for {direction}/{horizon_bucket(horizon_days)} beliefs"
    return base, "rule"


# ---------- option math ----------

def _ncdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def div_pv(divs, as_of: date, expiration: date) -> float:
    """Present value today ($ a share, at RISK_FREE) of the cash dividends in `divs` whose ex-date falls after `as_of`
    and on or before `expiration`: what the share price is expected to drop by, in all, before the option expires.
    divs: [{"ex_date": date or "YYYY-MM-DD", "rate": $ a share}] (an option leg's "divs", or dividend_schedule's
    "before"). 0.0 when there are none."""
    tot = 0.0
    for d in divs or []:
        try:
            ex = d["ex_date"] if isinstance(d["ex_date"], date) else date.fromisoformat(str(d["ex_date"])[:10])
            rate = float(d["rate"])
        except (KeyError, TypeError, ValueError):
            continue
        if as_of < ex <= expiration and rate > 0:
            tot += rate * math.exp(-RISK_FREE * (ex - as_of).days / 365.0)
    return tot


def bs_price(spot: float, strike: float, t_years: float, vol: float, kind: str, div: float = 0.0) -> float:
    """Black-Scholes. `div` = present value of the cash dividends due before expiry (div_pv): the escrowed-dividend
    model, the textbook way to price an option on a stock with known cash dividends, prices it on the stock price
    less those dividends (the part of today's price that will be paid out, not kept, by expiry). 0 = no dividends."""
    if t_years <= 0 or vol <= 0 or strike <= 0 or spot <= 0:
        return max(0.0, spot - strike) if kind == "call" else max(0.0, strike - spot)
    s = spot - div if 0 < div < spot else spot
    sq = vol * math.sqrt(t_years)
    d1 = (math.log(s / strike) + (RISK_FREE + 0.5 * vol * vol) * t_years) / sq
    d2 = d1 - sq
    disc = math.exp(-RISK_FREE * t_years)
    if kind == "call":
        return s * _ncdf(d1) - strike * disc * _ncdf(d2)
    return strike * disc * _ncdf(-d2) - s * _ncdf(-d1)


def vol_with_dividends(listed_iv: float, kind: str, spot: float, strike: float, t_years: float, div: float) -> float:
    """The volatility that, with the dividends counted (bs_price's `div`), gives the same price as the listed implied
    volatility gives without them (2026-12-11 later).

    Our quote feed's implied volatilities are backed out of each option's mid by Black-Scholes with NO dividends
    (checked on live quotes: XOM Jun-17-2027 $125 call, feed IV 27.04% -> $39.554 vs a $39.555 mid at our 4% rate; at
    the $160 strike the call reads 26.1% and the put 29.8%, the gap dividends leave when a model ignores them). So the
    dividend is already inside those numbers: pricing at them AND taking the dividends off the stock counts it twice
    (that XOM call came out ~$1.86 below its listed price). Converting each vol this way keeps the option it was read
    from at its listed price, and by put-call parity lets the other kind at that strike use the same vol. `kind` is the
    contract the vol was read from. Unchanged when there's nothing to convert or no vol in 1%-500% matches (or the
    answer is outside half to twice the listed one)."""
    if div <= 0 or listed_iv <= 0 or t_years <= 0 or spot <= 0 or strike <= 0 or div >= spot:
        return listed_iv
    target = bs_price(spot, strike, t_years, listed_iv, kind)
    lo, hi = 0.01, 5.0
    if bs_price(spot, strike, t_years, lo, kind, div) > target or bs_price(spot, strike, t_years, hi, kind, div) < target:
        return listed_iv
    for _ in range(100):
        mid = 0.5 * (lo + hi)
        if bs_price(spot, strike, t_years, mid, kind, div) < target:
            lo = mid
        else:
            hi = mid
    v = 0.5 * (lo + hi)
    return round(v, 4) if 0.5 * listed_iv <= v <= 2.0 * listed_iv else listed_iv


def option_value(spot: float, strike: float, t_years: float, vol: float, kind: str, div: float = 0.0) -> float:
    """What a listed (American-style) option is worth by our estimate: Black-Scholes (on the stock price less the
    dividends due before expiry, `div`, see bs_price), except that an option is never worth less than exercising it
    right now pays. A deep in-the-money European put can sit below strike - stock price (Black-Scholes: $60 stock,
    $100 put, a year out at 40% vol = $37.84), but an American put can be exercised today for $40, so pricing it at
    $37.84 would be an arbitrage. Likewise a call on a stock about to pay a big dividend can be worth less as a
    European than stock price - strike; an American call is exercised before the ex-date instead. With no dividends a
    call is worth at least S - K e^(-rT) > S - K, so that floor never binds. Bounded below, not a full American
    price: what early exercise adds above the floor is left out (each card sizes it: early_exercise). Used for idea cards and
    practice marks; research grading (structure_return) and Close Call (a contract that settles at the close on
    expiry) keep plain bs_price with no dividends."""
    p = bs_price(spot, strike, t_years, vol, kind, div)
    return max(p, strike - spot) if kind == "put" else max(p, spot - strike)


def put_floored(spot: float, strike: float, t_years: float, vol: float, div: float = 0.0) -> bool:
    """True when option_value prices this put at its exercise value (the floor), so it acts like -100 shares."""
    return strike > spot and bs_price(spot, strike, t_years, vol, "put", div) < strike - spot


def call_floored(spot: float, strike: float, t_years: float, vol: float, div: float = 0.0) -> bool:
    """True when option_value prices this call at its exercise value (only possible with dividends due): +100 shares."""
    return div > 0 and strike < spot and bs_price(spot, strike, t_years, vol, "call", div) < spot - strike


def leg_div(leg: dict, as_of: date) -> float:
    """div_pv of an option leg's own "divs" (the dividends it was priced with) up to its expiration."""
    if not leg.get("divs") or not leg.get("expiration"):
        return 0.0
    return div_pv(leg["divs"], as_of, date.fromisoformat(str(leg["expiration"])[:10]))


TREE_STEPS = 400


def early_exercise_premium(spot: float, strike: float, t_years: float, vol: float, kind: str,
                           divs: Optional[list] = None, as_of: Optional[date] = None,
                           steps: int = TREE_STEPS, rate: Optional[float] = None) -> float:
    """What the right to exercise early adds to an option, $ a share (2026-12-14): the American minus the European
    value on one Cox-Ross-Rubinstein binomial tree, at the same vol, RISK_FREE and cash dividends as bs_price.

    Dividends are escrowed, as in bs_price: the tree runs on the stock price less the dividends still to come, and at
    each node the price you could exercise against adds back the ones not yet paid (valued to that node). Taking the
    difference on one tree (a control variate) cancels most of the tree's own error, so bs_price + this premium is
    the American value. Puts: worth something whenever the rate is above zero. Calls: only with a dividend due.
    Reporting only: no price in the app uses it. `rate`: the rate to run the tree at (default RISK_FREE; ratecheck
    passes the rate it is solving for)."""
    import numpy as np
    r = RISK_FREE if rate is None else float(rate)
    if t_years <= 0 or vol <= 0 or strike <= 0 or spot <= 0:
        return 0.0
    ds = []  # (years from now to the ex-date, $ a share)
    for d in divs or []:
        try:
            ex = d["ex_date"] if isinstance(d["ex_date"], date) else date.fromisoformat(str(d["ex_date"])[:10])
            rate = float(d["rate"])
        except (KeyError, TypeError, ValueError):
            continue
        if as_of is not None and rate > 0:
            tx = (ex - as_of).days / 365.0
            if 0 < tx <= t_years:
                ds.append((tx, rate))
    if kind == "call" and not ds:
        return 0.0  # no dividend: never worth exercising a call early
    n = max(50, int(steps))
    dt = t_years / n
    u = math.exp(vol * math.sqrt(dt))
    dn = 1.0 / u
    growth = math.exp(r * dt)
    p = (growth - dn) / (u - dn)
    if not 0.0 < p < 1.0:
        return 0.0
    disc = 1.0 / growth

    def to_come(t: float) -> float:  # value at time t of the dividends whose ex-date is after t
        return sum(a * math.exp(-r * (tx - t)) for tx, a in ds if tx > t + 1e-12)

    s0 = spot - to_come(0.0)
    if s0 <= 0:
        return 0.0
    sign = 1.0 if kind == "call" else -1.0
    j = np.arange(n + 1)
    st = s0 * u ** (n - 2 * j)  # escrowed price at expiry: every dividend paid by then
    eu = np.maximum(sign * (st - strike), 0.0)
    am = eu.copy()
    for i in range(n - 1, -1, -1):
        eu = disc * (p * eu[:-1] + (1 - p) * eu[1:])
        am = disc * (p * am[:-1] + (1 - p) * am[1:])
        full = s0 * u ** (i - 2 * np.arange(i + 1)) + to_come(i * dt)
        am = np.maximum(am, sign * (full - strike))
    return max(0.0, float(am[0] - eu[0]))


def early_exercise(trade: dict, price: float, as_of: date) -> Optional[dict]:
    """How much the card's prices leave out by pricing American options as European with a floor (option_value), per
    option leg and for one unit of the trade (2026-12-14, reporting only; prices, odds, Greeks and grading unchanged).

    A leg's vol read from its OWN listed price (per-strike cards: puts below the stock price, calls at or above it,
    price_at_strike_vols) already has early exercise in it: the feed backs its implied vols out of American prices with
    a European formula, so Black-Scholes at that vol gives back the listed price. Those legs are "in_price". Every
    other leg (a put at or above the stock price on a per-strike card, which takes the call's vol; any leg on a one-vol
    or past-volatility card) is missing max(0, Black-Scholes + premium - option_value). "net" = $ for one unit of the
    trade (x100 x contracts, + for legs bought): what counting it would add to the trade's net cost. None if no
    option legs."""
    legs = [l for l in trade.get("trade_legs") or [] if l.get("instrument") == "option" and l.get("strike_price")]
    if not legs or price <= 0:
        return None
    per_strike = trade.get("vol_source") == "implied_strike"
    base = float(trade.get("vol") or 0)
    out, net = [], 0.0
    for l in legs:
        k, kind = float(l["strike_price"]), str(l.get("option_type", "")).lower()
        exp = date.fromisoformat(str(l["expiration"])[:10])
        t = max((exp - as_of).days, 1) / 365.0
        v = float(l.get("vol") or base)
        if v <= 0 or kind not in ("call", "put"):
            continue
        d = leg_div(l, as_of)
        prem = early_exercise_premium(price, k, t, v, kind, l.get("divs"), as_of)
        in_price = per_strike and kind == ("put" if k < price else "call") and bool(l.get("vol"))
        missing = 0.0 if in_price else max(0.0, bs_price(price, k, t, v, kind, d) + prem
                                          - option_value(price, k, t, v, kind, d))
        q = int(l.get("quantity", 1))
        if not in_price:
            net += (1 if l.get("action") == "Buy" else -1) * missing * 100 * q
        out.append({"strike": k, "kind": kind, "action": l.get("action"), "quantity": q,
                    "premium": round(prem, 4), "missing": round(missing, 4), "in_price": in_price})
    if not out:
        return None
    return {"legs": out, "net": round(net, 2), "steps": TREE_STEPS}


def _cents(x: float) -> str:
    return f"${x:,.2f}"


def early_exercise_note(trade: dict, ticker: str = "") -> Optional[str]:
    """The card's sentence for early_exercise (the trade's "early_exercise"): what it would add, a share and for the
    trade, and which legs already have it in their price. None when there's nothing worth a line (no puts and no
    dividend-paying calls, or every leg's premium under half a cent)."""
    ee = trade.get("early_exercise")
    if not ee:
        return None
    legs = [l for l in ee["legs"] if l["premium"] >= 0.005]
    if not legs:
        if not any(l["kind"] == "put" for l in ee["legs"]):
            return None
        return ("How much does early exercise add? Less than a cent a share on each option here (a binomial tree at "
                "the same volatility and dividends), so pricing them as European changes nothing you'd see.")
    name = lambda l: f"{library._k(l['strike'])} {l['kind']}"
    miss = [l for l in legs if not l["in_price"] and l["missing"] >= 0.005]
    has = [l for l in legs if l["in_price"]]
    parts = []
    if miss:
        each = " and ".join(f"{_cents(l['missing'])}{' a share' if i == 0 else ''} on the {name(l)}"
                            for i, l in enumerate(miss))
        net = float(ee["net"])
        debit = float(trade.get("net_cost") or 0) >= 0
        per = " a contract" if all(l["quantity"] == 1 for l in ee["legs"]) else " for one set of contracts"
        amt = f"${abs(net):,.0f}"
        if abs(net) < 0.5:
            whole = "Across the trade they about cancel out."
        elif debit:
            whole = f"Counted, the trade would cost about {amt} {'more' if net > 0 else 'less'}{per}."
        else:
            whole = f"Counted, the trade would collect about {amt} {'less' if net > 0 else 'more'}{per}."
        parts.append(f"How much does early exercise add? A binomial tree at the same volatility and dividends puts it at "
                     f"{each}. The price here leaves that out: it is Black-Scholes, with the exercise floor. {whole}")
    if has:
        lead = "" if miss else "How much does early exercise add? "
        names = " and ".join(name(l) for l in has)
        one = len(has) == 1
        parts.append(f"{lead}The {names}{' is' if one else ' are'} priced at {'its' if one else 'their'} own listed "
                     f"volatility, which already has early exercise in it (worth about "
                     + ", ".join(_cents(l["premium"]) for l in has) + " a share), so the price shown does too.")
    return " ".join(parts) if parts else None


def with_early_exercise(trade: dict, ticker: str, price: float, as_of: date) -> dict:
    """The card with "early_exercise" and its note, placed after the first exercise note (and the dividend note)."""
    ee = early_exercise(trade, price, as_of)
    if not ee:
        return trade
    out = dict(trade, early_exercise=ee)
    note = early_exercise_note(out, ticker)
    ex = list(out.get("exercise") or [])
    if note and ex:
        ex.insert(2 if out.get("dividends") and len(ex) > 1 else 1, note)
        out["exercise"] = ex
    return out


def position_greeks(legs: list[dict], spot: float, vol: float, as_of: date, floor: bool = True,
                     units: float = 1) -> Optional[dict]:
    """
    Black-Scholes Greeks of one unit of the position (options x100, stock legs in shares), at the same spot,
    vol, dividends (each leg's "divs", see leg_div) and time to expiry the card's prices use. An option priced at its
    exercise value (option_value's floor) counts as -100 shares (put) or +100 (call) with no gamma, theta or vega, the
    slope of the price the card shows. delta: share-equivalents; gamma: change in delta per $1 move;
    theta: $ per calendar day; vega: $ per 1 vol point. None if there are no option legs.
    floor=False: plain Black-Scholes throughout, for Close Call's spreads, which are marked without the floor.
    units: how many units the trade holds. Scaled before rounding: one unit's delta rounded to 0.1 and then times 15
    contracts read "+965 sh" on a trade the risk table, right below, called 964 shares.
    """
    opts = [l for l in legs if l.get("instrument") == "option"]
    if not opts or spot <= 0 or vol <= 0:
        return None
    exp = date.fromisoformat(opts[0]["expiration"])
    days = max((exp - as_of).days, 1)
    t = days / 365.0
    disc = math.exp(-RISK_FREE * t)
    delta = gamma = theta = vega = 0.0
    for l in legs:
        sign = 1.0 if l.get("action") == "Buy" else -1.0
        if l.get("instrument") == "stock":
            delta += sign * l.get("quantity", 100)
            continue
        k = float(l["strike_price"])
        kind = l["option_type"].lower()
        m = sign * l.get("quantity", 1) * 100
        lv = float(l.get("vol") or vol)  # a leg priced at its own strike's implied vol keeps it here too
        dv = leg_div(l, as_of)
        s = spot - dv if 0 < dv < spot else spot  # escrowed dividends (bs_price): d(price)/d(spot) is unchanged
        sq = lv * math.sqrt(t)
        d1 = (math.log(s / k) + (RISK_FREE + 0.5 * lv * lv) * t) / sq
        d2 = d1 - sq
        pdf = math.exp(-0.5 * d1 * d1) / math.sqrt(2 * math.pi)
        decay = -s * pdf * lv / (2 * math.sqrt(t))
        if floor and kind == "put" and put_floored(spot, k, t, lv, dv):
            delta += m * -1.0  # priced at its exercise value (option_value): moves 1:1 with the stock, no time value
            continue
        if floor and kind == "call" and call_floored(spot, k, t, lv, dv):
            delta += m * 1.0
            continue
        if kind == "call":
            dl, th = _ncdf(d1), decay - RISK_FREE * k * disc * _ncdf(d2)
        else:
            dl, th = _ncdf(d1) - 1.0, decay + RISK_FREE * k * disc * _ncdf(-d2)
        th -= dl * RISK_FREE * (spot - s)  # the dividends' present value grows as their dates near
        delta += m * dl
        gamma += m * pdf / (s * sq)
        theta += m * th / 365.0
        vega += m * s * pdf * math.sqrt(t) / 100.0
    return {"delta": round(delta * units, 1), "gamma": round(gamma * units, 2), "theta": round(theta * units, 2),
            "vega": round(vega * units, 2), "vol": round(vol, 4), "days": days, "rate": RISK_FREE}


GENERIC_DIVIDEND = "Prices here assume no dividends"


def dividend_schedule(divs: list[dict], as_of: date, expiration: date) -> dict:
    """Pure: what a stock's regular cash dividends mean for an option expiring on `expiration`.
    divs: [{"ex_date": date, "rate": float, "special": bool}] (market.cash_dividends). Declared ex-dates count as
    they are; after the last known one, the next are projected at the usual gap between the last few ex-dates with the
    latest amount (no projection when the stock looks to have stopped paying). Returns
    {"pays", "rate", "gap_days", "trailing" ($ a share, last 365 days), "before": [{"ex_date", "rate", "declared"}],
    "next_after": date or None}."""
    reg = sorted((d for d in divs if not d.get("special") and d.get("rate", 0) > 0), key=lambda d: d["ex_date"])
    trailing = sum(d["rate"] for d in reg if as_of - timedelta(days=365) < d["ex_date"] <= as_of)
    out = {"pays": False, "rate": None, "gap_days": None, "trailing": round(trailing, 4), "before": [], "next_after": None}
    if not reg:
        return out
    tail = reg[-5:]
    gaps = sorted((b["ex_date"] - a["ex_date"]).days for a, b in zip(tail, tail[1:]))
    gap = gaps[len(gaps) // 2] if gaps else None
    last = reg[-1]
    if gap is None or gap < 20:
        gap = None  # one payment on file, or bunched dates: don't guess a cadence
    stale = (as_of - last["ex_date"]).days > (1.5 * gap if gap else 400)
    out.update(pays=not stale, rate=last["rate"], gap_days=gap)
    if stale:
        return out
    for d in reg:
        if as_of < d["ex_date"] <= expiration:
            out["before"].append({"ex_date": d["ex_date"], "rate": d["rate"], "declared": True})
    nxt = next((d["ex_date"] for d in reg if d["ex_date"] > expiration), None)
    if gap and nxt is None:
        cur = last["ex_date"]
        while True:
            cur = cur + timedelta(days=gap)
            if cur <= as_of:
                continue
            if cur > expiration:
                nxt = cur
                break
            out["before"].append({"ex_date": cur, "rate": last["rate"], "declared": False})
    out["next_after"] = nxt
    return out


def _every(gap: Optional[int]) -> str:
    if not gap:
        return ""
    m = round(gap / 30.4)
    return {0: "", 1: " every month", 3: " every 3 months", 6: " twice a year", 12: " once a year"}.get(
        m, f" every {m} months" if m else "")


def _day(d: date) -> str:
    return f"{d:%b} {d.day}"


def dividend_note(trade: dict, ticker: str, price: float, as_of: date, divs: Optional[list[dict]]) -> Optional[str]:
    """One plain sentence or three on the dividends a card's Black-Scholes prices leave out, for this stock and this
    expiration: how much it pays, which ex-dates fall before expiry, and roughly what allowing for them would do to
    the trade's value (minus the option legs' delta in shares x the dividends: the share price drops by the dividend
    on the ex-date), per contract: the legs are one contract's and the card picks the count, so the Greeks fold's
    whole-position delta is N times this. None when there's nothing to say or no data. Display only."""
    if divs is None or not trade.get("expiration"):
        return None
    opts = [l for l in trade.get("trade_legs") or [] if l.get("instrument") == "option"]
    if not opts or price <= 0:
        return None
    exp = date.fromisoformat(trade["expiration"])
    s = dividend_schedule(divs, as_of, exp)
    exp_s = _day(exp) + (f", {exp.year}" if (exp - as_of).days > 300 else "")  # a year out: "Dec 17, 2027"
    if not s["pays"]:
        return (f"{ticker} hasn't paid a regular cash dividend in the past year, so leaving dividends out of these "
                "prices doesn't change them.")
    rate = s["rate"]
    yld = s["trailing"] / price * 100 if s["trailing"] else None
    pct = "" if not yld else (" (under 0.1% a year at today's price)" if yld < 0.05 else f" ({yld:.1f}% a year at today's price)")
    head = f"{ticker} pays ${rate:,.2f} a share{_every(s['gap_days'])}{pct}."
    if not s["before"]:
        when = f" Its next ex-dividend date is expected around {_day(s['next_after'])}," if s["next_after"] else " No ex-dividend date is expected"
        return (f"{head}{when} after this expires on {exp_s}, so leaving dividends out of these prices doesn't "
                "change them.")
    total = sum(d["rate"] for d in s["before"])
    n = len(s["before"])
    dates = ", ".join(("" if d["declared"] else "about ") + _day(d["ex_date"]) for d in s["before"])
    likely = "is set" if all(d["declared"] for d in s["before"]) else "is likely"
    count = "One ex-dividend date " + likely if n == 1 else f"{n} ex-dividend dates {'are set' if likely == 'is set' else 'are likely'}"
    it = "them" if n > 1 else "it"
    lead = (f"{head} {count} before this expires on {exp_s}: {dates}"
            + (f" (${total:,.2f} a share in all)" if n > 1 else "") + ".")
    if trade.get("no_div") is not None:  # priced with them (price_with_dividends): say what leaving them out would do
        diff = (float(trade["no_div"]["net_cost"]) - float(trade.get("net_cost") or 0)) * 100
        why = (f" The prices here allow for {it}: the share price usually drops by the dividend on the ex-date, which "
               f"makes calls cost less and puts more.")
        if any(l.get("instrument") == "stock" and l.get("action") == "Buy" for l in trade.get("trade_legs") or []):
            why += f" The trade's shares are paid {'the dividends' if n > 1 else 'the dividend'} on top."
        same = ""
        if trade.get("vol_for_divs"):  # vols read from listed prices: say the dividend is counted once
            each = any(l.get("listed_vol") for l in trade.get("trade_legs") or [])
            why += (f" The {'volatilities are' if each and len(opts) > 1 else 'volatility is'} read from the listed prices allowing for "
                    f"{it} too (the quotes' own figures leave dividends out), so the dividend isn't counted twice"
                    + (" and each strike matches the quotes its volatility was read from." if each else "."))
            same = " at the same volatilit" + ("ies" if len(opts) > 1 else "y")
        if abs(diff) < 1:
            return f"{lead}{why} For this trade that's under $1 a contract either way."
        amt = f"${math.floor(abs(diff) + 0.5):,.0f}"
        nd, nc = float(trade["no_div"]["net_cost"]), float(trade.get("net_cost") or 0)
        # Said as what they pay or collect, not "worth more": for a sold put "worth $37 more" read backwards (the put
        # alone is worth $37 LESS without the dividend, so they'd collect $37 less), right after "puts cost more".
        if nc >= 0 and nd >= 0:
            change = f"cost about {amt} {'more' if nd > nc else 'less'} a contract"
        elif nc < 0 and nd < 0:
            change = f"bring in about {amt} {'less' if nd > nc else 'more'} a contract"
        else:
            change = f"move its price by about {amt} a contract"
        return f"{lead}{why} Leaving {it} out{same}, this trade would {change}."
    g = position_greeks(opts, price, float(trade.get("vol") or 0.3), as_of)
    # The whole-share delta the sentence prints, so "+81 shares x $0.65" reads as $53 (it said $52 from delta 80.6).
    raw = (g or {}).get("delta") or 0.0
    delta = math.copysign(math.floor(abs(raw) + 0.5), raw)
    effect = -delta * total
    if abs(effect) >= 1:
        effect = math.copysign(math.floor(abs(effect) + 0.5), effect)  # halves up, as people round
    lead = lead[:-1] + ". The prices here leave dividends out"
    if abs(effect) < 1:
        return (f"{lead}; that's worth under $1 a contract either way (each contract's delta of {delta:+,.0f} shares x "
                f"${total:,.2f}).")
    side = "less" if effect < 0 else "more"
    return (f"{lead}; allowing for {it} would make each contract worth roughly ${abs(effect):,.0f} {side} "
            f"(its delta of {delta:+,.0f} shares x ${total:,.2f}), so the card's numbers look a little "
            f"{'better' if effect < 0 else 'worse'} than they should.")


def with_dividends(trade: dict, ticker: str, price: float, as_of: date, divs: Optional[list[dict]]) -> dict:
    """The card's generic no-dividends sentence (end of the first exercise note) swapped for this stock's own, as
    the second note."""
    note = dividend_note(trade, ticker, price, as_of, divs)
    ex = list(trade.get("exercise") or [])
    if not note or not ex or GENERIC_DIVIDEND not in ex[0]:
        return trade
    ex[0] = ex[0][:ex[0].index(GENERIC_DIVIDEND)].rstrip()
    ex.insert(1, note)
    return dict(trade, exercise=ex, dividends=True)


def price_with_dividends(trade: dict, ticker: str, price: float, as_of: date, divs: Optional[list[dict]]) -> dict:
    """An option card re-priced for the stock's own cash dividends (2026-12-11): every option leg at its own vol on
    the stock price less the dividends due before its expiry (bs_price's escrowed-dividend model; declared ex-dates as
    they are, later ones projected by dividend_schedule), with each leg carrying the dividends it was priced with as
    "divs" [{"ex_date", "rate"}] so the Greeks, the odds, the payoff chart and a practice trade opened from the card
    all use the same ones. Premiums, max loss / gain, breakevens, capital and Greeks are recomputed; "no_div" is the
    net cost of the same legs at the same vols without dividends, so the note can say what leaving them out would
    change. Vols read from listed quotes (vol_source "implied" / "implied_strike") are first converted with
    vol_with_dividends (the feed's IVs leave dividends out); each converted leg keeps the quote's own as "listed_vol"
    (one-vol cards: the trade's), and "vol_for_divs" marks the card. No dividend due before expiry (or no data):
    prices are unchanged and the note says why (with_dividends). Run after price_at_strike_vols. Display pricing
    only: grading (structure_return) and Close Call keep no dividends."""
    legs = trade.get("trade_legs") or []
    opts = [l for l in legs if l.get("instrument") == "option"]
    base = float(trade.get("vol") or 0)
    if divs is None or not opts or price <= 0 or base <= 0 or not trade.get("expiration"):
        return with_dividends(trade, ticker, price, as_of, divs)
    sched = dividend_schedule(divs, as_of, max(date.fromisoformat(l["expiration"]) for l in opts))
    due = [{"ex_date": d["ex_date"].isoformat(), "rate": round(float(d["rate"]), 4)}
           for d in sched["before"]] if sched["pays"] else []
    if not due:
        return with_dividends(trade, ticker, price, as_of, divs)
    # Vols read from listed quotes leave the dividends out (vol_with_dividends): convert them, so the dividend isn't
    # counted twice and each option stays at the price it's listed at. The stock's past volatility needs no change.
    src = trade.get("vol_source")
    vol = base
    if src == "implied":  # one vol for every strike, read from the at-the-money call nearest the card's expiry
        exp0 = date.fromisoformat(trade["expiration"])
        vol = vol_with_dividends(base, "call", price, price, max((exp0 - as_of).days, 1) / 365.0,
                                 div_pv([d for d in due if d["ex_date"] <= exp0.isoformat()], as_of, exp0))
    new_legs, nd_legs = [], []
    for l in legs:
        nd = l
        if l.get("instrument") == "option":
            exp = date.fromisoformat(l["expiration"])
            mine = [d for d in due if d["ex_date"] <= exp.isoformat()]
            t = max((exp - as_of).days, 1) / 365.0
            k, kind, d = float(l["strike_price"]), l["option_type"].lower(), div_pv(mine, as_of, exp)
            if src == "implied_strike" and l.get("vol"):  # read from the out-of-the-money side (price_at_strike_vols)
                lv = float(l["vol"])
                v = vol_with_dividends(lv, "put" if k < price else "call", price, k, t, d)
                if v != lv:
                    l = dict(l, vol=v, listed_vol=lv)
            v = float(l.get("vol") or vol)
            nd = dict(l, est_premium=round(option_value(price, k, t, v, kind), 2))
            l = dict(l, divs=mine, est_premium=round(option_value(price, k, t, v, kind, d), 2))
        new_legs.append(l)
        nd_legs.append(nd)
    econ = library.economics(new_legs, price)
    out = dict(trade, trade_legs=new_legs, net_cost=econ["net_cost"], capital=econ["capital"],
               max_loss=econ["max_loss"], max_profit=econ["max_profit"], break_even=econ["break_even"],
               greeks=position_greeks(new_legs, price, vol, as_of),
               no_div={"net_cost": library.economics(nd_legs, price)["net_cost"]}, div_priced=True)
    if vol != base:
        out.update(vol=vol, listed_vol=base)
    if src in ("implied", "implied_strike") and (vol != base or any(l.get("listed_vol") for l in new_legs)):
        out["vol_for_divs"] = True  # the card's vols were read from listed prices allowing for the dividends
    return with_dividends(out, ticker, price, as_of, divs)


def price_at_strike_vols(trade: dict, price: float, as_of: date, iv_row) -> dict:
    """Re-price an option card's legs at each strike's own listed implied volatility (the smile / skew), instead of
    one at-the-money vol for every strike. Desk convention: each strike takes the out-of-the-money side's vol (puts
    below the stock price, calls at or above it); by put-call parity the same vol prices either kind. Strikes and
    structure are unchanged; premiums, max loss / gain, breakevens, capital and Greeks are recomputed from the new
    premiums (the payoff is read off them, one method for every structure).

    `iv_row(kind, strike, expiration) -> (expiration, strike, iv) | None` (market.option_iv_row). All or nothing:
    every option leg needs a listed contract at its own strike (within 1%) and expiry (within 3 days) with a sane vol
    (half to twice the card's vol); otherwise the trade comes back unchanged (one-vol pricing, labelled as before).
    Display pricing only: grading marks every pick at the stock's realized vol (grader.structure_return)."""
    legs = trade.get("trade_legs") or []
    opts = [l for l in legs if l.get("instrument") == "option"]
    base = float(trade.get("vol") or 0)
    if not opts or base <= 0 or price <= 0:
        return trade
    vols = {}
    for l in opts:
        k = float(l["strike_price"])
        exp = date.fromisoformat(l["expiration"])
        side = "put" if k < price else "call"
        try:
            row = iv_row(side, k, exp)
        except Exception:
            row = None
        if not row or abs(float(row[1]) - k) > 0.01 * k or abs((row[0] - exp).days) > 3:
            return trade
        iv = float(row[2])
        if not (0.5 * base <= iv <= 2.0 * base) or not (0.03 < iv < 4.0):
            return trade
        vols[id(l)] = iv
    t = max((date.fromisoformat(opts[0]["expiration"]) - as_of).days, 1) / 365.0
    new_legs = []
    for l in legs:
        if id(l) in vols:
            v = vols[id(l)]
            l = dict(l, vol=round(v, 4), est_premium=round(option_value(price, float(l["strike_price"]), t, v,
                                                                   l["option_type"].lower()), 2))
        new_legs.append(l)
    econ = library.economics(new_legs, price)
    out = dict(trade, trade_legs=new_legs, vol_source="implied_strike",
               net_cost=econ["net_cost"], capital=econ["capital"], max_loss=econ["max_loss"],
               max_profit=econ["max_profit"], break_even=econ["break_even"],
               greeks=position_greeks(new_legs, price, base, as_of),
               one_vol={"net_cost": trade.get("net_cost"), "vol": trade.get("vol")})
    return out


def strike_step(price: float) -> float:
    if price < 25:
        return 0.5
    if price < 100:
        return 1.0
    if price < 250:
        return 2.5
    return 5.0


def round_strike(x: float, price: float) -> float:
    step = strike_step(price)
    return max(step, round(round(x / step) * step, 2))  # never $0 or below on cheap, jumpy stocks


def _easter(year: int) -> date:
    """Western Easter Sunday (anonymous Gregorian algorithm)."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 19 * l) // 433
    month = (h + l - 7 * m + 90) // 25
    return date(year, month, (h + l - 7 * m + 33 * month + 19) % 32)


def _exchange_holiday_friday(d: date) -> bool:
    """US exchanges closed on this Friday? Only the holidays that can land on a 15th-21st Friday matter here:
    Good Friday, and Juneteenth (since 2022; observed on Friday the 18th when the 19th is a Saturday, e.g. 2027)."""
    if d == _easter(d.year) - timedelta(days=2):
        return True
    return d.year >= 2022 and d.month == 6 and d.day in (18, 19) and (d.day == 19 or date(d.year, 6, 19).weekday() == 5)


def third_friday(year: int, month: int) -> date:
    """The standard monthly expiration: the third Friday, or the Thursday before it when exchanges are closed that
    Friday (June 2027: Juneteenth is observed Fri Jun 18, so June's options expire Thu Jun 17)."""
    d = date(year, month, 15)
    while d.weekday() != 4:
        d += timedelta(days=1)
    return d - timedelta(days=1) if _exchange_holiday_friday(d) else d


MIN_DAYS_TO_EXPIRY = 30


def pick_expiry(as_of: date, horizon_days: int) -> date:
    # Never short-fuse: at least 30 days. Same-day and short-dated options lose beginners the most
    # (Bogousslavsky & Muravyev 2025: 0DTE trades averaged -4.6% vs +0.1% for other options).
    target = as_of + timedelta(days=max(MIN_DAYS_TO_EXPIRY, min(horizon_days, 730)))
    y, m = target.year, target.month
    exp = third_friday(y, m)
    if exp < target:
        m = 1 if m == 12 else m + 1
        y = y + 1 if m == 1 else y
        exp = third_friday(y, m)
    return exp


def _smile(points: list[tuple[float, float]]):
    """(vol at x, d vol / d strike at x) on a straight line between the legs' own (strike, vol) points, flat beyond
    the outer strikes. One point (or a one-vol card) = the same vol everywhere."""
    pts = sorted(points)

    def at(x: float) -> tuple[float, float]:
        if x <= pts[0][0]:
            return pts[0][1], 0.0
        for (k0, v0), (k1, v1) in zip(pts, pts[1:]):
            if x <= k1:
                s = (v1 - v0) / (k1 - k0) if k1 > k0 else 0.0
                return v0 + s * (x - k0), s
        return pts[-1][1], 0.0
    return at


def chance_above(spot: float, x: float, t_years: float, vol_at) -> float:
    """Risk-neutral chance the stock ends above x at expiry, read from the same vols the card's prices use.
    With the vol varying by strike this is the digital with its skew term, N(d2(sigma_x)) - e^(rT) vega dsigma/dK
    (the same formula Close Call uses, yesno.skew_odds), so the chances reproduce the card's own leg prices: e^(-rT)
    times the chance integrated between two strikes is exactly the call spread's Black-Scholes price."""
    if x <= 0:
        return 1.0
    sig, slope = vol_at(x)
    if t_years <= 0 or sig <= 0 or spot <= 0:
        return 1.0 if spot > x else 0.0
    sq = sig * math.sqrt(t_years)
    d1 = (math.log(spot / x) + (RISK_FREE + 0.5 * sig * sig) * t_years) / sq
    d2 = d1 - sq
    vega = spot * math.exp(-0.5 * d1 * d1) / math.sqrt(2 * math.pi) * math.sqrt(t_years)
    p = _ncdf(d2) - math.exp(RISK_FREE * t_years) * vega * slope
    return min(1.0, max(0.0, p))


PAST_VOL_DAYS = 60   # the past window the card's implied volatility is set beside (market.features "vol60")


def vol_context(trade: dict, price: float, as_of: date, past20: Optional[float], past60: Optional[float],
                history_days: int = 0) -> Optional[dict]:
    """Pure, display only (2026-12-15): the volatility a live option card is priced at, beside how much the stock has
    actually moved. A desk's first question about any option price is "is that vol rich or cheap?", and the card
    showed the implied vol alone.
    implied: the card's at-the-money implied vol (trade["vol"]: the ATM call nearest the card's expiry, the base the
    per-strike vols are read around). past20 / past60: close-to-close volatility of the stock's daily log returns over
    the last 20 / 60 sessions, annualized (market.realized_vol on the adjusted daily closes, as of the card's date).
    move_*: one standard deviation of the stock's return to the first option expiry, vol x sqrt(calendar days / 365),
    at the implied vol and at the past-60-day pace; ratio = implied / past60. Only for cards priced off listed options
    ("implied" / "implied_strike"): a card priced at the past volatility has nothing to compare. None without 60
    sessions of history (realized_vol would quietly use fewer) or with an implausible input."""
    if trade.get("vol_source") not in ("implied", "implied_strike"):
        return None
    opts = [l for l in trade.get("trade_legs") or [] if l.get("instrument") == "option"]
    iv = float(trade.get("vol") or 0)
    if not opts or price <= 0 or not past60 or history_days < PAST_VOL_DAYS or not (0.03 < iv < 4.0):
        return None
    p60 = float(past60)
    if not (0.05 < p60 < 2.5):   # realized_vol clamps to [0.05, 2.5]: a clamped value isn't a measurement
        return None
    days = max((date.fromisoformat(opts[0]["expiration"]) - as_of).days, 1)
    rt = math.sqrt(days / 365.0)
    p20 = float(past20) if past20 and 0.05 < float(past20) < 2.5 else None
    return {"implied": round(iv, 4), "past20": round(p20, 4) if p20 else None, "past60": round(p60, 4),
            "days": days, "expiration": opts[0]["expiration"],
            "move_implied": round(iv * rt, 4), "move_past": round(p60 * rt, 4),
            "ratio": round(iv / p60, 3), "price": round(float(price), 2)}


def expiry_odds(trade: dict, price: float, as_of: date) -> Optional[dict]:
    """The risk-neutral chances behind an option card: that it ends with a gain at expiration, that it pays its
    full max gain, and that it loses its full max loss (in %), read from the vols the card's own prices use.

    The payoff at expiry is piecewise linear with kinks at strikes, so the price line splits at every strike and
    breakeven into stretches that are wholly a gain, a loss, the max gain or the max loss; each stretch's chance is
    the risk-neutral chance of ending in it (chance_above). Risk-neutral, not a forecast: it's what option prices
    imply, before bid/ask, with the dividends the prices allow for (none when the card leaves them out) and no early
    exercise (the same assumptions as the prices). Display only:
    grading never reads it. None when there are no option legs or the legs expire on different days."""
    legs = trade.get("trade_legs") or []
    opts = [l for l in legs if l.get("instrument") == "option"]
    base = float(trade.get("vol") or 0)
    if not opts or price <= 0 or base <= 0 or len({l["expiration"] for l in opts}) != 1:
        return None
    days = max((date.fromisoformat(opts[0]["expiration"]) - as_of).days, 1)
    t = days / 365.0
    per_strike = trade.get("vol_source") == "implied_strike" and all(l.get("vol") for l in opts)
    pts = sorted({(float(l["strike_price"]), float(l["vol"])) for l in opts}) if per_strike else [(price, base)]
    vol_at = _smile(pts)
    dv = leg_div(opts[0], as_of)  # the dividends the card's prices allow for: the stock ends lower by them
    fwd_spot = price - dv if 0 < dv < price else price
    econ = library.economics(legs, price)
    bes = [float(b) for b in str(econ["break_even"]).split(" / ")] if econ.get("break_even") else []
    ks = sorted({float(l["strike_price"]) for l in opts})
    edges = sorted({0.0, *ks, *[b for b in bes if b > 0]})
    # chance of ending above each edge, kept non-increasing (a steep smile can nudge one past its neighbour)
    above, run = [], 1.0
    for x in edges:
        run = min(run, chance_above(fwd_spot, x, t, vol_at))
        above.append(run)
    above.append(0.0)
    unlimited = econ["max_profit"] == "Unlimited"
    top = None if unlimited else float(econ["max_profit"])
    worst = -float(econ["max_loss"])
    tol = 0.5  # dollars a contract: rounding in the premiums
    gain = full_gain = full_loss = 0.0
    for i, a in enumerate(edges):
        b = edges[i + 1] if i + 1 < len(edges) else None
        mid = (a + b) / 2 if b is not None else a * 1.5 + 1.0
        p = max(0.0, above[i] - above[i + 1])
        y = library.payoff_at_expiry(legs, mid, price)
        y_a = library.payoff_at_expiry(legs, a, price)
        y_b = library.payoff_at_expiry(legs, b, price) if b is not None else library.payoff_at_expiry(legs, mid + 1.0, price)
        flat = abs(y_a - y_b) < 1e-6 if b is not None else abs(y - y_b) < 1e-6
        if y > tol / 100:
            gain += p
        if flat and top is not None and abs(y - top) <= tol:
            full_gain += p
        if flat and abs(y - worst) <= tol and worst < 0:
            full_loss += p
    pct = lambda v: round(100 * v, 1)
    return {"gain": pct(gain), "full_gain": None if unlimited else pct(full_gain), "full_loss": pct(full_loss),
            "days": days, "rate": RISK_FREE, "skew": bool(per_strike and len(pts) > 1),
            "vols": [round(v, 4) for _, v in pts]}


def position_odds(legs: list[dict], entry_value: float, spot: float, vol: float, as_of: date,
                  contracts: int = 1) -> Optional[dict]:
    """The same risk-neutral chances as an idea card's (expiry_odds), for a practice options trade already open:
    from today's stock price and the days left, the chance it ends at expiration with a gain on what was paid to
    open it (`entry_value`, one unit, as stored: bought legs +, sold legs -, stock legs at the open price), at its
    full max gain, at its full max loss. Read from the vols the Portfolio marks it with (each leg's own vol when
    every option leg carries one, e.g. Close Call; else the trade's one vol), so the odds and the marks agree.

    Returns max gain / max loss / breakevens in dollars for the whole trade (x contracts). None when there are no
    option legs, legs expire on different days, or it expires today or earlier. Display only."""
    opts = [l for l in legs if l.get("instrument") == "option"]
    if not opts or spot <= 0 or vol <= 0 or len({l["expiration"] for l in opts}) != 1:
        return None
    days = (date.fromisoformat(opts[0]["expiration"]) - as_of).days
    if days < 1:
        return None
    t = days / 365.0
    per_leg = all(l.get("vol") for l in opts)
    pts = sorted({(float(l["strike_price"]), float(l["vol"])) for l in opts}) if per_leg else [(spot, vol)]
    vol_at = _smile(pts)
    dv = leg_div(opts[0], as_of)  # dividends the trade was priced with, still to come (none for older trades)

    def pnl(s: float) -> float:  # one unit's gain at expiration if the stock ends at s
        v = 0.0
        for l in legs:
            sign = 1.0 if l["action"] == "Buy" else -1.0
            if l.get("instrument") == "stock":
                v += sign * s * l.get("quantity", 100)
            else:
                k = float(l["strike_price"])
                iv = max(0.0, s - k) if l["option_type"].lower() == "call" else max(0.0, k - s)
                v += sign * iv * 100 * l.get("quantity", 1)
        return v - entry_value

    ks = sorted({float(l["strike_price"]) for l in opts})
    hi = max([spot * 3] + [k * 1.5 for k in ks])
    xs = sorted({0.0, *ks, hi})
    ys = [pnl(x) for x in xs]
    unlimited = pnl(hi + 1.0) - ys[-1] > 1e-6
    top = None if unlimited else max(ys)
    worst = min(ys)
    bes = []
    for i in range(1, len(xs)):
        y0, y1 = ys[i - 1], ys[i]
        if (y0 < 0) != (y1 < 0) and y1 != y0:
            bes.append(xs[i - 1] + y0 / (y0 - y1) * (xs[i] - xs[i - 1]))
    edges = sorted({0.0, *ks, *[b for b in bes if b > 0]})
    above, run = [], 1.0
    for x in edges:
        run = min(run, chance_above(spot - dv if 0 < dv < spot else spot, x, t, vol_at))
        above.append(run)
    above.append(0.0)
    tol = 0.5  # dollars a unit: cent rounding in the stored prices
    gain = full_gain = full_loss = 0.0
    for i, a in enumerate(edges):
        b = edges[i + 1] if i + 1 < len(edges) else None
        mid = (a + b) / 2 if b is not None else a * 1.5 + 1.0
        p = max(0.0, above[i] - above[i + 1])
        y = pnl(mid)
        flat = abs(pnl(a) - (pnl(b) if b is not None else pnl(mid + 1.0))) < 1e-6
        if y > tol:
            gain += p
        if flat and top is not None and top > tol and abs(y - top) <= tol:
            full_gain += p
        if flat and worst < -tol and abs(y - worst) <= tol:
            full_loss += p
    pct = lambda v: round(100 * v, 1)
    n = max(1, int(contracts or 1))
    bpos = [b for b in bes if b > 0]
    side = None  # where the stock has to end for a gain, read off the breakevens
    if len(bpos) == 1:
        side = "above" if pnl(bpos[0] + 1.0) > pnl(bpos[0] - min(1.0, bpos[0] / 2)) else "below"
    elif len(bpos) == 2:
        side = "between" if pnl((bpos[0] + bpos[1]) / 2) > 0 else "outside"
    return {"gain": pct(gain), "full_gain": None if top is None or top <= tol else pct(full_gain),
            "full_loss": pct(full_loss) if worst < -tol else None,
            "max_gain_usd": None if top is None else round(top * n, 2), "max_loss_usd": round(max(0.0, -worst) * n, 2),
            "break_even": [round(b, 2) for b in bpos], "days": days, "rate": RISK_FREE,
            "gain_side": side, "skew": bool(per_leg and len(pts) > 1), "per_leg_vols": per_leg}


def build_trade(structure: str, ticker: str, price: float, vol: float, as_of: date, horizon_days: int,
                target_price: float = 0.0, max_width: Optional[float] = None) -> dict:
    """Legs + estimated economics for one structure. `max_width` ($ between strikes) narrows a vertical spread or an
    Iron Condor's wings to at most that (at least one strike step), keeping the strike nearest the stock price where it
    was: how fit_budget makes one contract fit a budget (NARROWABLE). None = the usual width."""
    if structure in ("Buy Stock", "Sell / Avoid"):
        action = "Buy" if structure == "Buy Stock" else "Sell / avoid"
        return {
            "type": structure,
            "expiration": None,
            "trade_legs": [{"action": action, "ticker": ticker, "quantity": 1, "instrument": "stock"}],
            "net_cost": price if structure == "Buy Stock" else 0.0,
            "max_loss": "Full position value" if structure == "Buy Stock" else None,
            "max_profit": "Unlimited" if structure == "Buy Stock" else None,
            "break_even": round(price, 2) if structure == "Buy Stock" else None,
            "estimated": False,
            "vol": round(vol, 4),
        }

    exp = pick_expiry(as_of, horizon_days)
    t = max((exp - as_of).days, 1) / 365.0
    sd = price * vol * math.sqrt(t)
    legs: list[dict] = []

    def leg(action: str, kind: str, k: float, qty: int = 1) -> dict:
        k = max(strike_step(price), round(k, 2))  # a strike can't be $0 or negative
        prem = option_value(price, k, t, vol, kind)
        legs.append({
            "action": action, "ticker": ticker, "option_type": kind.capitalize(),
            "strike_price": k, "expiration": exp.isoformat(), "quantity": qty,
            "est_premium": round(prem, 2), "instrument": "option",
        })
        return {"k": k, "p": prem}

    if structure == "Long Call":
        a = leg("Buy", "call", round_strike(price * 0.97, price))
        cost = a["p"]
        out = {"max_loss": round(cost * 100, 2), "max_profit": "Unlimited", "break_even": round(a["k"] + cost, 2)}
    elif structure == "Long Put":
        a = leg("Buy", "put", round_strike(price * 1.03, price))
        cost = a["p"]
        out = {"max_loss": round(cost * 100, 2), "max_profit": round((a["k"] - cost) * 100, 2), "break_even": round(a["k"] - cost, 2)}
    elif structure == "Bull Call Spread":
        lo = round_strike(price, price)
        hi = max(round_strike(price + 0.75 * sd, price), lo + strike_step(price))
        if max_width:
            hi = max(min(hi, lo + _width(max_width, price)), lo + strike_step(price))
        a, b = leg("Buy", "call", lo), leg("Sell", "call", hi)
        cost = a["p"] - b["p"]
        out = {"max_loss": round(cost * 100, 2), "max_profit": round((hi - lo - cost) * 100, 2), "break_even": round(lo + cost, 2)}
    elif structure == "Bear Put Spread":
        hi = round_strike(price, price)
        lo = min(round_strike(price - 0.75 * sd, price), hi - strike_step(price))
        if max_width:
            lo = min(max(lo, hi - _width(max_width, price)), hi - strike_step(price))
        a, b = leg("Buy", "put", hi), leg("Sell", "put", lo)
        cost = a["p"] - b["p"]
        out = {"max_loss": round(cost * 100, 2), "max_profit": round((hi - lo - cost) * 100, 2), "break_even": round(hi - cost, 2)}
    elif structure == "Iron Condor":
        step = strike_step(price)
        sp = round_strike(price - 0.75 * sd, price)
        sc = round_strike(price + 0.75 * sd, price)
        lp = min(round_strike(price - 1.25 * sd, price), sp - step)
        lc = max(round_strike(price + 1.25 * sd, price), sc + step)
        if max_width:
            w_ = _width(max_width, price)
            lp, lc = min(max(lp, sp - w_), sp - step), max(min(lc, sc + w_), sc + step)
        a, b = leg("Buy", "put", lp), leg("Sell", "put", sp)
        c, d = leg("Sell", "call", sc), leg("Buy", "call", lc)
        credit = b["p"] + c["p"] - a["p"] - d["p"]
        cost = -credit
        width = max(sp - lp, lc - sc)
        out = {"max_loss": round((width - credit) * 100, 2), "max_profit": round(credit * 100, 2),
               "break_even": f"{round(sp - credit, 2)} / {round(sc + credit, 2)}"}
    elif structure == "Long Straddle":
        k = round_strike(price, price)
        a, b = leg("Buy", "call", k), leg("Buy", "put", k)
        cost = a["p"] + b["p"]
        out = {"max_loss": round(cost * 100, 2), "max_profit": "Unlimited",
               "break_even": f"{round(k - cost, 2)} / {round(k + cost, 2)}"}
    elif structure == "Long Strangle":
        step = strike_step(price)
        kc = max(round_strike(price + 0.5 * sd, price), round_strike(price, price) + step)
        kp = min(round_strike(price - 0.5 * sd, price), round_strike(price, price) - step)
        a, b = leg("Buy", "call", kc), leg("Buy", "put", kp)
        cost = a["p"] + b["p"]
        out = {"max_loss": round(cost * 100, 2), "max_profit": "Unlimited",
               "break_even": f"{round(kp - cost, 2)} / {round(kc + cost, 2)}"}
    elif structure in library.LIB:
        if structure in library.HAS_STOCK:
            legs.append(library.stock_leg(ticker, price))
        library.build(structure, ticker, price, sd, lambda x: round_strike(x, price), strike_step(price), leg, target_price,
                      max_width=_width(max_width, price) if max_width else None)
        out, cost = {}, 0.0
    else:
        raise ValueError(f"unknown structure {structure}")

    econ = library.economics(legs, price)  # read off the payoff: one method for every structure
    return {"type": structure, "expiration": exp.isoformat(), "trade_legs": legs,
            "net_cost": econ["net_cost"], "capital": econ["capital"], "estimated": True, "vol": round(vol, 4),
            "max_loss": econ["max_loss"], "max_profit": econ["max_profit"], "break_even": econ["break_even"],
            "plain": library.PLAIN.get(structure, ""), "exercise": library.exercise_notes(legs, ticker),
            "greeks": position_greeks(legs, price, vol, as_of)}


def structure_return(trade: dict, entry_price: float, exit_price: float, entry: date, at: date, vol: float) -> Optional[float]:
    """
    Return on capital at risk if the structure were held from `entry` to `at`
    and the underlying moved entry_price -> exit_price. Options are marked with
    Black-Scholes at the remaining time (intrinsic at/after expiry).
    """
    st = trade.get("type")
    if st == "Buy Stock":
        return exit_price / entry_price - 1.0
    if st == "Sell / Avoid":
        return 0.0
    all_legs = trade.get("trade_legs", [])
    legs = [l for l in all_legs if l.get("instrument") == "option"]
    if not legs:
        return None
    shares = sum(l.get("quantity", 100) for l in all_legs if l.get("instrument") == "stock")
    exp = date.fromisoformat(legs[0]["expiration"])
    t_entry = max((exp - entry).days, 1) / 365.0
    t_now = max((exp - at).days, 0) / 365.0
    v0 = v1 = 0.0
    for l in legs:
        sign = (1.0 if l["action"] == "Buy" else -1.0) * l.get("quantity", 1)
        kind = l["option_type"].lower()
        v0 += sign * bs_price(entry_price, l["strike_price"], t_entry, vol, kind) * 100
        v1 += sign * bs_price(exit_price, l["strike_price"], t_now, vol, kind) * 100
    pnl = (v1 - v0) + shares * (exit_price - entry_price)
    if shares:
        risk = shares * entry_price + v0
    else:
        risk = library.economics([dict(l, est_premium=bs_price(entry_price, l["strike_price"], t_entry, vol, l["option_type"].lower()))
                                  for l in legs], entry_price)["max_loss"]
    return max(-1.0, pnl / max(risk, 0.01))


def normalize_prefs(prefs: Optional[dict]) -> dict:
    p = prefs or {}
    inst = str(p.get("instrument") or "auto").lower()
    goal = str(p.get("goal") or "").lower()
    out = {"instrument": inst if inst in ("auto", "shares", "options") else "auto",
           "goal": goal if goal in library.GOALS else ""}
    # What they're willing to put on this idea, and for how long (0 = not said: no cap / the AI picks the time frame)
    try:
        b = float(p.get("budget_usd") or 0)
    except (TypeError, ValueError):
        b = 0.0
    try:
        h = int(float(p.get("horizon_days") or 0))
    except (TypeError, ValueError):
        h = 0
    out["budget_usd"] = round(min(max(b, 10.0), 1_000_000.0), 2) if b > 0 else 0.0
    out["horizon_days"] = min(max(h, 7), 730) if h > 0 else 0
    return out


def _width(w: float, price: float) -> float:
    """A spread width in whole strike steps (at least one)."""
    step = strike_step(price)
    return max(step, math.floor(w / step + 1e-9) * step)


# Structures whose one-contract cost shrinks when the strikes move closer (fit_budget narrows them before giving up).
NARROWABLE = ("Bull Call Spread", "Bear Put Spread", "Bull Put Spread", "Bear Call Spread", "Iron Condor")


def spread_width(trade: dict) -> Optional[float]:
    """$ between the strikes of a vertical spread (an Iron Condor: its wider wing). None for anything else."""
    opts = [l for l in trade.get("trade_legs") or [] if l.get("instrument") == "option"]
    if trade.get("type") not in NARROWABLE or not opts:
        return None
    if trade.get("type") == "Iron Condor":
        by = {}
        for l in opts:
            by.setdefault(l["option_type"].lower(), []).append(float(l["strike_price"]))
        return max((max(v) - min(v)) for v in by.values() if len(v) == 2) if by else None
    ks = [float(l["strike_price"]) for l in opts]
    return max(ks) - min(ks) if len(ks) == 2 else None


def strikes_text(trade: dict) -> str:
    """'$185/$210' (an Iron Condor: '$150/$160 and $210/$220'), strikes low to high."""
    opts = sorted((l for l in trade.get("trade_legs") or [] if l.get("instrument") == "option"),
                  key=lambda l: float(l["strike_price"]))
    ks = [library._k(float(l["strike_price"])) for l in opts]
    if len(ks) == 4:
        return f"{ks[0]}/{ks[1]} and {ks[2]}/{ks[3]}"
    return "/".join(ks)


def narrow_to_fit(structure: str, trade: dict, *, build, price: float, budget: float) -> Optional[dict]:
    """The widest narrower version of this spread whose one contract fits `budget`: the far strike steps toward the
    one nearest the stock price, one strike step at a time (`build(structure, width=$)`), down to one step. Narrower
    caps the gain lower as well as the cost, so the widest that fits stays closest to the idea as designed. None when
    even one step's width costs more than the budget, or the structure isn't a spread."""
    w0 = spread_width(trade)
    if structure not in NARROWABLE or not w0:
        return None
    step = strike_step(price)
    w = _width(w0 - step, price)
    while w >= step - 1e-9 and w < w0 - 1e-9:
        try:
            t = build(structure, width=w)
        except Exception:
            return None
        c = per_unit_cost(t, price)
        if 0 < c <= budget and (spread_width(t) or w0) < w0 - 1e-9:
            return t
        if w <= step + 1e-9:
            break
        w = _width(w - step, price)
    return None


def per_unit_cost(trade: dict, price: float) -> float:
    """Money one unit ties up: one contract's capital for options, one share for shares, 0 for 'avoid'."""
    t = trade.get("type")
    if t == "Sell / Avoid":
        return 0.0
    if t == "Buy Stock":
        return float(price)
    return float(trade.get("capital") or 0.0)


def size_for_budget(trade: dict, price: float, budget: float) -> dict:
    """How this trade fits a budget: whole contracts for options, fractional shares for shares."""
    unit = per_unit_cost(trade, price)
    if budget <= 0 or unit <= 0:
        return {"budget": budget, "fits": True, "units": 0, "unit": "none", "cost": 0.0}
    if trade.get("type") == "Buy Stock":
        n = round(budget / unit, 4)
        return {"budget": budget, "fits": True, "units": n, "unit": "shares", "cost": round(n * unit, 2)}
    n = int(budget // unit)
    return {"budget": budget, "fits": n >= 1, "units": n, "unit": "contracts", "cost": round(n * unit, 2),
            "per_unit": round(unit, 2)}


def _ties_up_detail(structure: str, trade: dict, price: float) -> str:
    """What the over-budget amount is made of, so the reader can check it against the card shown instead (which has
    other strikes): a Cash-Secured Put's cash to buy 100 shares at its strike less the premium it collects, a Covered
    Call's 100 shares less the premium, else just the strikes. Polish 2026-12-16: "One Cash-Secured Put contract ties
    up about $5,418" sat over a Bull Put Spread selling the $57 put, where 100 x $57 - $152 = $5,548."""
    legs = [l for l in trade.get("trade_legs") or [] if l.get("instrument") == "option"]
    if structure in ("Cash-Secured Put", "Covered Call") and len(legs) == 1:
        k, prem = float(legs[0]["strike_price"]), float(legs[0].get("est_premium") or 0)
        if structure == "Cash-Secured Put":
            base, sold = f"cash to buy 100 shares at {library._k(k)}", "put"
        else:
            base, sold = f"100 shares at ${price:,.2f}", f"{library._k(k)} call"
        return f" ({base}, less the ${prem * 100:,.0f} the {sold} collects)" if prem > 0 else f" ({base})"
    ks = strikes_text(trade)
    return f" at {ks}" if ks else ""


def fit_budget(structure: str, trade: dict, *, direction: str, risk: str, prefs: dict, build, price: float) -> tuple[str, dict, str]:
    """Keep the chosen structure if one unit fits the budget; otherwise the closest structure that does.

    `build(structure, width=None) -> trade`. Order: the same spread with its strikes closer together (narrow_to_fit,
    widest that fits), then other options of the same kind that fit (cheapest first), then shares (any amount).
    Returns (structure, trade, reason or '')."""
    budget = float(prefs.get("budget_usd") or 0)
    if budget <= 0 or size_for_budget(trade, price, budget)["fits"]:
        return structure, trade, ""
    over = per_unit_cost(trade, price)
    narrow = narrow_to_fit(structure, trade, build=build, price=price, budget=budget)
    if narrow is not None:
        c = per_unit_cost(narrow, price)
        return structure, narrow, (
            f"One {structure} contract at {strikes_text(trade)} ties up about ${over:,.0f}, more than the ${budget:,.0f} "
            f"you set, so this one has its strikes closer together: {strikes_text(narrow)}, about ${c:,.0f} each. "
            "That caps the most it can make lower too, and bid/ask costs weigh more on a narrower spread.")
    tried = []
    for name in library.allowed(direction, risk, prefs.get("instrument", "auto"), prefs.get("goal", "")):
        if name == structure or (library.LIB.get(name) or {}).get("family") != "options":
            continue
        try:
            t = build(name)
        except Exception:
            continue
        c = per_unit_cost(t, price)
        if 0 < c <= budget:
            tried.append((c, name, t))
    note = f"One {structure} contract{_ties_up_detail(structure, trade, price)} ties up about ${over:,.0f}, more than the ${budget:,.0f} you set"
    if tried:
        c, name, t = min(tried, key=lambda x: x[0])
        return name, t, f"{note}, so this uses a {name} (about ${c:,.0f} each)."
    if direction == "bullish" and prefs.get("instrument") != "options":
        return "Buy Stock", build("Buy Stock"), f"{note}, so this uses shares: any amount works."
    if structure in ("Protective Put", "Collar"):
        # "Insurance for shares I have": the price includes buying the 100 shares, which an owner already holds
        return structure, trade, (f"One {structure} contract ties up about ${over:,.0f} because it includes buying "
                                  f"100 shares, more than the ${budget:,.0f} you set. If you already own the shares, "
                                  f"only the options are new money (see the deal below).")
    return structure, trade, f"{note}. No version of this idea fits that amount."


def select(direction: str, horizon_days: int, conviction: str, risk: str, prefs: dict, *, claude_pick: str = "",
           claude_why: str = "", stats: Optional[dict] = None, rank: int = 0, is_etf: bool = False,
           price: float = 100.0, target_price: float = 0.0) -> tuple[str, str]:
    """Pick the structure for one pick. Returns (structure, plain-words reason)."""
    risk = (risk or "moderate").lower()
    opts = library.allowed(direction, risk, prefs["instrument"], prefs["goal"], target_price)
    if not opts:
        opts = library.allowed(direction, risk, "auto", "", target_price) or ["Sell / Avoid"]
    if price < 10 and any(library.LIB[o]["family"] == "options" for o in opts):
        thin = "Buy Stock" if direction == "bullish" else "Sell / Avoid"
        return thin, "Options on stocks under $10 are usually thin and costly to trade, so this uses shares."
    if claude_pick in opts:
        structure, why = claude_pick, claude_why or "Best fit for this company and your settings."
    elif prefs["goal"] or prefs["instrument"] != "auto":
        structure = opts[0]
        if prefs["goal"] or structure == "Sell / Avoid":
            why = "Best fit for what you said matters most."  # (hidden on stay-out cards)
        elif structure == "Buy Stock":
            why = "You chose shares: the simplest way to own this idea, any amount, no end date."
        else:
            # "Any options strategy": the user never named a goal, so don't claim one
            why = "Fits your belief's direction and your risk level, with options as you asked."
    else:
        structure, why = default_structure(direction, horizon_days, conviction, risk), "rule"
        if structure not in opts:
            structure = opts[0]
        structure, mix = vary_structure(structure, direction, risk, rank, is_etf, price)
        why = mix or "Fits your belief's direction, time frame and risk level."
    # The shared track record can swap in a structure that has clearly done better (same allowed set).
    if stats:
        base = (stats.get(structure) or {}).get("mean")
        best, best_mean = structure, base if base is not None else -1e9
        for s_ in opts:
            st = stats.get(s_) or {}
            if st.get("n", 0) >= 40 and st.get("mean") is not None and st["mean"] > best_mean + 0.02:
                best, best_mean = s_, st["mean"]
        if best != structure:
            structure, why = best, f"Learned: {best} has done better than {structure} for beliefs like this."
    # Shares first. With "Let the AI pick", the top two bullish ideas are plain shares for Careful and
    # Balanced users; the third keeps its options strategy. Bold gets options first, shares second.
    # Every card can switch to the other version (see alternative()).
    lead_shares = rank < 2 if risk != "aggressive" else rank == 1
    if (prefs["instrument"] == "auto" and not prefs["goal"] and direction == "bullish"
            and structure in library.LIB and library.LIB[structure]["family"] == "options" and lead_shares):
        return "Buy Stock", "Shares first: the simplest way to back your belief. Tap Options to see a version with more leverage."
    return structure, why


_GOAL_ASK = {"upside": "for the biggest upside", "limited": "to know your worst case up front",
             "income": "to earn income", "protect": "to protect shares you own"}
_DIR_CALL = {"bullish": "rising", "bearish": "falling", "volatile": "big-move-either-way", "neutral": "sideways"}
_RISK_WORD = {"conservative": "Careful", "moderate": "Balanced", "aggressive": "Bold"}


def goal_note(structure: str, direction: str, risk: str, goal: str) -> str:
    """When the person picked a goal ("Earn income" ...) that the chosen structure doesn't serve, say so in plain
    words instead of calling it the "best fit for what you said matters most". '' when the goal is met."""
    meta = library.LIB.get(structure)
    if not goal or goal not in _GOAL_ASK or not meta or structure == "Sell / Avoid" or goal in meta["goals"]:
        return ""
    risk = (risk or "moderate").lower()
    ask, call = _GOAL_ASK[goal], _DIR_CALL.get(direction, direction)
    serving = [n for n in library.ORDER.get((direction, goal), []) if goal in library.LIB[n]["goals"]]
    if serving:
        levels = [w for r, w in _RISK_WORD.items() if r in library.LIB[serving[0]]["risks"]]
        return (f"You asked {ask}. For a {call} call that's a {serving[0]}, which is offered only at "
                f"{' or '.join(levels)} risk, so this is a {structure} instead.")
    why = {"income": " (income trades win when the price stays put)"}.get(goal, "") if direction == "volatile" else ""
    return f"You asked {ask}, but no options trade does that for a {call} call{why}, so this is a {structure} instead."


def alternative(structure: str, direction: str, horizon_days: int, conviction: str, risk: str, price: float) -> str:
    """The other way to trade the same idea, so every card can switch Shares <-> Options.
    Returns "" when there is no sensible other version."""
    risk = (risk or "moderate").lower()
    fam = (library.LIB.get(structure) or {}).get("family")
    if fam == "options":
        return "Buy Stock" if direction == "bullish" else "Sell / Avoid"
    if fam == "shares":
        if price < 10:
            return ""  # options on cheap stocks are thin
        opts = library.allowed(direction, risk if risk != "conservative" else "moderate", "options", "")
        if not opts:
            return ""
        base = default_structure(direction, horizon_days, conviction, risk if risk != "conservative" else "moderate")
        return base if base in opts else opts[0]
    return ""
