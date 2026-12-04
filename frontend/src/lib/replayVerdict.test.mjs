// node src/lib/replayVerdict.test.mjs
import assert from 'node:assert/strict';
import { replayVerdict } from './replayVerdict.js';

const r = (b, s, right, beat) => ({ basket_return: b, spy_return: s, belief_right: right, beat_spy: beat });

// Bearish call, picks rose 39.8% while the S&P rose 73.1%: lost money short, but trailed the market (graded right).
const v = replayVerdict(r(0.398, 0.731, false, true), false);
assert.match(v, /betting against them would have lost money/);
assert.match(v, /trail the S&P 500 by 33\.3 pts/);
assert.match(v, /graded against the S&P 500/);

// Bearish, fell 5% while the S&P fell 10%: "the market did even better" made no sense for a fall.
assert.equal(replayVerdict(r(-0.05, -0.10, true, false), false),
  'They fell, but the S&P 500 fell 5.0 pts more. Calls here are graded against the S&P 500.');
assert.match(replayVerdict(r(-0.2, 0.1, true, true), false), /would have paid off/);
assert.equal(replayVerdict(r(0.2, 0.1, false, false), false), "They didn't fall, so the belief wouldn't have paid off.");

// Bullish.
assert.equal(replayVerdict(r(0.3, 0.1, true, true), true), 'The belief would have paid off, and beaten the market.');
assert.match(replayVerdict(r(0.1, 0.2, true, false), true), /^Right direction, but the S&P 500 did 10\.0 pts better\./);
assert.match(replayVerdict(r(-0.05, -0.15, false, true), true), /lost money, though they did 10\.0 pts better than the S&P 500/);
assert.equal(replayVerdict(r(-0.1, 0.1, false, false), true), "The belief wouldn't have paid off over that year.");

console.log('replayVerdict ok');
