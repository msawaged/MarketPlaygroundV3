"""
"Is it just size or the past year's trend?": the live forward test's lead with each idea set against stocks like it.

The beta block (betamatch.py) allows for market risk only. The next thing a finance professor asks is the other known
tilts: does the #1 lean on small companies, or on stocks that already rose (momentum)? This sets each idea against a
benchmark of similar stocks, the way Daniel, Grinblatt, Titman & Wermers (1997, "Measuring mutual fund performance
with characteristic-based benchmarks") do for funds:

- the pool is every stock our real-time calls named on that market day and graded at that checkpoint (each stock once,
  its return averaged if several calls named it), so the benchmark rode the same days as the idea;
- the pool is cut into thirds by size and, inside each size third, into thirds by past-year return: nine groups;
- an idea's matched result is sign x (its return - its group's average return), sign flipped for a bearish idea; then
  the #1 minus the average idea, as on the rest of the forward test.

Size is the stock's dollars traded a day (`ldvol`: log of the average close x volume over the year up to the call, as
stored on the idea when it was made; our IEX feed is a slice of all trading, fine for ranking stocks against each other),
which goes closely with company size; we don't keep market values. Past-year return is `mom250` (about 250 sessions up
to the call). Both are read as of the call: nothing from after it.
The pool is stocks our own calls named, not the whole market, so this asks "did the #1 beat stocks of its size and
trend that we also named that day?". Value (cheap vs dear on earnings or book) isn't in our data, so it's left out.

Each idea's two numbers sit in its stored features; like the betas, the hourly job copies them once per graded idea
into the small table `pick_tilts`. Reporting only: nothing here feeds a pick, a grade, the ranker or a gate.
"""
from __future__ import annotations

from typing import Callable, Optional

from . import db
from .betamatch import CHUNK, parse

PER_RUN = 15000
KEYS = {"ldvol": '"ldvol":', "mom": '"mom250":'}
PLACEHOLDER = {"ldvol": 15.0, "mom": 0.0}   # what market.ldvol / market._ret give without enough history
MIN_POOL = 45     # distinct stocks a market day needs before its nine groups are formed (about 5 a group)
MIN_COVER = 0.9   # share of calls whose ideas are all matched before a figure is given
GROUPS = 3        # thirds by size, then thirds by past-year return inside each


def hourly(limit: int = PER_RUN) -> dict:
    """The hourly job's last step: store size and past-year return of every graded real-time idea not stored yet."""
    ids = [r["id"] for r in db.query(
        """SELECT p.id FROM picks p JOIN beliefs b ON b.id = p.belief_id
           WHERE b.source <> 'seed_backfill' AND p.direction IN ('bullish', 'bearish')
             AND EXISTS (SELECT 1 FROM outcomes o WHERE o.pick_id = p.id)
             AND NOT EXISTS (SELECT 1 FROM pick_tilts x WHERE x.pick_id = p.id)
           ORDER BY p.id""")]
    find = "strpos" if db.is_postgres() else "instr"
    cols = ", ".join(f"substr(features, {find}(features, '{k}') + {len(k)}, 40) AS {n}, {find}(features, '{k}') AS {n}_at"
                     for n, k in KEYS.items())
    stored = 0
    for k in range(0, min(len(ids), limit), CHUNK):
        part = ids[k:min(k + CHUNK, limit)]
        rows = db.query(f"SELECT id, {cols} FROM picks WHERE id IN ({','.join('?' for _ in part)})", part)
        got = []
        for r in rows:
            v = {n: parse(r[n]) if int(r[f"{n}_at"] or 0) > 0 else None for n in KEYS}
            if all(x is not None for x in v.values()):
                # Under ~6 months of prices the features hold placeholders (ldvol 15.0, mom250 0.0): stored as
                # unknown (NULL), so the idea isn't put in the smallest or the flattest third by mistake.
                got.append((r["id"], None if v["ldvol"] == PLACEHOLDER["ldvol"] else v["ldvol"],
                            None if v["mom"] == PLACEHOLDER["mom"] else v["mom"]))
        if got:
            db.executemany("INSERT INTO pick_tilts (pick_id, ldvol, mom) VALUES (?,?,?) ON CONFLICT (pick_id) DO NOTHING", got)
        stored += len(got)
    return {"stored": stored, "left": len(ids) - stored}


def _thirds(names: list, key: Callable) -> dict:
    """name -> 0, 1 or 2 by rank of key(name) (ties broken by name, so the cut never depends on row order)."""
    s = sorted(names, key=lambda t: (key(t), t))
    n = len(s)
    return {t: min(GROUPS - 1, i * GROUPS // n) for i, t in enumerate(s)}


def benchmarks(pool: dict) -> dict:
    """pool: ticker -> (ldvol, mom, [returns]) for one market day and checkpoint. -> ticker -> (group's average return,
    size third, trend third, size rank 0..1, trend rank 0..1). Empty when the day has under MIN_POOL stocks."""
    if len(pool) < MIN_POOL:
        return {}
    st = {t: (v[0], v[1], sum(v[2]) / len(v[2])) for t, v in pool.items()}
    size = _thirds(list(st), lambda t: st[t][0])
    trend = {}
    for g in range(GROUPS):
        trend.update(_thirds([t for t in st if size[t] == g], lambda t: st[t][1]))
    groups: dict = {}
    for t in st:
        groups.setdefault((size[t], trend[t]), []).append(st[t][2])
    n = len(st)
    rank = lambda i: {t: (j + 0.5) / n for j, t in enumerate(sorted(st, key=lambda t: (st[t][i], t)))}  # noqa: E731
    rs, rm = rank(0), rank(1)
    return {t: (sum(groups[(size[t], trend[t])]) / len(groups[(size[t], trend[t])]), size[t], trend[t], rs[t], rm[t])
            for t in st}


def matched(calls: list[dict], summary: Callable) -> Optional[dict]:
    """The forward test's lead at one checkpoint, as graded and matched for size and past-year return, on the same calls.

    calls: {"lift", "day", "ideas": [(is the #1, ticker, direction, return, ldvol or None, mom or None), ...]}.
    summary(tops, leads, days) gives the statistics the page shows. A call is left out when any idea lacks its two
    numbers or its day's pool is too small; under MIN_COVER of the calls: only the cover, no figure.
    `lean_size` / `lean_trend` (and _avg for the average idea): where the idea sits in its day's pool, 0 = middle,
    in points of rank from -50 to +50, signed by the call (bullish on a bigger stock or on a past winner = +;
    bearish on one = -), so they read as "how much the idea bets on size / on the trend continuing"."""
    if not calls:
        return None
    pools: dict = {}
    for c in calls:
        for i in c["ideas"]:
            if i[4] is not None and i[5] is not None and i[3] is not None:
                p = pools.setdefault(c["day"], {}).setdefault(i[1], (i[4], i[5], []))
                p[2].append(float(i[3]))
    bench = {d: benchmarks(p) for d, p in pools.items()}
    kept = [c for c in calls if all(i[1] in bench.get(c["day"], {}) and None not in (i[3], i[4], i[5])
                                    for i in c["ideas"])]
    if not kept:
        return None
    out = {"calls": len(kept), "cover": round(len(kept) / len(calls), 4)}
    if out["cover"] < MIN_COVER:
        return out
    n, avg = len(kept), lambda xs: sum(xs) / len(xs)  # noqa: E731
    sign = lambda i: -1.0 if str(i[2]).lower() == "bearish" else 1.0  # noqa: E731
    tops, leads, ls, lt, ls_a, lt_a = [], [], [], [], [], []
    for c in kept:
        b = bench[c["day"]]
        adj = [sign(i) * (float(i[3]) - b[i[1]][0]) for i in c["ideas"]]
        lean_s = [sign(i) * (b[i[1]][3] - 0.5) for i in c["ideas"]]
        lean_t = [sign(i) * (b[i[1]][4] - 0.5) for i in c["ideas"]]
        k = next(j for j, i in enumerate(c["ideas"]) if i[0])
        tops.append(adj[k])
        leads.append(adj[k] - avg(adj))
        ls.append(lean_s[k]), lt.append(lean_t[k]), ls_a.append(avg(lean_s)), lt_a.append(avg(lean_t))
    s = summary(tops, leads, [c["day"] for c in kept])
    out.update(lift=round(sum(leads) / n, 5), gross_lift=round(sum(c["lift"] for c in kept) / n, 5),
               lean_size=round(avg(ls) * 100, 1), lean_size_avg=round(avg(ls_a) * 100, 1),
               lean_trend=round(avg(lt) * 100, 1), lean_trend_avg=round(avg(lt_a) * 100, 1),
               days=len({c["day"] for c in kept}),
               **{k: s[k] for k in ("lift_t", "lift_t_nw", "overlap_floor") if k in s})
    return out
