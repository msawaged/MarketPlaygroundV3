"""Why does the brain's Close Call score lose to the market's odds? A stable reliability diagram and score split.

A Brier gap can come from two faults with different cures. Miscalibration: the forecaster's 60% happens 50% of the
time (fixable by recalibrating). Poor discrimination: its numbers don't sort what happens from what doesn't (the
inputs carry no edge). CORP (Dimitriadis, Gneiting & Jordan 2021, PNAS 118(8) e2016191118) separates them without
choosing bins: isotonic regression (pool-adjacent-violators) maps each forecast to the rate it actually came true at,
and the mean Brier score splits exactly as

    Brier = MCB - DSC + UNC
    MCB = Brier(forecast) - Brier(recalibrated)     miscalibration, >= 0
    DSC = Brier(base rate) - Brier(recalibrated)    discrimination, >= 0
    UNC = base rate * (1 - base rate)               the same for both forecasters on the same questions

(Murphy's 1973 reliability and resolution terms, for the Brier score.) Questions closing on the same day share one
market move, so the 90% ranges resample whole closing days, as record_verdict counts each day once. The verdict names a
cause only when its range clears zero. Reporting only: nothing here moves an odds, a grade or the learning gate.
"""
from __future__ import annotations

import random
from typing import Optional

MIN_DAYS = 5          # same as yesno.MIN_VERDICT_DAYS: below this the page says it's too early
BOOT = 400            # day resamples for the ranges (~0.3 s on 250 questions)
GRID = tuple(round(0.05 * i, 2) for i in range(1, 20))   # where the curve's band is read: 5%, 10%, ... 95%


def pav(ps: list[float], ys: list[float]) -> list[float]:
    """Isotonic (non-decreasing) fit of outcomes on forecasts, by pool-adjacent-violators. Equal forecasts are pooled
    first (CORP), so the fit is a function of the forecast. Returns the recalibrated value for each input, in order."""
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    blocks: list[list] = []   # [sum_y, count, first_pos, last_pos] over the sorted order
    for pos, i in enumerate(order):
        if blocks and ps[order[blocks[-1][3]]] == ps[i]:
            b = blocks[-1]
            b[0] += ys[i]; b[1] += 1; b[3] = pos
        else:
            blocks.append([ys[i], 1, pos, pos])
        while len(blocks) > 1 and blocks[-2][0] / blocks[-2][1] >= blocks[-1][0] / blocks[-1][1]:
            b = blocks.pop()
            a = blocks[-1]
            a[0] += b[0]; a[1] += b[1]; a[3] = b[3]
    out = [0.0] * len(ps)
    for s, c, lo, hi in blocks:
        for pos in range(lo, hi + 1):
            out[order[pos]] = s / c
    return out


def split(ps: list[float], ys: list[float]) -> dict:
    """CORP split of the mean Brier score: brier = mcb - dsc + unc (exactly, up to rounding)."""
    n = len(ps)
    cal = pav(ps, ys)
    ybar = sum(ys) / n
    bs = sum((p - y) ** 2 for p, y in zip(ps, ys)) / n
    rc = sum((c - y) ** 2 for c, y in zip(cal, ys)) / n
    unc = ybar * (1 - ybar)
    return {"brier": bs, "mcb": bs - rc, "dsc": unc - rc, "unc": unc, "cal": cal}


def curve(ps: list[float], cal: list[float]) -> list[list]:
    """The recalibrated curve as its PAV steps: [lowest forecast, highest forecast, came-true rate, questions] for each
    pooled block, lowest first. Exact (no thinning) and short: a few dozen steps at most."""
    steps: dict = {}
    for p, c in zip(ps, cal):
        k = round(c, 6)
        s = steps.setdefault(k, [p, p, c, 0])
        s[0], s[1], s[3] = min(s[0], p), max(s[1], p), s[3] + 1
    return [[round(a, 3), round(b, 3), round(c, 3), n] for a, b, c, n in sorted(steps.values(), key=lambda s: s[0])]


def _at(ps: list[float], cal: list[float], xs) -> dict:
    """The recalibrated curve read at each x (the step at or below x); x outside the forecasts' range is left out."""
    import bisect
    pts = sorted(zip(ps, cal))
    keys = [p for p, _ in pts]
    out = {}
    for x in xs:
        if x < keys[0] or x > keys[-1]:
            continue
        out[x] = pts[bisect.bisect_right(keys, x) - 1][1]
    return out


def _q(xs: list[float], a: float) -> float:
    xs = sorted(xs)
    k = (len(xs) - 1) * a
    lo = int(k)
    hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


_CACHE: dict = {}


def cached(rows: list[dict]) -> Optional[dict]:
    """reliability(rows), recomputed only when the graded set changes (the scorecard is read on every Close Call visit;
    the resamples take a fraction of a second). One entry kept."""
    key = (len(rows), round(sum(float(r.get("brain_p") or 0) + float(r.get("market_p") or 0) + (1 if r.get("above") else 0)
                                for r in rows), 6))
    if key not in _CACHE:
        _CACHE.clear()
        _CACHE[key] = reliability(rows)
    return _CACHE[key]


def reliability(rows: list[dict], boot: int = BOOT, seed: int = 7) -> Optional[dict]:
    """The brain's odds and the market's on the same graded questions. rows: market_p, brain_p, above, expiration."""
    rows = [r for r in rows if r.get("market_p") is not None and r.get("brain_p") is not None and r.get("above") is not None]
    if not rows:
        return None
    by_day: dict = {}
    for r in rows:
        by_day.setdefault(str(r.get("expiration") or ""), []).append(
            (float(r["brain_p"]), float(r["market_p"]), 1.0 if bool(r["above"]) else 0.0))
    days = sorted(by_day)

    def terms(items):
        y = [i[2] for i in items]
        b = split([i[0] for i in items], y)
        m = split([i[1] for i in items], y)
        return b, m

    items = [it for d in days for it in by_day[d]]
    b, m = terms(items)
    bp, mp = [i[0] for i in items], [i[1] for i in items]
    out = {"n": len(items), "days": len(days), "unc": round(b["unc"], 4), "min_days": MIN_DAYS,
           "base_rate": round(sum(i[2] for i in items) / len(items), 3),
           "brain": {"brier": round(b["brier"], 4), "mcb": round(b["mcb"], 4), "dsc": round(b["dsc"], 4),
                     "avg_p": round(sum(bp) / len(bp), 3), "curve": curve(bp, b["cal"])},
           "market": {"brier": round(m["brier"], 4), "mcb": round(m["mcb"], 4), "dsc": round(m["dsc"], 4),
                      "avg_p": round(sum(mp) / len(mp), 3), "curve": curve(mp, m["cal"])},
           "d_mcb": round(b["mcb"] - m["mcb"], 4), "d_dsc": round(b["dsc"] - m["dsc"], 4)}
    if len(days) < 2 or boot <= 0:
        out["verdict"] = "too_early"
        return out
    rng = random.Random(seed)
    keys = ("b_mcb", "b_dsc", "m_mcb", "m_dsc", "d_mcb", "d_dsc", "d_brier")
    draws: dict = {k: [] for k in keys}
    bands: dict = {"brain": {x: [] for x in GRID}, "market": {x: [] for x in GRID}}
    for _ in range(boot):
        its = [it for d in (rng.choice(days) for _ in days) for it in by_day[d]]
        bb, mm = terms(its)
        for k, v in (("b_mcb", bb["mcb"]), ("b_dsc", bb["dsc"]), ("m_mcb", mm["mcb"]), ("m_dsc", mm["dsc"]),
                     ("d_mcb", bb["mcb"] - mm["mcb"]), ("d_dsc", bb["dsc"] - mm["dsc"]),
                     ("d_brier", bb["brier"] - mm["brier"])):
            draws[k].append(v)
        for who, ps, s in (("brain", [i[0] for i in its], bb), ("market", [i[1] for i in its], mm)):
            for x, v in _at(ps, s["cal"], GRID).items():
                bands[who][x].append(v)
    rng90 = {k: [round(_q(v, 0.05), 4), round(_q(v, 0.95), 4)] for k, v in draws.items()}
    out["brain"]["mcb_90"], out["brain"]["dsc_90"] = rng90["b_mcb"], rng90["b_dsc"]
    out["market"]["mcb_90"], out["market"]["dsc_90"] = rng90["m_mcb"], rng90["m_dsc"]
    out["d_mcb_90"], out["d_dsc_90"], out["d_brier_90"] = rng90["d_mcb"], rng90["d_dsc"], rng90["d_brier"]
    lo_p, hi_p = _q(bp, 0.05), _q(bp, 0.95)
    # The brain's curve band, only where the middle 90% of its forecasts lie and most resamples reach (else a guess).
    out["brain"]["band"] = [[x, round(_q(v, 0.05), 3), round(_q(v, 0.95), 3)] for x, v in bands["brain"].items()
                            if lo_p <= x <= hi_p and len(v) >= 0.8 * boot]
    out["verdict"] = verdict(out)
    return out


def verdict(r: dict) -> str:
    """Which part of the brain's gap to the market clears luck (90% day-resampled range excluding zero).
    'calibration': the brain's MCB is clearly higher; 'discrimination': its DSC is clearly lower; 'both'; or 'unclear'.
    Never a cause the ranges don't support; 'too_early' under MIN_DAYS closing days."""
    if r.get("days", 0) < MIN_DAYS or "d_mcb_90" not in r:
        return "too_early"
    worse_cal = r["d_mcb_90"][0] > 0
    worse_dsc = r["d_dsc_90"][1] < 0
    if worse_cal and worse_dsc:
        return "both"
    if worse_cal:
        return "calibration"
    if worse_dsc:
        return "discrimination"
    return "unclear"
