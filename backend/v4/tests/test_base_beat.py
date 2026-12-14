"""The yardstick beside the #1's beat rate (research._pick 7th item, _metrics base_beat): how often the average idea
for the same beliefs beat the S&P. Reporting only: no gate reads it."""
from backend.v4 import research


def _belief(exs, date="2026-01-05"):
    return {"date": date, "cands": [{"ex": e, "exa": e} for e in exs]}


def test_pick_carries_share_of_ideas_that_beat():
    b = _belief([0.05, -0.02, 0.01, -0.04])
    p = research._pick(b, b["cands"][0])
    assert len(p) == 7
    assert p[6] == 0.5
    assert abs(p[1] - 0.0) < 1e-12  # the lift's belief mean is unchanged


def test_metrics_base_beat_counts_each_belief_once():
    b1 = _belief([0.05, -0.02, -0.01, -0.04])   # 1 of 4 ideas beat
    b2 = _belief([0.03, 0.02], "2026-01-06")    # 2 of 2
    m = research._metrics([research._pick(b1, b1["cands"][0]), research._pick(b2, b2["cands"][1])])
    assert m["beat"] == 1.0
    assert m["base_beat"] == round((0.25 + 1.0) / 2, 4)


def test_metrics_without_base_item_has_no_base_beat():
    m = research._metrics([(0.02, 0.0, 0.02, 0.0, "2026-01-05"), (-0.01, 0.0, -0.01, 0.0, "2026-01-06")])
    assert "base_beat" not in m
    assert m["beat"] == 0.5
