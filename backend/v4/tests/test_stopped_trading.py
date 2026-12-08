"""A company bought out or delisted stops trading and its history just ends, so a later checkpoint had no close and the
pick was never graded (ROKU after the Fox deal closed in Nov 2026: 8 real-time picks sat ungraded). That is survivorship
bias in the real-time record. Now such a pick is graded at its last close, held as cash from then, while the S&P runs
on to the checkpoint (the CRSP delisting-return idea). Only when the history ends 3+ weeks before the S&P's AND Alpaca
no longer lists the stock: a quiet stretch or a stock still listed waits, as before. No close after the checkpoint is
read, and the official grade formula is unchanged."""
from __future__ import annotations

from datetime import date, timedelta

import pytest

from backend.v4 import db, grader, market, research

TODAY = date(2026, 12, 8)


def _days(a: str, b: str) -> list[str]:
    d, out = date.fromisoformat(a), []
    while d <= date.fromisoformat(b):
        if d.weekday() < 5:
            out.append(d.isoformat())
        d += timedelta(days=1)
    return out


SPY_D = _days("2026-09-01", "2026-12-07")
HIST = {
    "SPY": (SPY_D, [500.0 + i for i in range(len(SPY_D))]),        # rises 1 a day
    "GONE": (_days("2026-09-01", "2026-11-05"), None),             # bought out: last trade Nov 5
    "QUIET": (_days("2026-09-01", "2026-11-05"), None),            # no trades since, but still listed
    "PAUSE": (_days("2026-09-01", "2026-11-25"), None),            # ended under 3 weeks ago
}
HIST = {k: (d, c if c is not None else [100.0] * (len(d) - 1) + [120.0]) for k, (d, c) in HIST.items()}
LISTED = {"QUIET", "PAUSE", "SPY"}


@pytest.fixture(autouse=True)
def _env(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("MP_SQLITE_PATH", str(tmp_path / "t.db"))
    db.reset_for_tests()
    market.clear_cache()

    def closes(s):
        s = s.upper()
        if s not in HIST:
            raise market.MarketDataError("no data")
        return list(HIST[s][0]), list(HIST[s][1])

    monkeypatch.setattr(market, "daily_closes", closes)
    monkeypatch.setattr(market, "dividend_ratio", lambda s: (_ for _ in ()).throw(market.MarketDataError("x")))
    monkeypatch.setattr(market, "asset_info", lambda s: {"symbol": s, "tradable": True} if s.upper() in LISTED else None)
    monkeypatch.setattr(market, "today", lambda: TODAY)


def _call(bid, tk, entry, direction="bullish", px=100.0, spy=None):
    spy = spy if spy is not None else HIST["SPY"][1][HIST["SPY"][0].index(entry)]
    db.execute("INSERT INTO beliefs (id, user_id, text, norm_text, created_at, as_of_date, source, direction) "
               "VALUES (?,?,?,?,?,?,?,?)", (bid, "seed", "x", "x", entry + "T15:00:00+00:00", entry, "seed_news", direction))
    db.execute("INSERT INTO picks (id, belief_id, ticker, direction, entry_date, entry_price, spy_entry, final_rank) "
               "VALUES (?,?,?,?,?,?,?,?)", (f"{bid}-0", bid, tk, direction, entry, px, spy, 0))


def _o(pid, cp):
    return db.query_one("SELECT * FROM outcomes WHERE pick_id = ? AND checkpoint_days = ?", (pid, cp))


def test_stopped_trading_needs_a_long_gap_and_no_listing():
    d = HIST["GONE"][0]
    assert market.stopped_trading("GONE", d) == "2026-11-05"
    assert market.stopped_trading("QUIET", d) is None                       # still listed: just quiet
    assert market.stopped_trading("GONE", HIST["PAUSE"][0]) is None         # history ended under 3 weeks ago
    assert market.stopped_trading("GONE", d, date(2026, 11, 3)) is None     # checkpoint before the last trade
    assert market.stopped_trading("GONE", []) is None


def test_a_bought_out_stock_is_graded_at_its_last_close_while_the_sp_runs_on():
    _call("up", "GONE", "2026-11-02")                      # bullish at $100; deal paid $120 (last close Nov 5)
    _call("dn", "GONE", "2026-11-02", direction="bearish")
    out = grader.grade()
    assert out["stopped_trading"] == 4                     # grades written: 7 and 30 days, two picks
    o = _o("up-0", 7)
    spy_d, spy_c = HIST["SPY"]
    i0, i1 = spy_d.index("2026-11-02"), spy_d.index("2026-11-09")
    assert o["eval_date"] == "2026-11-09"                   # the checkpoint's date, the S&P's close that day
    assert o["stopped_on"] == "2026-11-05"
    assert o["price"] == pytest.approx(120.0) and o["ret"] == pytest.approx(0.20)
    assert o["spy_ret"] == pytest.approx(spy_c[i1] / spy_c[i0] - 1)
    assert o["dir_excess"] == pytest.approx(0.20 - (spy_c[i1] / spy_c[i0] - 1))
    assert _o("dn-0", 7)["dir_excess"] == pytest.approx(-o["dir_excess"])
    # 30 days: the same cash, the S&P further on; the 90-day checkpoint isn't due yet
    o30 = _o("up-0", 30)
    assert o30["eval_date"] == "2026-12-02" and o30["ret"] == pytest.approx(0.20)
    assert o30["spy_ret"] > o["spy_ret"]
    assert _o("up-0", 90) is None
    # graded once: a second run adds nothing
    assert grader.grade()["graded"] == 0


def test_a_still_listed_or_recently_paused_stock_waits_and_a_call_after_the_last_trade_is_never_graded():
    _call("q", "QUIET", "2026-11-02")
    _call("p", "PAUSE", "2026-11-20", spy=HIST["SPY"][1][HIST["SPY"][0].index("2026-11-20")])
    _call("late", "GONE", "2026-11-06", spy=HIST["SPY"][1][HIST["SPY"][0].index("2026-11-06")])
    out = grader.grade()
    assert out["stopped_trading"] == 0 and out["graded"] == 0
    assert _o("q-0", 7) is None and _o("p-0", 7) is None and _o("late-0", 7) is None


def test_survivorship_counts_real_time_picks_graded_at_their_last_price():
    _call("up", "GONE", "2026-11-02")
    _call("q", "QUIET", "2026-11-02")
    grader.grade()
    sv = research.survivorship(today=TODAY)
    assert sv["realtime"]["7"] == {"due": 2, "graded": 1, "missing": 1, "stopped": 1}
    assert sv["realtime"]["30"] == {"due": 2, "graded": 1, "missing": 1, "stopped": 1}
