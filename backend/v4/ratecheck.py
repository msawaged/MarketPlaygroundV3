"""Is 4% the market's rate? A once-a-day check of the flat risk-free rate every option price in the app uses
(strategy.RISK_FREE: cards, practice marks, Close Call, Price check) against the rate SPY's and QQQ's own listed
options imply.

Put-call parity: for one expiration, call - put = S e^{-qT} - K e^{-rT} at every strike K, so the call-minus-put mids
fall in a straight line across strikes with slope -e^{-rT}. The slope gives the market's rate (the same rate a box
spread locks in), and the dividends drop out with the intercept. Read at the middle of bid and ask, near the money
(within BAND of the price), on expirations MIN_DAYS to MAX_DAYS out, while the market is open (outside hours the
call and put quotes can be set at different moments).

Listed SPY and QQQ options are American, and that is NOT small here (2026-12-14): a put's early-exercise value grows
with how far it is in the money, which bends call-minus-put down at the high strikes. The first live runs read SPY's
rate at -8% to -21% a year from the raw mids; a binomial tree says early exercise alone tilts the line by 9-15 points
on 1-2 month SPY options. So each strike's mids are first turned into European ones: the tree's early-exercise
premium (strategy.early_exercise_premium, at the strike's own listed vol and the fund's cash dividends) comes off the
put, and off the call when a dividend is due. The premium depends on the rate being solved for, so the rate is the
one at which the corrected mids read back that same rate (secant method). `raw` keeps the uncorrected reading.

Reporting only: nothing here changes a price, odd, grade, pick or gate. The rate the app prices with stays
strategy.RISK_FREE; /methods shows the two side by side."""
from __future__ import annotations

import json
import math
from datetime import date, datetime, timedelta, timezone
from typing import Callable, Optional

from . import db, market

KEY = "ratecheck:v2"   # v2 (2026-12-14): early-exercise correction; v1 held one over-trusted corrected reading
UNDERLYINGS = ("SPY", "QQQ")
MIN_DAYS, MAX_DAYS = 20, 120      # calendar days to expiration: long enough that the rate moves prices measurably
BAND = 0.04                       # strikes within 4% of the price
MIN_STRIKES = 8                   # call and put both quoted tightly at this many strikes, or the expiration is skipped
MAX_GAP = 0.10                    # a leg's bid/ask gap at most 10% of its mid (or 10 cents)
FROM_HOUR = 11                    # New York time: quotes have settled after the open
MAX_SE = 0.01                     # an expiration's rate is kept only if its standard error is under 1 point
TREE_STEPS = 200                  # binomial steps for the early-exercise correction (premium differences, ~1 cent)
MODEL_ERR = 0.15                  # share of the early-exercise correction counted as its own error (see measure)
ROUNDS = 4                        # secant rounds (x2) solving for the rate the corrected mids read back


def _mid(r: dict) -> Optional[float]:
    b, a = float(r.get("bid") or 0), float(r.get("ask") or 0)
    if b <= 0 or a < b:
        return None
    m = (a + b) / 2
    return m if a - b <= max(0.10, MAX_GAP * m) else None


def _fit(pts: list[tuple[float, float]]) -> Optional[tuple[float, float, float]]:
    """OLS of y on x: (slope, intercept, slope's standard error)."""
    n = len(pts)
    if n < 3:
        return None
    mx = sum(x for x, _ in pts) / n
    my = sum(y for _, y in pts) / n
    sxx = sum((x - mx) ** 2 for x, _ in pts)
    if sxx <= 0:
        return None
    b = sum((x - mx) * (y - my) for x, y in pts) / sxx
    a = my - b * mx
    sse = sum((y - a - b * x) ** 2 for x, y in pts)
    return b, a, math.sqrt(sse / (n - 2) / sxx)


def implied_rate(rows: list[dict], years: float, spot: float, premium: Optional[Callable] = None) -> Optional[dict]:
    """The rate one expiration's call and put quotes imply (put-call parity across strikes), or None when too few
    strikes are quoted tightly enough. One pass drops strikes more than 4 typical errors off the line (a stale quote).
    premium(strike, kind, vol, rate) -> $ a share of early-exercise value to take off each mid (American quotes);
    None reads the mids as they are."""
    got = _implied(rows, years, spot, premium)
    return got if "rate" in got else None


def _implied(rows: list[dict], years: float, spot: float, premium: Optional[Callable] = None) -> dict:
    """implied_rate, or on failure {"why": ...} with the counts that say where it fell short (2026-12-14: the first
    two live runs found no usable expiration for SPY or QQQ and stored nothing that said why)."""
    if years <= 0 or spot <= 0:
        return {"why": "no time left"}
    raw = _fit_rate(rows, years, spot)
    if premium is None or "rate" not in raw:
        return raw
    from .strategy import RISK_FREE
    ivs = sorted(float(r["iv"]) for r in rows if r.get("iv"))
    typical = ivs[len(ivs) // 2] if ivs else 0.2

    def f(rate):  # the rate the mids read once the premium at `rate` comes off
        return _fit_rate(rows, years, spot, lambda r: _prem(premium, r, typical, rate))

    # Solve f(rate) = rate. The premium grows fast with the rate (f's slope is about 3 on 1-month SPY options), so
    # plain repetition runs away from the answer; the secant method finds it in a few rounds.
    r0, r1 = RISK_FREE, RISK_FREE + 0.01
    g0, g1 = f(r0), f(r1)
    for _ in range(ROUNDS * 2):
        if "rate" not in g0 or "rate" not in g1:
            bad = g0 if "rate" not in g0 else g1
            return dict(bad, raw=raw["rate"])
        h0, h1 = g0["rate"] - r0, g1["rate"] - r1
        if h1 == h0:
            break
        slope = (g1["rate"] - g0["rate"]) / (r1 - r0)
        if abs(h1) < 5e-5:
            # a shift e in what the mids read moves the answer by e / (slope - 1)
            se = g1["se"] / max(abs(slope - 1.0), 0.1)
            return {"rate": round(r1, 5), "se": round(se, 5), "strikes": g1["strikes"], "raw": raw["rate"]}
        r2 = r1 - h1 * (r1 - r0) / (h1 - h0)
        if not -0.05 < r2 < 0.15:
            break
        r0, g0, r1, g1 = r1, g1, r2, f(r2)
    return {"why": "early-exercise correction didn't settle", "raw": raw["rate"]}


def _prem(premium: Callable, r: dict, typical: float, rate: float) -> float:
    return float(premium(float(r["strike"]), r.get("type"), float(r.get("iv") or typical), rate) or 0.0)


def _fit_rate(rows: list[dict], years: float, spot: float, adj: Optional[Callable] = None) -> dict:
    """The parity fit on the mids (each less adj(row), when given: the early-exercise premium)."""
    calls, puts = {}, {}
    n_band = n_wide = 0
    for r in rows:
        k = float(r.get("strike") or 0)
        if k <= 0 or abs(k / spot - 1) > BAND:
            continue
        n_band += 1
        m = _mid(r)
        if m is None:
            n_wide += 1
            continue
        if adj is not None:
            m -= adj(r)
        (calls if r.get("type") == "call" else puts)[k] = m
    pts = sorted((k, calls[k] - puts[k]) for k in calls if k in puts)
    diag = {"quotes": n_band, "loose": n_wide, "pairs": len(pts)}
    if len(pts) < MIN_STRIKES:
        return {"why": "too few strikes with a tight call and put", **diag}
    fit = _fit(pts)
    if not fit:
        return {"why": "no fit", **diag}
    b, a, _ = fit
    res = sorted(abs(y - a - b * x) for x, y in pts)
    typ = res[len(res) // 2] / 0.6745 if res[len(res) // 2] > 0 else 0.0
    if typ > 0:
        kept = [(x, y) for x, y in pts if abs(y - a - b * x) <= 4 * typ]
        if len(kept) >= MIN_STRIKES and len(kept) < len(pts):
            pts, fit = kept, _fit(kept)
            if not fit:
                return {"why": "no fit", **diag}
            b, a, _ = fit
    disc = -b
    diag.update(slope=round(b, 5), resid=round(typ, 4))
    if not 0.5 < disc < 1.05:
        return {"why": "slope out of range", **diag}
    rate = -math.log(disc) / years
    se = fit[2] / (disc * years)
    return {"rate": round(rate, 5), "se": round(se, 5), "strikes": len(pts)}


def tree_premium(spot: float, t_years: float, divs: list, as_of: date) -> Callable:
    """premium(strike, kind, vol, rate) for one expiration: the binomial tree's American minus European value."""
    from .strategy import early_exercise_premium

    def premium(k, kind, vol, rate):
        return early_exercise_premium(spot, k, t_years, vol, kind, divs, as_of, steps=TREE_STEPS, rate=rate)
    return premium


def _upcoming(divs, today: date, exp: date) -> list:
    """The fund's regular dividends with an ex-date before `exp` (declared, then projected at its usual cadence)."""
    if not divs:
        return []
    from .strategy import dividend_schedule
    try:
        return [{"ex_date": d["ex_date"], "rate": d["rate"]} for d in dividend_schedule(divs, today, exp)["before"]]
    except Exception:
        return []


def measure(u: str, chain: Optional[Callable] = None, price: Optional[Callable] = None,
            years: Optional[Callable] = None, today: Optional[date] = None, divs: Optional[Callable] = None,
            american: bool = True) -> dict:
    """Every usable expiration of `u` MIN_DAYS..MAX_DAYS out, and their inverse-variance blend. american: take the
    early-exercise premium off each mid first (see the module note)."""
    chain = chain or market.option_chain_near
    price = price or market.latest_price
    years = years or market.quote_years
    divs = divs or market.cash_dividends
    today = today or market.now_ny().date()
    spot = float(price(u))
    try:
        paid = divs(u) or []
    except Exception:
        paid = []
    mid = today + timedelta(days=(MIN_DAYS + MAX_DAYS) // 2)
    rows = chain(u, spot, mid, days=(MAX_DAYS - MIN_DAYS) // 2, band=BAND) or []
    failed = not rows and chain is market.option_chain_near and market.option_feed_failed()
    by_exp: dict[date, list] = {}
    for r in rows:
        e = r.get("expiration")
        if isinstance(e, date) and MIN_DAYS <= (e - today).days <= MAX_DAYS:
            by_exp.setdefault(e, []).append(r)
    exps, skipped = [], []
    for e in sorted(by_exp):
        t = years(e)
        prem = tree_premium(spot, t, _upcoming(paid, today, e), today) if american else None
        got = _implied(by_exp[e], t, spot, prem)
        row = {"expiration": e.isoformat(), "days": (e - today).days, **got}
        if "rate" in got and got.get("raw") is not None:
            # The correction rests on each strike's listed vol (backed out of American prices with a European formula)
            # and on projected dividends, so it is only so exact. Live Dec 14 19:13: it moved SPY's readings by 16-24
            # points, from -10..-15% to +4..+8%. Counting MODEL_ERR of the move as error keeps a big correction from
            # passing the 1-point bar on the fit's noise alone.
            fit_se = got["se"]
            row["fit_se"] = fit_se
            row["se"] = round(math.sqrt(fit_se ** 2 + (MODEL_ERR * (got["rate"] - got["raw"])) ** 2), 5)
            got = row
        if "rate" in got and got["se"] < MAX_SE:
            exps.append(row)
        else:
            if "rate" in got:
                row["why"] = "too noisy"
            skipped.append(row)
    out = {"underlying": u, "spot": round(spot, 2), "expirations": exps,
           # where it fell short, for the logs and the next session: how many quotes came back, how many expirations
           # they covered, and each skipped expiration's counts (the first few; the page never shows these)
           "fetched": len(rows), "feed_failed": bool(failed), "skipped": skipped[:6], "n_skipped": len(skipped)}
    if exps:
        w = [1.0 / max(x["se"], 1e-5) ** 2 for x in exps]
        out["rate"] = round(sum(wi * x["rate"] for wi, x in zip(w, exps)) / sum(w), 5)
        if all(x.get("raw") is not None for x in exps):  # what the mids read before the early-exercise correction
            out["raw"] = round(sum(wi * x["raw"] for wi, x in zip(w, exps)) / sum(w), 5)
        out["se"] = round(1.0 / math.sqrt(sum(w)), 5)
        out["low"] = min(x["rate"] for x in exps)
        out["high"] = max(x["rate"] for x in exps)
    return out


def price_effect(market_rate: float, used: float, vol: float = 0.20, days: int = 30) -> dict:
    """What pricing at `used` instead of `market_rate` does to a `days`-out at-the-money call (percent of its price)
    and to Close Call's odds of a close above today's price (points), at `vol`. For the page's one-line yardstick."""
    t = days / 365.0
    sq = vol * math.sqrt(t)

    def call(r):
        d1 = (r + 0.5 * vol * vol) * t / sq
        return _n(d1) - math.exp(-r * t) * _n(d1 - sq)

    def odds(r):
        return _n((r - 0.5 * vol * vol) * t / sq)

    c_used, c_mkt = call(used), call(market_rate)
    return {"call_pct": round((c_used / c_mkt - 1) * 100, 2), "odds_pts": round((odds(used) - odds(market_rate)) * 100, 2),
            "vol": vol, "days": days}


def _n(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def run(chain: Optional[Callable] = None, price: Optional[Callable] = None, years: Optional[Callable] = None,
        today: Optional[date] = None, divs: Optional[Callable] = None) -> dict:
    from .strategy import RISK_FREE
    now = datetime.now(timezone.utc).isoformat()
    per = []
    for u in UNDERLYINGS:
        try:
            per.append(measure(u, chain, price, years, today, divs))
        except Exception as e:  # one underlying failing shouldn't lose the other
            per.append({"underlying": u, "error": str(e)[:160], "expirations": []})
    ok = [p for p in per if p.get("rate") is not None]
    out = {"at": now, "day": (today or market.now_ny().date()).isoformat(), "used": RISK_FREE, "per": per}
    if not ok:
        out["error"] = "no expiration had enough tightly quoted strikes"
        return out
    w = [1.0 / max(p["se"], 1e-5) ** 2 for p in ok]
    rate = sum(wi * p["rate"] for wi, p in zip(w, ok)) / sum(w)
    out.update(rate=round(rate, 5), effect=price_effect(rate, RISK_FREE))
    return out


def due(now: Optional[datetime] = None, open_now: Optional[bool] = None) -> Optional[str]:
    """Why not to run now (None = run): once a trading day, while the market is open, from FROM_HOUR New York time."""
    now = now or market.now_ny()
    if open_now is None:
        try:
            open_now = market.is_open()
        except Exception:
            open_now = False
    if not open_now:
        return "market closed"
    if now.hour < FROM_HOUR:
        return f"before {FROM_HOUR} am ET"
    prev = latest()
    if prev and prev.get("day") == now.date().isoformat() and not prev.get("error"):
        return "already checked today"
    return None


def daily(force: bool = False) -> dict:
    """The hourly job's hook: run once a trading day and keep the result (a failed run keeps the last good one)."""
    if not force:
        why = due()
        if why:
            return {"skipped": why}
    return store(run())


def store(out: dict) -> dict:
    prev = latest()
    if out.get("error") and prev and not prev.get("error"):
        prev["last_error"] = {"at": out["at"], "error": out["error"]}
        out = prev
    db.execute("DELETE FROM kv_cache WHERE k = ?", (KEY,))
    db.execute("INSERT INTO kv_cache (k, v, created_at) VALUES (?,?,?)", (KEY, json.dumps(out), out["at"]))
    return out


def latest() -> Optional[dict]:
    try:
        row = db.query_one("SELECT v FROM kv_cache WHERE k = ?", (KEY,))
        return json.loads(row["v"]) if row and row.get("v") else None
    except Exception:
        return None


def summary() -> Optional[dict]:
    """The headline for /v4/methods: the blended rate, each underlying's, and the price effect of the gap. `raw`: what
    the quotes read before the early-exercise correction. When no check has read a rate yet, {"unread": True, ...} with
    how uncertain each expiration's reading was (the page says so instead of staying silent)."""
    r = latest()
    if not r:
        return None
    if r.get("error"):
        ses = sorted(x["se"] for p in r.get("per") or [] for x in p.get("skipped") or [] if x.get("se") is not None)
        moves = sorted(abs(x["rate"] - x["raw"]) for p in r.get("per") or [] for x in p.get("skipped") or []
                       if x.get("rate") is not None and x.get("raw") is not None)
        return {"unread": True, "day": r.get("day"), "used": r.get("used"),
                "typical_se": ses[len(ses) // 2] if ses else None, "max_se": MAX_SE,
                "typical_move": moves[len(moves) // 2] if moves else None,
                # the corrected readings' range, per fund with at least one
                "ranges": [{"underlying": p["underlying"], "low": min(x["rate"] for x in got), "high": max(x["rate"] for x in got),
                            "n": len(got)}
                           for p in r.get("per") or []
                           for got in [[x for x in p.get("skipped") or [] if x.get("rate") is not None and x.get("raw") is not None]]
                           if got]}
    per = [{"underlying": p["underlying"], "rate": p["rate"], "low": p["low"], "high": p["high"], "raw": p.get("raw"),
            "n": len(p["expirations"]), "min_days": min(x["days"] for x in p["expirations"]),
            "max_days": max(x["days"] for x in p["expirations"])}
           for p in r.get("per") or [] if p.get("rate") is not None]
    return {"day": r.get("day"), "rate": r.get("rate"), "used": r.get("used"), "effect": r.get("effect"), "per": per}
