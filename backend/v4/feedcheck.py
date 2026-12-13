"""Which prices are we grading on? A nightly check of the IEX daily bars every grade, feature and research number is
built from, against the consolidated tape (SIP: every US exchange, with the official closing-auction close).

Every price history in the app comes from Alpaca's IEX feed (ALPACA_DATA_FEED, default "iex", the free plan). IEX is
one exchange among ~16: its daily bar's close is IEX's last trade, not the official close, and its volume is a small
slice. Three sessions flagged it (stretched-looking betas, stale closes for thin names) without numbers. This measures
it on a sample of recent picks' tickers: how far IEX closes sit from the official ones, how many sessions IEX has no
bar, the IEX share of volume, beta and volatility on both, and how many recently graded calls would land on the other
side of the S&P if both ends were read from the other feed.

Reporting only: nothing here changes a grade, feature, pick, gate or the feed the app reads. SIP history is free when
the request's end is at least 15 minutes old, so `end` is set 20 minutes back; if SIP is refused the report says so.
Proposal: docs/feature_ideas.md, 2026-12-13 "Which prices are we grading on?"."""
from __future__ import annotations

import hashlib
import json
import logging
import math
import os
from bisect import bisect_left, bisect_right
from datetime import date, datetime, timedelta, timezone
from typing import Any, Callable, Optional

from . import db, market

log = logging.getLogger(__name__)

KEY = "feedcheck:v1"
BENCH = "SPY"
TOP_N = 20            # most-picked tickers of the last PICK_DAYS
SPREAD_N = 20         # plus this many others, spread across the rest (thin names included), chosen by a fixed hash
PICK_DAYS = 45
GRADED_DAYS = 30      # outcomes graded in the last this many days are re-read both ways
MAX_GRADES = 10000     # the most recent this many; the report says "the latest" when it hits the cap
HISTORY_DAYS = 500    # calendar days of bars per feed
WINDOW = 252          # sessions for beta and volatility (about a year, as risk.stats / movers betas)
MIN_MATCH = 120
THIN_USD = 20e6       # "thin": median consolidated dollar volume under $20M a day
END_LAG_MIN = 20      # SIP history is free only when end is 15+ minutes old


def _bars(symbols: list[str], feed: str, start: str, end: str) -> dict[str, list[tuple[str, float, float]]]:
    """{sym: [(date, close, volume)]} ascending, from Alpaca's multi-symbol daily bars, split- and dividend-adjusted
    (as market.daily_closes)."""
    out: dict[str, list[tuple[str, float, float]]] = {s: [] for s in symbols}
    params = {"symbols": ",".join(symbols), "timeframe": "1Day", "start": start, "end": end, "adjustment": "all",
              "feed": feed, "limit": 10000}
    for _ in range(40):
        r = market._session.get(f"{market._data_base()}/v2/stocks/bars", headers=market._headers(), params=params,
                                timeout=20)
        if r.status_code != 200:
            raise market.MarketDataError(f"{feed} bars: HTTP {r.status_code} {r.text[:120]}")
        data = r.json() or {}
        for sym, bars in (data.get("bars") or {}).items():
            if sym in out:
                out[sym].extend((str(b["t"])[:10], float(b["c"]), float(b.get("v") or 0.0)) for b in bars or [])
        if not data.get("next_page_token"):
            break
        params["page_token"] = data["next_page_token"]
    for s in out:
        out[s].sort()
    return out


def sample_tickers(today: Optional[date] = None) -> list[str]:
    """The TOP_N most-picked tickers of the last PICK_DAYS, plus SPREAD_N of the rest picked by a fixed hash (so thin
    names are in it and the sample stays the same from night to night while the picks do)."""
    today = today or market.today()
    since = (today - timedelta(days=PICK_DAYS)).isoformat()
    rows = db.query("SELECT ticker, COUNT(*) AS n FROM picks WHERE entry_date >= ? GROUP BY ticker", (since,))
    ok = [(str(r["ticker"]).upper(), int(r["n"])) for r in rows
          if r.get("ticker") and str(r["ticker"]).replace(".", "").isalpha() and str(r["ticker"]).upper() != BENCH]
    ok.sort(key=lambda x: (-x[1], x[0]))
    top = [t for t, _ in ok[:TOP_N]]
    rest = sorted((t for t, _ in ok[TOP_N:]), key=lambda t: hashlib.sha1(t.encode()).hexdigest())
    return top + rest[:SPREAD_N]


def _pct(xs: list[float], q: float) -> Optional[float]:
    if not xs:
        return None
    s = sorted(xs)
    k = (len(s) - 1) * q
    lo, hi = math.floor(k), math.ceil(k)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def _returns(rows: list[tuple[str, float, float]]) -> dict[str, float]:
    """{date: close-to-close return} over the last WINDOW sessions (as risk._returns)."""
    out = {}
    for k in range(max(1, len(rows) - WINDOW), len(rows)):
        a, b = rows[k - 1][1], rows[k][1]
        if a > 0 and b > 0:
            out[rows[k][0]] = b / a - 1.0
    return out


def _beta_vol(r: dict[str, float], m: dict[str, float]) -> Optional[tuple[float, float]]:
    days = [d for d in r if d in m]
    n = len(days)
    if n < MIN_MATCH:
        return None
    rs, ms = [r[d] for d in days], [m[d] for d in days]
    mr, mm = sum(rs) / n, sum(ms) / n
    vm = sum((y - mm) ** 2 for y in ms) / (n - 1)
    if vm <= 1e-12:
        return None
    cov = sum((x - mr) * (y - mm) for x, y in zip(rs, ms)) / (n - 1)
    vol = math.sqrt(sum((x - mr) ** 2 for x in rs) / (n - 1)) * math.sqrt(252) * 100
    return cov / vm, vol


def _close_before(rows, d: str) -> Optional[float]:
    i = bisect_right(rows, (d, math.inf, math.inf)) - 1
    return rows[i][1] if i >= 0 else None


def _close_after(rows, d: str) -> Optional[float]:
    i = bisect_left(rows, (d, -math.inf, -math.inf))
    return rows[i][1] if i < len(rows) else None


def _grade(direction: str, rows, spy, entry: str, ev: str) -> Optional[float]:
    """The call's return vs the S&P, close to close: the close on or before the entry date to the close on or after
    the check date, read from one feed (as the grader: sign flipped for bearish, sizes for a big-move call)."""
    a, b, sa, sb = _close_before(rows, entry), _close_after(rows, ev), _close_before(spy, entry), _close_after(spy, ev)
    if not (a and b and sa and sb):
        return None
    r, s = b / a - 1.0, sb / sa - 1.0
    if direction == "volatile":
        return abs(r) - abs(s)
    return (1.0 if direction == "bullish" else -1.0) * (r - s)


def compare(iex: dict, sip: dict, grades: list[dict], tickers: list[str], start: str) -> dict:
    """The report from both feeds' bars ({sym: [(date, close, volume)]}) and recently graded calls
    ([{ticker, direction, entry_date, eval_date}]). Pure, so it can be tested with planted bars."""
    gaps, gaps_thin, gaps_liquid, missing, vratio, beta_d, vol_d = [], [], [], [], [], [], []
    per = []
    spy_i, spy_s = _returns(iex.get(BENCH) or []), _returns(sip.get(BENCH) or [])
    for t in [BENCH] + [x for x in tickers if x != BENCH]:
        si, ss = iex.get(t) or [], sip.get(t) or []
        if len(ss) < 20:
            continue
        ci = {d: (c, v) for d, c, v in si}
        tail = ss[-WINDOW:]
        g = [abs(ci[d][0] / c - 1.0) * 1e4 for d, c, _ in tail if d in ci and c > 0]
        miss = sum(1 for d, _, _ in tail if d not in ci) / len(tail)
        vr = [ci[d][1] / v for d, _, v in tail if d in ci and v > 0]
        usd = _pct([c * v for _, c, v in tail], 0.5) or 0.0
        thin = usd < THIN_USD
        row: dict[str, Any] = {"ticker": t, "sessions": len(tail), "missing_pct": round(miss * 100, 1),
                               "gap_med_bps": round(_pct(g, 0.5), 1) if g else None,
                               "gap_p95_bps": round(_pct(g, 0.95), 1) if g else None,
                               "iex_vol_pct": round(_pct(vr, 0.5) * 100, 2) if vr else None,
                               "usd_m": round(usd / 1e6, 1), "thin": thin}
        if t != BENCH:
            bi, bs = _beta_vol(_returns(si), spy_i), _beta_vol(_returns(ss), spy_s)
            if bi and bs:
                row.update(beta_iex=round(bi[0], 2), beta_sip=round(bs[0], 2), vol_iex=round(bi[1], 1),
                           vol_sip=round(bs[1], 1))
                beta_d.append(abs(bi[0] - bs[0]))
                vol_d.append(abs(bi[1] - bs[1]))
        gaps.extend(g)
        (gaps_thin if thin else gaps_liquid).extend(g)
        missing.append(miss)
        if vr:
            vratio.append(_pct(vr, 0.5))
        per.append(row)

    flips, diffs, n = 0, [], 0
    for o in grades:
        e, ev = str(o["entry_date"])[:10], str(o["eval_date"])[:10]
        if e < start:
            continue
        gi = _grade(o["direction"], iex.get(o["ticker"]) or [], iex.get(BENCH) or [], e, ev)
        gs = _grade(o["direction"], sip.get(o["ticker"]) or [], sip.get(BENCH) or [], e, ev)
        if gi is None or gs is None:
            continue
        n += 1
        diffs.append(abs(gi - gs) * 100)
        flips += (gi > 0) != (gs > 0)

    r1 = lambda x, k=1: None if x is None else round(x, k)  # noqa: E731
    per.sort(key=lambda r: -(r.get("gap_med_bps") or 0))
    return {
        "tickers": len(per),
        "thin": sum(1 for r in per if r["thin"]),
        "thin_usd_m": THIN_USD / 1e6,
        "sessions": WINDOW,
        "gap_med_bps": r1(_pct(gaps, 0.5)), "gap_p95_bps": r1(_pct(gaps, 0.95)),
        "gap_med_bps_thin": r1(_pct(gaps_thin, 0.5)), "gap_p95_bps_thin": r1(_pct(gaps_thin, 0.95)),
        "gap_med_bps_liquid": r1(_pct(gaps_liquid, 0.5)),
        "missing_pct": r1(sum(missing) / len(missing) * 100 if missing else None),
        "iex_vol_pct": r1(_pct(vratio, 0.5) * 100 if vratio else None, 2),
        "beta_diff_med": r1(_pct(beta_d, 0.5), 2), "beta_diff_max": r1(max(beta_d) if beta_d else None, 2),
        "vol_diff_med": r1(_pct(vol_d, 0.5)),
        "grades": n, "grade_flips": flips, "grade_flip_pct": r1(flips / n * 100 if n else None, 2),
        "grade_diff_med_pts": r1(_pct(diffs, 0.5), 3), "grade_diff_p95_pts": r1(_pct(diffs, 0.95), 2),
        "worst": per[:5],
        "rows": per,
    }


def _recent_grades(tickers: list[str], today: date) -> list[dict]:
    if not tickers:
        return []
    since = (datetime.combine(today - timedelta(days=GRADED_DAYS), datetime.min.time())
             .replace(tzinfo=timezone.utc).isoformat())
    marks = ",".join("?" for _ in tickers)
    return db.query(f"""SELECT p.ticker, p.direction, p.entry_date, o.eval_date FROM outcomes o JOIN picks p
                        ON p.id = o.pick_id WHERE o.graded_at >= ? AND p.ticker IN ({marks})
                        ORDER BY o.graded_at DESC LIMIT {int(MAX_GRADES)}""", (since, *tickers))


def run(bars: Optional[Callable] = None, today: Optional[date] = None, now: Optional[datetime] = None) -> dict:
    """Fetch both feeds for the sample and build the report. Never raises: a failure is in the report's 'error'."""
    today = today or market.today()
    now = now or datetime.now(timezone.utc)
    out: dict[str, Any] = {"at": now.isoformat(), "feed": os.getenv("ALPACA_DATA_FEED", "iex")}
    if bars is None and not os.getenv("ALPACA_API_KEY"):
        return dict(out, error="no market data key")
    try:
        tickers = sample_tickers(today)
        start = (today - timedelta(days=HISTORY_DAYS)).isoformat()
        end = (now - timedelta(minutes=END_LAG_MIN)).strftime("%Y-%m-%dT%H:%M:%SZ")
        syms = tickers + [BENCH]
        fetch = bars or _bars
        iex = fetch(syms, "iex", start, end)
        try:
            sip = fetch(syms, "sip", start, end)
        except Exception as e:
            return dict(out, error=f"consolidated (SIP) bars refused: {str(e)[:160]}")
        grades = _recent_grades(tickers, today)
        out.update(compare(iex, sip, grades, tickers, start))
        out["grades_capped"] = len(grades) >= MAX_GRADES
    except Exception as e:
        log.warning("[feedcheck] failed: %s", e)
        out["error"] = f"{type(e).__name__}: {str(e)[:160]}"
    return out


def store(bars: Optional[Callable] = None) -> dict:
    out = run(bars)
    prev = latest()
    if out.get("error") and prev and not prev.get("error"):
        prev["last_error"] = {"at": out["at"], "error": out["error"]}  # keep the last good report, note the failure
        out = prev
    db.execute("DELETE FROM kv_cache WHERE k = ?", (KEY,))
    db.execute("INSERT INTO kv_cache (k, v, created_at) VALUES (?,?,?)", (KEY, json.dumps(out), out["at"]))
    return out


def latest() -> Optional[dict]:
    row = db.query_one("SELECT v FROM kv_cache WHERE k = ?", (KEY,))
    try:
        return json.loads(row["v"]) if row and row.get("v") else None
    except ValueError:
        return None


def summary() -> Optional[dict]:
    """The headline numbers for /v4/methods (no per-ticker rows)."""
    r = latest()
    if not r:
        return None
    if r.get("error"):
        return {"at": r.get("at"), "error": r["error"]}
    keep = ("at", "tickers", "thin", "thin_usd_m", "sessions", "gap_med_bps", "gap_p95_bps", "gap_med_bps_thin",
            "gap_p95_bps_thin", "gap_med_bps_liquid", "missing_pct", "iex_vol_pct", "beta_diff_med", "beta_diff_max",
            "vol_diff_med", "grades", "grades_capped", "grade_flips", "grade_flip_pct", "grade_diff_med_pts", "grade_diff_p95_pts")
    return {k: r.get(k) for k in keep if k in r}
