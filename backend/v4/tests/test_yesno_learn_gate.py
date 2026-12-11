"""Close Call learning gate (yesno.learn / yesno.test_gain): the learned lean replaces the starting rules only if it
beats the market's odds on unseen questions with each closing day counted once, on at least MIN_VERDICT_DAYS days.
Questions closing the same day share one market move, so per-question t's overstate the evidence."""
import random
from datetime import date, timedelta

import pytest

from backend.v4 import db, yesno


@pytest.fixture(autouse=True)
def _db(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("MP_SQLITE_PATH", str(tmp_path / "t.db"))
    db.reset_for_tests()
    yield


def test_gain_counts_each_closing_day_once():
    # 6 closing days, 30 questions each; the model gains a lot on some days and loses on others (one market move
    # each day), a small average gain. Per question that looks very sure; per day it is noise.
    per_day = [0.06, -0.05, 0.05, -0.04, 0.05, -0.03]
    d, days = [], []
    for i, g in enumerate(per_day):
        for j in range(30):
            d.append(g + (0.001 if j % 2 else -0.001))
            days.append(f"2026-12-{10 + i:02d}")
    r = yesno.test_gain(d, days)
    assert r["days"] == 6 and r["mean"] > 0
    assert r["t_iid"] >= yesno.MIN_T                 # would have passed the old per-question gate
    assert r["t_days"] < yesno.MIN_T                 # not once each day counts once
    assert r["t"] == r["t_days"]                     # the gate reads the more cautious one


def test_gain_on_independent_days_matches_the_plain_count():
    rnd = random.Random(3)
    d = [0.01 + rnd.gauss(0, 0.05) for _ in range(200)]
    r = yesno.test_gain(d, [f"d{i}" for i in range(200)])   # one question per closing day
    assert r["days"] == 200
    assert r["t_days"] == pytest.approx(r["t_iid"], rel=0.05)
    assert r["t"] <= r["t_iid"]


def test_gain_one_day_has_no_clustered_t_and_losses_read_the_clustered_t():
    r = yesno.test_gain([0.01, 0.02, 0.03], ["a", "a", "a"])
    assert r["days"] == 1 and r["t_days"] is None and r["t"] is None
    r = yesno.test_gain([-0.02, -0.01, -0.03, -0.02], ["a", "a", "b", "b"])
    assert r["mean"] < 0 and r["t"] == r["t_days"]


def _rows(n, per_day, signal, seed=1):
    """n graded questions, per_day asked each day, each closing the next day (so all of a day's questions share a
    closing day). The 'trend' feature really moves the odds by `signal` in log-odds."""
    rnd = random.Random(seed)
    d0 = date(2025, 3, 3)
    for i in range(n):
        asked = d0 + timedelta(days=i // per_day)
        exp = asked + timedelta(days=1)
        trend = rnd.choice((-1.0, 1.0))
        mp = rnd.uniform(0.3, 0.7)
        p_true = yesno._sig(yesno._logit(mp) + signal * trend)
        f = {"m_logit": yesno._logit(mp), "trend": trend, "ideas": 0.0, "crowd": 0.0, "dist_sd": 0.0}
        db.execute("""INSERT INTO yesno_calls (id, user_id, ticker, level, expiration, side, market_p, brain_p, created_at,
                      above, graded_at, features) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                   (f"r{i}", "brain", "WINR", 100.0 + i, exp.isoformat(), "yes", mp, mp, asked.isoformat() + "T15:00:00",
                    1 if rnd.random() < p_true else 0, exp.isoformat(), db.dumps(f)))


def test_learn_waits_when_the_unseen_questions_close_on_too_few_days():
    # 420 questions, 60 a day: the newest 30% (126) close on only 3 days. A strong real signal still waits.
    _rows(420, 60, signal=1.5)
    r = yesno.learn()
    assert r["test_n"] == 126 and r["test_days"] == 3 < yesno.MIN_VERDICT_DAYS
    assert r["active"] is False and yesno.active_model() is None
    assert "only 3 days" in r["note"]
    assert r["t_iid"] >= yesno.MIN_T            # the old gate would have let it go live
    lr = yesno.scorecard()["learning"]
    assert lr["test_days"] == 3 and lr["min_days"] == yesno.MIN_VERDICT_DAYS and lr["min_graded"] == yesno.MIN_LEARN
    assert lr["min_t"] == yesno.MIN_T and "brier_model" in lr


def test_learn_goes_live_on_a_real_signal_over_enough_closing_days():
    _rows(600, 10, signal=1.5, seed=4)          # test window: 180 questions closing on 18 days
    r = yesno.learn()
    assert r["test_days"] >= yesno.MIN_VERDICT_DAYS
    assert r["active"] is True and r["t"] >= yesno.MIN_T and r["t"] <= r["t_iid"]
    assert r["brier_model"] < r["brier_market"]
    assert yesno.active_model() is not None
