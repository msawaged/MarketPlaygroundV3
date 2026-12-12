"""'Early reads flip' (baserate._flips): how often a call behind / ahead of the S&P at an early check ends the other
way at a later one. Planted grades: early and final independent -> about half flip; perfectly persistent -> none;
small cells hidden; both directions counted."""
from __future__ import annotations

import random

from backend.v4 import baserate, db
from backend.v4.tests.test_v4 import env  # noqa: F401  (autouse fixture: throwaway SQLite, fake market)


def _call(i: int, direction: str, grades: dict) -> None:
    bid = f"b-flip-{direction}-{i}"
    db.execute("""INSERT INTO beliefs (id, user_id, text, norm_text, source, direction, as_of_date, horizon_days, created_at)
                  VALUES (?, 'u', 't', 't', 'user', ?, '2026-01-02', 90, '2026-01-02')""", (bid, direction))
    pid = f"p-{bid}"
    db.execute("""INSERT INTO picks (id, belief_id, ticker, direction, entry_date, entry_price)
                  VALUES (?, ?, 'WINR', ?, '2026-01-02', 1)""", (pid, bid, direction))
    for cp, (r, br) in grades.items():
        db.execute("""INSERT INTO outcomes (pick_id, checkpoint_days, eval_date, price, ret, spy_ret, dir_excess, graded_at,
                                            belief_right, bench_ret)
                      VALUES (?, ?, '2026-04-01', 1, 0, 0.0, 0, '2026-04-01', ?, ?)""", (pid, cp, r, br))


def test_early_reads_flip_independent_vs_persistent(monkeypatch):
    rnd = random.Random(7)
    # bullish: 7-day and 90-day results independent coin flips
    for i in range(800):
        e, f = rnd.random() < 0.5, rnd.random() < 0.5
        _call(i, "bullish", {7: (int(e), 0.01 if e else -0.01), 90: (int(f), 0.02 if f else -0.02)})
    # bearish: the 90-day result always matches the 7-day one (bench_ret sign flipped for bearish: S&P - bench)
    for i in range(300):
        e = i % 3 != 0
        _call(i, "bearish", {7: (int(e), -0.01 if e else 0.01), 30: (int(e), -0.03 if e else 0.03),
                             90: (int(e), -0.02 if e else 0.02)})
    out = baserate.compute()
    c = out["flips"]["bullish"]["7>90"]
    assert c["n"] == 800 and c["behind"] + c["ahead"] == 800
    assert 0.42 < c["behind_ahead"] / c["behind"] < 0.58 and 0.42 < c["ahead_behind"] / c["ahead"] < 0.58
    assert abs(c["corr"]) < 0.12 and c["corr_n"] == 800
    assert "30>90" not in out["flips"]["bullish"]           # no 30-day grades planted for bullish
    for k in ("7>30", "7>90", "30>90"):
        b = out["flips"]["bearish"][k]
        assert b["n"] == 300 and b["behind"] == 100 and b["ahead"] == 200
        assert b["behind_ahead"] == 0 and b["ahead_behind"] == 0 and b["corr"] > 0.99
    # public: a cell is shown only when both sides have MIN_N calls (bearish behind = 100 = MIN_N, shown)
    pub = baserate.public()["flips"]
    assert "7>90" in pub["bullish"] and "7>90" in pub["bearish"]
    monkeypatch.setattr(baserate, "MIN_N", 101)
    assert "bearish" not in baserate.public()["flips"] and "7>90" in baserate.public()["flips"]["bullish"]


def test_early_reads_flip_counts_each_call_once_and_skips_ungraded():
    # two picks on one call, same grades: still one call; a call with only an early grade isn't counted
    _call(0, "volatile", {7: (0, -0.01), 90: (1, 0.05)})
    db.execute("""INSERT INTO picks (id, belief_id, ticker, direction, entry_date, entry_price)
                  VALUES ('p2', 'b-flip-volatile-0', 'FLAT', 'volatile', '2026-01-02', 1)""")
    for cp, r in ((7, 0), (90, 1)):
        db.execute("""INSERT INTO outcomes (pick_id, checkpoint_days, eval_date, price, ret, spy_ret, dir_excess, graded_at,
                                            belief_right, bench_ret) VALUES ('p2', ?, '2026-04-01', 1, 0, 0, 0, '2026-04-01', ?, NULL)""", (cp, r))
    _call(1, "volatile", {7: (1, 0.01)})
    c = baserate.compute()["flips"]["volatile"]["7>90"]
    assert c == {"n": 1, "behind": 1, "behind_ahead": 1, "ahead": 0, "ahead_behind": 0, "corr": None, "corr_n": 1}
