import assert from 'node:assert/strict';
import { marksText } from './marks.js';

// re-marked today, two legs, vol fell
let t = marksText({ source: 'today', legs: [{ strike: 185, type: 'Call', vol: 0.30, open_vol: 0.32 }, { strike: 202.5, type: 'Call', vol: 0.28, open_vol: 0.30 }] }, 0.31);
assert.match(t, /each strike's listed implied volatility today \(avg 29\.0%, 31\.0% when it opened, down 2\.0 pts\)/);
assert.match(t, /change in volatility shows in the gain/);
// one leg, unchanged
t = marksText({ source: 'today', legs: [{ strike: 100, type: 'Put', vol: 0.25, open_vol: 0.25 }] });
assert.match(t, /the \$100 put's listed implied volatility today \(25\.0%, the same as when it opened\)/);
// fell back to opening vols
t = marksText({ source: 'opened', legs: [{ strike: 58, type: 'Put', vol: 0.31, open_vol: 0.31 }, { strike: 51, type: 'Put', vol: 0.35, open_vol: 0.35 }] });
assert.match(t, /from when it opened \(avg 33\.0%\): there's no usable quote/);
assert.match(t, /not a change in volatility/);
// one vol
t = marksText({ source: 'one_vol', legs: [{ strike: 50, type: 'Call', vol: null }] }, 0.4);
assert.match(t, /one volatility for every strike, the 40\.0% it opened at/);
assert.equal(marksText({ source: 'one_vol', legs: [] }, null), null);
// Close Call
assert.match(marksText({ source: 'close_call', legs: [] }), /settles on the close on expiration day/);
// nothing to say
assert.equal(marksText(null), null);
assert.equal(marksText({ source: 'today', legs: [] }), null);
console.log('marks ok');

// vols converted for dividends (2026-12-11): not called the quote's own figure
const dv = marksText({ source: 'today', legs: [{ strike: 180, type: 'Call', vol: 0.2067, open_vol: 0.2067, div: true }] });
assert.match(dv, /the \$180 call's implied volatility today \(20\.7%, the same as when it opened, read from listed prices allowing for dividends\)/);
