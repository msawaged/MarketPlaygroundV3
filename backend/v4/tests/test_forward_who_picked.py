"""The live forward test grades the #1 each call showed when it was made. It says how many of those were ordered by
ranker v2 (the engine stores "rv2" on the picks only then) and the newest call graded, so the Brain page doesn't
imply that today's #1 made calls it never picked."""
from __future__ import annotations

import pytest

from backend.v4 import brain, db


@pytest.fixture(autouse=True)
def _db(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("MP_SQLITE_PATH", str(tmp_path / "t.db"))
    db.reset_for_tests()
    yield


def _add(bid, day, top_feats, src="seed_news", days=(7,)):
    db.execute("INSERT INTO beliefs (id, user_id, text, norm_text, created_at, as_of_date, source) VALUES (?,?,?,?,?,?,?)",
               (bid, "u", "x", "x", f"{day}T15:00:00", day, src))
    for j, ex in enumerate((0.03, 0.0)):
        feats = db.dumps(top_feats if j == 0 else {"num": {}})
        db.execute("INSERT INTO picks (id, belief_id, ticker, direction, entry_date, entry_price, features, final_rank) VALUES (?,?,?,?,?,?,?,?)",
                   (f"{bid}-{j}", bid, f"T{j}", "bullish", day, 10.0, feats, j))
        for d in days:
            db.execute("INSERT INTO outcomes (pick_id, checkpoint_days, eval_date, price, ret, spy_ret, dir_excess, graded_at) VALUES (?,?,?,?,?,?,?,?)",
                       (f"{bid}-{j}", d, day, 10.0, 0.0, 0.0, ex, day))


def test_forward_counts_calls_whose_number_one_a_ranker_ordered():
    _add("w-old", "2026-11-03", {"num": {}}, days=(7, 30))
    _add("w-conf", "2026-11-09", {"num": {}, "rv2_conf": "high"})            # a confidence label alone is not a ranker
    _add("w-rv2", "2026-11-12", {"num": {}, "rv2": 0.41, "rv2_conf": "low"})
    _add("w-rv2b", "2026-11-20", {"num": {}, "rv2": -0.02})
    _add("w-back", "2026-11-21", {"num": {}, "rv2": 0.9}, src="seed_backfill")  # practice: never in the forward test
    out = brain._forward()["by_days"]
    assert out["7"]["beliefs"] == 4 and out["7"]["ranked"] == 2
    assert out["7"]["last"] == "2026-11-20"
    assert out["30"]["beliefs"] == 1 and out["30"]["ranked"] == 0 and out["30"]["last"] == "2026-11-03"


def test_forward_ranked_ignores_a_ranker_score_on_a_lower_idea():
    # Only the #1's stored "rv2" counts (the engine stores it on every idea of a ranked call, the #1 included).
    db.execute("INSERT INTO beliefs (id, user_id, text, norm_text, created_at, as_of_date, source) VALUES (?,?,?,?,?,?,?)",
               ("w-x", "u", "x", "x", "2026-11-05T15:00:00", "2026-11-05", "user"))
    for j, feats in enumerate(({"num": {}}, {"num": {}, "rv2": 0.3})):
        db.execute("INSERT INTO picks (id, belief_id, ticker, direction, entry_date, entry_price, features, final_rank) VALUES (?,?,?,?,?,?,?,?)",
                   (f"w-x-{j}", "w-x", f"T{j}", "bullish", "2026-11-05", 10.0, db.dumps(feats), j))
        db.execute("INSERT INTO outcomes (pick_id, checkpoint_days, eval_date, price, ret, spy_ret, dir_excess, graded_at) VALUES (?,?,?,?,?,?,?,?)",
                   (f"w-x-{j}", 7, "2026-11-12", 10.0, 0.0, 0.0, 0.01 * j, "2026-11-12"))
    assert brain._forward()["by_days"]["7"]["ranked"] == 0


def test_top_flags_reads_new_calls_incrementally_and_matches_a_full_read(monkeypatch):
    # The warm-up reads each live call's #1 labels once, then only calls made since (brain._top_flags).
    _add("i-1", "2026-11-03", {"num": {}, "rv2": 0.2, "rv2_conf": "high"})
    _add("i-2", "2026-11-04", {"num": {}, "rv2_conf": ""})                     # an empty label doesn't count
    conf, first, ranked = brain._top_flags()
    assert conf == {"i-1": "high"} and first == "2026-11-03" and ranked == {"i-1"}
    seen = []
    real = db.query
    monkeypatch.setattr(db, "query", lambda sql, params=(): seen.append(params) or real(sql, params))
    _add("i-3", "2026-11-05", {"num": {}, "rv2": -0.1, "rv2_conf": "low"})
    _add("i-4", "2026-11-05", {"num": {}, "rv2": 0.5}, src="seed_backfill")   # practice: never counted
    conf, first, ranked = brain._top_flags()
    assert seen and seen[-1] == ("2026-11-04T09:00:00",)                       # only since the newest seen, less 6 h
    assert conf == {"i-1": "high", "i-3": "low"} and first == "2026-11-03" and ranked == {"i-1", "i-3"}
    monkeypatch.setattr(brain, "TOP_FULL_EVERY", 0)                             # a full re-read agrees
    assert brain._top_flags() == (conf, first, ranked)


def test_top_flags_start_over_on_another_database(tmp_path, monkeypatch):
    _add("j-1", "2026-11-03", {"num": {}, "rv2": 0.2, "rv2_conf": "mid"})
    assert brain._top_flags()[2] == {"j-1"}
    monkeypatch.setenv("MP_SQLITE_PATH", str(tmp_path / "other.db"))
    db.reset_for_tests()
    assert brain._top_flags() == ({}, None, set())
