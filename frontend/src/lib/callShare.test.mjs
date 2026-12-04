// node src/lib/callShare.test.mjs
import assert from 'node:assert/strict';
import { callShareCard, canShareImage, scoredPick } from './callShare.js';

const asOf = '2026-12-04';
const now = Date.parse('2026-12-04T08:00:00Z');  // 9.7 days after the call: the card says "9 days ago"
const pick = (ticker, vs, entry = '2026-11-24', direction = 'bullish') => ({ ticker, vs_spy: vs, entry_date: entry, direction });

// The headline is the call's own score (the card's chip), not an average of the picks.
const b = {
  text: 'Airlines will rally on holiday travel', direction: 'bullish', created_at: '2026-11-24T15:00:00Z',
  call: { playing_out: false, vs_spy: -0.012, measured_by: 'JETS' },
  picks: [pick('DAL', 0.031), pick('BKNG', 0.004), pick('UAL', 0.02)],
};
const c = callShareCard(b, asOf, now, 'x.test');
assert.equal(c.headline, '-1.2 pts vs the S&P 500 in 9 days, measured by JETS');   // picks average +1.8: not used
assert.equal(c.good, false);
assert.deepEqual(c.picks.map((p) => p.value), ['+3.1 pts', '+0.4 pts', '+2.0 pts']);

// Measured by the picks themselves (or a fund that is one of the picks): no "measured by".
assert.equal(callShareCard({ ...b, call: { ...b.call, measured_by: 'your picks' } }, asOf, now).headline, '-1.2 pts vs the S&P 500 in 9 days');
assert.equal(callShareCard({ ...b, call: { ...b.call, measured_by: 'DAL' } }, asOf, now).headline, '-1.2 pts vs the S&P 500 in 9 days');
assert.equal(c.footnote, undefined);  // the usual education footnote

// Big-move calls read as "moved more/less".
const v = { ...b, direction: 'volatile', call: { playing_out: true, vs_spy: 0.025, measured_by: 'your picks' } };
assert.equal(callShareCard(v, asOf, now).headline, 'Moved 2.5 pts more than the S&P 500 in 9 days');

// Made today: the backend already has an intraday vs_spy, but the card says "new", so no image.
const today = { ...b, created_at: '2026-12-04T07:00:00Z', call: null, picks: [pick('DAL', 0.003, asOf)] };
assert.equal(scoredPick(today.picks[0], asOf), false);
assert.equal(canShareImage(today, asOf), false);
assert.equal(callShareCard(today, asOf, now), null);

// A pick added today to an older call reads "new" like on the card.
const mixed = { ...b, picks: [pick('DAL', 0.031), pick('JETS', 0.001, asOf)] };
assert.deepEqual(callShareCard(mixed, asOf, now).picks.map((p) => [p.value, p.good]), [['+3.1 pts', true], ['new', null]]);

console.log('callShare tests passed');
