"""'How much risk you hold': beta, concentration and volatility of the practice account's current holdings."""
import math
import random
from datetime import date, timedelta

import pytest

from backend.v4 import risk

N = 260
DATES = [(date(2025, 11, 3) + timedelta(days=k)).isoformat() for k in range(N)]


def _closes(rets, start=100.0):
    out = [start]
    for r in rets:
        out.append(out[-1] * (1 + r))
    return out


rng = random.Random(7)
SPY_R = [rng.gauss(0.0004, 0.01) for _ in range(N - 1)]
IDIO = [rng.gauss(0, 0.004) for _ in range(N - 1)]
SERIES = {
    "SPY": (DATES, _closes(SPY_R, 600.0)),
    "HI": (DATES, _closes([2 * m for m in SPY_R])),             # beta exactly 2
    "LO": (DATES, _closes([0.5 * m + e for m, e in zip(SPY_R, IDIO)])),  # beta ~0.5, own news on top
    "NEW": (DATES[-60:], _closes([0.01] * 59)),                 # listed 3 months ago: too little history
}


def bars(t):
    if t not in SERIES:
        raise KeyError(t)
    return SERIES[t]


def _pf(positions, total, cash, opts=()):
    return {"account": {"total_value": total, "cash_balance": cash}, "positions": list(positions),
            "option_positions": list(opts)}


def test_account_beta_is_the_value_weighted_sum_with_cash_at_zero():
    pf = _pf([{"ticker": "HI", "market_value": 30000, "position_type": "long"},
              {"ticker": "LO", "market_value": 20000, "position_type": "long"}], 100000, 50000)
    r = risk.measure(pf, bars)
    hi = next(x for x in r["rows"] if x["ticker"] == "HI")
    lo = next(x for x in r["rows"] if x["ticker"] == "LO")
    assert hi["beta"] == 2.0 and hi["weight"] == 30.0
    assert 0.4 < lo["beta"] < 0.6
    assert r["beta"] == pytest.approx(0.3 * 2.0 + 0.2 * lo["beta"], abs=0.01)
    # the headline is the table as shown, added up
    assert r["beta"] == round(sum(x["weight"] / 100 * x["beta"] for x in r["rows"]), 2)
    # "if the S&P fell 10%": beta x -10% x account
    assert r["shock_usd"] == round(r["beta"] * -0.10 * 100000)
    assert r["cash_pct"] == 50.0 and r["measured_pct"] == 50.0 and r["unmeasured"] == []
    # concentration: 30k and 20k -> 50^2 / (30^2 + 20^2) = 1.9 equal-sized holdings; largest 30% of the account
    assert r["effective_n"] == 1.9 and r["largest"] == {"ticker": "HI", "kind": "long", "pct": 30.0}
    # volatility of today's mix replayed, half in cash: about 0.7x the S&P's (mostly market moves), far below HI's
    assert r["vol"] is not None and r["vol_days"] >= risk.MIN_RETURNS
    assert 0.6 < r["vol"] / r["spy_vol"] < 0.8 and r["vol"] < hi["vol"]


def test_short_counts_against_the_market_and_short_history_is_not_guessed():
    pf = _pf([{"ticker": "HI", "market_value": 10000, "position_type": "short"},
              {"ticker": "NEW", "market_value": 5000, "position_type": "long"}], 100000, 85000)
    r = risk.measure(pf, bars)
    assert r["beta"] == pytest.approx(-0.2, abs=1e-9)   # -10% weight x beta 2
    new = next(x for x in r["rows"] if x["ticker"] == "NEW")
    assert new["beta"] is None and new["vol"] is None   # never a made-up 1.0
    assert r["unmeasured"] == ["NEW"] and r["measured_pct"] == 10.0


def test_options_count_in_size_not_in_beta_and_empty_accounts_show_nothing():
    pf = _pf([{"ticker": "HI", "market_value": 10000, "position_type": "long"}], 100000, 80000,
             opts=[{"ticker": "LO", "structure": "call spread", "value": 10000}])
    r = risk.measure(pf, bars)
    assert r["options_pct"] == 10.0 and r["holdings"] == 2 and r["beta"] == 0.2
    assert r["effective_n"] == 2.0
    assert risk.measure(_pf([], 100000, 100000), bars) is None
    # market data down: rows still show, nothing measured, no crash
    r = risk.measure(_pf([{"ticker": "HI", "market_value": 10000}], 100000, 90000), lambda t: 1 / 0)
    assert r["beta"] is None and r["shock_usd"] is None and r["vol"] is None and r["unmeasured"] == ["HI"]


def test_stats_matches_a_textbook_beta():
    spy = dict(zip(DATES[1:], SPY_R))
    st = risk.stats({d: 1.5 * x for d, x in spy.items()}, spy)
    assert st["beta"] == 1.5
    sd = math.sqrt(sum((x - sum(SPY_R) / len(SPY_R)) ** 2 for x in SPY_R) / (len(SPY_R) - 1))
    assert st["vol"] == round(1.5 * sd * math.sqrt(252) * 100, 1)
    assert risk.stats(dict(list(spy.items())[:50]), spy) is None
