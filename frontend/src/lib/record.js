// "Check it yourself" under the Brain page's live forward test: what the downloadable CSV (backend/v4/record.py) adds
// up to, so a reader who averages its columns lands on numbers the page already states. `open` on each checkpoint is
// the forward test without the calls people made, which the file leaves out.
const n = (v) => Number(v).toLocaleString('en-US');
const signed = (v, unit) => {
  const x = (Math.abs(Number(v)) * 100).toFixed(2);
  return x === '0.00' ? `0.00${unit}` : `${v > 0 ? '+' : '−\u2060'}${x}${unit}`;
};

export function recordView(byDays) {
  const days = Object.keys(byDays || {}).map(Number).filter((d) => byDays[String(d)]?.open?.beliefs > 0).sort((a, b) => a - b);
  if (!days.length) return null;
  const rows = days.map((d) => {
    const o = byDays[String(d)].open;
    return { days: d, calls: n(o.beliefs), beat: `${(o.top_beat * 100).toFixed(1)}%`, avg: signed(o.top_avg, '%'), lead: signed(o.lift, ' pts') };
  });
  // A call graded at 30 days was graded at 7 too, so the widest gap is how many calls are left out, not the sum.
  const left = Math.max(...days.map((d) => byDays[String(d)].beliefs - byDays[String(d)].open.beliefs));
  const leftText = left > 0
    ? `It leaves out the ${n(left)} ${left === 1 ? 'call that came' : 'calls that came'} from people (typed in, or on a story they pasted), since those are theirs, so it can differ a touch from the boxes above.`
    : '';
  return { rows, left, leftText };
}
