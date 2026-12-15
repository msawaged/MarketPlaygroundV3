import assert from 'node:assert/strict';
import { shortDate, volTitle, volTiles, volMoveLine, volCompare, volStance, VOL_NOTE } from './volContext.js';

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
console.log('volContext ok');
