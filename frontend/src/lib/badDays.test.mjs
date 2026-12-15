import assert from 'node:assert/strict';
import { badDaysLine, badDaysNote, dayText } from './badDays.js';

const b = { days: 252, var_level: 0.95, var_rank: 13, var_usd: 1240, var_pct: 1.24, es_level: 0.975, es_n: 7, es_usd: 1810,
  es_pct: 1.81, worst_usd: 2950, worst_day: '2026-04-06', first_day: '2025-12-12', last_day: '2026-12-14' };
assert.equal(badDaysLine(b), 'On 13 of the past 252 trading days (1 in 20), today\'s mix would have lost $1,240 or more in a day '
  + '(1.2% of your account). The worst 7 (1 in 40) lost $1,810 on average, and the worst day (Apr 6, 2026) lost $2,950.');
assert.match(badDaysLine({ ...b, var_pct: 0.42 }), /\(0\.42% of your account\)/);
assert.match(badDaysNote(b, true), /95% value at risk and 97\.5% expected shortfall/);
assert.match(badDaysNote(b, true), /Dec 12, 2025 to Dec 14, 2026/);
assert.match(badDaysNote(b, true), /options repriced in full/);
// Basel's 97.5% ES is a 10-day-plus, stressed-period measure: the note must not call this one-day figure the banks' own
assert.doesNotMatch(badDaysNote(b, true), /measure banks report/);
assert.match(badDaysNote(b, true), /over 10 days or more and on a stressed period/);
assert.doesNotMatch(badDaysNote(b, false), /options/);
// a hedged mix that never lost on 1 day in 20
assert.match(badDaysLine({ ...b, var_usd: -5, worst_usd: 40 }), /fewer than 1 day in 20\. Its worst day was Apr 6, 2026: −\u2060\$40\./);
assert.equal(badDaysLine(null), null);
assert.equal(dayText('2027-01-04'), 'Jan 4, 2027');
console.log('badDays ok');
