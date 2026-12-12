"""Practice options: what closing a trade would get on the listed quotes, beside the practice mark."""
from datetime import date

from backend.v4 import practice_options as po

EXP = "2027-01-15"
D = date(2027, 1, 15)


def _leg(action, kind, k, q=1):
    return {"action": action, "instrument": "option", "option_type": kind, "strike_price": k, "expiration": EXP,
            "quantity": q}


def _row(kind, k, bid, ask, exp=D):
    return {"type": kind, "strike": k, "expiration": exp, "bid": bid, "ask": ask}


def test_spread_sells_long_at_bid_and_buys_short_at_ask():
    legs = [_leg("Buy", "Call", 100), _leg("Sell", "Call", 110)]
    chain = [_row("call", 100, 5.00, 5.20), _row("call", 110, 1.00, 1.10), _row("put", 100, 3.0, 3.2)]
    # mark $410 a unit, opened at $300, $300 set aside; 2 contracts
    got = po.exit_from_chain(legs, chain, 104.0, 2, 410.0, 300.0, 300.0)
    assert got["natural"] == (5.00 - 1.10) * 100 * 2      # 780
    assert got["mid"] == (5.10 - 1.05) * 100 * 2          # 810
    assert got["mark"] == 820.0
    assert got["cost"] == 40.0                            # 820 - 780
    assert got["gain_natural"] == 180.0 and got["gain_mid"] == 210.0 and got["gain_mark"] == 220.0
    assert not got["wide"]
    assert [l["strike"] for l in got["legs"]] == [100, 110]


def test_short_put_and_shares_and_dividends():
    legs = [{"action": "Buy", "instrument": "stock", "quantity": 100}, _leg("Sell", "Call", 55)]
    chain = [_row("call", 55, 0.80, 0.90)]
    got = po.exit_from_chain(legs, chain, 50.0, 1, 4915.0, 4900.0, 4900.0, cash_unit=25.0)
    assert got["natural"] == 25.0 + 5000.0 - 90.0
    assert got["gain_natural"] == 35.0


def test_gain_never_below_losing_what_was_set_aside():
    legs = [_leg("Sell", "Put", 90)]
    chain = [_row("put", 90, 30.0, 40.0)]
    got = po.exit_from_chain(legs, chain, 60.0, 1, -3000.0, 200.0, 1000.0)
    assert got["gain_natural"] == -1000.0
    assert not got["wide"]  # a $10 gap on a $35 mid is under half of it

def test_wide_and_missing_quotes():
    legs = [_leg("Buy", "Call", 100)]
    assert po.exit_from_chain(legs, [_row("call", 105, 1, 2)], 100.0, 1, 150.0, 100.0, 100.0) is None   # not listed
    assert po.exit_from_chain(legs, [_row("call", 100, 0, 0)], 100.0, 1, 150.0, 100.0, 100.0) is None   # no ask
    assert po.exit_from_chain(legs, [_row("call", 100, 1.0, 1.1, exp=date(2027, 1, 22))], 100.0, 1, 150.0, 100.0,
                              100.0) is None   # another expiry
    no_bid = po.exit_from_chain(legs, [_row("call", 100, 0, 0.5)], 100.0, 1, 30.0, 100.0, 100.0)
    assert no_bid["wide"] and no_bid["natural"] == 0.0
    tight = po.exit_from_chain(legs, [_row("call", 100, 1.0, 1.1)], 100.0, 1, 105.0, 100.0, 100.0)
    assert not tight["wide"]
