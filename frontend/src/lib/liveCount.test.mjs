// Run: node frontend/src/lib/liveCount.test.mjs
import assert from 'node:assert/strict';
import { liveCountNote } from './liveCount.js';

const base = { n: 1553, days: 30, need: ['rskew'], checked_at: '2026-12-12T07:00:00+00:00' };
assert.equal(liveCountNote({ ...base, graded: 1696, ranker_ordered: 8, missing_inputs: 135 }),
  "That's 1,553 of the 1,696 real-time calls graded 30 days on when it was last checked (Dec 12), leaving out 8 the ranker itself ordered (their #1 wasn't the old way's, so there's nothing to compare) and 135 where some idea doesn't have the skew reading this rule ranks on yet (it's filled in a few hundred a night).");
// the parts add up
assert.equal(1553 + 8 + 135, 1696);
assert.equal(liveCountNote({ ...base, graded: 1561, ranker_ordered: 8, missing_inputs: 0 }),
  "That's 1,553 of the 1,561 real-time calls graded 30 days on when it was last checked (Dec 12), leaving out 8 the ranker itself ordered (their #1 wasn't the old way's, so there's nothing to compare).");
assert.equal(liveCountNote({ n: 400, days: 30, graded: 400, ranker_ordered: 0, missing_inputs: 0 }),
  "That's every real-time call graded 30 days on.");
assert.match(liveCountNote({ ...base, need: ['zzz'], graded: 10, ranker_ordered: 0, missing_inputs: 2, n: 8 }), /the input this rule ranks on/);
// older stored checks have no breakdown: say nothing rather than guess
assert.equal(liveCountNote({ n: 1553, days: 30 }), '');
assert.equal(liveCountNote(null), '');
console.log('liveCount ok');
