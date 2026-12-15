"""The numbers behind /methods ("How the numbers work"): one page an expert reviewer can read for every modelling choice
and known simplification. The page's prose is fixed; every threshold it quotes comes from here, read straight from the
constants the code runs on, so the page can't drift from the app. Reporting only: nothing here changes a gate, grade,
price or pick."""
from __future__ import annotations

import os

from . import grader, market, research, strategy, yesno


def facts() -> dict:
    return {
        # Grading
        "checkpoints": list(grader.CHECKPOINTS),
        "research_days": research.DAYS,
        "stopped_days": market.STOPPED_DAYS,  # a stock that stopped trading this long is graded at its last close
        # The ranker gate (research._passes / fit_production / live_check)
        "min_lift_pts": round(research.MIN_LIFT * 100, 2),
        "min_t": research.MIN_T,
        "min_t_risk": research.MIN_T_ADJ,
        "raw_beat_slack_pts": round(research.RAW_BEAT_SLACK * 100, 2),
        "embargo_days": research.DAYS,
        "live_days": research.LIVE_DAYS,
        "live_min_calls": research.LIVE_MIN_CALLS,
        # Checks the Brain page reports for every way; for a fixed research rule the luck bar (LUCK_ALPHA) and
        # STEADY_MIN of TIME_BLOCKS stretches are also part of its gate (research.rule_candidates)
        "luck_alpha": research.LUCK_ALPHA,
        "time_blocks": research.TIME_BLOCKS,
        "steady_min": research.STEADY_MIN,
        "pbo_blocks": research.PBO_BLOCKS,
        "winsor_pct": round(research.WINSOR_Q * 100, 2),
        "realtime_verdict_dates": research.REALTIME_VERDICT_DATES,
        # Options
        "risk_free_pct": round(strategy.RISK_FREE * 100, 2),
        "min_days_to_expiry": strategy.MIN_DAYS_TO_EXPIRY,
        # Close Call
        "yesno_max_days": yesno.MAX_DAYS,
        "yesno_max_tilt": yesno.MAX_TILT,
        "yesno_skew_band_pct": round(yesno.SKEW_BAND * 100, 2),
        "yesno_learn_min": yesno.MIN_LEARN,
        "yesno_learn_test_pct": round(yesno.TEST_SHARE * 100),
        "yesno_learn_min_t": yesno.MIN_T,
        "yesno_learn_min_days": yesno.MIN_VERDICT_DAYS,
        # Practice account and data
        "starting_cash": 100000,
        "stock_feed": os.getenv("ALPACA_DATA_FEED", "iex"),
        "options_feed": os.getenv("ALPACA_OPTIONS_FEED", "indicative"),
        # IEX closes vs the official (consolidated) ones, from the nightly check (backend/v4/feedcheck.py)
        "feedcheck": _feedcheck(),
        # The flat rate above vs the one SPY's and QQQ's own options imply (backend/v4/ratecheck.py, once a trading day)
        "ratecheck": _ratecheck(),
        # The Treasury's own 1- and 3-month bill yields (backend/v4/billrate.py, the plain yardstick for the 4%)
        "billrate": _billrate(),
    }


def _billrate():
    try:
        from . import billrate
        return billrate.summary()
    except Exception:
        return None


def _ratecheck():
    try:
        from . import ratecheck
        return ratecheck.summary()
    except Exception:
        return None


def _feedcheck():
    try:
        from . import feedcheck
        return feedcheck.summary()
    except Exception:
        return None
