// Run: node frontend/src/lib/lean.test.mjs
import assert from 'node:assert/strict';
import { leanText } from './lean.js';

// Live Dec 3 record: 112 graded over 9 closing days, Brier 0.2394 vs 0.2271, past 2 errors -> 'worse'.
const worse = { graded: 112, days: 9, verdict: 'worse', brier_brain: 0.2394, brier_market: 0.2271, disagree: { n: 21, right: 7 }, min_days: 5 };
let t = leanText('starting rules', worse);
assert.equal(t.label, "Brain's lean (starting rules, has trailed the market)");
assert.ok(t.trailing);
assert.match(t.note, /worse than the market's odds alone: on 112 graded questions closing on 9 days/);
assert.match(t.note, /Brier 0\.2394 vs the market's 0\.2271/);
assert.match(t.note, /right 7 of 21/);
assert.match(t.note, /Read the market's odds as the better guide/);
assert.doesNotMatch(t.note + t.label, /untested/);

// never "untested" once anything is graded; too early names the days
t = leanText('starting rules', { graded: 20, days: 2, verdict: 'too_early', min_days: 5 });
assert.equal(t.label, "Brain's lean (starting rules, not proven yet)");
assert.match(t.note, /On 20 graded questions closing on 2 days it's too early/);
assert.match(t.note, /waits for 5 days, 2 so far/);
assert.ok(!t.trailing);

// scorecard not loaded yet / nothing graded
t = leanText('starting rules', null);
assert.equal(t.label, "Brain's lean (starting rules, not proven yet)");
assert.match(t.note, /None of its answers are graded yet/);

t = leanText('starting rules', { graded: 200, days: 12, verdict: 'about_same', brier_brain: 0.23, brier_market: 0.231 });
assert.match(t.label, /no better than the market so far/);
assert.match(t.note, /On 200 graded questions closing on 12 days, their odds and the market's have been about even/);

t = leanText('starting rules', { graded: 1, days: 1, verdict: 'better' });
assert.match(t.note, /On 1 graded question, their odds/);
assert.doesNotMatch(t.note, /Brier/);

// learned lean keeps its own wording
t = leanText('learned', worse);
assert.equal(t.label, "Brain's lean (learned)");
assert.ok(!t.trailing);
console.log('lean ok');
