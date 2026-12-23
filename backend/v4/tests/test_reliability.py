"""Close Call's reliability split (reliability.py): CORP / PAV, Brier = MCB - DSC + UNC, day-resampled verdicts."""
from __future__ import annotations

import random

import pytest

from backend.v4 import reliability as R


def _truth(n=600, days=30, seed=1):
    rng = random.Random(seed)
    out = []
    for i in range(n):
        p = rng.uniform(0.15, 0.85)
        out.append((p, 1.0 if rng.random() < p else 0.0, f"2026-11-{1 + i % days:02d}"))
    return out


def test_pav_is_non_decreasing_pools_ties_and_keeps_order():
    ps = [0.9, 0.1, 0.5, 0.5, 0.3, 0.7]
    ys = [0, 1, 1, 0, 0, 1]
    cal = R.pav(ps, ys)
    pairs = sorted(zip(ps, cal))
    assert all(a[1] <= b[1] + 1e-12 for a, b in zip(pairs, pairs[1:]))
    assert cal[2] == cal[3]                      # equal forecasts get one value
    assert sum(cal) == pytest.approx(sum(ys))    # PAV keeps the total


def test_split_adds_up_exactly():
    data = _truth()
    ps, ys = [d[0] for d in data], [d[1] for d in data]
    for q in (ps, [min(0.99, p + 0.1) for p in ps], [0.5] * len(ps)):
        s = R.split(q, ys)
        assert s["mcb"] - s["dsc"] + s["unc"] == pytest.approx(s["brier"], abs=1e-12)
        assert s["mcb"] >= -1e-12 and s["dsc"] >= -1e-12


def test_constant_forecast_has_no_discrimination():
    ys = [d[1] for d in _truth()]
    s = R.split([0.6] * len(ys), ys)
    assert s["dsc"] == pytest.approx(0.0, abs=1e-12)
    assert s["mcb"] == pytest.approx((0.6 - sum(ys) / len(ys)) ** 2, abs=1e-12)


def test_shifted_truth_loses_on_calibration_not_discrimination():
    data = _truth()
    ys = [d[1] for d in data]
    t = R.split([d[0] for d in data], ys)
    sh = R.split([d[0] + 0.1 for d in data], ys)
    assert sh["dsc"] == pytest.approx(t["dsc"], abs=1e-12)   # a monotone shift sorts outcomes exactly as well
    assert sh["mcb"] > t["mcb"] + 0.005


def _rows(brain, market, data):
    return [{"brain_p": b, "market_p": m, "above": y == 1.0, "expiration": d}
            for b, m, (_, y, d) in zip(brain, market, data)]


def test_verdict_names_calibration_when_the_brain_leans_one_way():
    data = _truth(n=900, days=30)
    rows = _rows([min(0.99, d[0] + 0.15) for d in data], [d[0] for d in data], data)
    r = R.reliability(rows, boot=200)
    assert r["verdict"] == "calibration"
    assert r["d_mcb_90"][0] > 0
    assert r["brain"]["mcb"] - r["brain"]["dsc"] + r["unc"] == pytest.approx(r["brain"]["brier"], abs=2e-4)


def test_verdict_names_discrimination_when_the_brain_adds_noise():
    data = _truth(n=900, days=30)
    rng = random.Random(3)
    noisy = [0.5 + 0.3 * (rng.random() - 0.5) for _ in data]   # unrelated to the truth, centred on the base rate
    r = R.reliability(_rows(noisy, [d[0] for d in data], data), boot=200)
    assert r["verdict"] in ("discrimination", "both")
    assert r["d_dsc_90"][1] < 0


def test_same_forecaster_is_unclear_and_few_days_is_too_early():
    data = _truth(n=300, days=20)
    p = [d[0] for d in data]
    assert R.reliability(_rows(p, p, data), boot=100)["verdict"] == "unclear"
    few = [(a, y, "2026-11-01" if i % 2 else "2026-11-02") for i, (a, y, _) in enumerate(data)]
    assert R.reliability(_rows(p, p, few), boot=50)["verdict"] == "too_early"


def test_curve_steps_cover_every_question_and_cache_reuses():
    data = _truth(n=200, days=10)
    rows = _rows([d[0] for d in data], [d[0] for d in data], data)
    r = R.cached(rows)
    assert sum(s[3] for s in r["brain"]["curve"]) == 200
    rates = [s[2] for s in r["brain"]["curve"]]
    assert rates == sorted(rates)
    assert R.cached(rows) is r
    assert R.reliability([]) is None
