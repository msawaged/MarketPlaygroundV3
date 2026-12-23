// "Where the brain's score gap comes from": words and chart points for the scorecard's `reliability` block
// (backend reliability.py, CORP: Dimitriadis, Gneiting & Jordan 2021). Brier = miscalibration - sorting + uncertainty.
// The 90% ranges resample whole closing days; a cause is named only when its range clears zero.
const f3 = (x) => Number(x || 0).toFixed(3);
const sgn3 = (x) => { const v = Number(x || 0); const s = Math.abs(v).toFixed(3); return s === '0.000' ? s : `${v > 0 ? '+' : '−'}${s}`; };
const pc = (p) => `${Math.round(Number(p || 0) * 100)}%`;
const range = (r) => (Array.isArray(r) ? `${sgn3(r[0])} to ${sgn3(r[1])}` : '');

// The top step of each curve: the questions each side gave its highest odds, and how often they came true.
export function topStep(side) {
  const c = side && side.curve;
  if (!Array.isArray(c) || !c.length) return null;
  const [lo, hi, rate, n] = c[c.length - 1];
  return { lo, hi, rate, n };
}

// Do the three rounded terms visibly add up to the rounded Brier score? If not, the table says rounding is why.
export function addsUp(side, unc) {
  const r = (x) => Math.round(Number(x || 0) * 1000);
  return r(side.mcb) - r(side.dsc) + r(unc) === r(side.brier);
}

export function reliabilityText(rel) {
  if (!rel || !rel.n || !rel.brain || !rel.market) return null;
  const b = rel.brain;
  const m = rel.market;
  const q = `${rel.n.toLocaleString()} graded question${rel.n === 1 ? '' : 's'} (${rel.days} closing day${rel.days === 1 ? '' : 's'})`;
  const rows = [
    { who: 'Brain', mcb: f3(b.mcb), dsc: f3(b.dsc), brier: f3(b.brier), adds: addsUp(b, rel.unc) },
    { who: 'Market', mcb: f3(m.mcb), dsc: f3(m.dsc), brier: f3(m.brier), adds: addsUp(m, rel.unc) },
  ];
  const gaps = rel.d_mcb_90 ? { mcb: sgn3(rel.d_mcb), dsc: sgn3(rel.d_dsc), mcb90: range(rel.d_mcb_90), dsc90: range(rel.d_dsc_90) } : null;
  const calTxt = gaps ? `brain minus market ${gaps.mcb}, 90% range ${gaps.mcb90}` : '';
  const dscTxt = gaps ? `${f3(b.dsc)} vs the market's ${f3(m.dsc)}; brain minus market ${gaps.dsc}, 90% range ${gaps.dsc90}` : '';
  let verdict;
  let tone = 'neutral';
  switch (rel.verdict) {
    case 'discrimination':
      tone = 'notable';
      verdict = `The gap is in sorting, not calibration. The brain's odds are about as well calibrated as the market's (${calTxt}, which includes zero), but they sort what happens from what doesn't less well (${dscTxt}). So re-tuning its percentages wouldn't close the gap: the signals it adds to the market's odds have blurred the market's order rather than sharpened it.`;
      break;
    case 'calibration':
      tone = 'notable';
      verdict = `The gap is in calibration: the brain's percentages are further from how often things happened than the market's (${calTxt}), while it sorts outcomes about as well (${dscTxt}, which includes zero). That kind of fault can be fixed by re-tuning its percentages, but any fix would first have to beat the market on questions it never saw, like every change to the brain.`;
      break;
    case 'both':
      tone = 'notable';
      verdict = `The brain's odds are both less well calibrated than the market's (${calTxt}) and sort outcomes less well (${dscTxt}).`;
      break;
    case 'unclear':
      verdict = `Too few questions to tell which part the gap comes from: neither range clears zero (calibration: ${calTxt}; sorting: ${dscTxt}).`;
      break;
    default:
      verdict = `Too early to split the gap: questions closing on the same day share one market move, so each day counts once and the split waits for ${rel.min_days || 5} closing days (${rel.days} so far).`;
  }
  const tb = topStep(b);
  const tm = topStep(m);
  let example = '';
  if (tb && tm && tb.n >= 20 && tm.n >= 20) {
    example = `On the chart's right-hand end: the ${tb.n} questions the brain gave its highest odds (${pc(tb.lo)} to ${pc(tb.hi)}) came true ${pc(tb.rate)} of the time; the market's ${tm.n} highest (${pc(tm.lo)} to ${pc(tm.hi)}) came true ${pc(tm.rate)}.`;
  }
  return { head: `On ${q}, each score splits into three parts: Brier = miscalibration − sorting + uncertainty. Uncertainty (${f3(rel.unc)}) is the same for both, because it's the same questions; it's how hard they were (${pc(rel.base_rate)} ended above the line).`, rows, gaps, verdict, tone, example };
}

// SVG coordinates for the chart: steps as one path ("M x y H x V y ..."), the brain's band as a polygon.
export function stepPath(curve, sx, sy) {
  if (!Array.isArray(curve) || !curve.length) return '';
  let d = '';
  curve.forEach(([lo, hi, rate], i) => {
    const x0 = sx(lo);
    const x1 = sx(Math.max(hi, lo + 0.004));   // a one-forecast step still shows as a short dash
    d += i === 0 ? `M${x0.toFixed(1)} ${sy(rate).toFixed(1)}` : ` V${sy(rate).toFixed(1)}`;
    d += ` H${x1.toFixed(1)}`;
    const next = curve[i + 1];
    if (next) d += ` H${sx(next[0]).toFixed(1)}`;
  });
  return d;
}

export function bandPoints(band, sx, sy) {
  if (!Array.isArray(band) || band.length < 2) return '';
  const top = band.map(([x, , hi]) => `${sx(x).toFixed(1)},${sy(hi).toFixed(1)}`);
  const bot = band.slice().reverse().map(([x, lo]) => `${sx(x).toFixed(1)},${sy(lo).toFixed(1)}`);
  return [...top, ...bot].join(' ');
}
