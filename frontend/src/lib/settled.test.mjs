// Run: node frontend/src/lib/settled.test.mjs
import assert from 'node:assert/strict';
import { settledLine } from './settled.js';

assert.equal(settledLine(null), null);
assert.equal(settledLine({ n: 1701 }), null);   // older stored check: say nothing

// today's shape: 15 call days in one stretch
const one = settledLine({ gap_cs: { gap: 0.0113, calls: 1701, dates: 15, first: '2026-10-28', last: '2026-11-11', stretches: 1,
  stretch_days: 30, min_units: 5, settled: null,
  by_date: { t: 15, mean: 0.011, lo: 0.004, hi: 0.019, settled: true }, by_stretch: { t: 1, mean: 0.011, lo: null, hi: null } } });
assert.equal(one.head, 'Settled yet? Not yet.');
assert.equal(one.text, "Its lead over the old way's #1 on the same calls is +1.1 pts. Averaged per call day, the range that stays honest however often we re-check it runs +0.4 to +1.9 pts (with under 30 call days it is approximate). But those 15 call days (Oct 28 to Nov 11) sit in one 30-day market stretch, and calls that close together share the same market moves, so that range is if anything too narrow. We call it settled once the range across separate 30-day stretches clears zero, which needs at least 5 of them; there's 1 so far. This is about how much the record can tell so far, not a verdict on the rule.");

// too few days
const few = settledLine({ gap_cs: { gap: -0.002, dates: 3, first: '2026-12-01', last: '2026-12-03', stretches: 1, settled: null,
  by_date: { t: 3, lo: null, hi: null }, by_stretch: { t: 1, lo: null } } });
assert.match(few.text, /is -0\.2 pts\. Its 3 call days \(Dec 1 to Dec 3\) are too few for a range yet\./);

// enough stretches, still includes zero
const open = settledLine({ gap_cs: { gap: 0.005, dates: 120, first: '2026-10-28', last: '2027-04-30', stretches: 6, settled: null,
  by_date: { t: 120, lo: -0.001, hi: 0.011 }, by_stretch: { t: 6, lo: -0.01, hi: 0.02 } } });
assert.match(open.text, /runs -0\.1 to \+1\.1 pts\. But those 120 call days/);
assert.match(open.text, /6 separate 30-day stretches/);
assert.match(open.text, /Across those 6 stretches the range runs -1\.0 to \+2\.0 pts, which still includes zero\./);

// settled
const done = settledLine({ gap_cs: { gap: -0.008, dates: 150, first: '2026-10-28', last: '2027-05-30', stretches: 7, settled: 'behind',
  by_date: { t: 150, lo: -0.02, hi: -0.004 }, by_stretch: { t: 7, lo: -0.03, hi: -0.001 } } });
assert.equal(done.head, 'Settled: behind.');
assert.match(done.text, /Over 7 separate 30-day stretches, the range .* runs -3\.0 to -0\.1 pts, clear of zero\./);

console.log('settled ok');
