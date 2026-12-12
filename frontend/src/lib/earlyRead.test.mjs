// Run: node frontend/src/lib/earlyRead.test.mjs
import assert from 'node:assert/strict';
import { earlyCheckFor, earlyReadLine } from './earlyRead.js';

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
console.log('earlyRead ok');
