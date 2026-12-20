"""
"Check it yourself": the live forward test's calls as a CSV anyone can open (GET /v4/record.csv, linked from the Brain
page and "How the numbers work"). One row per call per checkpoint, for exactly the calls brain._forward counts, so a
reader can rebuild the #1's beat rate, average and lead in a spreadsheet and check any row against public prices.

Left out on purpose:
- Calls people typed, and the brain's calls on a story a person pasted in (seed_story): their words and choices are
  theirs. The Brain page says how many that is (brain._forward's "open" block is the same numbers without them).
- Practice calls (written with hindsight on past dates): not part of the forward test.
- Prices: they're the data feed's, not ours to pass on in bulk (to be safe; the terms weren't checked). Dates and
  returns are enough to check a row.

Reporting only: read-only, nothing here feeds a pick, a grade or a gate.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import io
import threading
import time

from . import betamatch, db

OPEN_SOURCES = ("seed_news", "seed_live")  # calls the app made on its own, from news or its own list of beliefs
COLUMNS = ("call_id", "called_at_utc", "market_day", "belief", "belief_from", "checkpoint_days", "graded_on",
           "pick1_ticker", "pick1_company", "pick1_direction", "pick1_stopped_trading_on", "stock_return_pct",
           "sp500_return_pct", "pick1_vs_sp500_pct", "avg_idea_vs_sp500_pct", "lead_pct", "ideas_graded",
           "other_ideas_vs_sp500_pct", "ordered_by", "pick1_beta", "lead_beta_matched_pct")
CHUNK = 500        # calls read at a time, so the 512Mi web service never holds the whole record
TTL = 900          # seconds a built file is reused
_cache: dict = {"key": None, "at": 0.0, "gz": b""}
_lock = threading.Lock()
_ASCII = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-", "…": "..."})


def _text(v) -> str:
    """One plain line; a leading = + - @ would be run as a formula by a spreadsheet, so it gets a quote mark."""
    s = " ".join(str(v or "").translate(_ASCII).split())
    return "'" + s if s[:1] in ("=", "+", "-", "@") else s


def _pct(v: float) -> str:
    return f"{float(v) * 100:.4f}"


def _rows(calls: list[dict], ranked: set) -> list[tuple]:
    """The CSV rows for some calls. Same rules as brain._forward: rising and falling ideas only, at least two graded
    at that checkpoint, and the #1 (final_rank 0) among them."""
    ph = ",".join("?" for _ in calls)
    groups: dict = {}
    for r in db.query(
            f"""SELECT p.belief_id, p.ticker, p.name, p.direction, p.final_rank, o.checkpoint_days AS d, o.eval_date,
                       o.ret, o.spy_ret, o.dir_excess AS ex, o.stopped_on, x.beta
                FROM picks p JOIN outcomes o ON o.pick_id = p.id
                     LEFT JOIN pick_betas x ON x.pick_id = p.id
                WHERE p.belief_id IN ({ph}) AND p.direction IN ('bullish', 'bearish')
                ORDER BY p.final_rank, p.id""", [c["id"] for c in calls]):
        groups.setdefault((r["belief_id"], int(r["d"])), []).append(r)
    by_call: dict = {}
    for (bid, d), ideas in groups.items():
        by_call.setdefault(bid, []).append((d, ideas))
    out = []
    for c in calls:
        for d, ideas in sorted(by_call.get(c["id"], []), key=lambda x: x[0]):
            top = next((i for i in ideas if i["final_rank"] == 0), None)
            if top is None or len(ideas) < 2:
                continue
            avg = sum(float(i["ex"]) for i in ideas) / len(ideas)
            level = None  # the lead with each idea set against the S&P at its own beta; blank until every beta is stored
            if all(i["beta"] is not None for i in ideas):
                bm = [betamatch.excess(i["direction"], i["ret"], i["spy_ret"], i["beta"]) for i in ideas]
                level = bm[ideas.index(top)] - sum(bm) / len(bm)
            out.append((
                hashlib.sha256(str(c["id"]).encode()).hexdigest()[:10], str(c["created_at"] or "")[:19],
                str(c["as_of_date"] or c["created_at"] or "")[:10], _text(c["text"]),
                "news" if c["source"] == "seed_news" else "app's own list", d, str(top["eval_date"])[:10],
                top["ticker"], _text(top["name"]), top["direction"], str(top.get("stopped_on") or "")[:10],
                _pct(top["ret"]), _pct(top["spy_ret"]), _pct(top["ex"]), _pct(avg), _pct(float(top["ex"]) - avg),
                len(ideas),
                "; ".join(f"{i['ticker']} {i['direction']} {_pct(i['ex'])}" for i in ideas if i is not top),
                "ranker" if c["id"] in ranked else "app score",
                "" if top["beta"] is None else f"{float(top['beta']):.4f}", "" if level is None else _pct(level)))
    return out


def build() -> bytes:
    """The whole file, gzipped."""
    from . import brain
    ranked = brain._top_flags()[2]
    ph = ",".join("?" for _ in OPEN_SOURCES)
    calls = db.query(f"SELECT id, text, created_at, as_of_date, source FROM beliefs WHERE source IN ({ph}) "
                     "ORDER BY created_at, id", OPEN_SOURCES)
    raw = io.BytesIO()
    with gzip.GzipFile(fileobj=raw, mode="wb", compresslevel=6, mtime=0) as gz:
        with io.TextIOWrapper(gz, encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(COLUMNS)
            for k in range(0, len(calls), CHUNK):
                w.writerows(_rows(calls[k:k + CHUNK], ranked))
    return raw.getvalue()


def csv_gz() -> bytes:
    """The file, built at most once per TTL however many people ask."""
    from . import brain
    with _lock:
        key = brain._top_key()
        if _cache["key"] != key or time.time() - _cache["at"] >= TTL:
            _cache.update(gz=build(), key=key, at=time.time())
        return _cache["gz"]
