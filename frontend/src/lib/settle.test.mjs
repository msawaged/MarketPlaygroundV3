// Run: node frontend/src/lib/settle.test.mjs
import assert from 'node:assert/strict';
import { settleNote } from './settle.js';

const call = (k, a) => ({ action: a, instrument: 'option', option_type: 'Call', strike_price: k, expiration: '2026-11-27' });
const put = (k, a) => ({ action: a, instrument: 'option', option_type: 'Put', strike_price: k, expiration: '2026-11-27' });

// a plain spread names the close it settled at
assert.equal(settleNote({ ticker: 'NVDA', structure: 'Bull Call Spread', expired: true, expiration: '2026-11-27', settle_price: 178.17,
  legs: [call(185, 'Buy'), call(200, 'Sell')] }), "Settled at NVDA's Nov 27 close, $178.17.");

// a YES that lost but closed between its strikes says why money still came back
let s = settleNote({ ticker: 'NVDA', structure: 'Close Call: YES NVDA > $180.00', expired: true, expiration: '2026-11-27',
  settle_price: 178.17, legs: [call(177.5, 'Buy'), call(182.5, 'Sell')] });
assert.equal(s, "NVDA closed at $178.17 on Nov 27, below the $180 line, so NO was right. It closed between the trade's $177.50 and $182.50 strikes, where it pays part, not all or nothing.");

// outside the strikes: no between-strikes note; a close exactly on the line is NO ("above" means above)
s = settleNote({ ticker: 'DAL', structure: 'Close Call: NO DAL > $57.50', expired: true, expiration: '2026-11-27', settle_price: 54.1,
  legs: [put(60, 'Buy'), put(55, 'Sell')] });
assert.equal(s, 'DAL closed at $54.10 on Nov 27, below the $57.50 line, so NO was right.');
assert.match(settleNote({ ticker: 'DAL', structure: 'Close Call: YES DAL > $57.50', expired: true, expiration: '2026-11-27',
  settle_price: 57.5, legs: [call(55, 'Buy'), call(60, 'Sell')] }), /right at the \$57\.50 line, so NO was right/);

// closed by hand, or no price yet: nothing
assert.equal(settleNote({ ticker: 'DAL', structure: 'Long Put', expired: false, expiration: '2026-12-11', settle_price: null }), null);
assert.equal(settleNote({ ticker: 'DAL', structure: 'Long Put', expired: true, expiration: '2026-12-11', settle_price: null }), null);
console.log('settle ok');
