"""'What if' grid on an open practice options trade (practice_options.scenarios): the whole trade re-priced at a few
stock prices, now and at expiration. The 0% 'now' cell must be the gain the Portfolio shows, the expiration column
must be the payoff less what it cost, and the moves must be sized to the trade's own volatility."""
from datetime import date

from backend.v4 import strategy
from backend.v4.practice_options import scenario_moves, scenarios, unit_value

OPEN = date(2026, 11, 16)
ON = date(2026, 12, 14)


def _legs(name, spot=100.0, vol=0.30, days=90):
    return strategy.build_trade(name, "XYZ", spot, vol, OPEN, days)["trade_legs"]


def _payoff(legs, s):
    total = 0.0
    for l in legs:
        sign = 1 if l["action"] == "Buy" else -1
        if l["instrument"] == "stock":
            total += sign * s * l["quantity"]
        else:
            k = l["strike_price"]
            iv = max(0.0, s - k) if l["option_type"].lower() == "call" else max(0.0, k - s)
            total += sign * iv * 100 * l["quantity"]
    return total


def test_now_at_zero_is_the_shown_gain_and_expiry_is_the_payoff():
    for name in ("Bull Call Spread", "Bear Put Spread", "Iron Condor", "Long Call", "Long Put", "Covered Call"):
        legs = _legs(name)
        entry = unit_value(legs, 100.0, 0.30, on=OPEN)
        n = 2
        sc = scenarios(legs, entry, 104.0, 0.30, ON, n)
        assert sc is not None, name
        zero = [r for r in sc["rows"] if r["move"] == 0.0]
        assert len(zero) == 1
        shown = round((unit_value(legs, 104.0, 0.30, on=ON) - entry) * n, 2)
        assert zero[0]["now"] == shown == sc["now"], (name, sc)
        for r in sc["rows"]:
            want = round((_payoff(legs, r["price"]) - entry) * n, 2)
            assert abs(r["expiry"] - want) <= 0.02 * n, (name, r, want)  # prices rounded to the cent


def test_rows_run_low_to_high_and_follow_the_trade_direction():
    legs = _legs("Long Call")
    entry = unit_value(legs, 100.0, 0.30, on=OPEN)
    sc = scenarios(legs, entry, 100.0, 0.30, ON, 1)
    moves = [r["move"] for r in sc["rows"]]
    assert moves == sorted(moves) and len(moves) == 7 and moves[3] == 0.0
    nows = [r["now"] for r in sc["rows"]]
    assert nows == sorted(nows)  # a long call gains as the stock rises
    put = _legs("Long Put")
    sc = scenarios(put, unit_value(put, 100.0, 0.30, on=OPEN), 100.0, 0.30, ON, 1)
    assert [r["now"] for r in sc["rows"]] == sorted([r["now"] for r in sc["rows"]], reverse=True)


def test_vol_shift_follows_vega_sign():
    long_call = _legs("Long Call")
    sc = scenarios(long_call, unit_value(long_call, 100.0, 0.30, on=OPEN), 100.0, 0.30, ON, 1)
    assert sc["vol_up"] > 0 > sc["vol_down"]
    condor = _legs("Iron Condor")  # short volatility
    sc = scenarios(condor, unit_value(condor, 100.0, 0.30, on=OPEN), 100.0, 0.30, ON, 1)
    assert sc["vol_up"] < 0 < sc["vol_down"]


def test_moves_scale_with_volatility_and_time():
    assert scenario_moves(0.30 * (7 / 365) ** 0.5) == [0.02, 0.05, 0.075]  # a one-week trade: small moves
    assert scenario_moves(0.30 * (90 / 365) ** 0.5) == [0.075, 0.15, 0.30]
    big = scenario_moves(0.90 * (365 / 365) ** 0.5)
    assert big == sorted(big) and big[-1] <= 0.50
    assert scenario_moves(0.0001) == [0.01, 0.02, 0.03]  # always increasing


def test_future_dividends_on_shares_count_at_expiration():
    legs = _legs("Covered Call")
    exp = next(l["expiration"] for l in legs if l["instrument"] == "option")
    legs = [dict(l, divs=[{"ex_date": "2027-01-10", "rate": 0.5}]) if l["instrument"] == "option"
            else dict(l, div_from=OPEN.isoformat()) for l in legs]
    assert exp > "2027-01-10"
    entry = unit_value(legs, 100.0, 0.30, on=OPEN)
    sc = scenarios(legs, entry, 100.0, 0.30, ON, 1)
    shares = sum(l["quantity"] for l in legs if l["instrument"] == "stock")
    assert sc["later_divs"] == round(0.5 * shares, 2)
    r = [x for x in sc["rows"] if x["move"] == 0.0][0]
    assert abs(r["expiry"] - round(_payoff(legs, 100.0) + 0.5 * shares - entry, 2)) <= 0.02


def test_none_without_options_or_price():
    assert scenarios([], 0.0, 100.0, 0.3, ON, 1) is None
    legs = _legs("Long Call")
    assert scenarios(legs, 100.0, 0.0, 0.3, ON, 1) is None
    assert scenarios(legs, 100.0, 100.0, 0.3, date(2030, 1, 1), 1) is None  # past expiration
