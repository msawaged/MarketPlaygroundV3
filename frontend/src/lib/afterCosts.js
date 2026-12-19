// "After trading costs" under the Brain page's live forward test: the same calls after buying at the ask and selling at
// the bid (backend/v4/costs.py, `net` on each checkpoint). Null until nearly every call's stocks have a measured spread.
const pct = (v) => { const x = (Number(v) * 100).toFixed(2); return x === '0.00' && v > 0 ? 'under 0.01%' : `${x}%`; };
const signed = (v, unit) => {
  const x = (Math.abs(Number(v)) * 100).toFixed(2);
  return x === '0.00' ? `0.00${unit}` : `${v > 0 ? '+' : '−\u2060'}${x}${unit}`;
};

export function afterCostsView(byDays) {
  const days = Object.keys(byDays || {}).map(Number).filter((d) => byDays[String(d)]?.net?.lift != null).sort((a, b) => a - b);
  if (!days.length) return null;
  const net = (d) => byDays[String(d)].net;
  const rows = days.map((d) => {
    const N = net(d);
    return { days: d, cost: pct(N.cost), costAvg: pct(N.cost_avg), before: signed(N.gross_lift, ''), after: signed(N.lift, '') };
  });
  const D = days[days.length - 1], N = net(D);
  const t = Number(N.lift_t_nw ?? N.lift_t ?? 0);
  const luck = Math.abs(t) >= 2 && !N.overlap_floor ? `is unlikely to be luck (t ${t.toFixed(1)})`
    : `could still be luck (t ${t.toFixed(1)}${N.overlap_floor && Math.abs(t) >= 2 ? ' if every call were independent' : ''})`;
  const lead = signed(N.lift, '') === '0.00' ? 'nothing is left of the lead' : N.lift < 0 ? `the #1 trails our average idea by ${pct(-N.lift).replace('%', '')} pts, which ${luck}`
    : `the #1 leads our average idea by ${pct(N.lift).replace('%', '')} pts, which ${luck}`;
  const verdict = `After ${D} days and costs, ${lead}. Against the S&P it did ${signed(N.top_avg, '%')} (${signed(N.gross_avg, '%')} before costs).`;
  // A few thinly traded stocks pull the average up, so say what the one in the middle costs too.
  const typical = `Half of those #1s cost ${pct(N.cost_med)} or less${N.spy != null ? `; SPY, the most traded fund, costs ${pct(N.spy)}` : ''}.`;
  // Any call left out makes "before" differ from the boxes above (which count every call), so say how many were.
  const all = Number(byDays[String(D)].beliefs), short = days.some((d) => net(d).calls < Number(byDays[String(d)].beliefs));
  const num = (v) => Number(v).toLocaleString('en-US');
  const cover = short ? ` Only calls where every idea has a measured spread count here (${num(N.calls)} of ${num(all)} after ${D} days), so "before" can differ a little from the boxes above.` : '';
  return { rows, verdict, typical, cover };
}
