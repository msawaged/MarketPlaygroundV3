// Run: node frontend/src/lib/methods.test.mjs
import assert from 'node:assert/strict';
import { methodsView, listDays, tiltText } from './methods.js';

// The live payload shape (backend/v4/methods.py facts()).
const f = {
  checkpoints: [7, 30, 90, 180, 365], research_days: 90, stopped_days: 21, min_lift_pts: 0.5, min_t: 1.5, min_t_risk: 1.0,
  raw_beat_slack_pts: 1.0, embargo_days: 90, live_days: 30, live_min_calls: 300, luck_alpha: 0.05, time_blocks: 4, steady_min: 3,
  pbo_blocks: 8, winsor_pct: 1.0, realtime_verdict_dates: 20, risk_free_pct: 4.0, min_days_to_expiry: 30,
  yesno_max_days: 70, yesno_max_tilt: 0.3, yesno_skew_band_pct: 2.0,
  yesno_learn_min: 200, yesno_learn_test_pct: 30, yesno_learn_min_t: 1.5, yesno_learn_min_days: 5, starting_cash: 100000, stock_feed: 'iex',
  options_feed: 'indicative',
};
const v = methodsView(f);
assert.equal(v.checkpoints, '7, 30, 90, 180 and 365 days');
assert.equal(v.stoppedWeeks, '3 weeks');
assert.equal(methodsView(null).stoppedWeeks, '…');
assert.equal(v.minLift, '0.5 pts');
assert.equal(v.slack, '1 pt');
assert.equal(v.minT, 1.5);
assert.equal(v.minTRisk, 1);
assert.equal(v.liveCalls, '300');
assert.equal(v.steadyMin, 3);
assert.equal(v.alpha, '5% false alarms');
assert.equal(v.winsor, '1%');
assert.equal(v.riskFree, '4%');
assert.equal(v.skewBand, '2%');
assert.equal(v.cash, '$100,000');
assert.equal(v.tilt, '0.3 in log-odds (about ±7 points near 50%)');
assert.equal(v.learnMin, 200);
assert.equal(v.learnTestPct, '30%');
assert.equal(v.learnMinT, 1.5);
assert.equal(v.learnMinDays, 5);
assert.match(v.stockFeed, /IEX/);
assert.match(v.optionsFeed, /indicative/);
// options practice trades are model prices; only Close Call trades at the mid
assert.match(v.optionsFeed, /model prices/);
assert.match(v.optionsFeed, /only Close Call trades at the middle/);
// ... and only when its quotes are tight (yesno.py falls back to smile / line implied vols otherwise)
assert.match(v.optionsFeed, /tight enough to use/);

// Nothing loaded (or the request failed): no guessed numbers anywhere.
const e = methodsView(null);
for (const [k, val] of Object.entries(e)) {
  if (k === 'stockFeed' || k === 'optionsFeed' || k === 'feedCheck' || k === 'rateCheck' || k === 'billRate') continue; // feedCheck: '' (hidden) until a report loads
  assert.ok(String(val).includes('…'), `${k} should read … before the facts load, got ${val}`);
}
assert.equal(listDays([90]), '90 days');
assert.equal(tiltText(undefined), '…');
// A bigger cap reads off the curve, not a straight line: 1.0 in log-odds is ~23 points, not 25.
assert.equal(tiltText(1), '1 in log-odds (about ±23 points near 50%)');
console.log('methods tests passed');

// The nightly IEX-vs-official-close check (feedcheck), as /v4/methods sends it
{
  const fc = { at: '2026-12-14T03:10:00+00:00', tickers: 41, thin: 6, thin_usd_m: 20, sessions: 252, gap_med_bps: 1.2,
    gap_p95_bps: 9.84, gap_med_bps_thin: 4, gap_p95_bps_thin: 38.5, missing_pct: 0.4, iex_vol_pct: 2.31,
    beta_diff_med: 0.02, beta_diff_max: 0.11, grades: 1834, grade_flips: 7, grade_flip_pct: 0.38, grade_diff_med_pts: 0.031 };
  const t = methodsView({ ...f, feedcheck: fc }).feedCheck;
  assert.match(t, /for 40 stocks and funds our ideas named lately, plus the S&P 500 fund \(last run Dec 14\)/);
  assert.match(t, /IEX closes sat a median 1\.2 bps from the official ones, and 95% were within 9\.8 bps; for the 6 thinly traded ones \(under \$20M a day\), 95% within 38\.5 bps\./);
  assert.match(t, /IEX had no trade at all on 0\.4% of sessions and carried a median 2\.3% of each stock's volume/);
  assert.match(t, /Betas measured on the two differ by a median 0\.02 \(at most 0\.11\)\./);
  assert.match(t, /Of 1,834 grades given in the last 30 days .* 7 \(0\.38%\) would land on the other side of the S&P on the official closes; the median grade moves 0\.03 pts\. Grades stay on IEX/);
  // the live Dec 13 report: every session traded, and the grades hit the cap
  const live = methodsView({ ...f, feedcheck: { ...fc, missing_pct: 0, grades: 4000, grades_capped: true } }).feedCheck;
  assert.match(live, /IEX traded every session and carried/);
  assert.match(live, /Of the latest 4,000 grades given/);
  // nothing until there's a report, after a failed check, or when the app reads SIP itself
  assert.equal(methodsView(f).feedCheck, '');
  assert.equal(methodsView({ ...f, feedcheck: { at: fc.at, error: 'consolidated (SIP) bars refused' } }).feedCheck, '');
  assert.equal(methodsView({ ...f, stock_feed: 'sip', feedcheck: fc }).feedCheck, '');
  assert.match(methodsView({ ...f, feedcheck: { ...fc, grades: 0, thin: 0 } }).feedCheck, /95% were within 9\.8 bps\. IEX had/);
}

// The daily rate check (ratecheck): the flat rate vs the one SPY's and QQQ's options imply
{
  const rc = { day: '2026-12-14', rate: 0.0372, used: 0.04, effect: { call_pct: 0.62, odds_pts: 0.06, vol: 0.2, days: 30 },
    per: [{ underlying: 'SPY', rate: 0.0368, low: 0.035, high: 0.039, n: 9, min_days: 21, max_days: 118 },
      { underlying: 'QQQ', rate: 0.0379, low: 0.036, high: 0.040, n: 7, min_days: 21, max_days: 116 }] };
  const t = methodsView({ ...f, ratecheck: rc }).rateCheck;
  assert.match(t, /On Dec 14, SPY's and QQQ's own listed options implied 3\.72% a year/);
  assert.match(t, /SPY 3\.68% on 9 expirations 21–118 days out, QQQ 3\.79% on 7 expirations 21–116 days out\)\./);
  assert.match(t, /Our 4% is 0\.28 points higher\. That makes a 30-day at-the-money call about 0\.6% dearer \(puts the other way\) and moves Close Call's odds of a close above today's price by under 0\.1 points \(at 20% volatility\)\./);
  assert.match(t, /The app keeps its flat rate/);
  assert.match(methodsView({ ...f, ratecheck: { ...rc, rate: 0.0396 } }).rateCheck, /That's about the same as the 4% we use\./);
  const one = methodsView({ ...f, ratecheck: { ...rc, per: [rc.per[0]], rate: 0.0368 } }).rateCheck;
  assert.match(one, /On Dec 14, SPY's own listed options implied 3\.68%/);
  assert.equal(methodsView(f).rateCheck, '');
  assert.equal(methodsView({ ...f, ratecheck: { ...rc, per: [] } }).rateCheck, '');
  // the uncorrected reading, when the report has it
  const raw = methodsView({ ...f, ratecheck: { ...rc, per: [{ ...rc.per[0], raw: -0.1123 }, { ...rc.per[1], raw: -0.0412 }] } }).rateCheck;
  assert.match(raw, /Read straight off the quotes, it would come out -11\.23% \(SPY\) and -4\.12% \(QQQ\)\. So the check first takes/);
  assert.doesNotMatch(t, /Read straight off/);
  // no check has read a rate yet (Dec 14's first runs): say so instead of nothing
  const un = methodsView({ ...f, ratecheck: { unread: true, day: '2026-12-14', used: 0.04, typical_se: 0.0273, max_se: 0.01 } }).rateCheck;
  assert.match(un, /On Dec 14 their quotes were too scattered to read it to within a point \(each expiration's reading was uncertain by about ±2\.7 points, against a bar of ±1\), so there's no comparison yet\. The app keeps its flat 4%\./);
  assert.match(methodsView({ ...f, ratecheck: { unread: true, day: '2026-12-14', used: 0.04 } }).rateCheck, /within a point, so there's no/);
  // a big early-exercise correction: say how big, and the corrected readings' range
  const big = methodsView({ ...f, ratecheck: { unread: true, day: '2026-12-14', used: 0.04, typical_se: 0.03, max_se: 0.01, typical_move: 0.2091,
    ranges: [{ underlying: 'SPY', low: 0.04401, high: 0.08326, n: 8 }, { underlying: 'QQQ', low: 0.0512, high: 0.0512, n: 1 }] } }).rateCheck;
  assert.match(big, /which on Dec 14 pulled the readings down by about 21 points\./);
  assert.match(big, /After it, SPY's readings ran from 4\.40% to 8\.33% and QQQ's one reading was 5\.12%: not close enough to say how near 4% is \(we want each reading within ±1 point\)\. So there's no comparison yet; the app keeps its flat 4%\./);
}
// The Treasury bill yardstick (billrate)
{
  const br = { day: '2026-12-14', used: 0.04, m1: 0.0371, m3: 0.0366, m1_cc: 0.03704, m3_cc: 0.03643,
    effect: { call_pct: 1.21, odds_pts: 0.07, vol: 0.2, days: 30 } };
  const t = methodsView({ ...f, billrate: br }).billRate;
  assert.match(t, /On Dec 14, one-month bills yielded 3\.71% and three-month bills 3\.66% a year \(the Treasury's daily yield curve, quoted as simple interest; 3\.64% compounded continuously/);
  assert.match(t, /Our 4% is 0\.36 points higher\. That makes a 30-day at-the-money call about 1\.2% dearer \(puts the other way\) and moves Close Call's odds of a close above today's price by under 0\.1 points \(at 20% volatility\)\./);
  assert.match(t, /the app keeps its flat 4%/);
  // live 2027-01-01: m3_cc 0.04435 prints as 4.44%, so the gap reads 0.44 (not the unrounded 0.435 -> "0.43")
  const jan = methodsView({ ...f, billrate: { day: '2026-12-31', used: 0.04, m1: 0.0437, m3: 0.0446, m1_cc: 0.04362, m3_cc: 0.04435,
    effect: { call_pct: -0.74, odds_pts: -0.25, vol: 0.2, days: 30 } } }).billRate;
  assert.match(jan, /4\.44% compounded continuously, the way the option model counts it\)\. Our 4% is 0\.44 points lower\./);
  assert.match(methodsView({ ...f, billrate: { ...br, m3_cc: 0.0396 } }).billRate, /That's about the same as the 4% we use\./);
  assert.equal(methodsView(f).billRate, '');
  assert.equal(methodsView({ ...f, billrate: { ...br, m3: null } }).billRate, '');
  // with the bills shown, the options check no longer says there's no comparison at all
  const un = { unread: true, day: '2026-12-14', used: 0.04, typical_se: 0.03, max_se: 0.01, typical_move: 0.17,
    ranges: [{ underlying: 'SPY', low: 0.045, high: 0.078, n: 8 }] };
  const both = methodsView({ ...f, ratecheck: un, billrate: br });
  assert.match(both.rateCheck, /So that check gives no comparison yet\.$/);
  assert.doesNotMatch(both.rateCheck, /no comparison yet; the app keeps/);
  assert.match(methodsView({ ...f, ratecheck: { unread: true, day: '2026-12-14', used: 0.04 }, billrate: br }).rateCheck, /so that check gives no comparison yet\.$/);
}
console.log('rate check text tests passed');
