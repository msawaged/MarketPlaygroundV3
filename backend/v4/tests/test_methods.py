"""/methods ("How the numbers work") quotes the thresholds the code actually runs on."""
import re
from pathlib import Path

from backend.v4 import grader, market, methods, research, strategy, yesno


def test_methods_facts_are_the_live_constants():
    f = methods.facts()
    assert f["checkpoints"] == list(grader.CHECKPOINTS)
    assert f["stopped_days"] == market.STOPPED_DAYS
    assert f["min_lift_pts"] == round(research.MIN_LIFT * 100, 2)
    assert f["min_t"] == research.MIN_T and f["min_t_risk"] == research.MIN_T_ADJ
    assert f["raw_beat_slack_pts"] == round(research.RAW_BEAT_SLACK * 100, 2)
    assert f["embargo_days"] == research.DAYS == f["research_days"]
    assert f["live_days"] == research.LIVE_DAYS and f["live_min_calls"] == research.LIVE_MIN_CALLS
    assert f["luck_alpha"] == research.LUCK_ALPHA
    assert f["time_blocks"] == research.TIME_BLOCKS and f["pbo_blocks"] == research.PBO_BLOCKS
    assert f["steady_min"] == research.STEADY_MIN
    assert f["risk_free_pct"] == round(strategy.RISK_FREE * 100, 2)
    assert f["min_days_to_expiry"] == strategy.MIN_DAYS_TO_EXPIRY
    assert f["yesno_max_days"] == yesno.MAX_DAYS and f["yesno_max_tilt"] == yesno.MAX_TILT
    assert f["yesno_learn_min"] == yesno.MIN_LEARN and f["yesno_learn_min_t"] == yesno.MIN_T
    assert f["yesno_learn_min_days"] == yesno.MIN_VERDICT_DAYS and f["yesno_learn_test_pct"] == round(yesno.TEST_SHARE * 100)
    # Every value is plain JSON (numbers, strings, lists of numbers): the page renders them as text.
    for k, v in f.items():
        if k == "feedcheck":  # the nightly IEX-vs-official-close report: None until it has run, else a flat dict
            assert v is None or all(isinstance(x, (int, float, str, type(None))) for x in v.values()), k
            continue
        if k == "ratecheck":  # the daily rate check: None until it has run (test_ratecheck covers its contents)
            assert v is None or isinstance(v, dict), k
            continue
        assert isinstance(v, (int, float, str, list)), k


def test_methods_starting_cash_matches_the_practice_engine():
    src = (Path(__file__).resolve().parents[2] / "paper_trading.py").read_text()
    m = re.search(r"self\.starting_balance = Decimal\('([\d.]+)'\)", src)
    assert m and float(m.group(1)) == methods.facts()["starting_cash"]


def test_methods_route_serves_the_facts():
    from fastapi.testclient import TestClient
    from backend.app import app
    r = TestClient(app).get("/v4/methods")
    assert r.status_code == 200
    assert r.json()["min_t"] == research.MIN_T


def test_methods_page_states_the_rule_gate_the_code_runs():
    """A fixed research rule's gate includes the luck bar and the steady-stretches check (research.rule_candidates),
    so /methods must not call those reporting-only for every way, and must quote the stretches from the facts."""
    import inspect
    src = inspect.getsource(research.rule_candidates)
    assert '"clear"' in src and '"clear_adj"' in src and '"steady"' in src
    page = (Path(__file__).resolve().parents[3] / "frontend/src/components/MethodsPage.jsx").read_text()
    assert "{v.steadyMin} of {v.blocks} stretches" in page
    assert "fixed rule from our research list" in page
    assert "a luck bar that raises the bar for every way ever tried" not in page  # the old 'reporting only' wording
