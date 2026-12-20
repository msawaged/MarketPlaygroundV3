import assert from 'node:assert/strict';
import { betaMatchView } from './betaMatch.js';

const risk = { calls: 2613, cover: 1, lift: 0.0063, gross_lift: 0.0046, top_avg: 0.0084, beta: 1.312, beta_avg: 1.25,
  spy: -0.0418, lift_t: 3.5, lift_t_nw: 3.5, overlap_floor: true };
const seven = { ...risk, calls: 5530, lift: 0.0012, gross_lift: 0.0022, spy: -0.0097, lift_t_nw: 1.1, overlap_floor: false };
const V = betaMatchView({ 30: { beliefs: 2613, risk }, 7: { beliefs: 5530, risk: seven } });
assert.deepEqual(V.rows[1], { days: 30, spy: '−\u20604.18%', beta: '1.31', betaAvg: '1.25', before: '+0.46', after: '+0.63' });
assert.equal(V.cover, '');
assert.equal(V.verdicts[0], "After 7 days, about 45% of the lead goes away (+0.22 to +0.12); what's left could still be luck (t 1.1).");
assert.equal(V.verdicts[1], "After 30 days, market risk doesn't explain the lead: matched, it goes from +0.46 to +0.63; it could still be luck (t 3.5 if every call were independent).");
const one = (o) => betaMatchView({ 7: { beliefs: 5530, risk: { ...seven, ...o } } }).verdicts[0];
assert.match(one({ lift_t_nw: 2.5 }), /what's left is unlikely to be luck/);
assert.match(one({ lift: -0.001 }), /none of the lead is left once beta is matched \(\+0\.22 to −\u20600\.10\)/);
assert.match(one({ gross_lift: -0.001 }), /no lead to explain/);
assert.match(betaMatchView({ 7: { beliefs: 5600, risk: seven } }).cover, /5,530 of 5,600 after 7 days/);
assert.equal(betaMatchView({ 7: { beliefs: 9, risk: { calls: 1, cover: 0.1 } } }), null);  // still filling in: no figure
assert.equal(betaMatchView(undefined), null);
console.log('betaMatch ok');
