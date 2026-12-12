"""Close Call's odds check cuts the same graded questions into 3 bands of the favourite's odds and gives each its own
verdict. Three looks at a 5% bar find something by luck far more often than 1 time in 20, so each band's bar counts
the looks (Bonferroni). Live Dec 12: the 55-65% band's gap was +11.6 pts at se 5.1 (2.27 errors) over 14 closing days,
shown as 'past luck' against the single bar 2.16; with 3 looks the bar is 2.75."""
from backend.v4 import yesno


def test_luck_bar_counts_looks_and_is_never_looser():
    assert abs(yesno.luck_bar(14) - 2.160) < 0.002
    assert abs(yesno.luck_bar(14, 3) - 2.746) < 0.002
    assert yesno.luck_bar(14, 1) == yesno.luck_bar(14) == yesno.luck_bar(14, 0)
    for days in (3, 5, 14, 40, 500):
        assert yesno.luck_bar(days, 3) >= yesno.luck_bar(days) >= 2.0
    assert yesno.luck_bar(1, 3) == float("inf")


def _rows():
    # 14 closing days; 55-65% favourites (odds 0.60) win 4 of 5 on most days; others near their odds
    rows = []
    for d in range(1, 15):
        exp = f"2026-12-{d:02d}"
        wins = 4 if d % 5 else 2
        rows += [{"market_p": 0.6, "above": 1 if i < wins else 0, "expiration": exp} for i in range(5)]
        rows += [{"market_p": 0.52, "above": 1 if i < (3 if d % 2 else 2) else 0, "expiration": exp} for i in range(5)]
        rows += [{"market_p": 0.7, "above": 1 if i < (4 if d % 3 else 3) else 0, "expiration": exp} for i in range(5)]
    return rows


def test_bands_use_the_stricter_bar_and_overall_keeps_one():
    r = yesno.odds_check(_rows())
    assert r["overall"]["looks"] == 1 and r["overall"]["bar"] == yesno.luck_bar(14)
    assert [b["band"] for b in r["bands"]] == ["50–55%", "55–65%", "65% or more"]
    for b in r["bands"]:
        assert b["looks"] == 3 and b["bar"] == yesno.luck_bar(b["days"], 3)
        t = b["gap"] / b["se"]
        if b["verdict"] == "fits":
            assert abs(t) <= b["bar"] + 1e-9
        else:
            assert abs(t) > b["bar"]


def test_a_band_between_the_two_bars_now_reads_within_luck():
    # 60% favourites winning 4 of 5 except every 4th day (2 of 5): 2.48 errors over 14 days, past the single bar
    # (2.16) but not the 3-look one (2.75). Alone it is one look and reads 'past luck'; as one of 3 bands, 'within luck'.
    def band(d):
        return [{"market_p": 0.6, "above": 1 if i < (4 if d % 4 else 2) else 0, "expiration": f"2026-12-{d:02d}"}
                for i in range(5)]
    alone = [x for d in range(1, 15) for x in band(d)]
    one = yesno.odds_check(alone)
    assert len(one["bands"]) == 1 and one["bands"][0]["looks"] == 1
    assert one["bands"][0]["verdict"] == "favourites_won_more" == one["overall"]["verdict"]
    others = [{"market_p": p, "above": 1 if i < 3 else 0, "expiration": f"2026-12-{d:02d}"}
              for d in range(1, 15) for p in (0.52, 0.7) for i in range(5)]
    r = yesno.odds_check(alone + others)
    mid = next(b for b in r["bands"] if b["band"] == "55–65%")
    assert mid["looks"] == 3 and abs(mid["gap"] / mid["se"] - 2.478) < 0.05
    assert mid["verdict"] == "fits"
