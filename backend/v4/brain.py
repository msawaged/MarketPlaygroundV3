"""
Public, aggregate view of the learning ("Watch the brain learn"). No user's own words ever appear here: the live
feeds show only beliefs the system itself practiced on (news hunches and generated beliefs) and graded picks.
Cached 60 seconds.
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from . import betamatch, costs, db, learning, lineages, market, nn, tiltmatch

_cache = {"at": 0.0, "v": None}
_lock = threading.Lock()
SEED_SOURCES = ("seed_news", "seed_live", "seed_backfill", "seed_story")  # seed_story: custom-story hunches


def _versions(limit: int = 24) -> list[dict]:
    out = []
    for r in reversed(nn.history(limit)):
        m = r.get("metrics") or {}
        out.append({
            "at": r["created_at"], "status": r["status"], "n_train": r["n_train"], "n_test": r["n_test"],
            "score": round(float(m.get("spearman") or 0), 4),                   # rank correlation on unseen beliefs
            "lift": round(float(m.get("top_pick_lift") or 0), 4),               # top pick vs the rest, unseen beliefs
            "lift_t": round(float(m.get("top_pick_lift_t") or 0), 2),
            "beliefs_in_test": m.get("beliefs_in_test"),
            "reason": m.get("reason") or "",
        })
    return out


def _growth(days: int = 30) -> list[dict]:
    """Running totals per day: beliefs learned, picks graded, and of those the grades of real-time calls ("live").
    Practice calls (seed_backfill) are made on past dates and graded at once at up to five checkpoints, so they
    dominate "graded"; "live" uses the forward test's definition (source <> 'seed_backfill'), never any hindsight."""
    since = (datetime.now(timezone.utc) - timedelta(days=days)).date()
    s = since.isoformat()
    live_join = ("FROM outcomes o JOIN picks p ON p.id = o.pick_id JOIN beliefs b ON b.id = p.belief_id "
                 "WHERE b.source <> 'seed_backfill' AND ")
    b0 = db.query_one("SELECT COUNT(*) AS n FROM beliefs WHERE substr(created_at, 1, 10) < ?", (s,))
    g0 = db.query_one("SELECT COUNT(*) AS n FROM outcomes WHERE substr(graded_at, 1, 10) < ?", (s,))
    l0 = db.query_one(f"SELECT COUNT(*) AS n {live_join} substr(o.graded_at, 1, 10) < ?", (s,))
    bd = {r["d"]: int(r["n"]) for r in db.query(
        "SELECT substr(created_at, 1, 10) AS d, COUNT(*) AS n FROM beliefs WHERE substr(created_at, 1, 10) >= ? GROUP BY d",
        (s,))}
    gd = {r["d"]: int(r["n"]) for r in db.query(
        "SELECT substr(graded_at, 1, 10) AS d, COUNT(*) AS n FROM outcomes WHERE substr(graded_at, 1, 10) >= ? GROUP BY d",
        (s,))}
    ld = {r["d"]: int(r["n"]) for r in db.query(
        f"SELECT substr(o.graded_at, 1, 10) AS d, COUNT(*) AS n {live_join} substr(o.graded_at, 1, 10) >= ? "
        "GROUP BY substr(o.graded_at, 1, 10)", (s,))}
    b, g, lv = (int(x["n"] if x else 0) for x in (b0, g0, l0))
    out = []
    for i in range(days + 1):
        d = (since + timedelta(days=i)).isoformat()
        b += bd.get(d, 0); g += gd.get(d, 0); lv += ld.get(d, 0)
        out.append({"d": d, "beliefs": b, "graded": g, "live": lv})
    return out


def _recent_learned(limit: int = 14) -> list[dict]:
    ph = ",".join("?" for _ in SEED_SOURCES)
    rows = db.query(f"SELECT id, text, direction, created_at, source FROM beliefs WHERE source IN ({ph}) "
                    "ORDER BY created_at DESC LIMIT ?", (*SEED_SOURCES, limit))
    if not rows:
        return []
    ids = [r["id"] for r in rows]
    picks = defaultdict(list)
    for p in db.query(f"SELECT belief_id, ticker, direction FROM picks WHERE shown = 1 AND belief_id IN ({','.join('?' for _ in ids)}) "
                      "ORDER BY final_rank", ids):
        if len(picks[p["belief_id"]]) < 3:
            picks[p["belief_id"]].append({"ticker": p["ticker"], "direction": p["direction"]})
    return [{"text": (r["text"] or "")[:120], "direction": r["direction"], "at": r["created_at"],
             "from_news": r["source"] in ("seed_news", "seed_story"), "picks": picks.get(r["id"], [])} for r in rows]


def _recent_graded(limit: int = 14) -> list[dict]:
    rows = db.query(
        """SELECT p.ticker, p.direction, o.checkpoint_days, o.dir_excess, o.ret, o.spy_ret, o.graded_at,
                  o.stopped_on, b.source, b.as_of_date
           FROM outcomes o JOIN picks p ON p.id = o.pick_id JOIN beliefs b ON b.id = p.belief_id
           ORDER BY o.graded_at DESC, o.checkpoint_days DESC LIMIT ?""", (limit,))
    return [{"ticker": r["ticker"], "direction": r["direction"], "days": r["checkpoint_days"],
             "vs_market": round(float(r["dir_excess"]), 4), "right": float(r["dir_excess"]) > 0, "at": r["graded_at"],
             # Which kind of call this was: a real-time call (made before the result existed, the forward test's set)
             # or a practice call dated in the past and graded at once. "WOOD after 365 days, graded 2h ago" read as
             # a year-old live call though real-time calls began Oct 28. called_on = the date the call is made as of.
             "live": r["source"] != "seed_backfill", "called_on": str(r["as_of_date"] or "")[:10] or None,
             # the company stopped trading (bought out, delisted) on this date: graded at that last price
             "stopped_on": str(r.get("stopped_on") or "")[:10] or None,
             # the stock's own move minus the S&P's. The feed shows this next to "bearish"/"bullish": the signed call
             # result (vs_market) read as "FXA bearish ✗ -3.8% vs S&P", which looks like the stock lagged (a win).
             "stock_vs_market": (round(float(r["ret"]) - float(r["spy_ret"]), 4)
                                 if r["ret"] is not None and r["spy_ret"] is not None else None)}
            for r in rows]


def _next_runs(now: datetime) -> dict:
    """When the brain next learns (hourly at :13) and when picks next get graded.

    The grader only uses closes from before today's New York date (grader.grade skips tk[0] >= today), so a
    trading day's close is graded by the first hourly run after midnight ET: 12:13 AM ET Tuesday to Saturday.
    The 22:47 UTC grade-and-train job runs before midnight ET, so it grades nothing new (it retrains).
    Market holidays have no close to grade: after Christmas (Fri Dec 25) the page said "Sat 12:13 AM ET, once
    Friday's close is final", so the day before the run must be a trading session (market._is_session)."""
    nxt = now.replace(minute=13, second=0, microsecond=0)
    if nxt <= now:
        nxt += timedelta(hours=1)
    g = nxt
    for _ in range(24 * 8):
        ny = g.astimezone(market.NY) if market.NY else g - timedelta(hours=5)
        if ny.hour == 0 and market._is_session(ny.date() - timedelta(days=1)):  # just after midnight following a session
            break
        g += timedelta(hours=1)
    return {"learning": nxt.isoformat(), "grading": g.isoformat()}


def _activity(limit: int = 20) -> list[dict]:
    """A timeline of what happened, newest first. People appear only as the topic of their belief, never their words."""
    ev = []
    for r in db.query("SELECT themes, direction, created_at FROM beliefs WHERE source = 'user' ORDER BY created_at DESC LIMIT 10"):
        th = db.loads(r["themes"], [])
        ev.append({"kind": "person", "at": r["created_at"], "topic": th[0] if th else "", "direction": r["direction"]})
    ph = ",".join("?" for _ in SEED_SOURCES)
    for r in db.query(f"""SELECT substr(created_at, 1, 13) AS h, source, COUNT(*) AS n, MAX(created_at) AS at FROM beliefs
                          WHERE source IN ({ph}) GROUP BY substr(created_at, 1, 13), source ORDER BY h DESC LIMIT 10""", SEED_SOURCES):
        ev.append({"kind": "news" if r["source"] in ("seed_news", "seed_story") else "practice", "at": r["at"], "n": int(r["n"])})
    for r in db.query("""SELECT substr(graded_at, 1, 13) AS h, COUNT(*) AS n, SUM(CASE WHEN dir_excess > 0 THEN 1 ELSE 0 END) AS right_n,
                         MAX(graded_at) AS at FROM outcomes GROUP BY substr(graded_at, 1, 13) ORDER BY h DESC LIMIT 6"""):
        ev.append({"kind": "graded", "at": r["at"], "n": int(r["n"]), "right": int(r["right_n"] or 0)})
    runs = nn.history(5)   # newest first; the 5th only tells whether the 4th had new data
    for i, v in enumerate(runs[:4]):
        prev = runs[i + 1] if i + 1 < len(runs) else None
        # A retrain on exactly the graded calls the run before had learns nothing new: the page says "re-checked".
        same = bool(prev) and prev.get("n_train") == v.get("n_train") and prev.get("n_test") == v.get("n_test")
        ev.append({"kind": "trained", "at": v["created_at"], "status": v["status"], "n": v["n_train"], "same_data": same})
    ev.sort(key=lambda e: e["at"] or "", reverse=True)
    return ev[:limit]


def health(public: bool = True) -> dict:
    """Last run of each background job. Public view: when and whether it worked, no error text."""
    out = {}
    for job in (("learning", "grading") if public else ("learning", "learning_cron", "learning_web", "grading")):
        row = db.query_one("SELECT v FROM kv_cache WHERE k = ?", (f"health:{job}",))
        h = db.loads(row["v"], None) if row else None
        if h and public:
            h = {k: h[k] for k in ("at", "ok") if k in h}
        out[job] = h
    return out


def _rule_name(model) -> str | None:
    """The research rule's name when a fixed rule orders the live #1 (research.RULE_PREFIX), else None."""
    from . import research
    m = str(model or "")
    return m[len(research.RULE_PREFIX):] if m.startswith(research.RULE_PREFIX) else None


def _live_summary(live) -> dict | None:
    """The real-time check the ranker last ran (research.live_check), cut to what the Brain page shows: which
    candidate, how many real-time calls, how many it needs, and the two #1s' average result vs the S&P on them."""
    if not isinstance(live, dict):
        return None
    mix, app = live.get("mix") or {}, live.get("app") or {}
    return {"candidate": live.get("candidate"), "ok": bool(live.get("ok")), "n": int(live.get("n") or 0),
            "needed": live.get("needed"), "days": live.get("days"), "alone": bool(live.get("alone")),
            "ours": mix.get("avg"), "app": app.get("avg"), "need": live.get("need"),
            # where the n comes from (older stored checks lack these: the page then says nothing about them)
            "graded": live.get("graded"), "ranker_ordered": live.get("ranker_ordered"),
            "missing_inputs": live.get("missing_inputs"), "checked_at": live.get("checked_at"),
            # "Settled yet?": a range on the lead that holds however often it's re-checked (research.gap_cs)
            "gap_cs": live.get("gap_cs")}


def _skill() -> dict:
    """The honest scorecard, at the horizon the brain learns on: does the app's #1 pick beat the S&P 500, and does
    it beat the app's own other ideas for the same belief (the part that is skill, not market luck)?"""
    rows = db.query(
        """SELECT CASE WHEN p.final_rank = 0 THEN 'top' ELSE 'rest' END AS g, COUNT(*) AS n,
                  SUM(CASE WHEN o.dir_excess > 0 THEN 1 ELSE 0 END) AS beat, AVG(o.dir_excess) AS ex
           FROM outcomes o JOIN picks p ON p.id = o.pick_id
           WHERE o.checkpoint_days = ? GROUP BY CASE WHEN p.final_rank = 0 THEN 'top' ELSE 'rest' END""",  # 0 = #1
        (learning.LABEL_DAYS,))
    out = {"days": learning.LABEL_DAYS}
    try:
        from . import research
        rv = research.ranker()
        if rv:
            out["ranker"] = {"active": rv.get("active"), "since": rv.get("at"), "oos": rv.get("oos"), "old": rv.get("old"),
                             "old_pit": rv.get("old_pit"),
                             "risk_check": bool(rv.get("risk_check")), "model": rv.get("model"),
                             "mix": bool(rv.get("mix")),  # False: the model alone orders the #1 (as tested)
                             "kind": rv.get("kind"),  # "rule": a fixed research rule orders the #1 (nothing trained)
                             "rule": _rule_name(rv.get("model")),
                             "live": _live_summary(rv.get("live")),
                             "confidence": rv.get("confidence")}
    except Exception:
        pass
    try:  # the luck bar: how many ways to pick the #1 were tested, and which cleared the multiple-testing bar
        from . import research
        row = db.query_one("SELECT v FROM kv_cache WHERE k = ?", (research.KEY,))
        rr = json.loads(row["v"]) if row and row.get("v") else {}
        if rr.get("luck"):
            out["luck"] = {**rr["luck"], "at": rr.get("at"), "n": (rr.get("results", {}).get("app (current #1)") or {}).get("n"),
                           # rules scored while an input is still being filled in on older calls (reporting only)
                           "provisional": rr.get("provisional") or {}, "low_coverage": rr.get("low_coverage") or {}}
            # research runs from before shrink_lifts existed, or before it counted what it leaves out (cheap: ~45 rules)
            if not (out["luck"].get("shrink") or {}).get("left_out") and rr.get("results"):
                try:
                    out["luck"]["shrink"] = research.shrink_lifts(rr["results"], skip=rr.get("provisional") or {})
                except Exception:
                    pass
            # runs stored before vs_live ranked by likely size: re-rank from the stored results (cheap, reporting only)
            if rr.get("live_rule") and rr.get("results") and (out["luck"].get("vs_live") or {}).get("order") is None:
                try:
                    out["luck"]["vs_live"] = research.vs_live(rr["results"], rr["live_rule"], shrink=out["luck"].get("shrink"))
                except Exception:
                    pass
    except Exception:
        pass
    try:  # "does it hold up in real time?": every research rule on real-time calls (research.realtime_store)
        from . import research
        rt = research.realtime_latest()
        if rt and rt.get("by_days"):
            out["realtime"] = rt
    except Exception:
        pass
    try:  # "same inputs live as in testing?": real-time inputs re-computed the practice way (research.skew_store)
        from . import research
        sk = research.skew_latest()
        if sk and sk.get("picks"):
            out["skew"] = {k: sk.get(k) for k in ("at", "days", "calls", "picks", "all", "session", "outside",
                                                  "session_calls", "worst", "filled_later", "top1")}
            out["skew"]["worst_detail"] = {k: (sk.get("features") or {}).get(k) for k in sk.get("worst") or []}
    except Exception:
        pass
    for r in rows:
        n = int(r["n"] or 0)
        out[r["g"]] = {"n": n, "beat_rate": round(int(r["beat"] or 0) / n, 3) if n else 0.0,
                       "avg_excess": round(float(r["ex"] or 0), 4)}
    return out


def _safe_regime() -> dict:
    try:
        return market.regime_state()
    except Exception:
        return {"regime": "unknown"}


def _safe_lineages() -> dict:
    try:
        return lineages.snapshot()
    except Exception:
        return {"generation": 0, "alive": [], "tree": [], "events": [], "retired": 0}


REFRESH_SECONDS = 45
_refreshing = {"on": False}


def snapshot() -> dict:
    """Serve the last snapshot instantly; refresh it in the background at most every REFRESH_SECONDS, so no visitor
    ever waits on the heavy queries and the small database sees one refresh at a time."""
    with _lock:
        v, age = _cache["v"], time.time() - _cache["at"]
        if v is not None and age < REFRESH_SECONDS:
            return v
        if v is not None:
            if not _refreshing["on"]:
                _refreshing["on"] = True
                threading.Thread(target=_refresh_bg, daemon=True).start()
            return v
    return _build()


def start_warmer(interval: int = 240) -> None:
    """Keeps the snapshot fresh even when nobody is looking, so the first visitor after a quiet spell never sees
    hours-old numbers (one light refresh every 4 minutes)."""
    def loop():
        time.sleep(2)  # build right after startup, so the first visitor after a deploy doesn't wait for it
        while True:
            try:
                if time.time() - _cache["at"] >= interval - 5:
                    _build()
            except Exception:
                pass
            time.sleep(interval)
    threading.Thread(target=loop, name="brain-warmer", daemon=True).start()


def _refresh_bg() -> None:
    try:
        _build()
    except Exception:
        pass
    finally:
        _refreshing["on"] = False


def _safe_trendlab():
    try:
        from . import trendlab
        t = trendlab.latest()
        return {k: t[k] for k in ("at", "stocks", "results", "verdict_vs_alma", "swing")} if t and t.get("results") else None
    except Exception:
        return None


# What each live call's #1 carried when it was made: its confidence label ("rv2_conf") and whether ranker v2 ordered it
# ("rv2"). The engine writes both once, when the call is made (research's enrichment later adds numbers and keeps
# them), so they're read incrementally. Two text searches through every pick's features were the brain warm-up's
# slowest queries (90 s and 67 s right after a boot on Dec 14): Postgres unpacked all ~53,000 picks' features, not
# just the ~10,000 #1s. Now: one pass over only the #1 picks of live calls (partial index ix_picks_top), and after
# that only calls made since the newest one seen (with an overlap), plus a full re-read once a day.
_TOP = {"key": None, "since": None, "full_at": 0.0, "conf": {}, "first": {}, "ranked": set()}
_TOP_LOCK = threading.Lock()
TOP_OVERLAP_H = 6       # re-read calls this close to the newest one seen (a call's picks are saved just after it)
TOP_FULL_EVERY = 86400  # seconds between full re-reads
_CONF_RE = re.compile(r'"rv2_conf"\s*:\s*"([^"]*)"')


def _top_key() -> str:
    return db._url() or os.getenv("MP_SQLITE_PATH", db._DEFAULT_SQLITE)


def _top_from(since: str) -> str:
    """since minus TOP_OVERLAP_H hours, as text comparable with created_at."""
    try:
        t = datetime.fromisoformat(since.replace("Z", "+00:00"))
        return (t - timedelta(hours=TOP_OVERLAP_H)).strftime("%Y-%m-%dT%H:%M:%S")
    except Exception:
        return since[:10]


def _top_flags() -> tuple[dict, str | None, set]:
    """(belief_id -> confidence label, first day a label was recorded, belief_ids whose #1 ranker v2 ordered),
    for live calls (never seed_backfill). Same tests as before: a "rv2" key on the #1; a label only when non-empty."""
    with _TOP_LOCK:
        key = _top_key()
        full = _TOP["key"] != key or _TOP["since"] is None or time.time() - _TOP["full_at"] >= TOP_FULL_EVERY
        sql = """SELECT p.belief_id, p.features, b.created_at FROM beliefs b
                 JOIN picks p ON p.belief_id = b.id AND p.final_rank = 0
                 WHERE b.source <> 'seed_backfill'"""
        if full:
            conf, first, ranked, since = {}, {}, set(), None
            rows = db.query(sql)
        else:
            conf, first, ranked, since = dict(_TOP["conf"]), dict(_TOP["first"]), set(_TOP["ranked"]), _TOP["since"]
            rows = db.query(sql + " AND b.created_at >= ?", (_top_from(since),))
        for r in rows:
            bid, f, t = r["belief_id"], str(r.get("features") or ""), str(r.get("created_at") or "")
            if t and (since is None or t > since):
                since = t
            if '"rv2":' in f:  # text check, as the old LIKE did, without parsing every pick's JSON
                ranked.add(bid)
            if "rv2_conf" in f:
                m = _CONF_RE.search(f)
                c = m.group(1) if m else (db.loads(f, {}) or {}).get("rv2_conf")
                if c:
                    conf[bid] = c
                    if t[:10]:
                        first[bid] = t[:10]
        del rows
        _TOP.update({"key": key, "since": since, "conf": conf, "first": first, "ranked": ranked})
        if full:
            _TOP["full_at"] = time.time()
        return dict(conf), (min(first.values()) if first else None), set(ranked)


def _forward() -> dict:
    """The live forward test: calls made in real time (never backfill, so no hindsight anywhere), directional ideas
    only. Per checkpoint: how the #1 pick did vs the S&P 500 and vs the average of the same belief's other ideas.
    This is the number to trust before real money; the walk-forward test is history, this is the future arriving."""
    import math
    rows = db.query(
        """SELECT p.belief_id, p.ticker, p.final_rank, o.checkpoint_days AS d, o.dir_excess AS ex, b.created_at, b.as_of_date, b.source,
                  p.direction, o.ret, o.spy_ret, x.beta, z.ldvol, z.mom
           FROM outcomes o JOIN picks p ON p.id = o.pick_id JOIN beliefs b ON b.id = p.belief_id
                LEFT JOIN pick_betas x ON x.pick_id = p.id LEFT JOIN pick_tilts z ON z.pick_id = p.id
           WHERE b.source <> 'seed_backfill' AND p.direction IN ('bullish', 'bearish')""")
    first = db.query_one("SELECT MIN(created_at) AS t FROM beliefs WHERE source <> 'seed_backfill'") or {}
    out = {"since": str(first.get("t") or "")[:10], "by_days": {}, "by_confidence": {}, "confidence_since": None}
    # Confidence labels started later than the forward test, so the by-confidence split covers only the newer calls.
    # "all" in each by_confidence day is the same subset taken together, so the page can show what the split adds
    # up to (the headline above it covers every live call and is a different, larger sample).
    # Who ordered each call's #1 when it was made: the engine stores "rv2" on the picks only while ranker v2 (a trained
    # model, or since Dec 5 a fixed research rule) orders them; otherwise it was the old way. The forward test grades
    # the #1 as shown, so the page says how many of its calls each one picked instead of implying today's #1 made them.
    conf, conf_first, ranked = _top_flags()
    out["confidence_since"] = conf_first
    from .record import OPEN_SOURCES
    groups: dict = {}
    made: dict = {}
    opened: set = set()  # calls in the downloadable record (record.py): everything but the ones people typed
    for r in rows:
        if r["source"] in OPEN_SOURCES:
            opened.add(r["belief_id"])
        groups.setdefault((int(r["d"]), r["belief_id"]), []).append((r["final_rank"], float(r["ex"]), r["ticker"], r["beta"],
            None if r["beta"] is None else betamatch.excess(r["direction"], r["ret"], r["spy_ret"], r["beta"]),
            float(r["spy_ret"]), r["direction"], r["ret"], r["ldvol"], r["mom"]))
        # The call's market day (as_of_date), like the research scorecard's real-time block: a call written on a
        # Saturday rides Monday's market, so counting UTC calendar days read "495 calls on 7 days" beside that
        # block's "499 graded 30 days on ... made on 6 days" for the same calls.
        made[r["belief_id"]] = str(r.get("as_of_date") or r.get("created_at") or "")[:10]

    def summary(tops: list[float], lifts: list[float], dates: list[str], window: int) -> dict:
        """lift_t counts every call as independent. Calls made the same day (or a few days apart) are graded over
        the same market days and the same news, so they aren't: lift_t_nw is the same lift's t with the
        overlap-honest error the research scorecard uses (research._se_overlap, window = the checkpoint's days),
        `days` the distinct call days and n_eff about how many independent calls the n is worth. The page judges
        "luck" on lift_t_nw. Reporting only: nothing here feeds ranking or a gate."""
        import numpy as np
        from .research import _block_t, _se_overlap
        n = len(tops)
        mean = sum(lifts) / n
        sd = math.sqrt(sum((x - mean) ** 2 for x in lifts) / (n - 1)) if n > 1 else 0.0
        out_ = {"beliefs": n, "top_beat": round(sum(1 for x in tops if x > 0) / n, 3),
                "top_avg": round(sum(tops) / n, 4), "lift": round(mean, 4),
                "lift_t": round(mean / (sd / math.sqrt(n)), 2) if sd > 0 else 0.0,
                "days": len(set(dates))}
        if n > 1 and all(dates):
            se_h = _se_overlap(np.array(lifts, dtype=float), dates, window=max(int(window), 1))
            se_p = sd / math.sqrt(n)
            # Overlap can only make calls less independent, never more. With a handful of call days that all
            # fall inside one window, the date sums nearly cancel (residuals sum to zero) and _se_overlap comes
            # out far too small: on Nov 17 the 'high' group (97 calls, 3 days) read t -3.5 against a plain -0.1.
            # So the overlap-honest error is never smaller than the plain one.
            # When the floor bites, the overlap couldn't be measured: n_eff = n would claim every call is
            # independent (346 calls made on 6 days "worth about 346 independent calls"), so the page says so instead.
            out_["overlap_floor"] = bool(se_h < se_p)
            se_h = max(se_h, se_p)
            out_["lift_t_nw"] = round(mean / se_h, 2) if se_h > 0 else 0.0
            out_["n_eff"] = int(round(min(n, n * (se_p / se_h) ** 2))) if se_h > 0 else n
            # how many separate checkpoint-long stretches of market these calls cover (research._block_t)
            im = _block_t(np.array(lifts, dtype=float), dates, window=max(int(window), 1))
            if im:
                out_.update({k: im[k] for k in ("im_q", "lift_t_im", "im_need", "im_from", "im_to") if k in im})
        return out_

    cost = _safe_costs()
    for d in sorted({k[0] for k in groups}):
        tops, lifts, dts, by_c, bids, names, risk, tilt = [], [], [], {}, [], [], [], []
        for (dd, bid), ideas in groups.items():
            if dd != d or len(ideas) < 2:
                continue
            top = [(i[1], i[2]) for i in ideas if i[0] == 0]  # final_rank is 0-based
            if not top:
                continue
            lift = top[0][0] - sum(i[1] for i in ideas) / len(ideas)
            tops.append(top[0][0])
            names.append((top[0][1], [i[2] for i in ideas]))
            lifts.append(lift)
            dts.append(made.get(bid, ""))
            risk.append({"lift": lift, "day": made.get(bid, ""), "spy": sum(i[5] for i in ideas) / len(ideas),
                         "ideas": [(i[0] == 0, i[3], i[4]) for i in ideas]})
            tilt.append({"lift": lift, "day": made.get(bid, ""),
                         "ideas": [(i[0] == 0, i[2], i[6], i[7], i[8], i[9]) for i in ideas]})
            bids.append(bid)
            if bid in conf:
                by_c.setdefault(conf[bid], ([], [], []))
                by_c[conf[bid]][0].append(top[0][0])
                by_c[conf[bid]][1].append(lift)
                by_c[conf[bid]][2].append(made.get(bid, ""))
        if not tops:
            continue
        out["by_days"][str(d)] = summary(tops, lifts, dts, d)
        out["by_days"][str(d)]["ranked"] = sum(1 for b in bids if b in ranked)
        out["by_days"][str(d)]["last"] = max((x for x in dts if x), default=None)  # newest call graded at d
        # the same three numbers on the calls in the downloadable CSV, so a reader who adds it up can match them
        o_t = [(t, x) for t, x, b in zip(tops, lifts, bids) if b in opened]
        if o_t:
            out["by_days"][str(d)]["open"] = {
                "beliefs": len(o_t), "top_beat": round(sum(1 for t, _ in o_t if t > 0) / len(o_t), 3),
                "top_avg": round(sum(t for t, _ in o_t) / len(o_t), 4),
                "lift": round(sum(x for _, x in o_t) / len(o_t), 4)}
        # the same calls after buying and selling at the quoted bid/ask (costs.py; reporting only)
        after = costs.net([(*c, *n) for *c, n in zip(tops, lifts, dts, names)], cost, lambda a, b, c: summary(a, b, c, d))
        if after:
            out["by_days"][str(d)]["net"] = after
        # the same calls with each idea set against the S&P at its own beta (betamatch.py; reporting only)
        level = betamatch.matched(risk, lambda a, b, c: summary(a, b, c, d))
        if level:
            out["by_days"][str(d)]["risk"] = level
        # ...and against stocks of its size and past-year trend named the same day (tiltmatch.py; reporting only)
        like = tiltmatch.matched(tilt, lambda a, b, c: summary(a, b, c, d))
        if like:
            out["by_days"][str(d)]["tilt"] = like
        if by_c:
            out["by_confidence"][str(d)] = {c: summary(*v, d) for c, v in by_c.items()}
            out["by_confidence"][str(d)]["all"] = summary([x for v in by_c.values() for x in v[0]],
                                                          [x for v in by_c.values() for x in v[1]],
                                                          [x for v in by_c.values() for x in v[2]], d)
    return out


def _safe_costs() -> dict:
    try:
        return costs.spreads()
    except Exception:
        return {}


def _safe_forward() -> dict:
    try:
        return _forward()
    except Exception:
        return {}


def _build() -> dict:
    # "Today" is the New York day, like every other time on the page (UTC rolls over at 7 PM ET, so after the
    # close the count reset and read fewer than one news round). created_at is ISO UTC, so compare from NY midnight.
    ny = market.now_ny()
    today = ny.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc).isoformat()
    one = lambda sql, args=(): int((db.query_one(sql, args) or {}).get("n") or 0)  # noqa: E731
    counts = {
        "beliefs": one("SELECT COUNT(*) AS n FROM beliefs"),
        "beliefs_today": one("SELECT COUNT(*) AS n FROM beliefs WHERE created_at >= ?", (today,)),
        "from_news": one("SELECT COUNT(*) AS n FROM beliefs WHERE source = 'seed_news'"),
        "people": one("SELECT COUNT(DISTINCT user_id) AS n FROM beliefs WHERE source = 'user'"),
        "picks": one("SELECT COUNT(*) AS n FROM picks"),
        "companies": one("SELECT COUNT(DISTINCT ticker) AS n FROM picks"),
        "graded": one("SELECT COUNT(*) AS n FROM outcomes"),
        "graded_right": one("SELECT COUNT(*) AS n FROM outcomes WHERE dir_excess > 0"),
        # Grades of real-time calls (the forward test's set). The rest are practice calls on past dates, graded at
        # once at 7/30/90/180/365 days, so "graded" alone reads as far more live market grading than there is.
        "graded_live": one("SELECT COUNT(*) AS n FROM outcomes o JOIN picks p ON p.id = o.pick_id "
                           "JOIN beliefs b ON b.id = p.belief_id WHERE b.source <> 'seed_backfill'"),
        "versions": one("SELECT COUNT(*) AS n FROM nn_models"),
        "label_days": learning.LABEL_DAYS,
    }
    themes = db.query("SELECT theme, COUNT(*) AS n FROM pick_themes GROUP BY theme ORDER BY COUNT(*) DESC LIMIT 18")
    cur = nn.status()
    v = {
        "now": datetime.now(timezone.utc).isoformat(),
        "counts": counts,
        "themes": [{"theme": t["theme"], "n": int(t["n"])} for t in themes],
        "growth": _growth(),
        "versions": _versions(),
        "current": {"status": cur.get("status", "none"), "weight": round(float(cur.get("weight") or 0), 3)},
        "learned": _recent_learned(),
        "activity": _activity(),
        "health": health(public=True),
        "next": _next_runs(datetime.now(timezone.utc)),
        "graded": _recent_graded(),
        "lineages": _safe_lineages(),
        "skill": _skill(),
        "forward": _safe_forward(),
        "regime": _safe_regime(),
        "trendlab": _safe_trendlab(),
    }
    with _lock:
        _cache.update(at=time.time(), v=v)
    return v
