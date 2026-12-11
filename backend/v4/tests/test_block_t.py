"""How many independent stretches back this? (research._block_t, docs/feature_ideas.md 2026-12-11) and the floor that
keeps the overlap-honest t from ever exceeding the plain one. Reporting only: no gate reads either."""
from datetime import date, timedelta

import numpy as np

from backend.v4 import research


def _days(start: str, n: int, step: int = 1) -> list[str]:
    d0 = date.fromisoformat(start)
    return [(d0 + timedelta(days=i * step)).isoformat() for i in range(n)]


def _shared_shock_picks(rng, days: list[str], per_day: int, lift: float = 0.0, shock_sd: float = 0.03,
                        noise_sd: float = 0.08, window: int = 30) -> list[tuple]:
    """Every call graded over `window` days shares the market path of the days it covers: one shock per calendar
    day, each call's lift = the true lift + the mean of the shocks over its window + its own noise."""
    d0 = date.fromisoformat(days[0])
    span = (date.fromisoformat(days[-1]) - d0).days + window + 1
    path = rng.normal(0, shock_sd, span)
    out = []
    for d in days:
        k = (date.fromisoformat(d) - d0).days
        common = float(path[k:k + window].mean()) * np.sqrt(window)
        for _ in range(per_day):
            ex = lift + common + float(rng.normal(0, noise_sd))
            out.append((ex, 0.0, ex, 0.0, d))
    return out


def test_one_window_of_calls_is_one_stretch_and_nw_never_beats_plain():
    # the ranker:v2.live case: ~1,500 calls on 14 call days inside one 30-day window, no true lift
    big = 0
    for seed in range(20):
        rng = np.random.default_rng(seed)
        picks = _shared_shock_picks(rng, _days("2026-10-28", 14), 110)
        m = research._metrics(picks, window=30)
        assert m["im_q"] == 1 and "lift_t_im" not in m
        assert abs(m["lift_t_nw"]) <= abs(m["lift_t"]) + 1e-9
        big += abs(m["lift_t"]) >= 3
    assert big >= 10  # the plain t is fooled most of the time; the stretch count says "one bet"


def test_floor_flags_when_overlap_could_not_be_measured():
    rng = np.random.default_rng(1)
    m = research._metrics(_shared_shock_picks(rng, _days("2026-10-28", 14), 110), window=30)
    assert m["overlap_floor"] is True and m["lift_t_nw"] == m["lift_t"]
    r = research._rt_row(m)
    assert r["overlap_floor"] is True and r["im_q"] == 1 and r["t"] == m["lift_t"]


def test_real_lift_over_many_stretches_clears():
    rng = np.random.default_rng(7)
    picks = _shared_shock_picks(rng, _days("2024-01-02", 240, 3), 6, lift=0.03, shock_sd=0.01,
                                window=90)  # ~720 days: 8 stretches
    m = research._metrics(picks, window=90)
    assert m["im_q"] == 8 and len(m["im_lifts"]) == 8
    assert m["lift_t_im"] >= m["im_need"] and m["im_p"] < 0.05
    assert 2.3 < m["im_need"] < 2.4  # t(7) 5% two-sided bar
    assert "lift_adj_t_im" in m


def test_no_true_lift_rejects_about_five_percent():
    # shared market path per date, zero true lift, calls over ~6 stretches: the stretch t-test keeps its size while the
    # plain t, counting every call as independent, rejects far too often
    im_rej = plain_rej = 0
    runs = 200
    for seed in range(runs):
        rng = np.random.default_rng(100 + seed)
        picks = _shared_shock_picks(rng, _days("2025-01-02", 180, 3), 4, window=90)
        lift = np.array([p[0] for p in picks])
        dts = [p[4] for p in picks]
        im = research._block_t(lift, dts, 90)
        im_rej += im["im_p"] < 0.05
        se = lift.std(ddof=1) / np.sqrt(len(lift))
        plain_rej += abs(lift.mean() / se) >= 1.96
    assert im_rej / runs <= 0.10
    assert plain_rej / runs >= 0.30


def test_thin_stretches_join_a_neighbour():
    lift = np.array([0.01] * 40 + [0.02] * 3 + [0.03] * 40 + [0.04] * 2)
    dts = ["2025-01-05"] * 40 + ["2025-02-10"] * 3 + ["2025-03-20"] * 40 + ["2025-05-01"] * 2
    im = research._block_t(lift, dts, 30)
    # raw 30-day stretches 0,1,2,3: the 3-call one joins the next, the thin last joins back
    assert im["im_q"] == 2
    assert im["im_from"] == "2025-01-05" and im["im_to"] == "2025-05-01"


def test_luck_carries_the_app_stretch_numbers():
    rng = np.random.default_rng(3)
    picks = _shared_shock_picks(rng, _days("2024-01-02", 240, 3), 6, lift=0.01, window=90)
    m = research._metrics(picks, window=90)
    L = research.luck({"app (current #1)": m})
    assert L["app_im_q"] == m["im_q"] and L["app_lift_t_im"] == m["lift_t_im"] and L["app_im_need"] == m["im_need"]
