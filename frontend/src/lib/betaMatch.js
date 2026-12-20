// "Is it just market risk?" under the Brain page's live forward test: the same calls with each idea set against the S&P
// at that stock's own beta (backend/v4/betamatch.py, `risk` on each checkpoint). Null until nearly every call has betas.
const signed = (v, unit = '') => {
  const x = (Math.abs(Number(v)) * 100).toFixed(2);
  return x === '0.00' ? `0.00${unit}` : `${v > 0 ? '+' : '−\u2060'}${x}${unit}`;
};
const r2 = (v) => Math.round(Number(v) * 1e4) / 100; // points, as shown
const num = (v) => Number(v).toLocaleString('en-US');

function luck(R) {
  const t = Number(R.lift_t_nw ?? R.lift_t ?? 0);
  if (Math.abs(t) >= 2 && !R.overlap_floor) return `is unlikely to be luck (t ${t.toFixed(1)})`;
  return `could still be luck (t ${t.toFixed(1)}${R.overlap_floor && Math.abs(t) >= 2 ? ' if every call were independent' : ''})`;
}

function verdict(d, R) {
  const before = r2(R.gross_lift), after = r2(R.lift);
  const tail = after === 0 ? '' : `; what's left ${luck(R)}`;
  if (before <= 0) return `After ${d} days there was no lead to explain (${signed(R.gross_lift)}); matched, it's ${signed(R.lift)}.`;
  if (after <= 0) return `After ${d} days, none of the lead is left once beta is matched (${signed(R.gross_lift)} to ${signed(R.lift)}).`;
  if (after >= before) return `After ${d} days, market risk doesn't explain the lead: matched, it goes from ${signed(R.gross_lift)} to ${signed(R.lift)}${tail.replace("what's left", 'it')}.`;
  return `After ${d} days, about ${Math.max(1, Math.round((1 - after / before) * 100))}% of the lead goes away (${signed(R.gross_lift)} to ${signed(R.lift)})${tail}.`;
}

export function betaMatchView(byDays) {
  const days = Object.keys(byDays || {}).map(Number).filter((d) => byDays[String(d)]?.risk?.lift != null).sort((a, b) => a - b);
  if (!days.length) return null;
  const risk = (d) => byDays[String(d)].risk;
  const rows = days.map((d) => {
    const R = risk(d);
    return { days: d, spy: signed(R.spy, '%'), beta: Number(R.beta).toFixed(2), betaAvg: Number(R.beta_avg).toFixed(2), before: signed(R.gross_lift), after: signed(R.lift) };
  });
  const D = days[days.length - 1];
  const short = days.some((d) => risk(d).calls < Number(byDays[String(d)].beliefs));
  const cover = short ? ` Only calls where every idea's beta is on file count here (${num(risk(D).calls)} of ${num(byDays[String(D)].beliefs)} after ${D} days), so "as graded" can differ a little from the boxes above.` : '';
  return { rows, verdicts: days.map((d) => verdict(d, risk(d))), cover };
}
