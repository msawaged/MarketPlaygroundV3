// "Did the rule beat the old #1?" on the Brain page's live forward test: on real-time calls the live research rule
// ordered, its #1 against the #1 the app's own score would have shown on the SAME call (backend research.ranker_vs_app,
// stored on skill.realtime.by_days.<d>.ranker_vs_app). Reporting only. Numbers are directional excess, fractions.
const signed = (v) => {
  const x = (Math.abs(Number(v)) * 100).toFixed(2);
  return x === '0.00' ? '0.00' : `${v > 0 ? '+' : '−\u2060'}${x}`;
};
const num = (v) => Number(v).toLocaleString('en-US');
const tt = (t) => `t ${Number(t) < 0 ? '−\u2060' : ''}${Math.abs(Number(t)).toFixed(1)}`;
export const H2H_SINCE = 'Dec 15';
const after = (d) => { const t = new Date('2026-12-16T12:00:00Z'); t.setUTCDate(t.getUTCDate() + d); return t.toLocaleDateString('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' }); }; // engine.process_belief began storing app0 (the old way's score) late on 2026-12-15
const pct = (v) => `${Math.round(Number(v) * 100)}%`;
export const H2H_MIN_DATES = 10; // the brain upgrade's own bar (docs/brain_upgrades.md, 2026-12-17): read it over 10+ call days
const H2H_MIN_N = 30;            // research.RVA_MIN_N: no gap is stored under this

function verdict(d, R) {
  const t = Number(R.t || 0), few = Number(R.dates) < H2H_MIN_DATES;
  const side = R.gap > 0 ? 'ahead of' : R.gap < 0 ? 'behind' : 'level with';
  const head = signed(R.gap) === '0.00' ? `After ${d} days the rule's #1 is level with the old #1 on the same calls`
    : `After ${d} days the rule's #1 is ${signed(R.gap)} points ${side} the old #1 on the same calls`;
  if (few) return `${head}, but these calls were made on only ${R.dates} ${R.dates === 1 ? 'day' : 'days'}, and a few days ride one market and the same news, so it could easily be luck (${tt(t)}). We read it from ${H2H_MIN_DATES} call days.`;
  if (Math.abs(t) >= 2) return `${head}, and over ${R.dates} call days that is unlikely to be luck (${tt(t)}).`;
  return `${head}; over ${R.dates} call days that could still be luck (${tt(t)}).`;
}

export function headToHeadView(realtime) {
  const by = realtime?.by_days || {};
  const R = (d) => by[String(d)]?.ranker_vs_app;
  const all = Object.keys(by).map(Number).filter((d) => R(d) && !R(d).error).sort((a, b) => a - b);
  const days = all.filter((d) => R(d).gap != null);
  if (!days.length) {
    // Nothing to score yet: say how far along it is, only if the rule has ordered graded calls at all.
    const d = all[0];
    if (d == null || !R(d).ranker_ordered) return null;
    const n = Number(R(d).n || 0);
    return { pending: `Waiting for grades: ${n ? `${num(n)} of the ${H2H_MIN_N} calls needed are` : 'no calls are'} graded ${d} days on so far. We began saving the old way's pick on ${H2H_SINCE}, so the first of them are graded ${d} days on from about ${after(d)}; calls the rule ordered before that can't be compared and are left out.` };
  }
  const rows = days.map((d) => {
    const x = R(d);
    return {
      days: d, calls: num(x.n), same: pct(x.same), gap: signed(x.gap),
      differ: x.n_diff ? `${num(x.n_diff)} · ${signed(x.gap_diff)}` : '–', ahead: x.ahead != null && x.n_diff ? pct(x.ahead) : '–',
    };
  });
  const D = days[0], X = R(D); // the shortest checkpoint has the most calls
  const left = days.map((d) => R(d).no_app0 || 0);
  const leftText = left.some((v) => v > 0)
    ? ` ${num(R(days[0]).no_app0 || 0)} calls the rule ordered before ${H2H_SINCE}, when we began saving the old way's pick, are left out${days.length > 1 ? ` (${days[0]} days)` : ''}.`
    : '';
  const why = X.n_diff ? ` On the ${num(X.n_diff)} calls where they chose different ideas (${pct(X.n_diff / X.n)} of them), the rule's #1 did better ${pct(X.ahead)} of the time after ${D} days.` : '';
  return { rows, verdicts: days.map((d) => verdict(d, R(d))), why, leftText };
}
