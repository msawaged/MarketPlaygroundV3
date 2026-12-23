// Run: node frontend/src/lib/reliability.test.mjs
import assert from 'node:assert/strict';
import { reliabilityText, topStep, addsUp, stepPath, bandPoints } from './reliability.js';

// Live Dec 22: 238 graded questions over 19 closing days (the scorecard's own rows).
const live = {
  n: 238, days: 19, unc: 0.246, min_days: 5, base_rate: 0.437,
  brain: { brier: 0.2497, mcb: 0.017, dsc: 0.0133, curve: [[0.246, 0.363, 0.0, 9], [0.364, 0.469, 0.333, 60], [0.47, 0.496, 0.429, 28], [0.497, 0.514, 0.462, 13], [0.515, 0.527, 0.5, 14], [0.527, 0.556, 0.515, 33], [0.556, 0.852, 0.519, 81]],
    band: [[0.4, 0.161, 0.458], [0.45, 0.164, 0.509], [0.5, 0.222, 0.626]] },
  market: { brier: 0.2391, mcb: 0.0189, dsc: 0.0259, curve: [[0.206, 0.382, 0.0, 12], [0.388, 0.465, 0.275, 51], [0.561, 0.82, 0.603, 73]] },
  d_mcb: -0.0019, d_dsc: -0.0126, d_mcb_90: [-0.0089, 0.0057], d_dsc_90: [-0.0212, -0.0025], verdict: 'discrimination',
};
let t = reliabilityText(live);
assert.match(t.head, /On 238 graded questions \(19 closing days\)/);
assert.match(t.head, /Uncertainty \(0\.246\)/);
assert.match(t.head, /44% ended above the line/);
assert.deepEqual(t.rows.map((r) => [r.who, r.mcb, r.dsc, r.brier, r.adds]), [
  ['Brain', '0.017', '0.013', '0.250', true],
  ['Market', '0.019', '0.026', '0.239', true],
]);
assert.match(t.verdict, /^The gap is in sorting, not calibration/);
assert.match(t.verdict, /brain minus market −0\.002, 90% range −0\.009 to \+0\.006, which includes zero/);
assert.match(t.verdict, /0\.013 vs the market's 0\.026; brain minus market −0\.013, 90% range −0\.021 to −0\.003/);
assert.equal(t.tone, 'notable');
assert.equal(t.example, "On the chart's right-hand end: the 81 questions the brain gave its highest odds (56% to 85%) came true 52% of the time; the market's 73 highest (56% to 82%) came true 60%.");

// Ranges straddle zero: never name a cause.
t = reliabilityText({ ...live, verdict: 'unclear', d_dsc_90: [-0.02, 0.004] });
assert.match(t.verdict, /^Too few questions to tell/);
assert.equal(t.tone, 'neutral');
t = reliabilityText({ ...live, verdict: 'calibration' });
assert.match(t.verdict, /never saw/);
t = reliabilityText({ ...live, days: 3, verdict: 'too_early', d_mcb_90: undefined });
assert.match(t.verdict, /waits for 5 closing days \(3 so far\)/);
assert.equal(reliabilityText(null), null);
assert.equal(reliabilityText({ n: 0 }), null);

// A rounding miss is flagged, not hidden.
assert.equal(addsUp({ mcb: 0.0174, dsc: 0.0126, brier: 0.2512 }, 0.2464), false);
assert.deepEqual(topStep(live.market), { lo: 0.561, hi: 0.82, rate: 0.603, n: 73 });
assert.equal(topStep({ curve: [] }), null);

// Chart geometry: x 0..1 -> 0..100, y 0..1 -> 100..0.
const sx = (p) => p * 100;
const sy = (p) => 100 - p * 100;
assert.equal(stepPath([[0.2, 0.3, 0.1, 5], [0.4, 0.6, 0.5, 9]], sx, sy), 'M20.0 90.0 H30.0 H40.0 V50.0 H60.0');
assert.equal(bandPoints([[0.4, 0.2, 0.5], [0.5, 0.3, 0.6]], sx, sy), '40.0,50.0 50.0,40.0 50.0,70.0 40.0,80.0');
assert.equal(bandPoints([[0.4, 0.2, 0.5]], sx, sy), '');
console.log('reliability ok');
