// "Settled yet?" (research.gap_cs via brain._live_summary): the real-time lead of the rule that orders the #1 over the
// old way's #1, with a range that stays honest however often it's re-checked (a confidence sequence). The proof is
// re-run every night, and a plain interval re-checked nightly would "prove" a zero lead far too often.
// Units: a call day's average gap (shown) and one value per 30-day stretch (decides "settled"), since calls made
// within a month of each other share market moves. The wording says it's about how much the record can tell, not
// about the rule. Older stored checks lack gap_cs: then we say nothing.

const pts = (v) => {
  const x = (Number(v) * 100).toFixed(1);
  if (x === '0.0' || x === '-0.0') return '0.0';
  return `${v > 0 ? '+' : ''}${x}`;
};
const day = (iso) => {
  const d = new Date(`${iso}T12:00:00Z`);
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' });
};
const n = (x) => Number(x).toLocaleString('en-US');
const range = (r) => `${pts(r.lo)} to ${pts(r.hi)} pts`;

export function settledLine(lv) {
  const g = lv?.gap_cs;
  if (!g || !g.by_date || !(g.dates > 0)) return null;
  const sd = g.stretch_days || 30, need = g.min_units || 5, s = g.by_stretch || {};
  const lead = `Its lead over the old way's #1 on the same calls is ${pts(g.gap)} pts.`;
  const span = g.first === g.last ? `${day(g.first)}` : `${day(g.first)} to ${day(g.last)}`;
  const stretchWord = g.stretches === 1 ? `one ${sd}-day market stretch` : `${n(g.stretches)} separate ${sd}-day stretches`;
  if (g.settled === 'ahead' || g.settled === 'behind') {
    return {
      head: `Settled: ${g.settled}.`,
      text: `${lead} Over ${stretchWord}, the range that stays honest however often we re-check it runs ${range(s)}, clear of zero.`,
    };
  }
  const d = g.by_date;
  const approx = d.t < 30 ? ' (with under 30 call days it is approximate)' : '';
  const byDate = d.lo == null
    ? `Its ${n(g.dates)} call days (${span}) are too few for a range yet.`
    : `Averaged per call day, the range that stays honest however often we re-check it runs ${range(d)}${approx}. But those ${n(g.dates)} call days (${span}) sit in ${stretchWord}, and calls that close together share the same market moves, so that range is if anything too narrow.`;
  const rule = s.lo == null
    ? `We call it settled once the range across separate ${sd}-day stretches clears zero, which needs at least ${need} of them; ${g.stretches === 1 ? "there's 1" : `there are ${n(g.stretches)}`} so far.`
    : `Across those ${n(g.stretches)} stretches the range runs ${range(s)}, which still includes zero.`;
  return {
    head: 'Settled yet? Not yet.',
    text: `${lead} ${byDate} ${rule} This is about how much the record can tell so far, not a verdict on the rule.`,
  };
}
