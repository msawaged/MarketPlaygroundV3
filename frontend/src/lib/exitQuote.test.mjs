import assert from 'node:assert/strict';
import { exitQuoteLines } from './exitQuote.js';

// a long call spread: listed natural $780, mid $810, practice mark $820
const q = { available: true, market_open: true, natural: 780, mid: 810, mark: 820, cost: 40, gain_natural: 180, gain_mid: 210,
  gain_mark: 220, wide: false, legs: [{ action: 'Buy', strike: 100, type: 'call', quantity: 1, bid: 5, ask: 5.2 }, { action: 'Sell', strike: 110.5, type: 'call', quantity: 1, bid: 1, ask: 1.1 }] };
let t = exitQuoteLines(q);
assert.match(t.main, /^On the listed quotes now, a real close would get about \$780, selling what you own at the bid/);
assert.match(t.main, /a gain of \$180, where the practice estimate shows a gain of \$220\./);
assert.equal(t.why, 'At the middle of bid and ask it would get about $810, $10 worse for you than the estimate (a model price, not a quote), and crossing the bid/ask costs $30.');
assert.equal(t.legs, '$100 call $5.00 bid / $5.20 ask · $110.50 call $1.00 bid / $1.10 ask');
assert.equal(t.wide, '');

// a short put: buying it back costs $353 at the ask, $349 at the mid; the model marks it at $451 to buy back
t = exitQuoteLines({ available: true, market_open: false, natural: -353, mid: -349, mark: -451, cost: -98, gain_natural: 98,
  gain_mark: 0, wide: true, legs: [{ action: 'Sell', strike: 90, type: 'put', quantity: 2, bid: 0, ask: 0.6 }] });
assert.match(t.main, /from the last session\), a real close would cost about \$353, buying back at the ask:/);
assert.match(t.main, /a gain of \$98, where the practice estimate shows a gain of \$0/);
assert.equal(t.why, 'At the middle of bid and ask it would cost about $349, $102 better for you than the estimate (a model price, not a quote), and crossing the bid/ask costs $4.');
assert.equal(t.legs, '$90 put ×2 no bid / $0.60 ask');
assert.match(t.wide, /wide/);

assert.equal(exitQuoteLines({ ...q, mid: 820.4, natural: 820, cost: 0 }).why, '');
assert.equal(exitQuoteLines({ ...q, mid: 820.4, natural: 800, cost: 20 }).why, 'The estimate is about the listed mid; crossing the bid/ask costs $20.');
assert.equal(exitQuoteLines({ available: false, why: 'Nope.' }).main, 'Nope.');
// the free indicative feed: no "now", and a line naming the source
t = exitQuoteLines({ ...q, feed: 'indicative' });
assert.match(t.main, /^On the latest listed quotes, a real close would get about \$780/);
assert.match(t.source, /Alpaca's free "indicative" option feed, which can lag and differ a little/);
assert.equal(exitQuoteLines({ ...q, feed: 'opra' }).source, '');
assert.match(exitQuoteLines({ ...q, feed: 'indicative', market_open: false }).main, /from the last session\)/);
assert.equal(exitQuoteLines(null), null);
console.log('exitQuote ok');
