"""Does it add to the live rule? (research._vs_live / vs_live / live_rule_name, docs/feature_ideas.md 2026-12-29).
Each other fixed rule set against the rule ranker v2 uses now. Reporting only: no gate reads it."""
from datetime import date, timedelta

import numpy as np

from backend.v4 import research


def _beliefs(n: int, seed: int = 3, plant: float = 0.0) -> list[dict]:
    """n beliefs of 4 ideas over ~n/2 call days. Feature a is noise; feature b, when plant > 0, adds plant to an idea's
    outcome, so a rule on b wins where it disagrees with a rule on a."""
    rng = np.random.default_rng(seed)
    d0 = date(2025, 1, 1)
    out = []
    for k in range(n):
        cands = []
        for _ in range(4):
            a, b = float(rng.normal()), float(rng.normal())
            cands.append({"f": {"a": a, "b": b}, "ex": float(rng.normal(0, 0.05)) + plant * b, "lead": True})
        out.append({"date": (d0 + timedelta(days=k // 2)).isoformat(), "cands": cands})
    return out


def _chosen(bs: list[dict], fn) -> list[tuple]:
    return [(id(b), research._top(b, [fn(c["f"]) for c in b["cands"]]), b) for b in bs]


live = lambda f: f["a"]


def test_copy_of_live_rule_agrees_always_and_adds_nothing():
    bs = _beliefs(400)
    base = {k: i for k, i, _ in _chosen(bs, live)}
    copy = lambda f: 2.0 * f["a"] + 1.0  # same order, different scale
    r = research._vs_live(_chosen(bs, copy), base, live, copy)
    assert r["same_as_live"] == 1.0 and r["n_diff_live"] == 0
    assert "lift_diff_live" not in r  # nothing to compare where they never differ
    assert r["enc_same"] == 1.0 and r["enc_live"] == 0.0


def test_rule_planted_to_win_on_disagreements_shows_it_and_the_blend_adds():
    bs = _beliefs(600, plant=0.03)
    base = {k: i for k, i, _ in _chosen(bs, live)}
    other = lambda f: f["b"]
    r = research._vs_live(_chosen(bs, other), base, live, other)
    assert 0.1 < r["same_as_live"] < 0.5 and r["n_diff_live"] > 300
    assert r["lift_diff_live"] > 0.02 and r["lift_diff_live_t"] > 3 and r["lift_diff_live_t_nw"] > 3
    assert r["lift_diff_live_t_nw"] <= r["lift_diff_live_t"]  # overlap-honest t never above the plain one
    assert r["lift_diff_live_im_q"] >= 2 and r["lift_diff_live_t_im"] is not None
    assert r["enc_live"] > 0 and r["enc_live_t"] > 3 and 0 < r["enc_same"] < 1


def test_no_planted_edge_no_clear_difference():
    bs = _beliefs(600, plant=0.0, seed=9)
    base = {k: i for k, i, _ in _chosen(bs, live)}
    other = lambda f: f["b"]
    r = research._vs_live(_chosen(bs, other), base, live, other)
    assert abs(r["lift_diff_live_t"]) < 3 and abs(r["enc_live_t"]) < 3


def test_summary_orders_by_honest_t_and_skips_the_live_rule_itself():
    res = {"L": {"n": 10, "lift": 0.01, "lift_t_nw": 2.0},
           "weak": {"n": 10, "lift": 0.001, "lift_t_nw": 0.5, "same_as_live": 0.4, "n_diff_live": 6},
           "strong": {"n": 10, "lift": 0.02, "lift_t_nw": 3.0, "same_as_live": 0.2, "n_diff_live": 8, "enc_live": 0.002},
           "untested": {"n": 10, "lift": 0.03, "lift_t_nw": 4.0}}
    s = research.vs_live(res, "L")
    assert s["live"] == "L" and s["live_lift"] == 0.01 and s["rules"] == 2
    assert [r["name"] for r in s["rows"]] == ["strong", "weak"]
    assert s["rows"][0]["enc_live"] == 0.002
    assert research.vs_live(res, None) == {}


def test_summary_ranks_by_likely_size_when_shrink_is_given():
    # Brain page Dec 30: coskew (lift +0.83, t_nw 3.0) was shown as "the strongest" over vxb (+1.39, t_nw 2.6) because
    # the list sorted on t; by likely size (empirical Bayes) vxb leads. Rules the shrink left out follow, by t.
    res = {"L": {"n": 10, "lift": 0.0145, "lift_t_nw": 2.9},
           "coskew": {"n": 10, "lift": 0.0083, "lift_t_nw": 3.0, "same_as_live": 0.29, "n_diff_live": 1929},
           "vxb": {"n": 10, "lift": 0.0139, "lift_t_nw": 2.57, "same_as_live": 0.3, "n_diff_live": 1900},
           "amihud": {"n": 10, "lift": 0.0121, "lift_t_nw": 2.63, "same_as_live": 0.24, "n_diff_live": 2058},
           "unshrunk": {"n": 10, "lift": 0.002, "lift_t_nw": 3.5, "same_as_live": 0.5, "n_diff_live": 900}}
    shrink = {"rules": {"L": {"lift_eb": 0.0084}, "coskew": {"lift_eb": 0.0068}, "vxb": {"lift_eb": 0.0076},
                        "amihud": {"lift_eb": 0.0075}}}
    s = research.vs_live(res, "L", k=4, shrink=shrink)
    assert s["order"] == "likely" and s["live_lift_eb"] == 0.0084
    assert [r["name"] for r in s["rows"]] == ["vxb", "amihud", "coskew", "unshrunk"]
    assert s["rows"][0]["lift_eb"] == 0.0076 and s["rows"][3]["lift_eb"] is None
    t_only = research.vs_live(res, "L", k=4)
    assert t_only["order"] == "t" and t_only["rows"][0]["name"] == "unshrunk"


def test_live_rule_name_reads_only_an_active_fixed_rule(monkeypatch):
    name = next(n for n, fn in research.fixed_rules().items() if fn is not None)
    for stored, want in [({"active": True, "kind": "rule", "model": research.RULE_PREFIX + name}, name),
                         ({"active": False, "kind": "rule", "model": research.RULE_PREFIX + name}, None),
                         ({"active": True, "kind": "gbm", "model": "gbm"}, None),
                         ({"active": True, "kind": "rule", "model": research.RULE_PREFIX + "no such rule"}, None),
                         (None, None)]:
        monkeypatch.setattr(research, "ranker", lambda s=stored: s)
        assert research.live_rule_name() == want
