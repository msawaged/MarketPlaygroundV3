"""Greeks of an open practice options trade (practice_options._greeks, shown in the Portfolio): the whole trade's
delta, theta and vega must describe how the value the Portfolio shows (unit_value x contracts) actually moves."""
from datetime import date, timedelta

from backend.v4 import market, practice_options, strategy
from backend.v4.practice_options import _greeks, unit_value

ON = date(2026, 12, 14)


def _fix_today(monkeypatch):
    monkeypatch.setattr(market, "today", lambda: ON)


def _value(legs, spot, vol, n, on=ON, bump_vol=0.0, exact=True):
    """unit_value x contracts. exact=True: the same pricing without unit_value's rounding of each leg to the cent,
    which would swamp a one-day or one-vol-point difference."""
    if bump_vol:
        legs = [dict(l, vol=(l.get("vol") or vol) + bump_vol) if l["instrument"] == "option" else l for l in legs]
        vol = vol + bump_vol
    if not exact:
        return unit_value(legs, spot, vol, on=on) * n
    whole = any(l.get("whole_cents") for l in legs)
    total = 0.0
    for l in legs:
        sign = 1 if l["action"] == "Buy" else -1
        if l["instrument"] == "stock":
            total += sign * spot * l["quantity"]
            continue
        t = max(0, (date.fromisoformat(l["expiration"]) - on).days) / 365.0
        f = strategy.bs_price if whole else strategy.option_value
        total += sign * f(spot, l["strike_price"], t, l.get("vol") or vol, l["option_type"].lower(),
                          strategy.leg_div(l, on)) * 100 * l["quantity"]
    return total * n


def test_whole_trade_greeks_follow_the_marked_value(monkeypatch):
    _fix_today(monkeypatch)
    for name in ("Bull Call Spread", "Bear Put Spread", "Iron Condor", "Long Call", "Cash-Secured Put", "Covered Call"):
        legs = strategy.build_trade(name, "XYZ", 100.0, 0.32, ON, 60)["trade_legs"]
        n = 3
        g = _greeks(legs, 100.0, 0.32, n)
        assert g is not None, name
        # the exact twin of unit_value agrees with it to the cent per leg
        assert abs(_value(legs, 100.0, 0.32, n) - _value(legs, 100.0, 0.32, n, exact=False)) <= 0.5 * len(legs) * n
        # delta: central difference over +-$1
        fd = (_value(legs, 101.0, 0.32, n) - _value(legs, 99.0, 0.32, n)) / 2.0
        assert abs(g["delta"] - fd) <= 0.5 + 0.01 * abs(fd), (name, g["delta"], fd)
        # theta: one calendar day later, same price and vols
        th = _value(legs, 100.0, 0.32, n, on=ON + timedelta(days=1)) - _value(legs, 100.0, 0.32, n)
        assert abs(g["theta"] - th) <= 0.1 + 0.03 * abs(th), (name, g["theta"], th)
        # vega: every vol up 1 point
        ve = _value(legs, 100.0, 0.32, n, bump_vol=0.01) - _value(legs, 100.0, 0.32, n)
        assert abs(g["vega"] - ve) <= 0.1 + 0.03 * abs(ve), (name, g["vega"], ve)


def test_scaled_by_contracts_and_per_strike_vols_used(monkeypatch):
    _fix_today(monkeypatch)
    legs = strategy.build_trade("Bull Call Spread", "XYZ", 100.0, 0.30, ON, 45)["trade_legs"]
    one = _greeks(legs, 100.0, 0.30, 1)
    four = _greeks(legs, 100.0, 0.30, 4)
    assert abs(four["delta"] - 4 * one["delta"]) <= 0.2 and abs(four["theta"] - 4 * one["theta"]) <= 0.05
    assert one["per_leg_vols"] is False
    skew = [dict(l, vol=v) for l, v in zip(legs, (0.34, 0.27))]
    g = _greeks(skew, 100.0, 0.30, 1)
    assert g["per_leg_vols"] is True and g["delta"] != one["delta"]


def test_close_call_spreads_skip_the_exercise_floor(monkeypatch):
    """A deep in-the-money put spread marked whole_cents (Close Call) is plain Black-Scholes, so its delta is not the
    floor's -100 shares per short leg / +100 per long leg (that would be 0 net for the spread)."""
    _fix_today(monkeypatch)
    exp = (ON + timedelta(days=200)).isoformat()
    legs = [{"instrument": "option", "action": "Buy", "option_type": "Put", "strike_price": 160.0, "quantity": 1,
             "expiration": exp, "vol": 0.2, "whole_cents": True},
            {"instrument": "option", "action": "Sell", "option_type": "Put", "strike_price": 150.0, "quantity": 1,
             "expiration": exp, "vol": 0.2, "whole_cents": True}]
    g = _greeks(legs, 100.0, 0.2, 1)
    fd = (_value(legs, 100.5, 0.2, 1) - _value(legs, 99.5, 0.2, 1)) / 1.0
    assert abs(g["delta"] - fd) <= 0.5, (g["delta"], fd)
    floored = strategy.position_greeks(legs, 100.0, 0.2, ON)
    assert floored["delta"] == 0.0 and g["delta"] != 0.0


def test_no_option_legs_gives_none(monkeypatch):
    _fix_today(monkeypatch)
    assert _greeks([{"instrument": "stock", "action": "Buy", "quantity": 100}], 100.0, 0.3, 1) is None
