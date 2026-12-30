// /review, "Reviewing the app?": where the app is weakest today, in plain sentences built from the same public numbers the
// Brain page, Close Call and /methods show (GET /v4/brain, /v4/yesno/scorecard, /v4/methods). Each line is left out
// while its numbers are missing, never guessed. Display only.

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const num = (x) => (x == null || x === '' || Number.isNaN(Number(x)) ? null : Number(x));
const int = (x) => Number(x).toLocaleString('en-US');
const MINUS = '−\u2060';
const pts = (x) => { const v = Math.round(x * 1000) / 10; return `${v > 0 ? '+' : v < 0 ? MINUS : ''}${Math.abs(v).toFixed(1)}`; };
const pct2 = (x) => `${(x * 100).toFixed(2)}%`;
const tTxt = (t) => `${t < 0 ? MINUS : ''}${Math.abs(t).toFixed(1)}`;

// "2026-10-28" (+ add days) -> "Oct 28", read as a calendar date (no time zone shift).
export function shortDay(iso, add = 0) {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(iso || ''));
  if (!m) return '';
  const d = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3] + add));
  return `${MONTHS[d.getUTCMonth()]} ${d.getUTCDate()}`;
}

// The live forward test is short: how many real-time calls are graded 30 days on, over how many call days and 30-day
// stretches of market, and when the 90-day grades (the backtest's horizon) begin. Same +91 days as the Brain page.
function realTimeLine(fwd) {
  const f = fwd || {};
  const x = (f.by_days || {})['30'] || {};
  if (num(x.beliefs) == null || num(x.days) == null || num(x.lift) == null) return null;
  const span = x.im_from && x.im_to ? ` (${shortDay(x.im_from)} to ${shortDay(x.im_to)})` : '';
  const q = num(x.im_q);
  const stretch = q == null ? '' : q <= 1 ? ', all inside one 30-day stretch of market, so closer to one bet than to many'
    : `, across ${q} separate 30-day stretches of market`;
  const first90 = !(f.by_days || {})['90'] && f.since ? ` The first 90-day grades, the horizon the backtest is scored on, arrive ${shortDay(f.since, 91)}.` : '';
  return {
    key: 'realtime',
    title: 'The real-time record is short',
    text: `Calls made before the result existed are the fair test, and ${int(x.beliefs)} of them are graded 30 days on so far, made on ${int(x.days)} days${span}${stretch}. There the #1 idea leads our average idea for the same belief by ${pts(x.lift)} points; we don't call that skill yet.${first90}`,
    link: '/brain',
  };
}

// The backtest: written in autumn 2026 as of past dates (hindsight, survivorship), and the rule picking today's #1 was
// chosen from many tried, so it has to clear a raised bar; counted with overlapping calls as one bet it may not.
function backtestLine(skill) {
  const s = skill || {};
  const l = s.luck || {};
  const active = !!(s.ranker && s.ranker.active);
  const o = (active && s.ranker.oos) || {};
  const bar = num(l.bar_ever);
  const tries = num(l.tries_ever);
  const t = num(active ? o.lift_t_nw : l.app_t_nw);
  let luck = '';
  if (bar != null && tries != null && t != null) {
    luck = t >= bar
      ? ` The way today's #1 is picked was chosen out of ${int(tries)} ways we tested; counting calls made close together as one bet, it clears the bar that many tries call for (t ${tTxt(t)}, needs ${bar.toFixed(2)}).`
      : ` The way today's #1 is picked was chosen out of ${int(tries)} ways we tested; counting calls made close together as one bet, it doesn't clear the bar that many tries call for (t ${tTxt(t)}, needs ${bar.toFixed(2)}).`;
  }
  return {
    key: 'backtest',
    title: 'The backtest has hindsight in it',
    text: `Practice calls were written in autumn 2026 as of past dates, on companies that still trade today, so hindsight and survivorship flatter them.${luck}`,
    link: '/brain',
  };
}

// Close Call: the brain's own odds against the market's (Brier score, clustered by closing day: yesno.record_verdict).
function closeCallLine(yn) {
  const y = yn || {};
  const n = num(y.graded), bm = num(y.brier_market), bb = num(y.brier_brain), days = num(y.days);
  if (!n || bm == null || bb == null || !y.verdict || y.verdict === 'too_early') return null;
  const score = `Brier score ${bb.toFixed(3)} against the market's ${bm.toFixed(3)}, lower is better, on ${int(n)} graded questions over ${int(days || 0)} closing days`;
  const verdict = y.verdict === 'worse' ? `The brain's own odds have done worse than the market's, by more than luck would explain (${score}). The odds Close Call shows are the market's, read from option prices; the brain's lean is a side note.`
    : y.verdict === 'better' ? `The brain's own odds have done better than the market's so far (${score}), but over few closing days; the odds Close Call shows are still the market's.`
      : `The brain's own odds haven't beaten the market's (${score}; the gap is within luck). The odds Close Call shows are the market's, read from option prices.`;
  const title = y.verdict === 'better' ? "The brain's odds against the market's" : "The brain doesn't beat the options market";
  return { key: 'closecall', title, text: verdict, link: '/close-call' };
}

// Option prices: flat rate vs Treasury bills, European formula with an early-exercise floor, practice fills at the
// model price with no costs, risk-neutral chances.
function optionsLine(m) {
  const x = m || {};
  const rf = num(x.risk_free_pct);
  const b = x.billrate || {};
  const bill = num(b.m3_cc);
  const rate = rf == null ? 'a flat risk-free rate' : `a flat ${+rf.toFixed(2)}% rate`;
  const bills = bill != null ? ` (three-month Treasury bills: ${pct2(bill)}, compounded continuously)` : '';
  return {
    key: 'options',
    title: 'Option prices are a model, not a fill',
    text: `Options are priced with Black-Scholes at ${rate}${bills}, each strike's own implied volatility and escrowed dividends, with an early-exercise floor rather than a full American price (each card sizes the gap with a binomial tree). Practice trades fill at that price with no bid/ask, commissions or slippage; the listed quotes are shown beside it. Every chance read from option prices is risk-neutral, not our forecast.`,
    link: '/methods#options',
  };
}

export function weakPoints({ brain, yesno, methods } = {}) {
  const b = brain || {};
  return [realTimeLine(b.forward), backtestLine(b.skill), closeCallLine(yesno), optionsLine(methods)].filter(Boolean);
}
