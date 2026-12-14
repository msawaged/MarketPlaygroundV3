"""'Settled yet?': research.conf_seq is a range that stays honest however often it is re-checked (a confidence
sequence), and research.gap_cs builds it on the live rule's real-time lead per call date and per 30-day stretch.
Reporting only: live_check's `ok` is unchanged."""
from __future__ import annotations

import math

import numpy as np

from backend.v4 import brain, research


def _crossed(x: np.ndarray, start: int, plain: bool = False) -> bool:
    """Would re-checking after every new unit have ever excluded 0?"""
    for t in range(start, len(x) + 1):
        if plain:
            v = x[:t]
            if abs(v.mean()) > 1.96 * v.std(ddof=1) / math.sqrt(t):
                return True
        elif research.conf_seq(x[:t])["settled"]:
            return True
    return False


def test_zero_gap_rarely_settles_under_daily_looks_but_a_plain_interval_often_does():
    rng = np.random.default_rng(7)
    runs = [rng.normal(0.0, 0.02, 120) for _ in range(400)]
    cs = np.mean([_crossed(x, research.CS_MIN_UNITS) for x in runs])
    plain = np.mean([_crossed(x, research.CS_MIN_UNITS, plain=True) for x in runs])
    assert cs <= 0.08, cs          # ~5% by design (asymptotic, so a little slack)
    assert plain >= 0.25, plain    # the peeking problem the range exists to avoid


def test_a_real_gap_gets_settled_eventually():
    rng = np.random.default_rng(3)
    hits = [research.conf_seq(rng.normal(0.01, 0.02, 200))["settled"] for _ in range(50)]
    assert np.mean(hits) >= 0.9


def test_too_few_units_give_no_range():
    r = research.conf_seq([0.01, 0.02, 0.03, 0.04])
    assert r["t"] == 4 and r["lo"] is None and r["hi"] is None and not r["settled"]
    r = research.conf_seq([0.01, 0.02, 0.03, 0.04, 0.05])
    assert r["lo"] < 0.03 < r["hi"]


def test_gap_cs_units_and_settled_only_on_stretches():
    # 15 call dates within one 30-day stretch, every gap clearly positive: the per-date range clears 0, but one
    # stretch can't settle anything
    pairs = [(f"2026-10-{d:02d}", 0.011 + 0.001 * (k % 3)) for d in range(10, 25) for k in range(5)]
    g = research.gap_cs(pairs, days=30)
    assert g["dates"] == 15 and g["stretches"] == 1 and g["calls"] == 75
    assert g["by_date"]["settled"] and g["by_stretch"]["lo"] is None and g["settled"] is None
    # six separate stretches, all ahead: settled ahead; all behind: settled behind
    many = [(f"2026-{m:02d}-0{d}", 0.01 + 0.002 * d) for m in range(1, 7) for d in range(1, 4)]
    assert research.gap_cs(many, days=30)["stretches"] == 6
    assert research.gap_cs(many, days=30)["settled"] == "ahead"
    assert research.gap_cs([(d, -x) for d, x in many], days=30)["settled"] == "behind"
    assert research.gap_cs([]) is None


def test_live_check_carries_the_range_and_brain_passes_it_on(monkeypatch):
    research._set_keys()

    def b(day):
        return {"date": f"2026-11-{day:02d}", "cands": [
            {"f": research.FeatRow({"z_mom60": 1.0}), "ex": 0.05, "exa": 0.05, "top": False, "app": 0.0, "miss": 0},
            {"f": research.FeatRow({"z_mom60": -1.0}), "ex": -0.05, "exa": -0.05, "top": True, "app": 1.0, "miss": 0}]}
    monkeypatch.setattr(research, "load", lambda **kw: [b(d) for d in range(1, 8)])
    lc = research.live_check(None, [0.0], [1.0], [1.0], keys=["z_mom60"], alone=True, min_calls=1)
    assert lc["ok"] and lc["gap_cs"]["dates"] == 7 and abs(lc["gap_cs"]["gap"] - 0.10) < 1e-9
    assert brain._live_summary({**lc, "candidate": "rule:x"})["gap_cs"] == lc["gap_cs"]
