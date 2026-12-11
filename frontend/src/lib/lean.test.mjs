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

// ---- learnText: the Close Call learning status (scorecard.learning)
import { learnText } from './lean.js';
const base = { min_graded: 200, min_t: 1.5, min_days: 5, test_share: 0.3 };
assert.equal(learnText(null, 10), null);
// live Dec 10: 160 graded, waiting for 200
let s = learnText({ ...base, active: false, graded: 160, note: 'waiting for 200 graded questions', at: '2026-12-11T00:13:34+00:00' }, 160);
assert.match(s, /^Learning comes next: once 200 questions are graded \(160 so far\)/);
assert.match(s, /newest 30%, which it never saw/);
assert.match(s, /t of 1\.5 or more, each closing day counted once, on at least 5 closing days/);
// status not written yet: falls back to the record's count
assert.match(learnText({ ...base, active: null, graded: null }, 42), /\(42 so far\)/);
// tested, too few closing days
s = learnText({ ...base, active: false, graded: 210, test_n: 63, test_days: 3, t: 2.4, t_iid: 2.4, t_days: 2.9, at: '2026-12-16T01:00:00+00:00' }, 210);
assert.match(s, /^Last learning test \(Dec 15\): the 63 questions it never trained on close on only 3 days/);
assert.match(s, /waits for 5 closing days before judging\. Starting rules stay\./);
// tested, failed
s = learnText({ ...base, active: false, graded: 300, test_n: 90, test_days: 7, t: 0.83, t_iid: 1.9, t_days: 0.83, brier_model: 0.2401, brier_market: 0.2433, at: '2026-12-22T01:00:00+00:00' }, 300);
assert.match(s, /on 90 questions it never trained on, closing on 7 days, its odds scored Brier 0\.2401 vs the market's 0\.2433 \(t 0\.8, needs 1\.5 with each closing day counted once\)/);
assert.match(s, /Not enough to replace the starting rules/);
// live
s = learnText({ ...base, active: true, graded: 400, test_n: 120, test_days: 11, t: 2.1, t_days: 2.1, brier_model: 0.22, brier_market: 0.23, at: '2026-12-30T01:00:00+00:00' }, 400);
assert.match(s, /^Learned lean: live \(tested Dec 29\)\. On 120 questions it never trained on, closing on 11 days, its odds beat the market's \(Brier 0\.22 vs the market's 0\.23; t 2\.1, each closing day counted once\)/);
assert.match(s, /goes back to the starting rules if it stops passing/);
