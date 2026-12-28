"""Close Call: YES + NO together vs the payout valued today (put-call parity), as shown under "How the odds work"."""
import math

from backend.v4 import yesno
from backend.v4.strategy import RISK_FREE


def test_pair_matches_discounted_payout():
    years = 12 / 365
    today = 1000 * math.exp(-RISK_FREE * years)
    yes = 541.63
    no = round(today - yes, 2)
    p = yesno.pair_value(yes, no, 1000.0, years)
    assert p is not None
    assert p["total"] == round(yes + no, 2)
    assert p["payout_today"] == round(today, 2) == 998.69
    assert p["payout"] == 1000.0 and p["rate"] == RISK_FREE


def test_pair_absent_when_prices_dont_add_up():
    # a clamp (each side at least $1) or a floor breaks parity: make no claim
    assert yesno.pair_value(999.0, 1.0, 1000.0, 30 / 365) is None
    assert yesno.pair_value(None, 400.0, 1000.0, 0.1) is None
    assert yesno.pair_value(500.0, 400.0, 0.0, 0.1) is None


def test_pair_tolerates_cent_rounding():
    years = 40 / 365
    today = 500 * math.exp(-RISK_FREE * years)
    assert yesno.pair_value(250.01, round(today - 250.01, 2) + 0.02, 500.0, years) is not None


def test_pair_on_the_screens_example():
    # SPY $670/$680, 12 days: YES $541.63 + NO $457.06 = $998.69 = $1,000 valued today
    q_yes, q_no, width, years = 541.63, 457.06, 1000.0, 12 / 365
    p = yesno.pair_value(q_yes, q_no, width, years)
    assert p["total"] == 998.69 and p["payout_today"] == 998.69
