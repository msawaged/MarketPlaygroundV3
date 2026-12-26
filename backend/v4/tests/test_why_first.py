"""engine.why_first: the pick card's "Why it's #1" facts, read from the call's own stored scores."""
from backend.v4 import engine

RULE = {"active": True, "kind": "rule", "mix": False, "keys": ["z_rskew"], "w": [-1.0],
        "model": "rule:avoid right-skewed stocks (-z_rskew)", "oos": {"lift": 0.0145, "n": 2703}}


def _idea(t, d, rv2, app0):
    return {"ticker": t, "direction": d, "rv2": rv2, "final_score": rv2, "features": {"app0": app0}}


def _sorted(valid, core):
    lead = lambda v: 1 if core not in ("bullish", "bearish") or v["direction"] == core else 0
    return sorted(valid, key=lambda v: (lead(v), v["final_score"]), reverse=True)


def test_rule_moved_the_top():
    v = _sorted([_idea("NVDA", "bullish", 0.1, 0.9), _idea("AMD", "bullish", 0.8, 0.2),
                 _idea("TSM", "bullish", 0.3, 0.5), _idea("INTC", "bearish", 2.0, 0.99)], "bullish")
    n = engine.why_first(v, RULE, "bullish")
    assert v[0]["ticker"] == "AMD"
    assert n["kind"] == "rule" and n["place"] == 1 and n["of"] == 3       # opposite-direction INTC not counted
    assert n["app_first"] == "NVDA"                                        # app's own #1 in the same direction
    assert n["input"] == "rskew" and n["favours"] == "low"                 # -z_rskew: least right-skewed to buy
    assert n["rule"] == "avoid right-skewed stocks (-z_rskew)" and n["lift"] == 0.0145


def test_rule_agrees_with_app_and_bearish_flips_the_end():
    v = _sorted([_idea("XLE", "bearish", 0.7, 0.9), _idea("XOM", "bearish", 0.2, 0.1)], "bearish")
    n = engine.why_first(v, RULE, "bearish")
    assert n["app_first"] is None
    assert n["favours"] == "high"                                          # most right-skewed to bet against


def test_learned_model_has_no_single_reason():
    v = _sorted([_idea("A", "bullish", 0.5, 0.1), _idea("B", "bullish", 0.1, 0.5)], "bullish")
    for rk in ({**RULE, "kind": "gbm"}, {**RULE, "mix": True}, {**RULE, "keys": ["z_a", "z_b"]}):
        assert engine.why_first(v, rk, "bullish") == {"kind": "learned"}


def test_nothing_said_when_rule_is_not_the_reason():
    v = _sorted([_idea("A", "bullish", 0.5, 0.1), _idea("B", "bullish", 0.1, 0.5)], "bullish")
    assert engine.why_first(v, {**RULE, "active": False}, "bullish") is None
    assert engine.why_first(v, {}, "bullish") is None
    # the #1 isn't the rule's favourite (e.g. something else reordered it): no claim
    v[0]["rv2"] = 0.0
    assert engine.why_first(v, RULE, "bullish") is None
    # a lone idea in its direction, or a 'volatile' #1 the ranker never orders
    assert engine.why_first([_idea("A", "bullish", 0.5, 0.1), _idea("B", "bearish", 0.9, 0.5)], RULE, "bullish") is None
    assert engine.why_first([_idea("A", "volatile", 0.5, 0.1), _idea("B", "volatile", 0.1, 0.5)], RULE, "volatile") is None
