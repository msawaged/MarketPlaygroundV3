"""Same yardstick before and after launch (docs/feature_ideas.md 2026-12-06): practice calls are graded from the
split-and-dividend-adjusted history (total return), real-time calls from a raw live price (price change only). Every
outcome now also stores a total-return grade for both kinds (ret_tr / spy_ret_tr / dir_excess_tr), read within one
fetched history. A dividend paid mid-hold moves a real-time call's dir_excess_tr by its yield and leaves dir_excess
alone; the practice copy of the same call gets the same dir_excess_tr; no close after the checkpoint is read.
Reporting only: the official grade is unchanged."""
from __future__ import annotations

from array import array
from datetime import date, timedelta

import pytest

from backend.v4 import db, grader, market, research

TODAY = date(2026, 12, 5)
EX = "2026-10-15"  # DIV pays $2 on a $100 stock, ex-date Oct 15


def _days(a: str, b: str) -> list[str]:
    d, out = date.fromisoformat(a), []
    while d <= date.fromisoformat(b):
        if d.weekday() < 5:
            out.append(d.isoformat())
        d += timedelta(days=1)
    return out


DATES = _days("2026-09-01", "2026-12-04")
RAW = {"DIV": [100.0 if d < EX else 98.0 for d in DATES], "SPY": [500.0] * len(DATES), "GRO": [50.0] * len(DATES)}
# adjusted for splits AND dividends (what daily_closes returns): before the ex-date scaled down by 1 - 2/100
ADJ = {"DIV": [98.0] * len(DATES), "SPY": RAW["SPY"], "GRO": RAW["GRO"]}


@pytest.fixture(autouse=True)
def _env(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("MP_SQLITE_PATH", str(tmp_path / "t.db"))
    db.reset_for_tests()
    market.clear_cache()
    read_upto = {"max": ""}

    def closes(s):
        s = s.upper()
        if s not in ADJ:
            raise market.MarketDataError("no data")
        return list(DATES), list(ADJ[s])

    def ratio(s):
        s = s.upper()
        if s not in ADJ:
            raise market.MarketDataError("no data")
        return list(DATES), array("d", [a / r for a, r in zip(ADJ[s], RAW[s])])

    monkeypatch.setattr(market, "daily_closes", closes)
    monkeypatch.setattr(market, "dividend_ratio", ratio)
    monkeypatch.setattr(market, "today", lambda: TODAY)
    yield read_upto


def _call(bid, source, picks, entry="2026-10-01"):
    db.execute("INSERT INTO beliefs (id, user_id, text, norm_text, created_at, as_of_date, source, direction) "
               "VALUES (?,?,?,?,?,?,?,?)", (bid, "seed", "x", "x", entry + "T15:00:00+00:00", entry, source, "bullish"))
    for j, (tk, px, spy) in enumerate(picks):
        db.execute("INSERT INTO picks (id, belief_id, ticker, direction, entry_date, entry_price, spy_entry, final_rank) "
                   "VALUES (?,?,?,?,?,?,?,?)", (f"{bid}-{j}", bid, tk, "bullish", entry, px, spy, j))


def _o(pid, cp=30):
    return db.query_one("SELECT * FROM outcomes WHERE pick_id = ? AND checkpoint_days = ?", (pid, cp))


def test_total_return_reads_one_history_and_nothing_after_the_checkpoint():
    d, c = market.daily_closes("DIV")
    r = market.dividend_ratio("DIV")
    # practice: entry at the entry date's close, both ends adjusted alike -> the $2 dividend is in (flat = 0%)
    assert market.total_return(d, c, "2026-10-01", "2026-11-02") == pytest.approx(0.0)
    # real time: raw $100 paid on Oct 1, put on the adjusted scale with the ratio on that day (0.98)
    assert market.total_return(d, c, "2026-10-01", "2026-11-02", 100.0, 1.0, r) == pytest.approx(0.0)
    # bought after the ex-date: no dividend due, price change only
    assert market.total_return(d, c, "2026-10-20", "2026-11-02", 98.0, 1.0, r) == pytest.approx(0.0)
    # an eval date the history doesn't have, or an entry after it: no grade
    assert market.total_return(d, c, "2026-10-01", "2026-11-01") is None  # a Sunday
    assert market.total_return(d, c, "2026-11-03", "2026-11-02") is None
    assert market.total_return(d, c, "2026-10-01", "2026-11-02", 100.0) is None  # real time needs the ratio
    # the eval close is the eval date's own: changing every later close changes nothing
    later = [x if dd <= "2026-11-02" else 1e6 for dd, x in zip(d, c)]
    assert market.total_return(d, later, "2026-10-01", "2026-11-02", 100.0, 1.0, r) == pytest.approx(0.0)


def test_dividend_ratio_needs_a_key_and_agreeing_histories(monkeypatch):
    monkeypatch.undo()  # the real dividend_ratio
    market.clear_cache()
    monkeypatch.delenv("ALPACA_API_KEY", raising=False)
    with pytest.raises(market.MarketDataError):
        market.dividend_ratio("DIV")
    monkeypatch.setenv("ALPACA_API_KEY", "k")
    monkeypatch.setattr(market, "daily_closes", lambda s: (list(DATES), list(ADJ["DIV"])))
    monkeypatch.setattr(market, "_split_only_closes", lambda s: (list(DATES), list(RAW["DIV"])))
    d, r = market.dividend_ratio("DIV")
    assert r[0] == pytest.approx(0.98) and r[-1] == pytest.approx(1.0) and len(d) == len(DATES)
    # a split-only history newer than the adjusted one (last closes disagree) is refused, not mixed
    market.clear_cache()
    monkeypatch.setattr(market, "_split_only_closes", lambda s: (list(DATES), RAW["DIV"][:-1] + [90.0]))
    with pytest.raises(market.MarketDataError):
        market.dividend_ratio("DIV")


def test_grader_stores_total_return_beside_price_only_and_practice_agrees():
    # the same call made in real time (raw prices) and as practice (adjusted entry, no spy_entry)
    _call("rt", "seed_news", [("DIV", 100.0, 500.0), ("GRO", 50.0, 500.0)])
    _call("pr", "seed_backfill", [("DIV", 98.0, None), ("GRO", 50.0, None)])
    grader.grade()
    rt, pr = _o("rt-0"), _o("pr-0")
    assert rt["eval_date"] == "2026-11-02"
    assert rt["dir_excess"] == pytest.approx(-0.02)    # price only: the $2 dividend reads as a 2% loss
    assert rt["dir_excess_tr"] == pytest.approx(0.0)   # with it counted: flat, like the practice grade
    assert pr["dir_excess"] == pytest.approx(0.0) and pr["dir_excess_tr"] == pytest.approx(0.0)
    assert rt["spy_ret_tr"] == pytest.approx(0.0) and rt["ret_tr"] == pytest.approx(0.0)
    # a stock with no dividend: both bases agree
    assert _o("rt-1")["dir_excess_tr"] == pytest.approx(_o("rt-1")["dir_excess"])
    # the 7-day grade ended before the ex-date: the price never moved and no dividend was due, so 0%. (Price only
    # reads -2% here because this history was re-adjusted after the ex-date; one fetch per grade keeps TR immune.)
    assert _o("rt-0", 7)["dir_excess_tr"] == pytest.approx(0.0)


def test_backfill_fills_old_grades_once_and_remembers_tickers_it_cannot():
    _call("rt", "seed_news", [("DIV", 100.0, 500.0), ("GONE", 10.0, 500.0)])
    db.execute("INSERT INTO outcomes (pick_id, checkpoint_days, eval_date, price, ret, spy_ret, dir_excess, graded_at) "
               "VALUES ('rt-0', 30, '2026-11-02', 98, -0.02, 0, -0.02, 'x'), "
               "('rt-1', 30, '2026-11-02', 10, 0, 0, 0, 'x')")
    out = grader.backfill_tr()
    assert out["rows"] == 1 and out["skipped_now"] == 1
    assert _o("rt-0")["dir_excess_tr"] == pytest.approx(0.0)
    assert _o("rt-0")["dir_excess"] == pytest.approx(-0.02)  # the official grade is untouched
    again = grader.backfill_tr()
    assert again["tickers"] == 0 and again["rows"] == 0 and again["tickers_left"] == 0


def test_realtime_scores_report_both_bases_on_the_same_calls(monkeypatch):
    monkeypatch.setattr(research, "fixed_rules", lambda: {"app (current #1)": None})
    def belief(i, ex_top, ex_tr_top, filled=True):
        c0 = {"f": None, "ex": ex_top, "ex_tr": ex_tr_top if filled else None, "top": True, "miss": 0}
        c1 = {"f": None, "ex": 0.0, "ex_tr": 0.0, "top": False, "miss": 0}
        return {"date": (date(2026, 10, 1) + timedelta(days=i % 25)).isoformat(), "cands": [c0, c1]}
    # the #1 is a 3%-yield payer: price only it trails by 0.5 pts, with dividends counted it's level
    live = [belief(i, -0.005 + (0.01 if i % 2 else -0.01), 0.0 + (0.01 if i % 2 else -0.01)) for i in range(240)]
    live += [belief(1000 + i, 0.02, 0.02, filled=False) for i in range(10)]  # older grades not filled in yet
    for b in live:
        for c in b["cands"]:
            c["exa"] = c["ex"]
    out = research.realtime_scores({}, days_list=(30,), data={30: live}, min_n=200, min_dates=5)
    row = out["by_days"]["30"]
    assert row["tr_calls"] == 240
    tr = row["rules"]["app (current #1)"]["tr"]
    assert tr["n"] == 240
    assert tr["lift_px"] == pytest.approx(-0.0025, abs=1e-4)  # same 240 calls, price only (#1 minus the call's mean)
    assert tr["lift_tr"] == pytest.approx(0.0, abs=1e-4)
    assert tr["gap"] == pytest.approx(0.005, abs=1e-4)
    assert 0 <= tr["beat_px"] <= tr["beat_tr"] <= 1


def test_dividend_ratio_does_not_refetch_on_every_call_while_histories_disagree(monkeypatch):
    # SPY's ex-date morning, 2026-12-18: the disagreement lasts for hours, and each graded pick asks again
    monkeypatch.undo()  # the real dividend_ratio
    market.clear_cache()
    monkeypatch.setenv("ALPACA_API_KEY", "k")
    n = {"split": 0}

    def split_only(s):
        n["split"] += 1
        return list(DATES), list(RAW["SPY"])

    monkeypatch.setattr(market, "daily_closes", lambda s: (list(DATES), [c * 0.997 for c in ADJ["SPY"]]))
    monkeypatch.setattr(market, "_split_only_closes", split_only)
    for _ in range(5):
        with pytest.raises(market.MarketDataError):
            market.dividend_ratio("SPY")
    assert n["split"] == 1
    market._ratio_bad["SPY"] -= market.RATIO_BAD_TTL + 1  # tried again later, once the day's bar is in
    monkeypatch.setattr(market, "daily_closes", lambda s: (list(DATES), list(ADJ["SPY"])))
    assert market.dividend_ratio("SPY")[1][-1] == pytest.approx(1.0)
    assert n["split"] == 2
    market.clear_cache()


def test_one_failed_price_lookup_does_not_stop_the_grading_run(monkeypatch):
    _call("a", "seed_news", [("DIV", 100.0, 500.0), ("GRO", 50.0, 500.0)])
    real, busy = market.close_on_or_after, {"left": 1}

    def flaky(s, d):
        if s == "SPY" and busy["left"]:
            busy["left"] -= 1
            raise market.MarketDataError("bars SPY: HTTP 429")
        return real(s, d)

    monkeypatch.setattr(market, "close_on_or_after", flaky)
    first = grader.grade()
    assert first["errors"] == 1 and first["graded"] >= 1
    assert grader.grade()["graded"] == 1  # the one that failed is picked up by the next run
    assert _o("a-0", 7) and _o("a-0", 30) and _o("a-1", 7) and _o("a-1", 30)


def test_finished_picks_do_not_use_up_the_grading_limit():
    # 2026-12-18: the oldest 50,000 picks were read, finished or not, so the newest were never graded
    _call("old", "seed_news", [("DIV", 100.0, 500.0), ("GRO", 50.0, 500.0)], entry="2026-10-01")
    assert grader.grade()["graded"] == 4  # 7 and 30 days, two picks
    _call("new", "seed_news", [("GRO", 50.0, 500.0)], entry="2026-11-27")  # 7 days = Dec 4, before TODAY
    _call("early", "seed_news", [("GRO", 50.0, 500.0)], entry="2026-11-28")  # 7 days = TODAY: not due yet
    assert [p["id"] for p in grader._due_picks(2)] == ["new-0"]
    assert grader.grade(limit=2)["graded"] == 1 and _o("new-0", 7)
    assert grader._due_picks(2) == []
