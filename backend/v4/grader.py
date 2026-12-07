"""
Grades picks against what the market actually did, then (optionally)
retrains the neural network.

Checkpoints: 7, 30, 90, 180 and 365 days after entry (only those that have
passed). For each: ticker return, SPY return, and directional excess
(direction sign × (ticker − SPY)), plus the return of the chosen trade
structure.

Two separate questions are graded (score_selection):
  1. Was the user's call right?  belief_right: did the belief's theme beat the market in the
     direction they called? That part is on the user.
  2. Did we express it well?     sel_edge: did each pick beat the SIMPLE way to trade the same
     idea: the sector fund among the ideas if there is one, otherwise the average of all the
     ideas in the same direction. That part is on us, and it's what the network learns from.

Run as a daily cron:  PYTHONPATH=./ python -m backend.v4.grader --train
"""
from __future__ import annotations

import argparse
import bisect
import json
from datetime import date, datetime, timedelta, timezone

from . import db, learning, market, nn, strategy

CHECKPOINTS = (7, 30, 90, 180, 365)


def _due_picks(limit: int) -> list[dict]:
    last_cp = (market.today() - timedelta(days=min(CHECKPOINTS) + 1)).isoformat()
    return db.query(
        """SELECT p.id, p.ticker, p.direction, p.entry_date, p.entry_price, p.legs, p.spy_entry,
                  (SELECT COUNT(*) FROM outcomes o WHERE o.pick_id = p.id) AS n_done
           FROM picks p
           WHERE p.entry_date <= ?
           ORDER BY p.entry_date
           LIMIT ?""",
        (last_cp, limit),
    )


def grade(limit: int = 50000) -> dict:
    done, skipped, errors, suspect = 0, 0, 0, 0
    today = market.today()
    rows_out = []
    for p in _due_picks(limit):
        entry = date.fromisoformat(p["entry_date"])
        due = [cp for cp in CHECKPOINTS if entry + timedelta(days=cp) < today]
        if p["n_done"] >= len(due):
            continue
        have = {r["checkpoint_days"] for r in db.query("SELECT checkpoint_days FROM outcomes WHERE pick_id = ?", (p["id"],))}
        try:
            spy_entry = float(p["spy_entry"]) if p.get("spy_entry") else market.price_on("SPY", entry)[1]
            dates, closes = market.daily_closes(p["ticker"])
            i0 = max(0, bisect.bisect_right(dates, p["entry_date"]) - 1)
            vol = market.realized_vol(closes, i0, 60) if closes else 0.35
        except market.MarketDataError:
            errors += 1
            continue
        # the history is split-adjusted, a real-time entry_price is not: put both on one scale (see market.split_factor)
        f = market.split_factor(dates, closes, p["entry_date"], p["entry_price"])
        if f is None:
            suspect += 1  # entry and history disagree with no split to explain it: a fake move, so don't grade it
            continue
        sign = 1.0 if p["direction"] == "bullish" else -1.0
        trade = db.loads(p["legs"], {})
        for cp in due:
            if cp in have:
                continue
            target = entry + timedelta(days=cp)
            tk = market.close_on_or_after(p["ticker"], target)
            sp = market.close_on_or_after("SPY", target)
            if not tk or not sp or tk[0] >= today.isoformat():
                skipped += 1
                continue
            ret = tk[1] / (p["entry_price"] * f) - 1.0
            spy_ret = sp[1] / spy_entry - 1.0
            try:  # exit put back on the entry's (pre-split) scale, where the trade's strikes live
                sret = strategy.structure_return(trade, p["entry_price"], tk[1] / f, entry, date.fromisoformat(tk[0]), vol)
            except Exception:
                sret = None
            # volatile picks were a bet on a BIG move either way: did it move more than the market?
            dx = (abs(ret) - abs(spy_ret)) if p["direction"] == "volatile" else sign * (ret - spy_ret)
            rows_out.append((p["id"], cp, tk[0], tk[1], ret, spy_ret, dx, sret,
                             datetime.now(timezone.utc).isoformat()))
            done += 1
        if len(rows_out) >= 500:
            _flush(rows_out)
    _flush(rows_out)
    try:
        fixed = repair_splits()
    except Exception as e:  # never let the repair block grading
        print(f"[grade] repair_splits failed: {type(e).__name__}: {e}", flush=True)
        fixed = {"repaired": 0, "suspect": 0}
    sel = score_selection()
    if done or sel or fixed["repaired"]:
        learning.invalidate()
    try:  # "the outside view": how often calls like this came true (one small kv row; info only)
        from . import baserate
        baserate.compute()
    except Exception as e:
        print(f"[grade] baserate failed: {type(e).__name__}: {e}", flush=True)
    return {"graded": done, "skipped": skipped, "errors": errors, "suspect": suspect, "selection_scored": sel,
            "split_repaired": fixed["repaired"], "split_suspect": fixed["suspect"]}


REPAIR_MIN_MOVE = 0.25  # a split moves a grade by 33%+ (2-for-1 = -50%, 1-for-2 = +100%); smaller moves are left alone
REPAIR_KEY = "grader:split_repair_v1"


def repair_splits(limit: int = 5000, force: bool = False) -> dict:
    """One-time re-grade of outcomes graded before split_factor existed whose entry_price is on a pre-split scale.
    Looks only at rows that moved 25%+ and were graded after the day their call was made (a practice call graded at
    once used one consistent history; ~500 rows on ~200 tickers in Nov 2026), and only a snap to a split ratio changes
    a row. The selection scores of that belief's checkpoint are cleared so score_selection redoes them. Idempotent;
    marked done in kv_cache once it ran without a data error, so the daily job doesn't refetch. Bad-data rows (no
    split fits) are counted, not changed."""
    if not force and db.query_one("SELECT v FROM kv_cache WHERE k = ?", (REPAIR_KEY,)):
        return {"repaired": 0, "suspect": 0, "done_before": True}
    rows = db.query(
        """SELECT o.pick_id, o.checkpoint_days, o.eval_date, o.price, o.ret, o.spy_ret,
                  p.belief_id, p.ticker, p.direction, p.entry_date, p.entry_price, p.legs
           FROM outcomes o JOIN picks p ON p.id = o.pick_id JOIN beliefs b ON b.id = p.belief_id
           WHERE (o.ret > ? OR o.ret < ?) AND substr(o.graded_at, 1, 10) > substr(b.created_at, 1, 10)
           LIMIT ?""", (REPAIR_MIN_MOVE, -REPAIR_MIN_MOVE, limit))
    fixes, clear, suspect, data_errors = [], set(), 0, 0
    for r in rows:
        try:
            dates, closes = market.daily_closes(r["ticker"])
        except market.MarketDataError:
            data_errors += 1
            continue
        f = market.split_factor(dates, closes, r["entry_date"], r["entry_price"])
        if f is None:
            suspect += 1
            continue
        if f == 1.0:
            continue
        e, px, spy_ret = float(r["entry_price"]), float(r["price"]), float(r["spy_ret"])
        ret = px / (e * f) - 1.0
        if abs(ret - float(r["ret"])) < 1e-6:
            continue
        dx = (abs(ret) - abs(spy_ret)) if r["direction"] == "volatile" else \
            (1.0 if r["direction"] == "bullish" else -1.0) * (ret - spy_ret)
        entry = date.fromisoformat(str(r["entry_date"])[:10])
        i0 = max(0, bisect.bisect_right(dates, str(r["entry_date"])[:10]) - 1)
        try:
            sret = strategy.structure_return(db.loads(r["legs"], {}), e, px / f, entry,
                                             date.fromisoformat(str(r["eval_date"])[:10]),
                                             market.realized_vol(closes, i0, 60) if closes else 0.35)
        except Exception:
            sret = None
        fixes.append((ret, dx, sret, r["pick_id"], r["checkpoint_days"]))
        clear.add((r["belief_id"], r["checkpoint_days"]))
    if fixes:
        db.executemany("UPDATE outcomes SET ret = ?, dir_excess = ?, structure_ret = ? "
                       "WHERE pick_id = ? AND checkpoint_days = ?", fixes)
        db.executemany("UPDATE outcomes SET bench_ret = NULL, sel_edge = NULL, belief_right = NULL "
                       "WHERE checkpoint_days = ? AND pick_id IN (SELECT id FROM picks WHERE belief_id = ?)",
                       [(cp, bid) for bid, cp in clear])
        print(f"[grade] repaired {len(fixes)} split-scaled grades on {len(clear)} belief checkpoints", flush=True)
    out = {"repaired": len(fixes), "suspect": suspect, "looked_at": len(rows), "data_errors": data_errors}
    if not data_errors:
        now = datetime.now(timezone.utc).isoformat()
        db.execute("DELETE FROM kv_cache WHERE k = ?", (REPAIR_KEY,))
        db.execute("INSERT INTO kv_cache (k, v, created_at) VALUES (?,?,?)", (REPAIR_KEY, json.dumps(out), now))
    return out


def _is_etf(row: dict) -> bool:
    if row.get("is_etf") is not None:
        return bool(row["is_etf"])
    f = db.loads(row.get("features"), {}) or {}
    return bool((f.get("num") or {}).get("is_etf"))


def _group_scores(rows: list[dict], core: str) -> list[tuple]:
    """rows: one belief's picks at one checkpoint. Returns update tuples
    (bench_ret, sel_edge, belief_right, bench_kind, pick_id, checkpoint_days)."""
    by_dir: dict[str, list[dict]] = {}
    for r in rows:
        by_dir.setdefault(r["direction"] or "bullish", []).append(r)
    bench: dict[str, tuple[float, str, set]] = {}
    for d, g in by_dir.items():
        funds = [r for r in g if r["etf"]]
        if funds:
            bench[d] = (sum(r["ret"] for r in funds) / len(funds), "fund", {r["pick_id"] for r in funds})
        else:
            bench[d] = (sum(r["ret"] for r in g) / len(g), "basket" if len(g) > 1 else "self", set())
    spy = rows[0]["spy_ret"]
    right = None
    if core in bench:
        b = bench[core][0]
        if core == "bullish":
            right = 1 if b > spy else 0
        elif core == "bearish":
            right = 1 if b < spy else 0
        elif core == "volatile":
            right = 1 if abs(b) > abs(spy) else 0
    out = []
    for r in rows:
        d = r["direction"] or "bullish"
        b, kind, fund_ids = bench[d]
        edge = None
        if kind != "self" and r["pick_id"] not in fund_ids:
            if d == "volatile":
                edge = abs(r["ret"]) - abs(b)
            else:
                edge = (1.0 if d == "bullish" else -1.0) * (r["ret"] - b)
        out.append((b, edge, right, kind, r["pick_id"], r["checkpoint_days"]))
    return out


def score_selection(max_beliefs: int = 5000) -> int:
    """Fill bench_ret / sel_edge / belief_right for graded outcomes (also catches up old rows).
    Waits until every pick of a belief has that checkpoint graded, or 5 days have passed."""
    pending = db.query(
        """SELECT DISTINCT p.belief_id FROM outcomes o JOIN picks p ON p.id = o.pick_id
           WHERE o.bench_ret IS NULL LIMIT ?""", (max_beliefs,))
    if not pending:
        return 0
    stale = (market.today() - timedelta(days=5)).isoformat()
    updates: list[tuple] = []
    ids = [r["belief_id"] for r in pending]
    for k in range(0, len(ids), 200):
        chunk = ids[k:k + 200]
        ph = ",".join("?" for _ in chunk)
        rows = db.query(
            f"""SELECT o.pick_id, o.checkpoint_days, o.ret, o.spy_ret, o.eval_date, o.bench_ret,
                       p.belief_id, p.direction, p.is_etf, p.features, b.direction AS core
                FROM outcomes o JOIN picks p ON p.id = o.pick_id JOIN beliefs b ON b.id = p.belief_id
                WHERE p.belief_id IN ({ph})""", chunk)
        counts = {r["belief_id"]: int(r["n"]) for r in db.query(
            f"SELECT belief_id, COUNT(*) AS n FROM picks WHERE belief_id IN ({ph}) GROUP BY belief_id", chunk)}
        groups: dict[tuple, list[dict]] = {}
        for r in rows:
            r["etf"] = _is_etf(r)
            r["ret"] = float(r["ret"])
            r["spy_ret"] = float(r["spy_ret"])
            groups.setdefault((r["belief_id"], r["checkpoint_days"]), []).append(r)
        for (bid, _cp), g in groups.items():
            if all(r["bench_ret"] is not None for r in g):
                continue
            if len(g) < counts.get(bid, 0) and max(r["eval_date"] for r in g) >= stale:
                continue  # wait for the rest of this belief's picks
            updates += _group_scores(g, g[0]["core"] or "")
    if updates:
        db.executemany("""UPDATE outcomes SET bench_ret = ?, sel_edge = ?, belief_right = ?, bench_kind = ?
                          WHERE pick_id = ? AND checkpoint_days = ?""", updates)
    return len(updates)


def _flush(rows: list) -> None:
    if not rows:
        return
    sql = """INSERT INTO outcomes (pick_id, checkpoint_days, eval_date, price, ret, spy_ret, dir_excess, structure_ret, graded_at)
             VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT (pick_id, checkpoint_days) DO NOTHING"""
    db.executemany(sql, rows)
    rows.clear()


# The daily job runs each phase in its own fresh process, one after another. On the 512Mi cron, doing them all in
# one process stacked their peaks (Python keeps memory it has touched), and the run was OOM-killed after grading had
# already finished. Now the peak is the biggest single phase, a dying phase can't take the others down, and each
# phase prints its timing so a slow or failing step is visible in the Render logs.
PHASE_TIMEOUT = {"grade": 3600, "train": 5400, "lineages": 1800, "ranker": 3600, "realtime": 1200, "skew": 1200}


def _phase(name: str, force_train: bool = False) -> dict:
    """Run one phase in this process and return its JSON-able result."""
    if name == "grade":
        return grade()
    if name == "train":
        return nn.train(force=force_train)
    if name == "lineages":
        from . import lineages
        return lineages.evolve()
    if name == "ranker":
        from . import research
        rv = research.fit_production()
        return {"active": rv.get("active"), "oos": rv.get("oos")}
    if name == "realtime":  # every fixed research rule scored on real-time calls (reporting only)
        from . import research
        rt = research.realtime_store()
        return {k: {"n": v.get("n"), "dates": v.get("dates"), "status": v.get("status")} for k, v in rt["by_days"].items()}
    if name == "skew":  # same inputs live as in testing? a sample of real-time calls re-computed (reporting only)
        from . import research
        sk = research.skew_store()
        return {"calls": sk.get("calls"), "picks": sk.get("picks"), "all": sk.get("all"), "top1": sk.get("top1")}
    raise ValueError(f"unknown phase {name}")


def _run_phase(name: str, force_train: bool = False) -> tuple[bool, dict]:
    """Run a phase in a child process. Its stderr (tracebacks, warnings) goes straight to the job log; its last stdout
    line is the JSON result. Returns (ok, result)."""
    import os
    import subprocess
    import sys
    import time
    t0 = time.time()
    print(f"[grade-and-train] {name}: start", flush=True)
    cmd = [sys.executable, "-m", "backend.v4.grader", "--phase", name] + (["--force-train"] if force_train else [])
    try:
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=None, text=True,
                           timeout=PHASE_TIMEOUT.get(name, 3600), env=os.environ.copy())
    except subprocess.TimeoutExpired:
        print(f"[grade-and-train] {name}: TIMED OUT after {time.time() - t0:.0f}s", flush=True)
        return False, {"error": f"{name} timed out"}
    secs = time.time() - t0
    lines = (p.stdout or "").strip().splitlines()
    for ln in lines[:-1]:  # anything else the phase printed
        print(ln, flush=True)
    if p.returncode != 0:
        why = "killed (out of memory?)" if p.returncode in (-9, 137) else f"exited {p.returncode}"
        print(f"[grade-and-train] {name}: FAILED, {why} after {secs:.0f}s", flush=True)
        return False, {"error": f"{name} {why}"}
    try:
        out = json.loads(lines[-1]) if lines else {}
    except ValueError:
        out = {"raw": lines[-1][-300:]}
    print(f"[grade-and-train] {name}: ok in {secs:.0f}s", flush=True)
    return True, out


def main() -> None:
    ap = argparse.ArgumentParser(description="Grade picks and retrain the network")
    ap.add_argument("--train", action="store_true", help="retrain the neural network after grading")
    ap.add_argument("--force-train", action="store_true", help="train even below the minimum data size (testing)")
    ap.add_argument("--phase", choices=sorted(PHASE_TIMEOUT), help="run one phase in this process (used internally)")
    args = ap.parse_args()
    if args.phase:
        print(json.dumps(_phase(args.phase, args.force_train), default=str), flush=True)
        return
    from .seeder import record_health
    result: dict = {}
    ok, result["grade"] = _run_phase("grade")
    if not ok:
        record_health("grading", False, result["grade"].get("error", "grading failed"))
        print(json.dumps(result, indent=2, default=str))
        raise SystemExit(1)
    train_ok = True
    if args.train or args.force_train:
        train_ok, result["train"] = _run_phase("train", args.force_train)
    # grading is the core job: record it now, with how the retrain went, before the optional extras
    record_health("grading", True, "" if train_ok else result["train"].get("error", ""),
                  {"graded": result["grade"].get("graded", 0),
                   "trained": (result.get("train") or {}).get("status") or (result.get("train") or {}).get("error")})
    _, result["lineages"] = _run_phase("lineages")  # one strategist generation per trading day; never blocks grading
    _, result["ranker_v2"] = _run_phase("ranker")    # refit ranker v2 (re-tested walk-forward; off if it stops beating)
    _, result["realtime"] = _run_phase("realtime")   # research rules on real-time calls; reporting only, never blocks
    _, result["skew"] = _run_phase("skew")           # live inputs vs practice inputs; reporting only, never blocks
    print(json.dumps(result, indent=2, default=str), flush=True)
    if not train_ok:
        raise SystemExit(1)  # so Render flags a broken retrain instead of it failing silently


if __name__ == "__main__":
    main()
