// Run: node frontend/src/lib/oddsCheck.test.mjs
import assert from 'node:assert/strict';
import { oddsCheckText, swingText } from './oddsCheck.js';

// Live Dec 3: 112 graded over 9 days, favourites 57% odds, won 68%; gap +10.5 pts, se 4.1 -> past luck.
const live = {
  overall: { n: 112, days: 9, odds: 0.573, won: 0.679, gap: 0.105, se: 0.041, verdict: 'favourites_won_more' },
  bands: [
    { band: '50–55%', n: 45, days: 7, odds: 0.52, won: 0.6, gap: 0.08, se: 0.073, verdict: 'fits' },
    { band: '55–65%', n: 55, days: 9, odds: 0.593, won: 0.745, gap: 0.153, se: 0.057, verdict: 'favourites_won_more' },
    { band: '65% or more', n: 12, days: 7, odds: 0.684, won: 0.667, gap: -0.018, se: 0.168, verdict: 'fits' },
  ],
};
let t = oddsCheckText(live);
assert.equal(t.head, 'On 112 graded questions (9 closing days), the side the market favoured had 57% odds on average and won 68% of the time.');
assert.match(t.verdict, /Favourites won 11 points more often than their odds said/);
assert.match(t.verdict, /9 days is a short record/);
assert.match(t.verdict, /not a rule to trade on/);
assert.equal(t.tone, 'notable');
assert.deepEqual(t.rows.map((r) => [r.band, r.odds, r.won, r.gap, r.luck]), [
  ['50–55%', '52%', '60%', 8, 'within luck'],
  ['55–65%', '59%', '75%', 16, 'past luck'],
  ['65% or more', '68%', '67%', -1, 'within luck'],
]);

t = oddsCheckText({ overall: { n: 1, days: 1, odds: 0.6, won: 1, gap: 0.4, se: null, verdict: 'too_early' }, bands: [] });
assert.match(t.head, /On 1 graded question \(1 closing day\)/);
assert.match(t.verdict, /waits for 5 days \(1 so far\)/);
assert.equal(t.tone, 'neutral');

t = oddsCheckText({ overall: { n: 30, days: 6, odds: 0.6, won: 0.6, gap: 0, se: 0.05, verdict: 'fits' }, bands: [] });
assert.match(t.verdict, /within what luck would explain/);
t = oddsCheckText({ overall: { n: 30, days: 6, odds: 0.7, won: 0.55, gap: -0.15, se: 0.05, verdict: 'favourites_won_less' }, bands: [] });
assert.match(t.verdict, /15 points less often/);

assert.equal(oddsCheckText(null), null);
assert.equal(oddsCheckText({ overall: null, bands: [] }), null);
// The reason given for favourites winning more follows the swing check, not a textbook line.
const asPriced = { n: 48, days: 9, priced_in: 0.0598, ratio: 1.08, inside: 0.646, se: 0.379, verdict: 'as_priced' };
t = oddsCheckText(live, 5, asPriced);
assert.match(t.verdict, /doesn't fit here: the stocks moved about as far as the options priced in/);
assert.match(t.verdict, /which way the stocks moved, not how far/);
t = oddsCheckText(live, 5, { ...asPriced, verdict: 'smaller', ratio: 0.7 });
assert.match(t.verdict, /swung less than the options priced in \(below\), the usual reason/);
t = oddsCheckText(live, 5, null);
assert.match(t.verdict, /the swing check below tests that/);

let s = swingText(asPriced);
assert.equal(s.head, 'On 48 stock moves (9 closing days), the options priced in a typical swing of ±6.0% by the close. The stocks\' moves came out 1.08 times that size, and 65% of closes landed within one priced-in swing (about 68% would if the options had the size right).');
assert.match(s.verdict, /within what luck would explain/);
assert.equal(s.tone, 'neutral');
s = swingText({ ...asPriced, verdict: 'smaller', ratio: 0.7 });
assert.match(s.verdict, /swung less/); assert.equal(s.tone, 'notable');
s = swingText({ n: 3, days: 1, priced_in: 0.05, ratio: 1, inside: 0.667, se: null, verdict: 'too_early' });
assert.match(s.head, /On 3 stock moves \(1 closing day\)/);
assert.match(s.verdict, /waits for 5 days \(1 so far\)/);
assert.equal(swingText(null), null);
console.log('oddsCheck ok');
