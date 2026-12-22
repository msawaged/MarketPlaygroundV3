import assert from 'node:assert/strict';
import { weakPoints, shortDay } from './review.js';

assert.equal(shortDay('2026-10-28', 91), 'Jan 27');
assert.equal(shortDay('2026-11-18'), 'Nov 18');
assert.equal(shortDay(''), '');

// Shaped like the live payloads of Dec 21.
const brain = {
  forward: { since: '2026-10-28', by_days: { 30: { beliefs: 2613, days: 22, lift: 0.0046, im_q: 1, im_from: '2026-10-28', im_to: '2026-11-18' } } },
  skill: { luck: { bar_ever: 3.36, tries_ever: 65, app_t_nw: 1.91 }, ranker: { active: true, oos: { lift_t_nw: 2.9 } } },
};
const yesno = { graded: 216, days: 18, brier_market: 0.2413, brier_brain: 0.2511, verdict: 'worse' };
const methods = { risk_free_pct: 4.0, billrate: { m3_cc: 0.04398 } };
const W = weakPoints({ brain, yesno, methods });
assert.deepEqual(W.map((w) => w.key), ['realtime', 'backtest', 'closecall', 'options']);
assert.equal(W[0].text, "Calls made before the result existed are the fair test, and 2,613 of them are graded 30 days on so far, made on 22 days (Oct 28 to Nov 18), all inside one 30-day stretch of market, so closer to one bet than to many. There the #1 idea leads our average idea for the same belief by +0.5 points; we don't call that skill yet. The first 90-day grades, the horizon the backtest is scored on, arrive Jan 27.");
assert.match(W[1].text, /chosen out of 65 ways we tested; .* doesn't clear the bar that many tries call for \(t 2\.9, needs 3\.36\)\.$/);
assert.match(W[2].text, /done worse than the market's, by more than luck would explain \(Brier score 0\.251 against the market's 0\.241, lower is better, on 216 graded questions over 18 closing days\)/);
assert.match(W[3].text, /at a flat 4% rate \(three-month Treasury bills: 4\.40%, compounded continuously\)/);

// More stretches, a 90-day checkpoint in: no "one bet", no arrival date. Old way live: its own overlap t.
const later = weakPoints({ brain: { forward: { since: '2026-10-28', by_days: { 30: { beliefs: 9000, days: 60, lift: -0.002, im_q: 3 }, 90: {} } },
  skill: { luck: { bar_ever: 3.36, tries_ever: 65, app_t_nw: 3.5 }, ranker: { active: false } } } });
assert.match(later[0].text, /made on 60 days, across 3 separate 30-day stretches of market\. .* by −\u20600\.2 points; we don't call that skill yet\.$/);
assert.match(later[1].text, /it clears the bar .* \(t 3\.5, needs 3\.36\)\.$/);
assert.deepEqual(later.map((w) => w.key), ['realtime', 'backtest', 'options']);

// Nothing loaded: only the lines that need no numbers, never a guess.
const none = weakPoints({});
assert.deepEqual(none.map((w) => w.key), ['backtest', 'options']);
assert.ok(!/\bt \d/.test(none[0].text));
assert.match(none[1].text, /at a flat risk-free rate, each strike's/);
// Close Call too early for a verdict: left out.
assert.equal(weakPoints({ yesno: { ...yesno, verdict: 'too_early' } }).some((w) => w.key === 'closecall'), false);
console.log('review ok');
const better = weakPoints({ yesno: { ...yesno, verdict: 'better', brier_brain: 0.23 } }).find((w) => w.key === 'closecall');
assert.equal(better.title, "The brain's odds against the market's");
assert.match(better.text, /done better than the market's so far/);
console.log('review titles ok');
