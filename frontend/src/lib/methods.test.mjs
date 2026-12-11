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
  if (k === 'stockFeed' || k === 'optionsFeed') continue;
  assert.ok(String(val).includes('…'), `${k} should read … before the facts load, got ${val}`);
}
assert.equal(listDays([90]), '90 days');
assert.equal(tiltText(undefined), '…');
// A bigger cap reads off the curve, not a straight line: 1.0 in log-odds is ~23 points, not 25.
assert.equal(tiltText(1), '1 in log-odds (about ±23 points near 50%)');
console.log('methods tests passed');
