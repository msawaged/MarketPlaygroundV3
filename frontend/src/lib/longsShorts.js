// "Longs and shorts separately" (research.by_direction / luck.by_dir, docs/feature_ideas.md 2027-01-01). Every rule is
// applied to both sides of a call and every pooled number mixes the two, so the Brain page also says how today's rule
// does on bullish and on bearish calls apart. Reporting only: nothing here changes a pick or a gate.

const pts = (v) => {
  const x = Math.round(Number(v) * 1000) / 10;
  return `${x > 0 ? '+' : x < 0 ? '\u2212' : ''}${Math.abs(x).toFixed(1)}`;
};
const tTxt = (s) => (s.lift_t_nw != null ? `t ${Number(s.lift_t_nw).toFixed(1)}` : null);
const n = (v) => Number(v || 0).toLocaleString('en-US');

/** bd: skill.luck.by_dir ({live, top, min_calls}). Returns null, or {text} for today's rule as one plain paragraph. */
export function longsShortsView(bd) {
  const L = bd?.live;
  if (!L || L.bull?.lift == null || L.bear?.lift == null || L.dir_gap_t_nw == null) return null;
  const side = (s, word) => `on the ${n(s.n)} ${word} calls its #1 led the average idea by ${pts(s.lift)} pts${tTxt(s) ? ` (${tTxt(s)})` : ''}`;
  let text = `Today\u2019s rule on each side: ${side(L.bull, 'bullish')}; ${side(L.bear, 'bearish')}.`;
  const g = Number(L.dir_gap_t_nw);
  const gap = `${pts(Math.abs(L.dir_gap)).replace('+', '')} pts apart, t ${Math.abs(g).toFixed(1)}`;
  if (Math.abs(g) >= 2) {
    text += ` The lead sits mostly on the ${g > 0 ? 'long (bullish)' : 'short (bearish)'} side (${gap}).`;
  } else {
    text += ` The two sides are not clearly different (${gap}), so it looks like one rule for both.`;
  }
  const min = Number(bd.min_calls || 500);
  const thin = [['bullish', L.bull], ['bearish', L.bear]].filter(([, s]) => Number(s.n) < min).map(([w]) => w);
  if (thin.length) text += ` The ${thin.join(' and ')} side has under ${n(min)} calls, so read it loosely.`;
  text += ' Each side has only part of the calls, so its t is weaker than the pooled one. These are practice calls with hindsight. Reporting only: it doesn\u2019t change today\u2019s #1.';
  return { text };
}
