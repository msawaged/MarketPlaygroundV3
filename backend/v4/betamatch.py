"""
"Is it just market risk?": the live forward test's lead with each idea set against the S&P at that stock's own beta.

Grades are stock minus S&P, which treats every stock as if it moved one for one with the market. A #1 that leans on
high-beta stocks would then look skilled in a rising market and unlucky in a falling one. The research scorecard has had
a risk-matched lead since November (research.load's `exa`); this is the same definition on the live forward test:
sign x (stock's return - beta x S&P's return), beta from daily returns over the year up to the call (market.beta_value;
1.0 with under ~6 months of history, i.e. the plain grade).

Each idea's beta already sits in its stored features, but Postgres has to unpack the whole JSON to read it (29 s for
27,000 ideas), so the hourly job copies it once per graded idea into the small table `pick_betas`.

Left out: cash's return on the part of the money beta says isn't in the market, and tilts other than beta (size, value,
momentum). Reporting only: nothing here feeds a pick, a grade, the ranker or a gate.
"""
from __future__ import annotations

import math
import re
from typing import Callable, Optional

from . import db

PER_RUN = 15000   # ideas copied per hourly run (the backlog takes about two runs)
CHUNK = 500
MIN_COVER = 0.9   # share of calls whose ideas all have a beta before a figure is given
KEY = '"beta":'
_NUM = re.compile(r"\s*(-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)\s*[,}]")  # the , or } proves the number wasn't cut short


def parse(text) -> Optional[float]:
    m = _NUM.match(str(text or ""))
    v = float(m.group(1)) if m else None
    return v if v is not None and math.isfinite(v) else None


def hourly(limit: int = PER_RUN) -> dict:
    """The hourly job's last step: store the beta of every graded real-time idea that doesn't have one here yet."""
    ids = [r["id"] for r in db.query(
        """SELECT p.id FROM picks p JOIN beliefs b ON b.id = p.belief_id
           WHERE b.source <> 'seed_backfill' AND p.direction IN ('bullish', 'bearish')
             AND EXISTS (SELECT 1 FROM outcomes o WHERE o.pick_id = p.id)
             AND NOT EXISTS (SELECT 1 FROM pick_betas x WHERE x.pick_id = p.id)
           ORDER BY p.id""")]
    find = "strpos" if db.is_postgres() else "instr"
    stored = 0
    for k in range(0, min(len(ids), limit), CHUNK):
        part = ids[k:min(k + CHUNK, limit)]
        rows = db.query(f"""SELECT id, substr(features, {find}(features, '{KEY}') + {len(KEY)}, 40) AS b FROM picks
                            WHERE id IN ({','.join('?' for _ in part)}) AND {find}(features, '{KEY}') > 0""", part)
        got = [(r["id"], b) for r in rows if (b := parse(r["b"])) is not None]
        if got:
            db.executemany("INSERT INTO pick_betas (pick_id, beta) VALUES (?,?) ON CONFLICT (pick_id) DO NOTHING", got)
        stored += len(got)
    return {"stored": stored, "left": len(ids) - stored}


def excess(direction: str, ret: float, spy_ret: float, beta: float) -> float:
    """The idea's result against the S&P at its own beta (research.load's risk-matched outcome)."""
    return (-1.0 if str(direction).lower() == "bearish" else 1.0) * (float(ret) - float(beta) * float(spy_ret))


def matched(calls: list[dict], summary: Callable) -> Optional[dict]:
    """The forward test's lead at one checkpoint, as graded and beta-matched, on the same calls.

    calls: {"lift", "day", "spy", "ideas": [(is the #1, beta or None, beta-matched result or None), ...]}.
    summary(tops, leads, days) gives the statistics the page shows. A call with any idea whose beta isn't stored is left
    out; under MIN_COVER of the calls: only the cover, no figure."""
    if not calls:
        return None
    kept = [c for c in calls if all(i[1] is not None for i in c["ideas"])]
    if not kept:
        return None
    out = {"calls": len(kept), "cover": round(len(kept) / len(calls), 4)}
    if out["cover"] < MIN_COVER:
        return out
    n, avg = len(kept), lambda xs: sum(xs) / len(xs)  # noqa: E731
    top = [next(i for i in c["ideas"] if i[0]) for c in kept]
    tops = [t[2] for t in top]
    leads = [t[2] - avg([i[2] for i in c["ideas"]]) for t, c in zip(top, kept)]
    s = summary(tops, leads, [c["day"] for c in kept])
    out.update(lift=round(sum(leads) / n, 5), gross_lift=round(sum(c["lift"] for c in kept) / n, 5),
               top_avg=round(sum(tops) / n, 5), beta=round(avg([t[1] for t in top]), 3),
               beta_avg=round(avg([avg([i[1] for i in c["ideas"]]) for c in kept]), 3),
               spy=round(avg([c["spy"] for c in kept]), 5),
               **{k: s[k] for k in ("top_beat", "lift_t", "lift_t_nw", "overlap_floor") if k in s})
    return out
