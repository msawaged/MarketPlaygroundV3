// Run: node frontend/src/lib/closeCallTeaser.test.mjs
import assert from 'node:assert/strict';
import { wantsCloseCall, pickQuestions, recordLine, teaser } from './closeCallTeaser.js';

assert.equal(wantsCloseCall('/close-call'), true);
assert.equal(wantsCloseCall('/close-call?ref=tt'), true);
assert.equal(wantsCloseCall('/yes-no'), true);
assert.equal(wantsCloseCall('/close-callx'), false);
assert.equal(wantsCloseCall('/select-tool'), false);
assert.equal(wantsCloseCall(null), false);

const q = (ticker, level, market_p, extra = {}) => ({ ticker, level, market_p, brain_p: 0.5, expiration: '2026-12-16', asked: '2026-12-10', result: 'open', spot: level * 1.01, ...extra });
const recent = [
  q('AVGO', 330, 0.576),
  q('XOM', 160, 0.625),
  q('SPY', 680, 0.498, { expiration: '2026-12-15' }),
  q('SPY', 690, 0.40),                              // same ticker: one per ticker
  q('NVDA', 182.5, 0.51),
  q('OLD', 10, 0.5, { asked: '2026-12-09' }),        // an older day's question
  q('DONE', 10, 0.5, { result: 'right' }),           // graded
  q('PAST', 10, 0.5, { expiration: '2026-12-09' }),  // closing day passed, not graded yet
];
const rows = pickQuestions(recent, '2026-12-10');
assert.deepEqual(rows.map((r) => r.question), ['SPY above $680', 'NVDA above $182.50', 'AVGO above $330']);
assert.equal(rows[0].odds, '49.8% yes');            // near 50 keeps a decimal
assert.equal(rows[1].odds, '51% yes');
assert.equal(rows[2].spot, '$333.30 when asked'); // asking-time price, not live
assert.equal(rows[0].early, false);
// Dec 15 (Polish): a question closing on Christmas Eve's 1 pm early close says so.
assert.equal(pickQuestions([q('XOM', 150, 0.52, { expiration: '2026-12-24' })], '2026-12-10')[0].early, true);
assert.deepEqual(pickQuestions([], '2026-12-10'), []);
assert.deepEqual(pickQuestions(null, '2026-12-10'), []);

// Live Dec 10: 160 graded over 13 closing days, market's favourite right 65%, brain's side 60%.
assert.equal(recordLine({ graded: 160, days: 13, market_side_right: 0.65, brain_side_right: 0.6 }),
  'On 160 graded questions over 13 closing days, the side the market favoured came true 65% of the time; the brain\'s side came true 60%.');
// Live Dec 14: with the odds beside it and the brain's verdict.
const live = { graded: 170, days: 14, market_side_right: 0.641, brain_side_right: 0.6, verdict: 'worse',
  odds_check: { overall: { n: 170, days: 14, odds: 0.576, won: 0.641, verdict: 'fits' } } };
assert.equal(recordLine(live),
  'On 170 graded questions over 14 closing days, the side the market favoured came true 64% of the time (its odds said 58% on average, a gap luck can explain so far); the brain\'s side came true 60%, and its odds have been further from what happened than the market\'s, by more than luck would explain.');
assert.match(recordLine({ ...live, verdict: 'too_early', odds_check: { overall: { n: 170, odds: 0.576, verdict: 'too_early' } } }),
  /said 58% on average, too early to say if the gap is real\); the brain's side came true 60%\.$/);
assert.match(recordLine({ ...live, odds_check: { overall: { n: 170, odds: 0.64, verdict: 'fits' } } }), /\(its odds said 64% on average\)/);
assert.doesNotMatch(recordLine({ ...live, odds_check: { overall: { n: 150, odds: 0.576, verdict: 'fits' } } }), /its odds said/); // other questions
assert.match(recordLine({ ...live, verdict: 'about_same' }), /60%, its odds about even with the market's\.$/);
assert.equal(recordLine({ graded: 5, market_side_right: 1 }), null);
assert.equal(recordLine(null), null);

assert.equal(teaser({ graded: 0, recent: [] }, '2026-12-10'), null);
const t = teaser({ graded: 160, days: 13, market_side_right: 0.65, brain_side_right: 0.6, recent }, '2026-12-10', 2);
assert.equal(t.rows.length, 2);
assert.match(t.record, /^On 160 graded/);
assert.equal(t.title, 'Open questions the brain asked today');
assert.equal(teaser({ graded: 0, recent }, '2026-12-11').title, 'Open questions the brain asked on Thu, Dec 10');
console.log('closeCallTeaser tests passed');
