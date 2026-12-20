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
console.log('prefs ok');
