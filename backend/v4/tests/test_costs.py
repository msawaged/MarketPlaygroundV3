"""After costs: quoted spreads (costs.py) and the live forward test net of them, on planted quotes."""
from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from backend.v4 import brain, costs, db, market
from backend.v4.tests.test_record import _add

NOW = datetime(2026, 12, 18, 20, 0, tzinfo=market.NY)


@pytest.fixture(autouse=True)
def _db(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("MP_SQLITE_PATH", str(tmp_path / "t.db"))
    db.reset_for_tests()
    yield


def _plant(spreads):
    db.executemany("INSERT INTO quoted_spreads (ticker, slot, spread, read_at) VALUES (?,?,?,?)",
                   [(t, "2026-12-07", s, "x") for t, s in spreads.items()])


def test_moments_are_midday_on_trading_days_and_already_over():
    s = costs.slots(NOW)
    assert [t.strftime("%Y-%m-%d %H") for t in s] == ["2026-11-05 11", "2026-11-20 14", "2026-12-07 11"]  # Dec 5: a Saturday
    assert costs.slots(s[-1] + timedelta(minutes=10))[-1] == s[-2]  # SIP history needs 15+ minutes
    assert all(market._is_session(t.date()) for t in costs.slots(NOW.replace(year=2027)))


def test_spread_needs_a_real_two_sided_quote():
    assert costs.spread(99.5, 100.5) == pytest.approx(0.01)
    assert costs.spread(10, 10) == 0.0
    for bid, ask in ((0, 10), (10, 0), (10, 9.9), (1, 1000), (None, 5)):
        assert costs.spread(bid, ask) is None


def test_quote_takes_the_newest_usable_quote_and_stops_on_a_refusal(monkeypatch):
    seen = {}

    class R:
        def __init__(self, code, body=None):
            self.status_code, self._b, self.text = code, body, "no"

        def json(self):
            return self._b

    def get(url, headers=None, params=None, timeout=None):
        seen.update(params)
        return get.r
    monkeypatch.setattr(market._session, "get", get)
    at = costs.slots(NOW)[-1]
    get.r = R(200, {"quotes": {"AAA": [{"bp": 0, "ap": 5}, {"bp": 99.5, "ap": 100.5}, {"bp": 1, "ap": 1}]}})
    assert costs._quote("AAA", at) == pytest.approx(0.01)
    assert (seen["end"], seen["start"], seen["sort"], seen["feed"]) == ("2026-12-07T16:00:00Z", "2026-12-07T15:30:00Z", "desc", "sip")
    get.r = R(200, {"quotes": None})
    assert costs._quote("AAA", at) is None
    get.r = R(422)
    assert costs._quote("AAA", at) is None
    get.r = R(429)
    with pytest.raises(costs.Refused):
        costs._quote("AAA", at)


def test_hourly_reads_spy_then_number_ones_first_and_resumes(monkeypatch):
    _add("a", "seed_news", [("bullish", 0.05, 0.01), ("bullish", 0.02, 0.01)])     # T0 is the #1, T1 the other
    _add("old", "seed_backfill", [("bullish", 0.05, 0.01)] * 4)                      # practice: T2, T3 never asked for
    asked = []

    def quote(t, at):
        if len(asked) == 4 and not quote.ok:
            raise costs.Refused("HTTP 429")
        asked.append((t, at.date().isoformat()))
        return None if t == "T1" else 0.001
    quote.ok = False
    out = costs.hourly(quote, NOW, pause=0)
    assert asked == [("SPY", "2026-12-07"), ("T0", "2026-12-07"), ("T1", "2026-12-07"), ("SPY", "2026-11-20")]
    assert out == {"error": "HTTP 429", "read": 4, "no_quote": 1, "left": 5}
    quote.ok = True
    assert costs.hourly(quote, NOW, pause=0)["left"] == 0 and len(asked) == 9 == len(set(asked))
    assert costs.hourly(quote, NOW, pause=0)["read"] == 0
    assert costs.spreads() == {"SPY": 0.001, "T0": 0.001}  # no quote is unknown, not free


def test_spread_is_the_median_of_the_newest_three():
    db.executemany("INSERT INTO quoted_spreads (ticker, slot, spread, read_at) VALUES (?,?,?,?)",
                   [("A", "2026-11-05", 0.9, "x"), ("A", "2026-11-20", 0.01, "x"), ("A", "2026-12-07", 0.03, "x"), ("A", "2026-12-21", 0.02, "x")])
    assert costs.spreads()["A"] == pytest.approx(0.02)


def test_forward_test_after_costs():
    _add("a", "seed_news", [("bullish", 0.05, 0.01), ("bullish", 0.02, 0.01)])
    _add("b", "seed_news", [("bearish", 0.03, -0.01), ("bearish", -0.06, -0.01)], day="2026-11-04")
    before = brain._forward()["by_days"]["7"]
    assert "net" not in before                                                      # nothing measured: no block
    _plant({"T0": 0.01, "T1": 0.002, "SPY": 0.00001})
    f = brain._forward()["by_days"]["7"]
    n = f.pop("net")
    assert f == before                                                              # the shown record doesn't move
    assert n["cover"] == 1 and n["calls"] == 2 and n["cost"] == 0.01 and n["cost_avg"] == 0.006
    assert n["gross_lift"] == pytest.approx(f["lift"], abs=1e-4)
    assert n["lift"] == pytest.approx(n["gross_lift"] - 0.004, abs=1e-5)             # the #1 pays 1.0%, the average idea 0.6%
    assert n["top_avg"] == pytest.approx(n["gross_avg"] - 0.01, abs=1e-5)
    assert n["spy"] == 0.00001


def test_an_unmeasured_stock_lowers_the_cover_not_the_cost():
    _add("a", "seed_news", [("bullish", 0.05, 0.01), ("bullish", 0.02, 0.01)])
    _add("b", "seed_news", [("bullish", 0.05, 0.01)] * 3)
    _plant({"T0": 0.01, "T1": 0.002, "T2": None})
    assert brain._forward()["by_days"]["7"]["net"] == {"calls": 1, "cover": 0.5}
