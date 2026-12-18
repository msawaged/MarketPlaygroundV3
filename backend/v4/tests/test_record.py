"""GET /v4/record.csv: the live forward test's calls as a file, so anyone can rebuild the Brain page's numbers."""
from __future__ import annotations

import csv
import gzip
import io

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.v4 import brain, db, record


@pytest.fixture(autouse=True)
def _db(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("MP_SQLITE_PATH", str(tmp_path / "t.db"))
    db.reset_for_tests()
    record._cache.update(key=None, at=0.0, gz=b"")
    yield


def _add(bid, src, ideas, text="Chips will rise", days=(7,), feats="{}", day="2026-11-03"):
    """ideas: (direction, stock return, S&P return), the #1 first."""
    db.execute("INSERT INTO beliefs (id, user_id, text, norm_text, created_at, as_of_date, source) VALUES (?,?,?,?,?,?,?)",
               (bid, "someone", text, text, f"{day}T15:04:05.123456+00:00", day, src))
    for j, (d, ret, spy) in enumerate(ideas):
        ex = abs(ret) - abs(spy) if d == "volatile" else (1 if d == "bullish" else -1) * (ret - spy)
        db.execute("INSERT INTO picks (id, belief_id, ticker, name, direction, entry_date, entry_price, features, final_rank) "
                   "VALUES (?,?,?,?,?,?,?,?,?)", (f"{bid}-{j}", bid, f"T{j}", f"Co {j}, Inc.", d, day, 123.45, feats, j))
        for cp in days:
            db.execute("INSERT INTO outcomes (pick_id, checkpoint_days, eval_date, price, ret, spy_ret, dir_excess, graded_at) "
                       "VALUES (?,?,?,?,?,?,?,?)", (f"{bid}-{j}", cp, "2026-11-10", 130.0, ret, spy, ex, "2026-11-10"))


def _read():
    text = gzip.decompress(record.csv_gz()).decode()
    return text, list(csv.DictReader(io.StringIO(text)))


def _fill():
    _add("a", "seed_news", [("bullish", 0.05, 0.01), ("bullish", 0.02, 0.01), ("volatile", 0.4, 0.01)], days=(7, 30))
    _add("b", "seed_live", [("bearish", 0.03, -0.01), ("bearish", -0.06, -0.01)], feats='{"rv2": 0.2}', day="2026-11-04")
    _add("mine", "user", [("bullish", 0.5, 0.0), ("bullish", 0.1, 0.0)], text="my private hunch")
    _add("story", "seed_story", [("bullish", 0.5, 0.0), ("bullish", 0.1, 0.0)], text="a story someone pasted")
    _add("old", "seed_backfill", [("bullish", 0.9, 0.0), ("bullish", 0.1, 0.0)], text="hindsight")
    _add("solo", "seed_news", [("bullish", 0.2, 0.0)])          # one idea: no average to compare with, as on the page


def test_the_file_adds_up_to_the_forward_test_without_peoples_calls():
    _fill()
    text, rows = _read()
    assert [(r["market_day"], r["checkpoint_days"]) for r in rows] == [("2026-11-03", "7"), ("2026-11-03", "30"), ("2026-11-04", "7")]
    seven = [r for r in rows if r["checkpoint_days"] == "7"]
    f = brain._forward()["by_days"]["7"]
    assert f["beliefs"] == 4 and f["open"]["beliefs"] == len(seven) == 2   # the page's boxes keep every live call
    col = lambda k: [float(r[k]) / 100 for r in seven]  # noqa: E731
    assert f["open"]["top_beat"] == sum(x > 0 for x in col("pick1_vs_sp500_pct")) / 2 == 0.5
    assert f["open"]["top_avg"] == pytest.approx(sum(col("pick1_vs_sp500_pct")) / 2, abs=1e-4)
    assert f["open"]["lift"] == pytest.approx(sum(col("lead_pct")) / 2, abs=1e-4)
    for r in rows:  # each row can be rebuilt from its own cells
        sign = 1 if r["pick1_direction"] == "bullish" else -1
        assert float(r["pick1_vs_sp500_pct"]) == pytest.approx(sign * (float(r["stock_return_pct"]) - float(r["sp500_return_pct"])), abs=2e-4)
        others = [float(x.rsplit(" ", 1)[1]) for x in r["other_ideas_vs_sp500_pct"].split("; ")]
        ideas = [float(r["pick1_vs_sp500_pct"]), *others]
        assert len(ideas) == int(r["ideas_graded"]) and sum(ideas) / len(ideas) == pytest.approx(float(r["avg_idea_vs_sp500_pct"]), abs=2e-4)
    assert [r["ordered_by"] for r in seven] == ["app score", "ranker"]


def test_nothing_of_peoples_calls_and_no_feed_prices_in_the_file():
    _fill()
    text, rows = _read()
    for s in ("private hunch", "pasted", "hindsight", "someone", "123.45", "130.0"):
        assert s not in text
    assert not any("price" in c for c in rows[0])


def test_text_cannot_run_as_a_spreadsheet_formula():
    _add("x", "seed_news", [("bullish", 0.1, 0.0), ("bullish", 0.0, 0.0)], text="=HYPERLINK(\"http://x\")\nChip’s up")
    assert _read()[1][0]["belief"] == "'=HYPERLINK(\"http://x\") Chip's up"


def test_calls_in_more_than_one_chunk_and_served_gzipped_or_plain(monkeypatch):
    from backend.v4.router import router
    monkeypatch.setattr(record, "CHUNK", 1)
    _fill()
    app = FastAPI()
    app.include_router(router, prefix="/v4")
    c = TestClient(app)
    a = c.get("/v4/record.csv")
    b = c.get("/v4/record.csv", headers={"accept-encoding": "identity"})
    assert a.status_code == 200 and a.headers["content-encoding"] == "gzip" and "content-encoding" not in b.headers
    assert a.text == b.text and len(a.text.strip().splitlines()) == 4
    assert "attachment" in a.headers["content-disposition"] and a.headers["content-type"].startswith("text/csv")


def test_empty_record_is_just_the_header():
    assert _read()[0].strip() == ",".join(record.COLUMNS)
