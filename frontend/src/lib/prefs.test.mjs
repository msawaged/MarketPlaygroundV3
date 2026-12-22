// Run: node frontend/src/lib/prefs.test.mjs
import assert from 'node:assert/strict';
import { expiryNote } from './prefs.js';

// Dec 20, 2026: "1 month" gets the Feb 19 monthly (Jan 15 is only 26 days out), "3 months" the Apr 16 one
assert.match(expiryNote(30, '2026-12-20', '2027-02-19'), /^You said 1 month; this expires in 61 days\./);
assert.match(expiryNote(90, '2026-12-20', '2027-04-16'), /^You said 3 months; this expires in 117 days\./);
assert.match(expiryNote(45, '2026-12-20', '2027-02-19'), /at least 45 days out/);
// across the March clock change the count stays whole days
assert.match(expiryNote(30, '2027-03-10', '2027-04-30'), /in 51 days/);
// close enough, no time asked for ("AI decides"), or no dates: nothing to explain
assert.equal(expiryNote(30, '2026-12-16', '2027-01-15'), '');
assert.equal(expiryNote(null, '2026-12-20', '2027-02-19'), '');
assert.equal(expiryNote(30, undefined, '2027-02-19'), '');
assert.equal(expiryNote(30, '2026-12-20', null), '');
// "AI decides": the AI's own reading (mostly 180 days) is explained as read, not said
assert.match(expiryNote(180, '2026-12-22', '2027-07-16', { read: true }), /^We read your belief as about 6 months; this expires in 206 days\. .*at least 6 months out/);
assert.match(expiryNote(120, '2026-12-22', '2027-05-21', { read: true }), /^We read your belief as about 4 months; this expires in 150 days\./);
assert.match(expiryNote(730, '2026-12-22', '2029-01-19', { read: true }), /about 2 years/);
// under 30 days the 30-day floor sets the date, and the note says so
assert.match(expiryNote(14, '2026-12-22', '2027-02-19', { read: true }), /about 2 weeks; this expires in 59 days\. Options here are never shorter than 30 days/);
assert.equal(expiryNote(14, '2026-12-16', '2027-01-15', { read: true }), '');
console.log('prefs ok');

// budgetFromText: an amount stated as the person's budget, nothing else
import { budgetFromText as bt } from './prefs.js';
assert.equal(bt('AI chip demand will keep rising over the next 2 weeks, I have $3,000'), 3000);
assert.equal(bt('I want to invest $500 in clean energy'), 500);
assert.equal(bt('airlines will crash, I can risk 2k'), 2000);
assert.equal(bt('Everyone is getting a pet. $1,500 to invest'), 1500);
assert.equal(bt('putting in $750 on chip stocks'), 750);
assert.equal(bt('I have 300 dollars, oil goes up'), 300);
assert.equal(bt('budget of $2.5k, AI keeps growing'), 2500);
assert.equal(bt("I've got $10,000 and think banks will rally"), 10000);
// prices, targets and market sizes are not budgets
assert.equal(bt('NVDA will hit $250 by summer'), 0);
assert.equal(bt('Nvidia becomes a $5 trillion company'), 0);
assert.equal(bt('oil goes back to $100'), 0);
assert.equal(bt('I have a feeling AAPL drops to $150'), 0);
assert.equal(bt('I bet $5 trillion gets spent on AI'), 0);
assert.equal(bt('Potatoes are in demand'), 0);
assert.equal(bt('I have $5'), 0);   // under the $10 minimum
assert.equal(bt(''), 0);
console.log('budgetFromText ok');
