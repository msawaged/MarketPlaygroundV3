"""'After you sold': what each sold practice stock did next vs the S&P 500, and the gain / loss tally of sales."""
from datetime import date, timedelta

from backend.v4 import after_sale

DATES = ["2026-11-09", "2026-11-10", "2026-11-11", "2026-11-12", "2026-11-13", "2026-11-16"]  # Mon..Fri, Mon
STOCK = [100.0, 102.0, 104.0, 99.0, 110.0, 112.2]
SPY = [600.0, 606.0, 612.0, 618.0, 630.0, 624.0]


def test_starts_at_the_sale_days_close_and_runs_to_the_latest_close():
    # sold Tue 2pm ET: from Tuesday's close (102) to Monday's (112.2): +10.0%; S&P 606 -> 624 = +3.0%
    a = after_sale.since_sale("2026-11-10T19:00:00+00:00", DATES, STOCK, DATES, SPY, today=date(2026, 11, 16))
    assert a == {"from": "2026-11-10", "to": "2026-11-16", "days": 6, "stock_pct": 10.0, "spy_pct": 3.0,
                 "vs_spy": 7.0, "final": False}
    # sold Tue 8am ET, before the open: it went at Monday's price, so from Monday's close
    a = after_sale.since_sale("2026-11-10T13:00:00+00:00", DATES, STOCK, DATES, SPY, today=date(2026, 11, 16))
    assert a["from"] == "2026-11-09"
    # Saturday sale: from Friday's close
    a = after_sale.since_sale("2026-11-14T15:00:00+00:00", DATES, STOCK, DATES, SPY, today=date(2026, 11, 16))
    assert a["from"] == "2026-11-13" and a["to"] == "2026-11-16" and a["stock_pct"] == 2.0 and a["spy_pct"] == -1.0


def test_nothing_until_a_close_after_the_sale_day():
    # sold Monday 11am: Monday's close is the start, no later close yet
    assert after_sale.since_sale("2026-11-16T16:00:00+00:00", DATES, STOCK, DATES, SPY, today=date(2026, 11, 16)) is None
    assert after_sale.since_sale(None, DATES, STOCK, DATES, SPY) is None
    assert after_sale.since_sale("2026-11-10T19:00:00+00:00", DATES, STOCK, [], [], today=date(2026, 11, 16)) is None


def test_freezes_ninety_days_after_the_sale_and_never_reads_later_closes():
    start = date(2026, 1, 5)
    dates = [(start + timedelta(days=k)).isoformat() for k in range(200)]
    closes = [100.0 + k for k in range(200)]
    spy = [500.0] * 200
    a = after_sale.since_sale("2026-01-05T18:00:00+00:00", dates, closes, dates, spy, today=start + timedelta(days=150))
    assert a["to"] == (start + timedelta(days=90)).isoformat() and a["final"] is True
    assert a["stock_pct"] == 90.0 and a["spy_pct"] == 0.0 and a["vs_spy"] == 90.0


def test_vs_spy_is_the_gap_of_the_moves_as_shown():
    # stock +1.04% -> 1.0, S&P +0.05% -> 0.1 (rounded half up after float noise is irrelevant): gap shown 0.9
    a = after_sale.since_sale("2026-11-09T19:00:00+00:00", ["2026-11-09", "2026-11-10"], [100.0, 101.04],
                              ["2026-11-09", "2026-11-10"], [1000.0, 1000.6], today=date(2026, 11, 10))
    assert a["stock_pct"] == 1.0 and a["spy_pct"] == 0.1 and a["vs_spy"] == 0.9


def _sold(pnl, vs, short=False, cost=True):
    return {"kind": "shares", "position_type": "short" if short else "long", "pnl": pnl if cost else None,
            "after": {"vs_spy": vs} if vs is not None else None}


def test_tally_counts_gains_and_losses_and_needs_ten_sales_for_averages():
    closed = [_sold(50, 4.0), _sold(20, 2.0), _sold(-30, -1.0), _sold(0.0, None), _sold(10, 1.0, short=True),
              _sold(None, 3.0, cost=False), {"kind": "options", "pnl": 100}]
    positions = [{"position_type": "long", "unrealized_pnl": -12}, {"position_type": "long", "unrealized_pnl": 5},
                 {"position_type": "short", "unrealized_pnl": -3}]
    t = after_sale.tally(closed, positions)
    assert (t["sold"], t["sold_gain"], t["sold_loss"], t["even"]) == (4, 2, 1, 1)  # shorts, options, no-cost left out
    assert (t["open_gain"], t["open_loss"]) == (1, 1)
    assert t["measured"] == 3 and t["winners_after"] is None and t["losers_after"] is None  # under 10: no averages
    many = [_sold(10, 2.0)] * 4 + [_sold(-10, -1.0)] * 3 + [_sold(-10, -3.0)] * 2 + [_sold(5, 1.0)] * 1
    t = after_sale.tally(many, [])
    assert t["measured"] == 10 and t["winners_n"] == 5 and t["losers_n"] == 5
    assert t["winners_after"] == 1.8 and t["losers_after"] == -1.8
    assert after_sale.tally([_sold(10, 1.0, short=True)], []) is None


def test_attach_reads_only_share_sales_and_caps_lookups():
    calls = []

    def bars(sym):
        calls.append(sym)
        if sym == "BAD":
            raise RuntimeError("no data")
        return DATES, (SPY if sym == "SPY" else STOCK)

    closed = [{"kind": "shares", "id": "1", "ticker": "nvda", "position_type": "long", "pnl": 20.0,
               "closed_at": "2026-11-10T19:00:00+00:00"},
              {"kind": "shares", "id": "2", "ticker": "BAD", "position_type": "long", "pnl": -5.0,
               "closed_at": "2026-11-10T19:00:00+00:00"},
              {"kind": "options", "id": "3", "ticker": "AAPL", "pnl": 1.0, "closed_at": "2026-11-10T19:00:00+00:00"}]
    p = after_sale.attach({"closed_trades": closed, "positions": []}, bars=bars, today=date(2026, 11, 16))
    assert closed[0]["after"]["stock_pct"] == 10.0 and closed[1]["after"] is None and "after" not in closed[2]
    assert sorted(calls) == ["BAD", "NVDA", "SPY"]
    assert p["after_sale"]["sold"] == 2 and p["after_sale"]["measured"] == 1
    lots = [{"kind": "shares", "id": str(k), "ticker": f"T{k}", "position_type": "long", "pnl": 1.0,
             "closed_at": "2026-11-10T19:00:00+00:00"} for k in range(after_sale.MAX_TICKERS + 3)]
    calls.clear()
    after_sale.attach({"closed_trades": lots, "positions": []}, bars=bars, today=date(2026, 11, 16))
    assert len(calls) == after_sale.MAX_TICKERS + 1  # + SPY
    assert lots[-1]["after"] is None and lots[0]["after"] is not None
    assert after_sale.attach({"closed_trades": []}, bars=bars)["after_sale"] is None
