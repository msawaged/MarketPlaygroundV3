import assert from 'node:assert/strict';
import { trendAgeWords } from './trendAge.js';

const xmas = new Date('2026-12-25T15:00:00Z');       // Fri Dec 25 2026, a holiday; newest bar is Thu Dec 24
const thuNoon = new Date('2026-12-24T16:00:00Z');    // during Thursday's session: the newest bar is today's
const sat = new Date('2026-12-19T15:00:00Z');        // Saturday after Fri Dec 18

assert.deepEqual(trendAgeWords({ dir: -1, age: 1, as_of: '2026-12-24' }, thuNoon),
  { badge: 'since today', note: "It only turned down today, so the trend isn't settled." });
assert.deepEqual(trendAgeWords({ dir: -1, age: 1, as_of: '2026-12-24' }, xmas),
  { badge: 'since yesterday', note: "It only turned down yesterday, so the trend isn't settled." });
assert.deepEqual(trendAgeWords({ dir: 1, age: 1, as_of: '2026-12-17' }, sat),
  { badge: 'since Thu', note: "It only turned up on Thursday, so the trend isn't settled." });
assert.deepEqual(trendAgeWords({ dir: 1, age: 1, as_of: '2026-11-20' }, xmas),
  { badge: 'since Nov 20', note: "It only turned up on Nov 20, so the trend isn't settled." });
// cards saved before as_of existed
assert.equal(trendAgeWords({ dir: 1, age: 1 }, xmas).badge, '1 day');
assert.match(trendAgeWords({ dir: 1, age: 1 }, xmas).note, /latest trading day/);
// age counts the turn's own bar: age 2 = two bars in this direction (not "turned 2 days ago")
assert.deepEqual(trendAgeWords({ dir: -1, age: 2, as_of: '2026-12-24' }, xmas),
  { badge: '2 days', note: "It has only pointed down for 2 trading days, so the trend isn't settled." });
assert.deepEqual(trendAgeWords({ dir: 1, age: 12 }, xmas), { badge: '12 days', note: '' });
assert.deepEqual(trendAgeWords({ dir: 1, age: 60 }, xmas), { badge: '60+ days', note: '' });
console.log('trendAge ok');
