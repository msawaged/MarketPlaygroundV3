import assert from 'node:assert/strict';
import { tiltMatchView } from './tiltMatch.js';

const thirty = { calls: 3057, cover: 0.98, lift: 0.00359, gross_lift: 0.00561, lean_size: 2.4, lean_size_avg: 3.6,
  lean_trend: 5.5, lean_trend_avg: 1.5, days: 25, lift_t: 2.2, lift_t_nw: 2.2, overlap_floor: true };
const seven = { ...thirty, calls: 5848, lift: 0.0019, gross_lift: 0.00211, lean_trend: 3.8, lean_trend_avg: 1.4, lift_t_nw: 2.7, overlap_floor: false };
const V = tiltMatchView({ 30: { beliefs: 3105, tilt: thirty }, 7: { beliefs: 5953, tilt: seven } });
assert.deepEqual(V.rows[1], { days: 30, size: '+2.4 / +3.6', trend: '+5.5 / +1.5', before: '+0.56', after: '+0.36' });
assert.equal(V.verdicts[0], "After 7 days, about 10% of the lead goes away (+0.21 to +0.19); what's left is unlikely to be luck (t 2.7).");
assert.equal(V.verdicts[1], "After 30 days, about 36% of the lead goes away (+0.56 to +0.36); what's left could still be luck (t 2.2 if every call were independent).");
assert.equal(V.leans, 'The #1 rides the past year\u2019s trend more than our average idea.');
assert.match(V.cover, /3,057 of 3,105 after 30 days/);
const one = (o) => tiltMatchView({ 7: { beliefs: 5848, tilt: { ...seven, ...o } } });
assert.equal(one({}).cover, '');
assert.match(one({ lift: -0.001 }).verdicts[0], /none of the lead is left against stocks of the same size and trend \(\+0\.21 to −\u20600\.10\)/);
assert.match(one({ lift: 0.003 }).verdicts[0], /size and trend don't explain the lead: matched, it goes from \+0\.21 to \+0\.30; it is unlikely/);
assert.match(one({ gross_lift: -0.001 }).verdicts[0], /no lead to explain/);
assert.equal(one({ lean_trend: 1.0, lean_size: -0.5, lean_size_avg: 2.0 }).leans, 'The #1 bets a little more on smaller companies.');
assert.equal(one({ lean_trend: 1.4 }).leans, 'The #1 leans on size and trend about as much as our average idea.');
assert.equal(tiltMatchView({ 7: { beliefs: 9, tilt: { calls: 1, cover: 0.1 } } }), null);  // still filling in
assert.equal(tiltMatchView(undefined), null);
console.log('tiltMatch ok');
