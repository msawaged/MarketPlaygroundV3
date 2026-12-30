import assert from 'node:assert/strict';
import { whyFirstText } from './whyFirst.js';

const base = { kind: 'rule', rule: 'avoid right-skewed stocks (-z_rskew)', input: 'rskew', favours: 'low', place: 1, of: 5, app_first: 'NVDA', lift: 0.0145, n: 2703 };
const t = whyFirstText(base, 'AMD');
assert.equal(t.lead, 'The brain\'s research rule ("avoid right-skewed stocks") puts first the idea whose daily moves over the past 3 months had the fewest rare big jumps up (the least lottery-like). Of the 5 ideas we found going your way, AMD ranked 1st on that. Without the rule, NVDA would have been first.');
assert.equal(t.record, 'On 2,703 practice calls it never saw, the rule\'s #1 beat the call\'s average idea by +1.5 pts after 90 days. Practice calls were written in autumn 2026 as of past dates, so hindsight can flatter them, and the rule was chosen from many we tried, so part of that may be luck. On any single call it is often wrong.');

// bearish end, the app agreed
const b = whyFirstText({ ...base, favours: 'high', app_first: null }, 'XLE');
assert.match(b.lead, /most rare big jumps up/);
assert.match(b.lead, /The app's own score had it first too\.$/);

// a rule without a plain-words entry falls back to its input label
assert.match(whyFirstText({ ...base, rule: 'betting against beta (-z_beta)', input: 'beta' }, 'KO').lead, /the idea with the lowest beta\./);
// no record numbers: still says the limits
assert.equal(whyFirstText({ ...base, lift: null }, 'AMD').record, 'It was chosen from many rules we tried, and on any single call it is often wrong.');
// learned model: no made-up reason
assert.match(whyFirstText({ kind: 'learned' }, 'AMD').lead, /no single reason/);
// nothing to say
assert.equal(whyFirstText(null, 'AMD'), null);
assert.equal(whyFirstText({ ...base, place: 2 }, 'AMD'), null);
assert.equal(whyFirstText({ ...base, of: 1 }, 'AMD'), null);
console.log('whyFirst ok');
