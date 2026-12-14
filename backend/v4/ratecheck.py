"""Is 4% the market's rate? A once-a-day check of the flat risk-free rate every option price in the app uses
(strategy.RISK_FREE: cards, practice marks, Close Call, Price check) against the rate SPY's and QQQ's own listed
options imply.

Put-call parity: for one expiration, call - put = S e^{-qT} - K e^{-rT} at every strike K, so the call-minus-put mids
fall in a straight line across strikes with slope -e^{-rT}. The slope gives the market's rate (the same rate a box
spread locks in), and the dividends drop out with the intercept. Read at the middle of bid and ask, near the money
(within BAND of the price), on expirations MIN_DAYS to MAX_DAYS out, while the market is open (outside hours the
call and put quotes can be set at different moments). Listed SPY and QQQ options are American: a put deep enough in
the money carries a little early-exercise value, which tilts the line and reads the rate a little low; near the money
that is small, and the report says so.

Reporting only: nothing here changes a price, odd, grade, pick or gate. The rate the app prices with stays
strategy.RISK_FREE; /methods shows the two side by side."""
from __future__ import annotations

import json
import math
from datetime import date, datetime, timedelta, timezone
from typing import Callable, Optional

from . import db, market

KEY = "ratecheck:v1"
UNDERLYINGS = ("SPY", "QQQ")
MIN_DAYS, MAX_DAYS = 20, 120      # calendar days to expiration: long enough that the rate moves prices measurably
BAND = 0.04                       # strikes within 4% of the price
MIN_STRIKES = 8                   # call and put both quoted tightly at this many strikes, or the expiration is skipped
MAX_GAP = 0.10                    # a leg's bid/ask gap at most 10% of its mid (or 10 cents)
FROM_HOUR = 11                    # New York time: quotes have settled after the open
MAX_SE = 0.01                     # an expiration's rate is kept only if its standard error is under 1 point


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


def implied_rate(rows: list[dict], years: float, spot: float) -> Optional[dict]:
    """The rate one expiration's call and put quotes imply (put-call parity across strikes), or None when too few
    strikes are quoted tightly enough. One pass drops strikes more than 4 typical errors off the line (a stale quote)."""
    got = _implied(rows, years, spot)
    return got if "rate" in got else None


def _implied(rows: list[dict], years: float, spot: float) -> dict:
    """implied_rate, or on failure {"why": ...} with the counts that say where it fell short (2026-12-14: the first
    two live runs found no usable expiration for SPY or QQQ and stored nothing that said why)."""
    if years <= 0 or spot <= 0:
        return {"why": "no time left"}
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


def measure(u: str, chain: Optional[Callable] = None, price: Optional[Callable] = None,
            years: Optional[Callable] = None, today: Optional[date] = None) -> dict:
    """Every usable expiration of `u` MIN_DAYS..MAX_DAYS out, and their inverse-variance blend."""
    chain = chain or market.option_chain_near
    price = price or market.latest_price
    years = years or market.quote_years
    today = today or market.now_ny().date()
    spot = float(price(u))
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
        got = _implied(by_exp[e], years(e), spot)
        row = {"expiration": e.isoformat(), "days": (e - today).days, **got}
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
        today: Optional[date] = None) -> dict:
    from .strategy import RISK_FREE
    now = datetime.now(timezone.utc).isoformat()
    per = []
    for u in UNDERLYINGS:
        try:
            per.append(measure(u, chain, price, years, today))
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
    """The headline for /v4/methods: the blended rate, each underlying's, and the price effect of the gap."""
    r = latest()
    if not r or r.get("error"):
        return None
    per = [{"underlying": p["underlying"], "rate": p["rate"], "low": p["low"], "high": p["high"],
            "n": len(p["expirations"]), "min_days": min(x["days"] for x in p["expirations"]),
            "max_days": max(x["days"] for x in p["expirations"])}
           for p in r.get("per") or [] if p.get("rate") is not None]
    return {"day": r.get("day"), "rate": r.get("rate"), "used": r.get("used"), "effect": r.get("effect"), "per": per}
