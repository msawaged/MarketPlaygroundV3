"""Survival of the smartest: the scoreboard's yardstick includes today's #1 (ranker v2 when it orders the #1 alone,
e.g. the research rule "avoid right-skewed stocks") on the very calls the strategists are scored on, picked within each
call's lead group from the pick's stored inputs, exactly as the engine orders a new call. Information only."""
from __future__ import annotations

import pytest

from backend.v4 import db, lineages, research

RULE = {"active": True, "kind": "rule", "model": "rule:avoid right-skewed stocks (-z_rskew)", "mix": False,
        "keys": ["z_rskew"], "mu": [0.0], "sd": [1.0], "w": [-1.0]}


@pytest.fixture(autouse=True)
def _db(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("MP_SQLITE_PATH", str(tmp_path / "t.db"))
    db.reset_for_tests()
    yield


def _plant(n=10):
    # each call: the stored #1 (rank 0, right-skewed) did +1%; the least right-skewed long did +3%; another long -2%;
    # a short on a competitor (+9%, least skewed of all) can never be the #1 of a bullish call
    for i in range(n):
        bid = f"b-today{i}"
        db.execute("INSERT INTO beliefs (id, user_id, text, norm_text, created_at, as_of_date, source, direction) VALUES (?,?,?,?,?,?,?,?)",
                   (bid, "seed", "x", "x", f"2095-03-{1 + i:02d}T00:00:00", "2026-01-01", "seed_backfill", "bullish"))
        for j, (d, ex, rank, rskew) in enumerate((("bullish", 0.01, 0, 0.9), ("bullish", 0.03, 1, -0.5),
                                                  ("bullish", -0.02, 2, 0.2), ("bearish", 0.09, 3, -2.0))):
            pid = f"p-today{i}-{j}"
            db.execute("INSERT INTO picks (id, belief_id, ticker, direction, entry_date, entry_price, features, final_rank) VALUES (?,?,?,?,?,?,?,?)",
                       (pid, bid, f"R{j}", d, "2026-01-01", 10.0, db.dumps({"num": {"rskew": rskew}}), rank))
            db.execute("INSERT INTO outcomes (pick_id, checkpoint_days, eval_date, price, ret, spy_ret, dir_excess, graded_at) VALUES (?,?,?,?,?,?,?,?)",
                       (pid, lineages.CHECKPOINT, "2026-04-01", 10.0, 0.0, 0.0, ex, "2026-04-01"))


def test_window_shows_todays_number_one_when_a_rule_picks_it(monkeypatch):
    _plant()
    monkeypatch.setattr(research, "ranker", lambda: dict(RULE))
    w = lineages.window_baselines(lineages._graded_beliefs(since="2095-01-01", pit=True))
    t = w["today"]
    # the rule's #1 is the least right-skewed LONG (+3%), never the short (+9%, opposite direction)
    assert t["n"] == 10 and abs(t["fitness"] - 0.03) < 1e-9 and t["beat_rate"] == 1.0
    assert t["model"] == RULE["model"]
    assert abs(w["app"]["fitness"] - 0.01) < 1e-9  # the stored #1 is unchanged beside it


def test_no_todays_number_one_when_ranker_is_off_or_mixed(monkeypatch):
    _plant()
    beliefs = lineages._graded_beliefs(since="2095-01-01", pit=True)
    monkeypatch.setattr(research, "ranker", lambda: None)
    assert "today" not in lineages.window_baselines(beliefs)
    monkeypatch.setattr(research, "ranker", lambda: {**RULE, "mix": True})
    assert "today" not in lineages.window_baselines(beliefs)
    monkeypatch.setattr(research, "ranker", lambda: {**RULE, "active": False})
    assert "today" not in lineages.window_baselines(beliefs)
    # without the stored inputs (the plain window, not the scoreboard's) there's nothing to score
    monkeypatch.setattr(research, "ranker", lambda: dict(RULE))
    assert "today" not in lineages.window_baselines(lineages._graded_beliefs(since="2095-01-01"))


def test_strategist_scores_ignore_the_stored_inputs(monkeypatch):
    _plant()
    plain = lineages._graded_beliefs(since="2095-01-01")
    pit = lineages._graded_beliefs(since="2095-01-01", pit=True)
    w = {"mom20": 1.0, "vol20": -0.5}
    assert lineages.score(w, plain) == lineages.score(w, pit)
