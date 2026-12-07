"""
Brain lineages ("survival of the smartest"): a small population of AI strategists competes on the same beliefs.

Each strategist is a different way of choosing the best company for a belief from the candidates the brain found:
Momentum likes companies already moving the right way, Value likes beaten-down ones, Steady likes calm ones,
Follow-the-AI trusts Claude's ranking, Big-picture prefers broad funds. For every graded belief, a strategist's
"call" is the candidate it ranks first, and its result is how that company did against the S&P 500 ninety days later
(practice only, no money). Once per trading day the weakest strategists are retired and the strongest evolve:
copies with slightly changed preferences. Over generations, what survives is what has worked.

Scores use the most recent graded beliefs, so the scoreboard says exactly that: how each would have done on the
latest graded calls. Selection on those same calls flatters a newborn, so a strategist only gets a say in the real
ranking (the "champion") once its LIVE record, calls graded after it was born that it never saw, beats the app's own
top pick on the same calls by a clear margin over at least LIVE_MIN calls. Cheap: no Claude calls, just arithmetic on picks the brain already graded.
"""
from __future__ import annotations

import random
import uuid
from datetime import datetime, timezone
from typing import Optional

from . import db

CHECKPOINT = 90          # days after the call (beliefs play out over months; 30 days is mostly noise)
WINDOW = 300             # most recent graded beliefs used for scoring
MIN_BELIEFS = 40         # don't evolve on less than this
POP_MAX = 8
CULL = 2                 # retired and replaced per generation
LIVE_MIN = 100           # live calls before a strategist can help rank real picks
LIVE_MARGIN = 0.005      # ...and it must beat the app's own top pick by half a point on average
CHAMPION_WEIGHT = 0.25   # how much a champion moves the real ranking
CHAMPION_KEY = "lineage_champion"
LIVE_KEY = "lineage_live_records"  # computed once per trading day (in evolve), read by the page
WINDOW_KEY = "lineage_window"      # the app's own #1 and the average idea on the scoring window (in evolve)
FEATURES = ("mom20", "mom60", "mom250", "rs60", "dist_high", "vol60", "claude_score", "claude_rank_frac", "is_etf", "same_dir",
            "mu_up", "mu_slope", "mu_dist", "mu_age", "mu_flips")
DIRECTIONAL = {"mom20", "mom60", "mom250", "rs60", "dist_high", "mu_up", "mu_slope", "mu_dist"}  # flipped for bearish picks
TREND_READY = 0.8        # share of graded picks that must carry trend-line features before Trend-rider joins

FOUNDERS = [
    ("Momentum", {"mom60": 1.0, "mom20": 0.5, "rs60": 0.8}),
    ("Value", {"dist_high": -1.0, "mom250": -0.6}),
    ("Steady", {"vol60": -1.0, "claude_score": 0.3}),
    ("Follow-the-AI", {"claude_score": 1.0, "claude_rank_frac": 0.8}),
    ("Big-picture", {"is_etf": 1.0, "same_dir": 0.6}),
    # Joined later (Nov 2026): rides MuLine (MuLabs' trend line) when it points the way of the call, avoids choppy names
    ("Trend-rider", {"mu_up": 1.0, "mu_slope": 0.6, "mu_flips": -0.5}),
]
LATE_FOUNDERS = {"Trend-rider": "mu_dist"}  # style -> feature that must be on most graded picks before it joins


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _event(kind: str, sid: str, detail: str) -> None:
    db.execute("INSERT INTO lineage_events (id, at, kind, strategist_id, detail) VALUES (?,?,?,?,?)",
               (f"le-{uuid.uuid4().hex[:12]}", _now(), kind, sid, detail[:200]))


def _add(name: str, style: str, gen: int, parent: Optional[str], weights: dict) -> str:
    sid = f"st-{uuid.uuid4().hex[:10]}"
    twins = db.query_one("SELECT COUNT(*) AS n FROM strategists WHERE name LIKE ?", (name + "%",))["n"]
    if twins:  # siblings born the same generation: "Gen 5", "Gen 5b", "Gen 5c"
        name = f"{name}{chr(ord('a') + twins)}"
    db.execute("""INSERT INTO strategists (id, name, style, gen, parent_id, weights, status, born_at)
                  VALUES (?,?,?,?,?,?,?,?)""", (sid, name, style, gen, parent, db.dumps(weights), "alive", _now()))
    return sid


def _name(sid: str) -> str:
    return db.query_one("SELECT name FROM strategists WHERE id = ?", (sid,))["name"]


def ensure_founders() -> None:
    if not db.query_one("SELECT COUNT(*) AS n FROM strategists")["n"]:
        for style, w in FOUNDERS:
            if style in LATE_FOUNDERS and not _features_ready(LATE_FOUNDERS[style]):
                continue
            sid = _add(f"{style} · Gen 1", style, 1, None, w)
            _event("born", sid, f"{style} · Gen 1 joined as a founder")
        return
    _add_late_founders()


def _features_ready(key: str) -> bool:
    """True once most graded picks carry `key` (older picks get it from research.enrich, hour by hour). A founder
    judged on picks that don't have its feature yet would be scored on noise."""
    row = db.query_one(
        f"""SELECT COUNT(*) AS n, SUM(CASE WHEN p.features LIKE '%{key}%' THEN 1 ELSE 0 END) AS k
            FROM outcomes o JOIN picks p ON p.id = o.pick_id WHERE o.checkpoint_days = ?""", (CHECKPOINT,))
    n, k = int(row["n"] or 0), int(row["k"] or 0)
    return n > 0 and k / n >= TREND_READY


def _add_late_founders() -> list[str]:
    """New founder styles join a running population once (never again after being retired), at the current
    generation, and then compete like everyone else."""
    added = []
    have = {r["style"] for r in db.query("SELECT DISTINCT style FROM strategists")}
    gen = int(db.query_one("SELECT MAX(gen) AS g FROM strategists")["g"] or 1)
    for style, w in FOUNDERS:
        if style in have or (style in LATE_FOUNDERS and not _features_ready(LATE_FOUNDERS[style])):
            continue
        sid = _add(f"{style} · Gen {gen}", style, gen, None, w)
        _event("born", sid, f"{_name(sid)} joined as a new founder")
        added.append(sid)
    return added


def directional(direction) -> bool:
    """Strategists compete on bullish/bearish ideas only (same rule as ranker v2, research.directional). A 'volatile'
    idea is graded on |stock move| - |S&P move| (grader.py), which a single stock beats ~75% of the time anyway. On
    2026-11-06 data (300-belief window) 10% of beliefs had one, averaging +10.7% vs -0.9% for their directional ideas,
    so a strategist that happened to choose it looked skilled: Follow-the-AI Gen 5's fitness fell from 2.41% to 1.68%
    without them, and Follow-the-AI Gen 2's live record from 2.63% to 1.22% (below the app's top pick)."""
    return str(direction).lower() in ("bullish", "bearish")


def score_candidates(weights: dict, nums: list[dict], directions: list[str]) -> Optional[list[float]]:
    """A strategist's raw scores for one belief's candidates, for the real ranking. Directional ideas are scored
    among themselves; others get their average, so a champion never moves a volatile idea (it never learned to
    judge one). None with fewer than 2 directional ideas (nothing to choose between)."""
    keep = [i for i, d in enumerate(directions) if directional(d)]
    if len(keep) < 2:
        return None
    sub = {i: raw_score(weights, features_of(nums[i], directions[i])) for i in keep}
    avg = sum(sub.values()) / len(sub)
    return [sub.get(i, avg) for i in range(len(nums))]


def _graded_beliefs(since: Optional[str] = None, limit: int = WINDOW, pit: bool = False) -> list[list[dict]]:
    """Candidates of the most recent graded beliefs: [[{feat..., ex, top}, ...], ...]. `since`: only beliefs created
    after that time (a strategist's live record: calls it never saw). Directional ideas only (see directional).
    pit: also give each candidate `pit`, the app's score for it as it stood on the call's own date (research._pit_score),
    so the scoreboard can show the app's #1 without the look-ahead practice calls' stored #1 carries. Display only."""
    rows = db.query(
        """SELECT p.belief_id, p.direction, p.features, p.final_rank, o.dir_excess, b.created_at, b.direction AS bdir,
                  b.source""" + (""", p.ticker, p.claude_score, p.final_score, o.sel_edge, o.eval_date, b.as_of_date"""
                                  if pit else "") + """
           FROM outcomes o JOIN picks p ON p.id = o.pick_id JOIN beliefs b ON b.id = p.belief_id
           WHERE o.checkpoint_days = ? AND b.created_at > ?
           ORDER BY b.created_at DESC""", (CHECKPOINT, since or ""))
    pit_ix = None
    if pit:
        from . import research
        pit_ix = research._pit_index(rows)  # every graded 90-day outcome: track records as of each call's date
    by: dict[str, list[dict]] = {}
    order: list[str] = []
    for r in rows:
        if not directional(r["direction"]):
            continue  # graded on |move|, not comparable with the others' directional excess
        if r["belief_id"] not in by:
            if len(order) >= limit:
                continue
            by[r["belief_id"]] = []
            order.append(r["belief_id"])
        core = str(r.get("bdir") or "").lower()
        extra = {}
        if pit_ix is not None:
            from . import research
            extra["pit"] = research._pit_score(pit_ix, r, r["final_rank"] == 0, float(r.get("final_score") or 0.0))
            # the stored inputs as the live ranker reads them, so the scoreboard can show today's #1 on these calls
            extra["_num"] = (db.loads(r["features"], {}) or {}).get("num", {}) or {}
            extra["_dir"] = r["direction"]
        by[r["belief_id"]].append(features_of(r["features"], r["direction"], ex=float(r["dir_excess"]),
                                              top=r["final_rank"] == 0,  # 0-based: 0 is the app's #1
                                              practice=r.get("source") == "seed_backfill",
                                              lead=core not in ("bullish", "bearish") or str(r["direction"]).lower() == core,
                                              **extra))
    return [by[b] for b in order if len(by[b]) >= 2]  # a choice needs at least two candidates


def features_of(features: object, direction: str, **extra) -> dict:
    num = (db.loads(features, {}) or {}).get("num", {}) if not isinstance(features, dict) or "num" in features else features
    sign = -1.0 if str(direction).lower() == "bearish" else 1.0
    f = {k: float(num.get(k, 0.0)) * (sign if k in DIRECTIONAL else 1.0) for k in FEATURES}
    f.update(extra)
    return f


def raw_score(weights: dict, f: dict) -> float:
    return sum(w * f.get(k, 0.0) for k, w in weights.items())


def _baseline(beliefs: list[list[dict]]) -> dict:
    """How the app's own top pick did on the same calls."""
    xs = [next((c["ex"] for c in cands if c.get("top")), None) for cands in beliefs]
    xs = [x for x in xs if x is not None]
    n = len(xs)
    return {"fitness": sum(xs) / n if n else 0.0, "beat_rate": sum(1 for x in xs if x > 0) / n if n else 0.0, "n": n}


def window_baselines(beliefs: list[list[dict]]) -> dict:
    """Yardsticks for the scoreboard, on the very calls the strategists are scored (and selected) on: the app's own
    #1 pick, and the average idea a strategist could have chosen (its lead group, see _lead), i.e. what picking at
    random would score. Without them '+2.6 pts vs the S&P' reads as skill even when the app's #1 did the same.
    `practice`: share of those calls made on past dates (seed_backfill). Information only: selection is unchanged."""
    app = _baseline(beliefs)
    avgs = [sum(c["ex"] for c in _lead(cands)) / len(_lead(cands)) for cands in beliefs]
    n = len(beliefs)
    rnd = lambda d: {k: round(v, 4) if isinstance(v, float) else v for k, v in d.items()}  # noqa: E731
    out = {"app": rnd(app),
           "avg_idea": round(sum(avgs) / n, 4) if n else 0.0,
           "practice": round(sum(1 for b in beliefs if b and b[0].get("practice")) / n, 3) if n else 0.0, "n": n}
    if n and all("pit" in c for cands in beliefs for c in cands):
        # Practice calls' stored #1 was chosen with track records that include later results (the Brain page's
        # "catch we found"); strategists never see those, so the fair yardstick is the app's #1 rebuilt as of each
        # call's date (calls made in real time keep their stored #1, which had no peek).
        out["app_pit"] = rnd(_baseline([[{**c, "top": c is max(_lead(cands), key=lambda x: x["pit"])} for c in cands]
                                        for cands in beliefs]))
    today = today_baseline(beliefs)
    if today:
        out["today"] = {**rnd({k: v for k, v in today.items() if k != "model"}), "model": today["model"]}
    return out


def today_baseline(beliefs: list[list[dict]]) -> Optional[dict]:
    """Today's #1 on the very calls the strategists are scored on, when ranker v2 orders the #1 on its own (a fixed
    research rule or a model live alone, not a mix): within each call's lead group, the idea research.score_candidates
    ranks first, exactly as engine orders a new call. Its inputs are each pick's stored features (as of the call's own
    date), so no peek. None when the ranker is off or mixed in, or the calls lack the stored inputs.
    Information only: selection, champions and the ranker are unchanged."""
    from . import research
    try:
        r = research.ranker() or {}
    except Exception:
        return None
    if not r.get("active") or r.get("mix") or research.WEIGHT < 0.999:
        return None
    if not beliefs or not all("_num" in c for cands in beliefs for c in cands):
        return None
    picked = []
    for cands in beliefs:
        try:
            sc = research.score_candidates([c["_num"] for c in cands], [c["_dir"] for c in cands])
        except Exception:
            sc = None
        if not sc:
            return None  # can't score them the way it runs live: say nothing rather than half a yardstick
        lead = [i for i, c in enumerate(cands) if c.get("lead", True)] or list(range(len(cands)))
        best = max(lead, key=lambda i: sc[i])
        picked.append([{**c, "top": i == best} for i, c in enumerate(cands)])
    return {**_baseline(picked), "model": str(r.get("model") or "")}


def _lead(cands: list[dict]) -> list[dict]:
    """The ideas that can be a belief's #1. The engine always shows ideas in the belief's own direction first
    (engine._leads), so a strategist can only reorder within that group; scoring its favourite over all ideas gave
    credit for a #1 users could never be shown (same fix as research._lead, 2026-11-11). On the 300-belief window
    (2026-11-13), shorts inside bullish beliefs averaged +4.11% vs the S&P (beat 58.9%) against -1.21% (44.4%) for
    the longs that weren't the app's #1, so evolution rewarded picking the opposite direction."""
    keep = [c for c in cands if c.get("lead", True)]
    return keep or cands


def score(weights: dict, beliefs: list[list[dict]]) -> dict:
    results = []
    for cands in beliefs:
        best = max(_lead(cands), key=lambda c: raw_score(weights, c))
        results.append(best["ex"])
    n = len(results)
    return {"fitness": sum(results) / n if n else 0.0, "beat_rate": sum(1 for x in results if x > 0) / n if n else 0.0, "n": n}


def _mutate(w: dict, rng: random.Random) -> dict:
    out = {k: v + rng.gauss(0, 0.3) for k, v in w.items()}
    if rng.random() < 0.5:  # sometimes pick up a new preference
        k = rng.choice(FEATURES)
        out[k] = out.get(k, 0.0) + rng.gauss(0, 0.5)
    return {k: round(v, 3) for k, v in out.items() if abs(v) > 0.02}


def evolve(seed: Optional[int] = None) -> dict:
    """One generation: score everyone, retire the weakest, the strongest evolve."""
    ensure_founders()
    rng = random.Random(seed)
    beliefs = _graded_beliefs(pit=True)
    alive = db.query("SELECT * FROM strategists WHERE status = 'alive'")
    for s in alive:
        r = score(db.loads(s["weights"], {}), beliefs)
        s.update(fitness=r["fitness"], beat_rate=r["beat_rate"], n_scored=r["n"])
        db.execute("UPDATE strategists SET fitness = ?, beat_rate = ?, n_scored = ? WHERE id = ?",
                   (r["fitness"], r["beat_rate"], r["n"], s["id"]))
    db.execute("DELETE FROM kv_cache WHERE k = ?", (WINDOW_KEY,))
    db.execute("INSERT INTO kv_cache (k, v, created_at) VALUES (?,?,?)", (WINDOW_KEY, db.dumps(window_baselines(beliefs)), _now()))
    if len(beliefs) < MIN_BELIEFS:
        _snap["v"] = None
        return {"evolved": False, "reason": f"needs {MIN_BELIEFS} graded beliefs, has {len(beliefs)}", "alive": len(alive)}
    alive.sort(key=lambda s: s["fitness"], reverse=True)
    gen = int(db.query_one("SELECT MAX(gen) AS g FROM strategists")["g"] or 1) + 1
    retired = []
    if len(alive) >= POP_MAX - 1:
        for s in alive[-CULL:]:
            db.execute("UPDATE strategists SET status = 'retired', retired_at = ? WHERE id = ?", (_now(), s["id"]))
            _event("retired", s["id"], f"{s['name']} retired after trailing the others")
            retired.append(s["id"])
        alive = alive[:-CULL]
    born = []
    parents = alive[:CULL] if alive else []
    while parents and len(alive) + len(born) < POP_MAX:
        p = parents[len(born) % len(parents)]
        child_w = _mutate(db.loads(p["weights"], {}), rng)
        r = score(child_w, beliefs)
        sid = _add(f"{p['style']} · Gen {gen}", p["style"], gen, p["id"], child_w)
        db.execute("UPDATE strategists SET fitness = ?, beat_rate = ?, n_scored = ? WHERE id = ?",
                   (r["fitness"], r["beat_rate"], r["n"], sid))
        _event("born", sid, f"{_name(sid)} evolved from {p['name']}")
        born.append(sid)
    champ = pick_champion()
    _snap["v"] = None
    return {"evolved": True, "generation": gen, "born": len(born), "retired": len(retired), "beliefs": len(beliefs),
            "champion": champ.get("name") if champ else None}


def live_record(s: dict) -> dict:
    """A strategist's record on calls created after it was born (never used to select it), next to the app's own
    top pick on the very same calls."""
    beliefs = _graded_beliefs(since=s["born_at"], limit=2000)
    return {"me": score(db.loads(s["weights"], {}), beliefs), "app": _baseline(beliefs)}


def pick_champion() -> Optional[dict]:
    """The alive strategist whose live record clearly beats the app's own top pick, if any. Stored in kv_cache."""
    best = None
    records = {}
    for s in db.query("SELECT * FROM strategists WHERE status = 'alive'"):
        lr = live_record(s)
        records[s["id"]] = {"me": {k: round(v, 4) if isinstance(v, float) else v for k, v in lr["me"].items()},
                            "app": {k: round(v, 4) if isinstance(v, float) else v for k, v in lr["app"].items()}}
        me, app = lr["me"], lr["app"]
        if me["n"] >= LIVE_MIN and me["fitness"] >= app["fitness"] + LIVE_MARGIN and me["beat_rate"] >= app["beat_rate"]:
            if not best or me["fitness"] > best["live"]["fitness"]:
                best = {"id": s["id"], "name": s["name"], "weights": db.loads(s["weights"], {}), "live": me, "app": app}
    db.execute("DELETE FROM kv_cache WHERE k = ?", (LIVE_KEY,))
    db.execute("INSERT INTO kv_cache (k, v, created_at) VALUES (?,?,?)", (LIVE_KEY, db.dumps(records), _now()))
    db.execute("DELETE FROM kv_cache WHERE k = ?", (CHAMPION_KEY,))
    if best:
        db.execute("INSERT INTO kv_cache (k, v, created_at) VALUES (?,?,?)", (CHAMPION_KEY, db.dumps(best), _now()))
        _event("champion", best["id"], f"{best['name']} earned a say in ranking real picks")
    return best


def champion() -> Optional[dict]:
    row = db.query_one("SELECT v FROM kv_cache WHERE k = ?", (CHAMPION_KEY,))
    return db.loads(row["v"], None) if row else None


_snap = {"at": 0.0, "v": None}
SNAP_TTL = 600  # live records only change when calls get graded; no need to recompute every page view


def snapshot() -> dict:
    """Public view (cached 10 minutes): scoreboard, family tree, live records, recent births and retirements."""
    import time
    if _snap["v"] is not None and time.time() - _snap["at"] < SNAP_TTL:
        return _snap["v"]
    v = _snapshot()
    _snap.update(at=time.time(), v=v)
    return v


def _snapshot() -> dict:
    rows = db.query("SELECT id, name, style, gen, parent_id, status, fitness, beat_rate, n_scored, born_at FROM strategists ORDER BY gen, born_at")
    if not rows:
        return {"generation": 0, "alive": [], "tree": [], "events": [], "retired": 0}
    seen: dict[str, int] = {}
    for r in rows:  # older rows may share a name; show siblings as "Gen 2", "Gen 2b"
        k = seen.get(r["name"], 0)
        seen[r["name"]] = k + 1
        if k:
            r["name"] = f"{r['name']}{chr(ord('a') + k)}"
    names = {r["id"]: r["name"] for r in rows}
    fmt = lambda r: {"id": r["id"], "name": r["name"], "style": r["style"], "gen": r["gen"], "parent": r["parent_id"],  # noqa: E731
                     "parent_name": names.get(r["parent_id"]), "status": r["status"],
                     "fitness": round(float(r["fitness"] or 0), 4), "beat_rate": round(float(r["beat_rate"] or 0), 3),
                     "n": int(r["n_scored"] or 0), "born_at": r["born_at"]}
    tree = [fmt(r) for r in rows][-60:]
    alive = sorted([t for t in tree if t["status"] == "alive"], key=lambda t: t["fitness"], reverse=True)
    row = db.query_one("SELECT v FROM kv_cache WHERE k = ?", (LIVE_KEY,))
    recs = db.loads(row["v"], {}) if row else {}
    for a in alive:  # never computed on page views: that re-read every graded pick and overloaded the database
        lr = recs.get(a["id"]) or {"me": {"n": 0}, "app": {"n": 0}}
        a["live"], a["live_app"] = lr["me"], lr["app"]
    ch = champion()
    wrow = db.query_one("SELECT v FROM kv_cache WHERE k = ?", (WINDOW_KEY,))
    window = db.loads(wrow["v"], None) if wrow else None  # None until the next evolve (old installs)
    events = db.query("SELECT at, kind, detail FROM lineage_events ORDER BY at DESC LIMIT 8")
    for e in events:  # older rows used different wording
        e["detail"] = (e["detail"] or "").replace(" was born from ", " evolved from ")
    return {"generation": max(r["gen"] for r in rows), "alive": alive, "tree": tree, "events": events,
            "retired": sum(1 for r in rows if r["status"] == "retired"), "checkpoint_days": CHECKPOINT,
            "champion": {"id": ch["id"], "name": ch["name"]} if ch else None, "live_min": LIVE_MIN,
            "window": window}


def bootstrap_background() -> None:
    """On a fresh install, score the founders and raise the first generation so the page isn't empty until the
    next trading day's grading run. Runs once (only when there are no strategists yet)."""
    import threading
    import time

    def run():
        time.sleep(90)
        try:
            if not db.query_one("SELECT COUNT(*) AS n FROM strategists")["n"]:
                evolve()
        except Exception:
            pass

    threading.Thread(target=run, name="lineages-bootstrap", daemon=True).start()
