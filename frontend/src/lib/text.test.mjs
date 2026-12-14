// Run: node frontend/src/lib/text.test.mjs
import assert from 'node:assert/strict';
import { oppositeOf, lowerFirst } from './text.js';

assert.equal(oppositeOf('Bitcoin may slide toward $38,000 as technical weakness deepens.'),
  "I don't think bitcoin will slide toward $38,000 as technical weakness deepens");
assert.equal(oppositeOf("Missile production demand will keep rising, lifting defense contractors' orders."),
  "I don't think missile production demand will keep rising, lifting defense contractors' orders");
assert.equal(oppositeOf('AI firms will pay publishers for medical content licensing deals'),
  "I don't think AI firms will pay publishers for medical content licensing deals");
assert.equal(oppositeOf("Europe's race to build AI data centers will pull in more chip and power spending"),
  "I don't think Europe's race to build AI data centers will pull in more chip and power spending");
assert.equal(oppositeOf('Social Security overhaul debates will reshape retirement benefits'),
  "I don't think Social Security overhaul debates will reshape retirement benefits");
assert.equal(oppositeOf('Nvidia will face tighter China scrutiny'), "I don't think Nvidia will face tighter China scrutiny");
assert.equal(oppositeOf('German small home solar systems will keep earning'), "I don't think German small home solar systems will keep earning");
assert.equal(oppositeOf('The Fed won\'t cut rates soon'), "I doubt that the Fed won't cut rates soon");
assert.equal(oppositeOf('Rate cuts could lift homebuilders'), "I don't think rate cuts will lift homebuilders");
assert.equal(lowerFirst('Chip stocks will keep rallying'), 'chip stocks will keep rallying');
assert.equal(lowerFirst('5G rollouts speed up'), '5G rollouts speed up');
console.log('text tests passed');

// Listing names -> company names (pick cards, news search).
import { shortName } from './text.js';
assert.equal(shortName('Coinbase Global, Inc. Class A Common Stock'), 'Coinbase Global, Inc.');
assert.equal(shortName('Delta Air Lines, Inc. Common Stock'), 'Delta Air Lines, Inc.');
assert.equal(shortName('Alphabet Inc. Class C Capital Stock'), 'Alphabet Inc.');
assert.equal(shortName('Microsoft Corporation Common Stock', true), 'Microsoft');
assert.equal(shortName('Taiwan Semiconductor Manufacturing Company Ltd. American Depositary Shares'), 'Taiwan Semiconductor Manufacturing Company Ltd.');
assert.equal(shortName('SPDR S&P 500 ETF Trust'), 'SPDR S&P 500 ETF Trust');
assert.equal(shortName('The Southern Company'), 'The Southern Company');
assert.equal(shortName(null), '');
console.log('shortName ok');

// Live Dec 8 / Dec 14: "I don't think venezuelan gas output will expand".
assert.equal(oppositeOf('Venezuelan gas output will expand, giving Western oil majors new supply'),
  "I don't think Venezuelan gas output will expand, giving Western oil majors new supply");
assert.equal(lowerFirst('Green hydrogen will scale up'), 'green hydrogen will scale up');
