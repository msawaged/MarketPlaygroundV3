"""
Visits by link tag (2026-12-06, growth_plan.md launch list item 3): how many people arrive on a tagged link
(`?ref=tt`, `?ref=ig`, `?ref=qr-library`, the share cards' `?ref=card`, ...) and how many of them then make an
account, answer a Close Call or make a first idea, so Murad can see which reel, bio link or poster actually brings people in.

Counts only: one row per (day, tag, kind) in ref_counts, no device or account stored. Same guards as install.py:
each device counts once per (tag, kind) per day (in-memory), each row has a daily cap, and a day takes at most
MAX_TAGS new tags (anything past that is counted under "other"), so a script can't flood the table.
The app keeps the tag on the device for 30 days, so an answer given a few days after the visit still counts.
Shown on Agent HQ (owner only) as the last 30 days.
"""
from __future__ import annotations

import re
import threading
from datetime import datetime, timedelta, timezone
from typing import Optional

from . import db

KINDS = ("visit", "account", "close_call", "idea")
DAILY_CAP = 5000          # per (day, tag, kind); far above real traffic
MAX_TAGS = 40             # distinct tags a day; more are folded into "other"
_TAG = re.compile(r"^[a-z0-9][a-z0-9_-]{0,23}$")
_SEEN_MAX = 20000

_lock = threading.Lock()
_seen: set = set()
_seen_day: Optional[str] = None


def init() -> None:
    db.execute("""CREATE TABLE IF NOT EXISTS ref_counts (
        day TEXT NOT NULL,
        ref TEXT NOT NULL,
        kind TEXT NOT NULL,
        n INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY (day, ref, kind)
    )""")


def clean_tag(ref: str) -> Optional[str]:
    """A tag as stored: lower case, letters, digits, '-' and '_', up to 24 characters. None if it isn't one."""
    t = str(ref or "").strip().lower()
    return t if _TAG.match(t) else None


def record(ref: str, kind: str, device_id: Optional[str] = None, now: Optional[datetime] = None) -> dict:
    """Count one visit / answer / first idea for a tag. Bad tags or kinds are refused; repeats from the same device
    for the same tag and kind on the same day are ignored."""
    global _seen_day
    kind = str(kind or "").strip()
    if kind not in KINDS:
        raise ValueError("Unknown event.")
    tag = clean_tag(ref)
    if not tag:
        raise ValueError("Unknown tag.")
    init()
    day = (now or datetime.now(timezone.utc)).date().isoformat()
    dev = str(device_id or "").strip()[:80]
    with _lock:
        if _seen_day != day or len(_seen) > _SEEN_MAX:
            _seen.clear()
            _seen_day = day
        if dev:
            key = (dev, tag, kind)
            if key in _seen:
                return {"ok": True, "counted": False}
            _seen.add(key)
    known = db.query_one("SELECT 1 AS x FROM ref_counts WHERE day = ? AND ref = ? LIMIT 1", (day, tag))
    if not known:
        n_tags = db.query_one("SELECT COUNT(DISTINCT ref) AS n FROM ref_counts WHERE day = ?", (day,))
        if n_tags and int(n_tags["n"] or 0) >= MAX_TAGS:
            tag = "other"
    row = db.query_one("SELECT n FROM ref_counts WHERE day = ? AND ref = ? AND kind = ?", (day, tag, kind))
    if row and int(row["n"]) >= DAILY_CAP:
        return {"ok": True, "counted": False}
    if not db.execute("UPDATE ref_counts SET n = n + 1 WHERE day = ? AND ref = ? AND kind = ?", (day, tag, kind)):
        try:
            db.execute("INSERT INTO ref_counts (day, ref, kind, n) VALUES (?, ?, ?, 1)", (day, tag, kind))
        except Exception:   # another worker inserted the same row first
            db.execute("UPDATE ref_counts SET n = n + 1 WHERE day = ? AND ref = ? AND kind = ?", (day, tag, kind))
    return {"ok": True, "counted": True, "ref": tag}


def summary(now: Optional[datetime] = None, days: int = 30) -> dict:
    """Per tag over the last `days` days (today included): visits, new accounts, Close Call answers and first ideas, most visits
    first, plus the totals."""
    init()
    start = ((now or datetime.now(timezone.utc)) - timedelta(days=days - 1)).date().isoformat()
    rows = db.query("SELECT ref, kind, SUM(n) AS n FROM ref_counts WHERE day >= ? GROUP BY ref, kind", (start,))
    by: dict = {}
    for r in rows:
        if r["kind"] in KINDS:
            by.setdefault(r["ref"], {k: 0 for k in KINDS})[r["kind"]] = int(r["n"] or 0)
    tags = [{"ref": k, **v} for k, v in by.items()]
    tags.sort(key=lambda t: (-t["visit"], -(t["account"] + t["close_call"] + t["idea"]), t["ref"]))
    total = {k: sum(t[k] for t in tags) for k in KINDS}
    return {"days": days, "tags": tags, "total": total}
