"""Longs and shorts separately (docs/feature_ideas.md 2027-01-01; research.by_direction, results[*]["by_dir"],
luck.by_dir): every method's #1s are also scored on bullish and bearish calls apart. Reporting only: the gate, the
luck bar and the pooled numbers don't move."""
import datetime as dt
import random

import pytest

from backend.v4 import db, research


@pytest.fixture(autouse=True)
def _db(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("MP_SQLITE_PATH", str(tmp_path / "t.db"))
    db.reset_for_tests()
    yield


def _picks(n, lift, rng, d0=dt.date(2024, 1, 1)):
    # (ex of #1, belief mean ex, risk-matched, risk-matched mean, date): the #1 leads the belief's mean by `lift`
    out = []
    for k in range(n):
        e = lift + rng.gauss(0, 0.02)
        out.append((e, 0.0, e, 0.0, (d0 + dt.timedelta(days=k)).isoformat()))
    return out


def test_by_direction_finds_an_edge_that_lives_only_on_longs():
    rng = random.Random(3)
    bull, bear = _picks(300, 0.01, rng), _picks(300, 0.0, rng)
    bd = research.by_direction(bull + bear, [False] * 300 + [True] * 300)
    assert bd["bull"]["n"] == 300 and bd["bear"]["n"] == 300
    assert bd["bull"]["lift_t"] > 3 and abs(bd["bear"]["lift"]) < 0.004
    assert bd["dir_gap"] > 0.006 and bd["dir_gap_t_nw"] > 1
    assert bd["bull"]["thin"] and bd["bull"]["lift_t_nw"] <= bd["bull"]["lift_t"]  # overlap never makes t bigger


def test_by_direction_symmetric_edge_shows_no_gap_and_thin_sides_get_n_only():
    rng = random.Random(5)
    bd = research.by_direction(_picks(400, 0.01, rng) + _picks(400, 0.01, rng), [False] * 400 + [True] * 400)
    assert abs(bd["dir_gap"]) < 0.005 and abs(bd["dir_gap_t_nw"]) < 2.5
    small = research.by_direction(_picks(100, 0.01, rng) + _picks(10, 0.0, rng), [False] * 100 + [True] * 10)
    assert small["bear"] == {"n": 10} and "dir_gap" not in small
    assert research.by_direction(_picks(5, 0.0, rng), [True] * 4) is None  # lists out of line: no split


def test_run_splits_each_rule_by_direction_without_moving_pooled_numbers():
    rng = random.Random(11)
    d0 = dt.date(2024, 1, 1)
    for k in range(400):
        bid = f"b-dir-{k}"
        asof = (d0 + dt.timedelta(days=k * 2)).isoformat()
        bear = k % 2 == 1
        db.execute("INSERT INTO beliefs (id, user_id, text, norm_text, created_at, as_of_date, source) VALUES (?,?,?,?,?,?,?)",
                   (bid, "seed", "x", "x", asof + "T00:00:00", asof, "seed_backfill"))
        for j in range(4):
            beta = rng.uniform(0.3, 2.5)
            # planted: low-beta longs do better; on bearish calls beta tells nothing
            ex = 0.0 if bear else (1.0 - beta) * 0.05
            pid = f"p-dir-{k}-{j}"
            db.execute("INSERT INTO picks (id, belief_id, ticker, direction, entry_date, entry_price, features, final_rank) VALUES (?,?,?,?,?,?,?,?)",
                       (pid, bid, f"T{j}", "bearish" if bear else "bullish", asof, 10.0, db.dumps({"num": {"beta": beta}}), j + 1))
            db.execute("INSERT INTO outcomes (pick_id, checkpoint_days, eval_date, price, ret, spy_ret, dir_excess, graded_at) VALUES (?,?,?,?,?,?,?,?)",
                       (pid, 90, asof, 10.0, 0.0, 0.0, ex + rng.gauss(0, 0.01), asof))
    out = research.run(data=research.load(), live_rule="betting against beta (-z_beta)")
    bab = out["results"]["betting against beta (-z_beta)"]
    bd = bab["by_dir"]
    assert bd["bull"]["n"] + bd["bear"]["n"] == bab["n"]
    assert bd["bull"]["lift"] > 0.02 and bd["bull"]["lift_t"] > 3
    assert abs(bd["bear"]["lift"]) < 0.005
    assert bd["dir_gap"] > 0.02 and bd["dir_gap_t_nw"] > 2
    # the pooled lift is the calls-weighted mix of the two sides
    mix = (bd["bull"]["lift"] * bd["bull"]["n"] + bd["bear"]["lift"] * bd["bear"]["n"]) / bab["n"]
    assert abs(mix - bab["lift"]) < 1e-3
    s = out["luck"]["by_dir"]
    assert s["live"]["name"] == "betting against beta (-z_beta)" and s["top"]
    gaps = [abs(r["dir_gap_t_nw"]) for r in s["top"]]
    assert gaps == sorted(gaps, reverse=True)
    assert s["min_calls"] == research.BY_DIR_TRUST
