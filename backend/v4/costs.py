"""
"After costs": what buying and selling each stock costs at its quoted bid/ask, so the live forward test's lead can be
shown net of it (proposal: docs/feature_ideas.md, 2026-12-18 "After costs").

Measured, not estimated. The proposal sketched Abdi & Ranaldo's (2017) estimator from daily highs, lows and closes; it
sets negative values to zero, which reads far too wide on the liquid stocks most of our #1s are. Quotes are available,
so this reads the national best bid and offer (SIP, every US exchange) standing at fixed midday moments: one request per
stock per moment. SIP history is free when the request's end is 15+ minutes old.

- The moments (`slots`) are a rule, the same for every stock and fixed before any number was seen: the first session on
  or after the 5th of each month at 11:00 New York, and on or after the 20th at 14:00, from Nov 5, 2026. Never near an
  open or close.
- A stock's spread is the median of its newest KEEP moments, (ask - bid) / mid.
- Buying at the ask and later selling at the bid costs one full spread (half each way), so that is the round trip. Same
  for a bearish idea (sell at the bid, buy back at the ask).

Left out: price impact, commissions, stock-borrow fees on bearish ideas, the wider quotes near the open or overnight.
Reporting only: nothing here feeds a pick, a grade, the ranker or a gate.
"""
from __future__ import annotations

import logging
import os
import time
from datetime import date, datetime, timedelta, timezone
from typing import Callable, Optional

from . import db, market

log = logging.getLogger(__name__)

FIRST = date(2026, 11, 5)       # real-time calls began Oct 28, 2026
SLOT_DAYS = ((5, 11), (20, 14))  # (day of month, hour in New York)
KEEP = 3                        # newest moments a stock's median is taken over
LOOKBACK_MIN = 30               # the quote standing at the moment: the newest one in the half hour before it
MAX_SPREAD = 0.5                # wider than half the price is a placeholder quote, not a market
PER_RUN = 400                   # requests an hourly run may make (Alpaca's free plan allows 200 a minute for the app)
PAUSE = 0.35                    # seconds between requests
RUN_SECS = 300                  # and stop after this long
MIN_COVER = 0.9                 # share of calls that need a measured spread before a net figure is given
BENCH = "SPY"


class Refused(RuntimeError):
    """The feed won't answer any request like this one (no permission, rate limit, server trouble): stop the run."""


def slots(now: Optional[datetime] = None) -> list[datetime]:
    """Every sampling moment that is over, oldest first."""
    now = now or market.now_ny()
    out, y, m = [], FIRST.year, FIRST.month
    while (y, m) <= (now.year, now.month):
        for dom, hour in SLOT_DAYS:
            d = date(y, m, dom)
            while not market._is_session(d):
                d += timedelta(days=1)
            if d.isoformat() in market.NYSE_EARLY_CLOSE:
                hour = 11
            t = datetime(d.year, d.month, d.day, hour, tzinfo=market.NY or timezone(timedelta(hours=-5)))
            if d >= FIRST and t <= now - timedelta(minutes=20):
                out.append(t)
        y, m = (y, m + 1) if m < 12 else (y + 1, 1)
    return out


def _quote(ticker: str, at: datetime) -> Optional[float]:
    """The quoted spread as a share of the mid at `at`, or None when there was no usable two-sided quote."""
    iso = lambda t: t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")  # noqa: E731
    try:
        r = market._session.get(f"{market._data_base()}/v2/stocks/quotes", headers=market._headers(), timeout=10, params={
            "symbols": ticker, "start": iso(at - timedelta(minutes=LOOKBACK_MIN)), "end": iso(at), "sort": "desc",
            "limit": 10, "feed": "sip"})
    except Exception as e:
        raise Refused(f"{type(e).__name__}: {str(e)[:120]}")
    if r.status_code in (400, 404, 422):  # this symbol isn't known to the feed: nothing to measure, don't ask again
        return None
    if r.status_code != 200:
        raise Refused(f"HTTP {r.status_code} {r.text[:120]}")
    for q in ((r.json() or {}).get("quotes") or {}).get(ticker) or []:
        s = spread(q.get("bp"), q.get("ap"))
        if s is not None:
            return s
    return None


def spread(bid, ask) -> Optional[float]:
    """(ask - bid) / mid; None for a one-sided, crossed or placeholder quote."""
    bid, ask = float(bid or 0), float(ask or 0)
    if bid <= 0 or ask < bid:
        return None
    s = (ask - bid) / ((ask + bid) / 2)
    return s if s <= MAX_SPREAD else None


def _todo(now: Optional[datetime] = None) -> list[tuple[str, datetime]]:
    """What's still to measure: SPY, then the stocks that were a real-time call's #1, then its other ideas; each stock
    once at the newest moment before any stock gets a second reading."""
    rows = db.query("""SELECT p.ticker, MIN(p.final_rank) AS best FROM picks p JOIN beliefs b ON b.id = p.belief_id
                       WHERE b.source <> 'seed_backfill' AND p.direction IN ('bullish', 'bearish') GROUP BY p.ticker""")
    names = [BENCH] + [r["ticker"] for r in sorted(rows, key=lambda r: ((r["best"] or 0) > 0, r["ticker"]))
                       if r["ticker"] and r["ticker"] != BENCH]
    done = {(r["ticker"], r["slot"]) for r in db.query("SELECT ticker, slot FROM quoted_spreads")}
    return [(t, s) for s in reversed(slots(now)[-KEEP:]) for t in names if (t, s.date().isoformat()) not in done]


def hourly(quote: Optional[Callable] = None, now: Optional[datetime] = None, pause: float = PAUSE) -> dict:
    """The hourly job's hook: measure up to PER_RUN missing (stock, moment) pairs. Most runs find nothing to do."""
    if quote is None and not os.getenv("ALPACA_API_KEY"):
        return {"error": "no market data key"}
    todo, out, rows, t0 = _todo(now), {}, [], time.time()
    for ticker, at in todo[:PER_RUN]:
        if time.time() - t0 > RUN_SECS:
            break
        try:
            s = (quote or _quote)(ticker, at)
        except Refused as e:
            out["error"] = str(e)
            break
        rows.append((ticker, at.date().isoformat(), s, datetime.now(timezone.utc).isoformat()))
        if pause:
            time.sleep(pause)
    db.executemany("INSERT INTO quoted_spreads (ticker, slot, spread, read_at) VALUES (?,?,?,?) "
                   "ON CONFLICT (ticker, slot) DO NOTHING", rows)
    return dict(out, read=len(rows), no_quote=sum(1 for r in rows if r[2] is None), left=len(todo) - len(rows))


def _median(xs: list[float]) -> float:
    xs, n = sorted(xs), len(xs)
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2


def spreads() -> dict[str, float]:
    """{ticker: round-trip cost as a share of price}: the median of its newest KEEP readings."""
    by: dict[str, list[float]] = {}
    for r in db.query("SELECT ticker, spread FROM quoted_spreads WHERE spread IS NOT NULL ORDER BY slot DESC"):
        got = by.setdefault(r["ticker"], [])
        if len(got) < KEEP:
            got.append(float(r["spread"]))
    return {t: _median(v) for t, v in by.items()}


def net(calls: list[tuple], cost: dict[str, float], summary: Callable) -> Optional[dict]:
    """The forward test's numbers at one checkpoint after a round trip at the quoted spread.

    calls: (the #1's result vs the S&P, its lead, the call's day, the #1's ticker, every graded idea's ticker).
    summary(tops, leads) gives the same statistics the page shows before costs, for the kept calls. A call counts only
    when every one of its ideas has a measured spread: the lead is the #1 against the average idea, and both pay. Under
    MIN_COVER of the calls: only the cover, no figure (unknown is never counted as free)."""
    if not calls or not cost:
        return None
    kept = [c for c in calls if all(t in cost for t in c[4])]
    out = {"calls": len(kept), "cover": round(len(kept) / len(calls), 4)}
    if not kept or out["cover"] < MIN_COVER:
        return out
    top_cost = [cost[c[3]] for c in kept]
    avg_cost = [sum(cost[t] for t in c[4]) / len(c[4]) for c in kept]
    s = summary([c[0] - k for c, k in zip(kept, top_cost)],
                [c[1] - (k - a) for c, k, a in zip(kept, top_cost, avg_cost)], [c[2] for c in kept])
    n = len(kept)
    out.update(cost=round(sum(top_cost) / n, 5), cost_med=round(_median(top_cost), 5), cost_avg=round(sum(avg_cost) / n, 5),
               gross_avg=round(sum(c[0] for c in kept) / n, 5), gross_lift=round(sum(c[1] for c in kept) / n, 5),
               top_avg=round(sum(c[0] for c in kept) / n - sum(top_cost) / n, 5),
               lift=round((sum(c[1] for c in kept) - sum(top_cost) + sum(avg_cost)) / n, 5),
               **{k: s[k] for k in ("top_beat", "lift_t", "lift_t_nw", "overlap_floor") if k in s})
    if cost.get(BENCH) is not None:
        out["spy"] = round(cost[BENCH], 6)
    return out
