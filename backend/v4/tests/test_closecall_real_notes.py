"""Close Call: what a real (American, share-settled) spread would do that the cash-settled practice one doesn't."""
from datetime import date

from backend.v4 import yesno


def test_real_notes_name_the_question_strikes_and_payout():
    notes = yesno.real_trade_notes("NVDA", 182.5, 187.5, date(2026, 12, 18))
    text = " ".join(notes)
    assert len(notes) == 5
    assert "settle in cash at the official close" in notes[0] and "American-style" in notes[0]
    # YES = buy the lower call, sell the upper one; NO = buy the upper put, sell the lower one
    assert "YES sells the $187.50 call" in notes[1] and "Exercising your $182.50 call" in notes[1]
    assert "NO sells the $182.50 put" in notes[2] and "exercising your $187.50 put" in notes[2]
    assert "$500 payout" in notes[1] and "$500 payout" in notes[2]
    # between the strikes the long leg is auto-exercised and the short one expires
    assert "between $182.50 and $187.50 on Fri Dec 18" in notes[3]
    assert "owning 100 shares bought at $182.50" in notes[3] and "short 100 shares sold at $187.50" in notes[3]
    assert "5:30 pm ET" in notes[4] and "Pin risk" in notes[4]
    assert "ex-dividend on" not in text  # no dividend due: no ex-date named


def test_real_notes_name_the_ex_dividend_dates():
    divs = {"pv": 1.0, "legs": [], "dates": [(date(2026, 12, 14), 1.03, True)]}
    notes = yesno.real_trade_notes("XOM", 150, 155, date(2026, 12, 18), divs)
    assert "(XOM goes ex-dividend on Dec 14)" in notes[1]
    assert "owe the dividend" in notes[1]
    on_settle = yesno.real_trade_notes("SPY", 675, 676, date(2026, 12, 18),
                                       {"pv": 1.9, "dates": [(date(2026, 12, 18), 1.9, False)]})
    assert "ex-dividend on Dec 18, the day this settles" in on_settle[1]
    assert "$100 payout" in on_settle[1]
