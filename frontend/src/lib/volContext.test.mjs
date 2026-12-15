import assert from 'node:assert/strict';
import { shortDate, volTitle, volTiles, volMoveLine, volCompare, volStance, grossVega, VOL_NOTE } from './volContext.js';

const vc = { implied: 0.42, past20: 0.38, past60: 0.35, days: 32, expiration: '2027-01-15', move_implied: 0.1242,
  move_past: 0.1036, ratio: 1.2, price: 185 };

assert.equal(shortDate('2027-01-15', '2026-12-15'), 'Jan 15, 2027');
assert.equal(shortDate('2026-12-24', '2026-12-15'), 'Dec 24');
assert.equal(volTitle(vc), 'options 42% · past 60 days 35%');
assert.deepEqual(volTiles(vc).map((t) => t.v), ['42%', '38%', '35%']);
assert.equal(volTiles({ ...vc, past20: null }).length, 2);
assert.equal(volMoveLine(vc, 'NVDA', '2026-12-15'),
  'By Jan 15, 2027 (32 days), options price a typical move of ±12.4%, about $162 to $208 from $185. At its past 60 days\' pace it would be ±10.4%.');
assert.match(volCompare(vc, 'NVDA'), /about 1\.2 times as much as it did over the past 60 days/);
assert.match(volCompare({ ...vc, ratio: 0.8 }, 'NVDA'), /less than it did over the past 60 days \(about 0\.8 times/);
assert.match(volCompare({ ...vc, ratio: 1.05 }, 'NVDA'), /about as much as it did over the past 60 days/);
assert.match(volStance(12.4, 2), /owns volatility \(vega \+\$24\.80 a point\)/);
assert.match(volStance(-8, 1), /short volatility \(vega −\$8\.00 a point\)/);
assert.match(volStance(0.3, 2), /matters little/);
assert.match(volStance(undefined, 1), /matters little/);
assert.ok(VOL_NOTE.includes('not a forecast'));

// Dec 15 (Polish): a bull call spread's legs cancel most of each other's vega, so it isn't "owning volatility".
// Local NVDA $185/$205 call spread, 94 days, 30% / 27.5%: net vega $5.74 a contract, legs $37.1 + $31.4 on their own.
const vcN = { price: 185, days: 94, implied: 0.30 };
const spread = { vol: 0.30, trade_legs: [
  { instrument: 'option', action: 'Buy', option_type: 'call', strike_price: 185, vol: 0.30, quantity: 1 },
  { instrument: 'option', action: 'Sell', option_type: 'call', strike_price: 205, vol: 0.275, quantity: 1 }] };
const gN = grossVega(spread, vcN);
assert.ok(gN > 66 && gN < 71, `gross ${gN}`);
assert.match(volStance(5.74, 6, gN, 'NVDA'), /^Its vega is small \(\+\$34\.44 a point\): on their own its options carry \$4\d\d a point, but what it sells cancels most of what it buys, .*mostly a bet on direction.*as NVDA moves between the strikes\.$/);
// A single long call keeps the plain reading (net = gross).
const call = { vol: 0.30, trade_legs: [spread.trade_legs[0]] };
assert.match(volStance(37.07, 2, grossVega(call, vcN), 'NVDA'), /owns volatility \(vega \+\$74\.14 a point\)/);
// An iron condor's net is a good share of its gross: still "short volatility".
assert.match(volStance(-30, 1, 100, 'SPY'), /short volatility/);
assert.equal(grossVega({ trade_legs: [] }, vcN), 0);
console.log('volContext ok');
