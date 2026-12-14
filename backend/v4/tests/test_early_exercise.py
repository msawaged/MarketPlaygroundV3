"""Early-exercise premium on option cards (2026-12-14, reporting only): a binomial tree sizes what pricing American
options as European with an exercise floor leaves out."""
from datetime import date

import pytest

from backend.v4 import strategy as s

D0 = date(2026, 12, 14)


def test_hull_american_put(monkeypatch):
    # Hull's textbook American put: S=K=50, r=10%, vol 40%, 5 months -> about 4.28 (Black-Scholes European 4.08).
    monkeypatch.setattr(s, "RISK_FREE", 0.10)
    eu = s.bs_price(50, 50, 5 / 12, 0.40, "put")
    am = eu + s.early_exercise_premium(50, 50, 5 / 12, 0.40, "put")
    assert eu == pytest.approx(4.076, abs=0.002)
    assert am == pytest.approx(4.284, abs=0.006)


def test_tree_converged_and_above_exercise_value():
    for args in [(100, 100, 1.0, 0.3, "put"), (100, 110, 0.5, 0.25, "put"), (60, 100, 1.0, 0.4, "put")]:
        a = s.early_exercise_premium(*args)
        b = s.early_exercise_premium(*args, steps=2500)
        assert a > 0 and a == pytest.approx(b, abs=0.005)
    # deep in the money: the American value can't sit below exercising now ($40)
    assert s.bs_price(60, 100, 1.0, 0.4, "put") + s.early_exercise_premium(60, 100, 1.0, 0.4, "put") >= 40 - 0.005


def test_calls_only_with_dividends():
    assert s.early_exercise_premium(100, 80, 0.5, 0.25, "call") == 0.0
    divs = [{"ex_date": "2027-02-10", "rate": 1.5}, {"ex_date": "2027-05-10", "rate": 1.5}]
    t = 0.5
    prem = s.early_exercise_premium(100, 80, t, 0.25, "call", divs, D0)
    assert prem > 0.5  # deep in the money ahead of $3 of dividends: worth exercising before the ex-date
    am = s.bs_price(100, 80, t, 0.25, "call", s.div_pv(divs, D0, date(2027, 6, 14))) + prem
    assert am >= 20 - 0.01
    # a dividend after expiry changes nothing
    late = [{"ex_date": "2027-09-10", "rate": 1.5}]
    assert s.early_exercise_premium(100, 80, t, 0.25, "call", late, D0) == 0.0


def _card(structure, vol_source="implied"):
    t = s.build_trade(structure, "NVDA", 185.0, 0.40, D0, 180)
    t["vol_source"] = vol_source
    return t


def test_one_vol_card_sizes_what_is_left_out():
    t = s.with_early_exercise(_card("Bear Put Spread"), "NVDA", 185.0, D0)
    ee = t["early_exercise"]
    legs = {l["strike"]: l for l in ee["legs"]}
    assert all(not l["in_price"] and l["missing"] > 0 for l in legs.values())
    want = sum((1 if l["action"] == "Buy" else -1) * l["missing"] * 100 for l in legs.values())
    assert ee["net"] == pytest.approx(want, abs=0.02) and ee["net"] > 0  # the long put is nearer the money
    note = t["exercise"][1]
    assert note.startswith("How much does early exercise add?") and "cost about $" in note and "more a contract" in note
    # prices, Greeks and payoff are untouched
    base = _card("Bear Put Spread")
    assert t["net_cost"] == base["net_cost"] and t["max_loss"] == base["max_loss"]


def test_short_put_says_collected():
    t = s.with_early_exercise(_card("Cash-Secured Put"), "NVDA", 185.0, D0)
    assert t["early_exercise"]["net"] < 0
    assert "would collect about $" in t["exercise"][1] and "more a contract" in t["exercise"][1]


def test_per_strike_vols_already_hold_it():
    # Per-strike card: a put below the stock price was read from its own listed put, so its price already has early
    # exercise in it; a put above the stock price takes the call's vol and is missing it.
    t = _card("Bear Put Spread", "implied_strike")
    legs = []
    for l in t["trade_legs"]:
        legs.append(dict(l, vol=0.42) if l.get("instrument") == "option" else l)
    t["trade_legs"] = legs
    lo = min(float(l["strike_price"]) for l in legs if l.get("instrument") == "option")
    legs.append({"action": "Buy", "ticker": "NVDA", "option_type": "put", "strike_price": 200.0,
                 "expiration": legs[0]["expiration"], "quantity": 1, "est_premium": 1.0, "instrument": "option",
                 "vol": 0.38})
    ee = s.early_exercise(t, 185.0, D0)
    by = {l["strike"]: l for l in ee["legs"]}
    assert by[lo]["in_price"] and by[lo]["missing"] == 0.0 and by[lo]["premium"] > 0
    assert not by[200.0]["in_price"] and by[200.0]["missing"] > 0
    note = s.early_exercise_note(dict(t, early_exercise=ee))
    assert "own listed volatility" in note and "$200 put" in note


def test_calls_without_dividends_get_no_line():
    t = s.with_early_exercise(_card("Bull Call Spread"), "NVDA", 185.0, D0)
    assert t["early_exercise"]["net"] == 0.0
    assert not any(n.startswith("How much does early exercise add?") for n in t["exercise"])


def test_note_goes_after_dividend_note():
    t = _card("Long Put")
    t = dict(t, dividends=True, exercise=[t["exercise"][0], "DIV NOTE"] + t["exercise"][1:])
    out = s.with_early_exercise(t, "NVDA", 185.0, D0)
    assert out["exercise"][1] == "DIV NOTE" and out["exercise"][2].startswith("How much does early exercise add?")
