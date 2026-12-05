"""Risk-neutral chances for an open practice options trade (strategy.position_odds): the idea card's odds, from
today's price and days left, measured against what was paid to open it."""
import math
from datetime import date, timedelta

from backend.v4 import strategy
from backend.v4.strategy import RISK_FREE, _ncdf, expiry_odds, position_odds

AS_OF = date(2026, 12, 4)


def _d2(spot, k, t, vol):
    sq = vol * math.sqrt(t)
    return (math.log(spot / k) + (RISK_FREE + 0.5 * vol * vol) * t) / sq - sq


def _entry(legs, spot):
    """One unit's value at the open, stored the practice way: bought legs +, sold legs -, stock at spot."""
    v = 0.0
    for l in legs:
        sign = 1 if l["action"] == "Buy" else -1
        v += sign * (spot * l.get("quantity", 100) if l["instrument"] == "stock" else l["est_premium"] * 100 * l["quantity"])
    return v


def test_fresh_trade_matches_the_idea_card():
    for name in ("Bull Call Spread", "Bear Put Spread", "Iron Condor", "Long Call", "Cash-Secured Put", "Covered Call"):
        tr = strategy.build_trade(name, "XYZ", 100.0, 0.32, AS_OF, 60)
        legs = tr["trade_legs"]
        card = expiry_odds(tr, 100.0, AS_OF)
        mine = position_odds(legs, _entry(legs, 100.0), 100.0, 0.32, AS_OF)
        assert abs(card["gain"] - mine["gain"]) <= 0.2, name
        assert (card["full_gain"] is None) == (mine["full_gain"] is None), name
        if card["full_gain"] is not None:
            assert abs(card["full_gain"] - mine["full_gain"]) <= 0.2, name
        if card["full_loss"]:
            assert abs(card["full_loss"] - (mine["full_loss"] or 0)) <= 0.2, name


def test_after_a_rise_a_call_spread_is_more_likely_to_gain_and_the_gain_is_on_what_was_paid():
    tr = strategy.build_trade("Bull Call Spread", "XYZ", 100.0, 0.30, AS_OF, 60)
    legs = tr["trade_legs"]
    entry = _entry(legs, 100.0)
    later = AS_OF + timedelta(days=20)
    o0 = position_odds(legs, entry, 100.0, 0.30, AS_OF)
    o1 = position_odds(legs, entry, 108.0, 0.30, later)
    assert o1["gain"] > o0["gain"] and o1["days"] == o0["days"] - 20
    # breakeven is still the lower strike plus the debit paid at the open, not today's price
    lo = min(l["strike_price"] for l in legs)
    assert abs(o1["break_even"][0] - (lo + entry / 100)) < 0.01
    t = o1["days"] / 365.0
    assert abs(o1["gain"] - round(100 * _ncdf(_d2(108.0, lo + entry / 100, t, 0.30)), 1)) <= 0.1


def test_dollars_scale_with_contracts_and_credit_trades_work():
    tr = strategy.build_trade("Bull Put Spread", "XYZ", 100.0, 0.30, AS_OF, 45)
    legs = tr["trade_legs"]
    entry = _entry(legs, 100.0)
    assert entry < 0  # a credit
    o = position_odds(legs, entry, 100.0, 0.30, AS_OF, contracts=3)
    assert abs(o["max_gain_usd"] - round(-entry * 3, 2)) < 0.02
    ks = sorted(l["strike_price"] for l in legs)
    assert abs(o["max_loss_usd"] - round(((ks[1] - ks[0]) * 100 + entry) * 3, 2)) < 0.02
    assert 50 < o["gain"] < 100 and o["full_gain"] > 0 and o["full_loss"] > 0


def test_stock_legs_count_from_the_open_price():
    tr = strategy.build_trade("Protective Put", "XYZ", 100.0, 0.30, AS_OF, 60)
    legs = tr["trade_legs"]
    entry = _entry(legs, 100.0)
    o = position_odds(legs, entry, 90.0, 0.30, AS_OF + timedelta(days=10))
    assert o["full_gain"] is None and o["max_gain_usd"] is None  # shares: unlimited upside
    k = [l["strike_price"] for l in legs if l["instrument"] == "option"][0]
    assert abs(o["max_loss_usd"] - round(entry - k * 100, 2)) < 0.02  # floor = put strike, on what was paid


def test_per_leg_vols_are_used_and_nothing_on_expiry_day():
    legs = [{"action": "Buy", "instrument": "option", "option_type": "Call", "strike_price": 95.0, "quantity": 1,
             "expiration": "2027-01-15", "vol": 0.34},
            {"action": "Sell", "instrument": "option", "option_type": "Call", "strike_price": 105.0, "quantity": 1,
             "expiration": "2027-01-15", "vol": 0.28}]
    o = position_odds(legs, 500.0, 100.0, 0.30, AS_OF)
    assert o["skew"] and o["per_leg_vols"]
    assert position_odds(legs, 500.0, 100.0, 0.30, date(2027, 1, 15)) is None
    assert position_odds([], 0.0, 100.0, 0.3, AS_OF) is None


def test_gain_side_names_where_the_stock_has_to_end():
    side = lambda name: position_odds(*(lambda tr: (tr["trade_legs"], _entry(tr["trade_legs"], 100.0)))(
        strategy.build_trade(name, "XYZ", 100.0, 0.3, AS_OF, 60)), 100.0, 0.3, AS_OF)["gain_side"]
    assert side("Long Call") == "above"
    assert side("Bear Put Spread") == "below"
    assert side("Iron Condor") == "between"
    assert side("Long Straddle") == "outside"
