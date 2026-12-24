// "Is it just size or the past year's trend?" under the Brain page's live forward test: the same calls with each idea set
// against stocks of its size and past-year return that our calls named the same day (backend/v4/tiltmatch.py, `tilt` on
// each checkpoint). Null until nearly every call is matched.
const signed = (v) => {
  const x = (Math.abs(Number(v)) * 100).toFixed(2);
  return x === '0.00' ? '0.00' : `${v > 0 ? '+' : '−\u2060'}${x}`;
};
const lean = (v) => {
  const x = Math.abs(Number(v)).toFixed(1);
  return x === '0.0' ? '0.0' : `${v > 0 ? '+' : '−\u2060'}${x}`;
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
  if (after <= 0) return `After ${d} days, none of the lead is left against stocks of the same size and trend (${signed(R.gross_lift)} to ${signed(R.lift)}).`;
  if (after >= before) return `After ${d} days, size and trend don't explain the lead: matched, it goes from ${signed(R.gross_lift)} to ${signed(R.lift)}${tail.replace("what's left", 'it')}.`;
  return `After ${d} days, about ${Math.max(1, Math.round((1 - after / before) * 100))}% of the lead goes away (${signed(R.gross_lift)} to ${signed(R.lift)})${tail}.`;
}

// Which way the #1 leans, compared with the average idea, in plain words (a gap under 2 rank points is "about the same").
function leans(R) {
  const parts = [];
  const gs = Number(R.lean_size) - Number(R.lean_size_avg), gt = Number(R.lean_trend) - Number(R.lean_trend_avg);
  if (Math.abs(gt) >= 2) parts.push(gt > 0 ? 'rides the past year\u2019s trend more than our average idea' : 'leans against the past year\u2019s trend more than our average idea');
  if (Math.abs(gs) >= 2) parts.push(gs > 0 ? 'bets a little more on bigger companies' : 'bets a little more on smaller companies');
  return parts.length ? `The #1 ${parts.join(' and ')}.` : 'The #1 leans on size and trend about as much as our average idea.';
}

export function tiltMatchView(byDays) {
  const days = Object.keys(byDays || {}).map(Number).filter((d) => byDays[String(d)]?.tilt?.lift != null).sort((a, b) => a - b);
  if (!days.length) return null;
  const tilt = (d) => byDays[String(d)].tilt;
  const rows = days.map((d) => {
    const R = tilt(d);
    return { days: d, size: `${lean(R.lean_size)} / ${lean(R.lean_size_avg)}`, trend: `${lean(R.lean_trend)} / ${lean(R.lean_trend_avg)}`,
      before: signed(R.gross_lift), after: signed(R.lift) };
  });
  const D = days[days.length - 1];
  const short = days.some((d) => tilt(d).calls < Number(byDays[String(d)].beliefs));
  const cover = short ? ` Only calls where every idea could be matched count here (${num(tilt(D).calls)} of ${num(byDays[String(D)].beliefs)} after ${D} days; a stock needs about 6 months of prices, a day about 45 named stocks), so "as graded" can differ a little from the boxes above.` : '';
  return { rows, verdicts: days.map((d) => verdict(d, tilt(d))), leans: leans(tilt(D)), leanDays: D, cover };
}
