"""Listed options are American: a put is never priced below what exercising it pays (strategy.option_value).

Before: a $100 put on a $60 stock a year out at 40% vol marked $37.84 (European Black-Scholes), under its $40
exercise value, on idea cards and in the Portfolio. Close Call keeps plain Black-Scholes (it settles at the close)."""
from datetime import date, timedelta

import pytest

from backend.v4 import library
from backend.v4 import practice_options as po
from backend.v4.strategy import bs_price, option_value, position_greeks, put_floored

ON = date(2026, 12, 7)
EXP = (ON + timedelta(days=365)).isoformat()


def _put(action, k, **kw):
    return dict({"action": action, "instrument": "option", "option_type": "Put", "strike_price": k,
                 "expiration": EXP, "quantity": 1}, **kw)


def test_deep_put_floored_at_exercise_value_calls_and_otm_unchanged():
    assert bs_price(60, 100, 1, 0.4, "put") == pytest.approx(37.84, abs=0.01)
    assert option_value(60, 100, 1, 0.4, "put") == 40.0
    assert put_floored(60, 100, 1, 0.4)
    # near the money the floor doesn't bind: same price as before
    assert option_value(95, 100, 0.25, 0.3, "put") == bs_price(95, 100, 0.25, 0.3, "put")
    assert not put_floored(95, 100, 0.25, 0.3)
    assert option_value(140, 100, 1, 0.4, "call") == bs_price(140, 100, 1, 0.4, "call")


def test_practice_mark_and_delta_use_the_floor():
    legs = [_put("Buy", 100)]
    assert po.unit_value(legs, 60, 0.4, on=ON) == pytest.approx(4000.0)
    assert po.unit_delta(legs, 60, 0.4, on=ON) == -100.0
    short = [_put("Sell", 100)]
    assert po.unit_value(short, 60, 0.4, on=ON) == pytest.approx(-4000.0)
    fp = po.floored_puts(legs, 60, 0.4, on=ON)
    assert fp == [{"action": "Buy", "strike": 100.0, "exercise_value": 40.0}]
    assert po.floored_puts(legs, 97, 0.4, on=ON) == []


def test_put_spread_never_worth_more_than_its_width():
    spread = [_put("Buy", 100), _put("Sell", 90)]
    for s in (40, 55, 70, 85, 95, 110):
        v = po.unit_value(spread, s, 0.4, on=ON)
        assert -1e-6 <= v <= 1000.0 + 1e-6
    assert po.unit_value(spread, 40, 0.4, on=ON) == pytest.approx(1000.0)


def test_close_call_legs_keep_black_scholes():
    no = [_put("Buy", 100, whole_cents=True), _put("Sell", 90, whole_cents=True)]
    t = 365 / 365.0
    want = round((bs_price(60, 100, t, 0.4, "put") - bs_price(60, 90, t, 0.4, "put")) * 100, 2)
    assert po.unit_value(no, 60, 0.4, on=ON) == want
    assert po.floored_puts(no, 60, 0.4, on=ON) == []


def test_card_greeks_floored_put_is_minus_100_shares():
    g = position_greeks([dict(_put("Buy", 100), est_premium=40.0)], 60, 0.4, ON)
    assert g["delta"] == -100.0 and g["gamma"] == 0 and g["theta"] == 0 and g["vega"] == 0


def test_exercise_note_says_puts_have_the_floor_only_when_there_is_a_put():
    put_note = library.exercise_notes([_put("Buy", 100)], "XYZ")[0]
    assert "never goes below what exercising it pays" in put_note
    assert "Prices here assume no dividends" in put_note  # the dividend swap still finds its sentence
    call = [dict(_put("Buy", 100), option_type="Call")]
    assert "never goes below" not in library.exercise_notes(call, "XYZ")[0]
