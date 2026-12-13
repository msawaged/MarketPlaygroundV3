"""research.shrink_lifts: empirical Bayes 'how much of that lead is likely real?' (reporting only)."""
import numpy as np

from backend.v4 import research


def _rules():
    return [k for k, fn in research.fixed_rules().items() if fn is not None]


def _results(lifts: dict, t_of) -> dict:
    return {k: {"n": 2703, "lift": v, "lift_t": t_of(k, v) * 1.5, "lift_t_nw": t_of(k, v)} for k, v in lifts.items()}


def test_pure_noise_shrinks_to_the_mean():
    # every rule has zero true lift; measured lifts are noise with se 0.005, so the spread is all noise
    rng = np.random.default_rng(1)
    names = _rules()
    lifts = {k: float(rng.normal(0, 0.005)) for k in names}
    lifts[research.VS_APP_BASE] = float(rng.normal(0, 0.005))
    se = 0.005
    s = research.shrink_lifts(_results(lifts, lambda k, v: v / se))
    assert 35 <= s["n_rules"] <= len(lifts)  # rules with |t| < SHRINK_MIN_T drop out
    best = max(s["rules"], key=lambda k: s["rules"][k]["lift"])
    r = s["rules"][best]
    assert r["keep"] < 0.35  # most of the best rule's lead is luck
    assert abs(r["lift_eb"] - s["mu"]) < abs(r["lift"] - s["mu"]) * 0.35 + 1e-4


def test_precise_big_rule_keeps_its_lead():
    rng = np.random.default_rng(2)
    names = _rules()
    lifts = {k: float(rng.normal(0, 0.01)) for k in names}  # real spread across rules (tau ~ 1 pt)
    star = names[3]
    lifts[star] = 0.03
    ses = {k: 0.004 for k in lifts}
    ses[star] = 0.0005  # measured very precisely
    s = research.shrink_lifts(_results(lifts, lambda k, v: v / ses[k]))
    r = s["rules"][star]
    assert r["keep"] > 0.95
    assert abs(r["lift_eb"] - 0.03) < 0.002


def test_excludes_lookahead_learned_and_skipped_rows():
    names = _rules()
    lifts = {k: 0.001 * (i - 10) for i, k in enumerate(names)}
    lifts.update({"app (current #1)": 0.05, "neural net (learned)": 0.05, research.VS_APP_BASE: 0.005})
    res = _results(lifts, lambda k, v: (v / 0.004) or 1.0)
    res[names[0]]["lift_t_nw"] = 0.01  # no usable se
    s = research.shrink_lifts(res, skip={names[1]: {"x": 0.2}})
    assert "app (current #1)" not in s["rules"] and "neural net (learned)" not in s["rules"]
    assert research.VS_APP_BASE in s["rules"]
    assert names[0] not in s["rules"] and names[1] not in s["rules"]
    for r in s["rules"].values():
        assert 0.0 <= r["keep"] <= 1.0
        # the estimate always sits between the mean and the measured lift
        lo, hi = sorted((s["mu"], r["lift"]))
        assert lo - 1e-4 <= r["lift_eb"] <= hi + 1e-4


def test_live_numbers_match_the_proposal():
    # 2026-12-09 run (docs/feature_ideas.md): the leader keeps roughly half its lead
    lifts = [0.0145, 0.0121, 0.0105, 0.0103, 0.0088, 0.0088, 0.0083, 0.0081, 0.0079, 0.0074, 0.0067, 0.0066, 0.006,
             0.0057, 0.0053, 0.0053, 0.0041, 0.0039, 0.0033, 0.0012, 0.0009, 0.0008, -0.0008, -0.0011, -0.0013, -0.0014,
             -0.0015, -0.0016, -0.002, -0.0022, -0.0026, -0.0027, -0.003, -0.0035, -0.0036, -0.0048, -0.005, -0.0087,
             -0.0128, -0.013, -0.0135, -0.0183]
    ts = [2.9, 2.63, 2.09, 2.17, 1.93, 1.97, 3.12, 1.43, 1.32, 2.13, 1.5, 1.48, 1.32, 2.09, 1.32, 0.99, 0.93, 0.61, 1.0,
          0.23, 0.21, 0.25, -0.18, -0.25, -0.15, -0.16, -0.49, -0.63, -0.59, -0.62, -1.01, -0.3, -0.36, -0.42, -0.54,
          -0.76, -0.99, -1.63, -1.58, -1.42, -1.48, -1.47]
    names = _rules()[: len(lifts) - 1] + [research.VS_APP_BASE]
    assert len(names) == len(lifts)
    res = {k: {"n": 2703, "lift": l, "lift_t_nw": t} for k, l, t in zip(names, lifts, ts)}
    s = research.shrink_lifts(res)
    lead = s["rules"][names[0]]
    assert 0.40 <= lead["keep"] <= 0.50
    assert 0.0065 <= lead["lift_eb"] <= 0.0075
    assert 0.004 <= s["tau"] <= 0.005


def test_too_few_rules():
    s = research.shrink_lifts({research.VS_APP_BASE: {"n": 100, "lift": 0.01, "lift_t_nw": 2.0}})
    assert s.get("error") and s["n_rules"] == 1


def test_counts_what_it_leaves_out():
    # Dec 13 live: the page said "43 fixed rules" beside "62 ways we tested"; left_out says where the rest went, and
    # n_rules + left_out adds up to every way scored (the page adds ways no longer scored from luck.tries_ever)
    names = _rules()
    lifts = {k: 0.001 * (i - 10) for i, k in enumerate(names)}
    lifts.update({"app (current #1)": 0.05, "neural net (learned)": 0.05, "mix: nn + rule": 0.02,
                  research.VS_APP_BASE: 0.005})
    res = _results(lifts, lambda k, v: (v / 0.004) or 1.0)
    res[names[0]]["lift_t_nw"] = 0.01  # no usable se
    res["not scored"] = {"n": 0}
    s = research.shrink_lifts(res, skip={names[1]: {"x": 0.2}})
    assert s["left_out"] == {"stored": 1, "fitted": 2, "filling": 1, "no_se": 1}
    scored = sum(1 for v in res.values() if v.get("n"))
    assert s["n_rules"] + sum(s["left_out"].values()) == scored
    assert research.luck(res)["tests"] == scored
    # too few rules still says what was left out
    t = research.shrink_lifts({research.VS_APP_BASE: {"n": 100, "lift": 0.01, "lift_t_nw": 2.0},
                               "app (current #1)": {"n": 100, "lift": 0.02, "lift_t_nw": 2.0}})
    assert t["error"] and t["left_out"]["stored"] == 1
