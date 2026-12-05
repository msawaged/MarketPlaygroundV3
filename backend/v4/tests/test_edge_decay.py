"""'Is the edge fading?': decay trend line and CUSUM alarm (research._decay / cusum / _cusum_backtest). Reporting only."""
from datetime import date, timedelta

import numpy as np

from backend.v4 import research


def _series(edges, per_date=5, seed=1, noise=0.10):
    """Calls on consecutive weekdays; edges[i] = the true mean lift on date i."""
    rng = np.random.default_rng(seed)
    d, dates, lift = date(2023, 1, 2), [], []
    for e in edges:
        while d.weekday() >= 5:
            d += timedelta(days=1)
        for _ in range(per_date):
            dates.append(d.isoformat())
            lift.append(e + rng.normal(0, noise))
        d += timedelta(days=1)
    return np.array(lift), dates


def test_cusum_recursion():
    s = research.cusum(np.array([0.0, 0.0, 0.3, -0.2]), 0.1)
    assert np.allclose(s, [-0.1, -0.2, 0.0, -0.3])


def test_steady_edge_flat_trend_no_alarm():
    lift, dates = _series([0.02] * 750, noise=0.03)
    dec = research._decay(lift, dates)
    assert abs(dec["slope"]) < 0.01 and not dec["clear"] and dec["half_life"] is None
    cs = research._cusum_backtest(lift, dates)
    assert cs["alarm_date"] is None and not cs["alarm"]
    assert abs(cs["k"] - 0.01) < 0.002 and cs["h"] > 0
    assert 0 <= cs["false_rate"] < 0.6


def test_false_alarm_rate_near_calibration():
    """Steady noisy edges: over ~3 years of dates (under the 7-year average wait) most runs stay quiet."""
    alarms = 0
    for sd in range(12):
        lift, dates = _series([0.014] * 750, per_date=7, seed=sd, noise=0.2)
        alarms += research._cusum_backtest(lift, dates)["alarm_date"] is not None
    assert alarms <= 6


def test_edge_that_stops_halfway_alarms_after_not_before():
    n = 750
    lift, dates = _series([0.04] * (n // 2) + [-0.01] * (n - n // 2))
    keys = sorted(set(dates))
    cs = research._cusum_backtest(lift, dates)
    assert cs["alarm_date"] is not None and cs["alarm_date"] > keys[n // 2]
    dec = research._decay(lift, dates)
    assert dec["slope"] < 0 and dec["clear"] and dec["start"] > dec["now"]


def test_fading_edge_half_life():
    n = 750
    lift, dates = _series(list(np.linspace(0.05, 0.01, n)), noise=0.02)
    dec = research._decay(lift, dates)
    assert dec["clear"] and dec["slope"] < 0 and dec["now"] > 0
    assert dec["half_life"] == round(0.5 * dec["now"] / -dec["slope"], 2)


def test_order_only_no_lookahead():
    """The alarm up to a date depends only on calls up to that date."""
    lift, dates = _series([0.03] * 400 + [-0.02] * 350)
    keys, x = research._per_date(lift, dates)
    s_full = research.cusum(x, 0.015)
    s_part = research.cusum(x[:500], 0.015)
    assert np.allclose(s_full[:500], s_part)


def test_too_few_dates_and_no_edge():
    lift, dates = _series([0.02] * 10)
    assert research._decay(lift, dates) is None
    lift, dates = _series([-0.02] * 300)
    assert research._cusum_backtest(lift, dates) is None


def test_metrics_carry_decay():
    lift, dates = _series([0.02] * 300)
    picks = [(float(v), 0.0, float(v), 0.0, d) for v, d in zip(lift, dates)]
    m = research._metrics(picks)
    assert "decay" in m and "cusum" in m
    assert m["decay"]["dates"] == 300
