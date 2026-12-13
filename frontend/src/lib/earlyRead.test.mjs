// Run: node frontend/src/lib/earlyRead.test.mjs
import assert from 'node:assert/strict';
import { earlyCheckFor, earlyReadLine, positionEarlyRead } from './earlyRead.js';

assert.equal(earlyCheckFor(3, 90, null), 7);
assert.equal(earlyCheckFor(45, 90, null), 30);
assert.equal(earlyCheckFor(45, 90, { checkpoint_days: 7 }), 7);     // its graded early check wins
assert.equal(earlyCheckFor(3, 7, null), null);                      // 7-day call: nothing earlier
assert.equal(earlyCheckFor(40, 30, null), null);                    // reached its own check
assert.equal(earlyCheckFor(100, 90, { checkpoint_days: 90 }), null);

const flips = { bullish: { '7>90': { n: 2400, behind: 1227, behind_ahead: 427, ahead: 1173, ahead_behind: 608 } } };
const wrong = earlyReadLine(flips, 'bullish', 7, 90, false);
assert.equal(wrong, 'Early read. Of 1,227 bullish calls going the wrong way vs the S&P after a week, 35% ended the right way at the 90-day check; of 1,173 going the right way, 52% ended the wrong way.');
const right = earlyReadLine(flips, 'bullish', 7, 90, true);
assert.equal(right, 'Early read. Of 1,173 bullish calls going the right way vs the S&P after a week, 52% ended the wrong way at the 90-day check; of 1,227 going the wrong way, 35% ended the right way.');
assert.equal(earlyReadLine(flips, 'bullish', 7, 90, null), wrong);
assert.equal(earlyReadLine(flips, 'bullish', 30, 90, false), null);   // no cell: no line
assert.equal(earlyReadLine(flips, 'bearish', 7, 90, false), null);
assert.equal(earlyReadLine(null, 'bullish', 7, 90, false), null);
// Practice share positions: long = bullish, short = bearish, read against the usual 90-day check.
const now = Date.parse('2026-12-12T12:00:00Z');
const day = 86400000;
const at = (d) => new Date(now - d * day).toISOString();
assert.deepEqual(positionEarlyRead({ position_type: 'long', opened_at: at(3), vs_spy: { ahead: -12.4 } }, now),
  { direction: 'bullish', early: 7, own: 90, rightNow: false });
assert.deepEqual(positionEarlyRead({ position_type: 'short', opened_at: at(40), vs_spy: { ahead: 8 } }, now),
  { direction: 'bearish', early: 30, own: 90, rightNow: true });
assert.equal(positionEarlyRead({ position_type: 'long', opened_at: at(3), vs_spy: { ahead: 0.2 } }, now).rightNow, null);  // even
assert.equal(positionEarlyRead({ position_type: 'long', opened_at: at(3) }, now).rightNow, null);                        // not measured
assert.equal(positionEarlyRead({ position_type: 'long', opened_at: at(95) }, now), null);   // held past the usual check
assert.equal(positionEarlyRead({ position_type: 'long', opened_at: null }, now), null);
assert.equal(positionEarlyRead({ position_type: 'long', opened_at: 'not a date' }, now), null);
assert.equal(positionEarlyRead({ position_type: 'call', opened_at: at(3) }, now), null);
assert.equal(positionEarlyRead(null, now), null);
console.log('earlyRead ok');
