// Run: node frontend/src/lib/greeks.test.mjs
import assert from 'node:assert/strict';
import { signedUsd, greeksRows, bookGreeks, bookGreeksText } from './greeks.js';

assert.equal(signedUsd(-3.4), '−$3.40');
assert.equal(signedUsd(1234.6), '+$1,235');
assert.equal(signedUsd(0.001), '$0');
assert.equal(signedUsd(-0.004), '$0');   // no "−$0.00"

const rows = greeksRows({ delta: 41.6, gamma: -1.234, theta: -5.25, vega: 18.3 }, 'NVDA');
assert.deepEqual(rows.map((r) => r.k), ['Delta', 'Gamma', 'Theta', 'Vega']);
assert.equal(rows[0].v, '+42 sh');
assert.match(rows[0].t, /owning 41\.6 shares: about \+\$41\.60 if NVDA rises \$1/);  // the delta itself, not the rounded share count
assert.match(greeksRows({ delta: -1234.4, gamma: 0, theta: 0, vega: 0 }, "SPY")[0].t, /being short 1,234 shares: about −\$1,234 if SPY rises \$1/);
assert.equal(rows[1].v, '−1.2');
assert.match(rows[1].t, /against you/);
assert.equal(rows[2].v, '−$5.25/day');
assert.match(rows[2].t, /^Time decay/);
assert.match(rows[3].t, /\+\$18\.30 if implied volatility rises 1 point\.$/);
const short = greeksRows({ delta: -0.3, gamma: 0, theta: 2, vega: -7 }, 'SPY');
assert.equal(short[0].v, '0 sh');
assert.match(short[0].t, /^About neutral/);
assert.match(short[2].t, /^Time works for you/);
assert.match(short[3].t, /you gain if it falls/);
assert.deepEqual(greeksRows(null, 'X'), []);

// Book: settling trades and trades without Greeks are left out; delta adds as dollars of stock.
const fixedRows = greeksRows({ delta: 1, gamma: 0, theta: -1, vega: 12 }, 'AMD', true);
assert.match(fixedRows[3].t, /^A real trade would change about \+\$12\.00 .*won't show here\.$/);

const opts = [
  { spot: 100, greeks: { delta: 50, theta: -4, vega: 10 }, marks: { source: 'today' } },
  { spot: 200, greeks: { delta: -10, theta: 1.5, vega: -3 }, marks: { source: 'today' } },
  { spot: 50, settling: true, greeks: { delta: 100, theta: -9, vega: 9 } },
  { spot: 50, greeks: null },
];
const b = bookGreeks(opts);
assert.deepEqual(b, { n: 2, dollarDelta: 3000, theta: -2.5, vega: 7, fixed: 0 });
assert.equal(bookGreeksText(b), "Your 2 options trades together move like owning about $3,000 of their stocks; time changes them by about −$2.50 a day; and if every implied volatility rose 1 point they'd change by about +$7.00.");
assert.equal(bookGreeks(opts.slice(0, 1)), null);
const mixed = bookGreeks([opts[0], { ...opts[1], marks: { source: 'one_vol' } }]);
assert.equal(mixed.fixed, 1);
assert.match(bookGreeksText(mixed), /on real trades \(1 of these is marked at the volatility it opened at, so its part won't show here\)\.$/);
assert.match(bookGreeksText({ ...mixed, fixed: 2 }), /on real trades \(these are marked at the volatilities they opened at, so it won't show here\)\.$/);
assert.equal(bookGreeksText(null), '');

console.log('greeks.test ok');
