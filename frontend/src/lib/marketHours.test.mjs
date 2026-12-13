import assert from 'node:assert/strict';
import { regularHours, nyDay, earlyCloseDay } from './marketHours.js';

// 2 pm ET on Thu Dec 24 2026 (19:00 UTC): an early-close day
assert.equal(nyDay(new Date('2026-12-24T19:00:00Z')), '2026-12-24');
assert.equal(regularHours(new Date('2026-12-24T19:00:00Z')), '9:30 am–1 pm ET today, an early close');
// 11 pm ET on Dec 23 is still Dec 23 in New York (04:00 UTC Dec 24)
assert.equal(regularHours(new Date('2026-12-24T04:00:00Z')), '9:30 am–4 pm ET');
// an ordinary day
assert.equal(regularHours(new Date('2026-12-18T19:00:00Z')), '9:30 am–4 pm ET');
assert.equal(earlyCloseDay('2026-11-27'), true);
assert.equal(earlyCloseDay('2026-12-31'), false);
console.log('marketHours ok');
