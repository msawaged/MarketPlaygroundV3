// node src/lib/callSummary.test.mjs
import assert from 'node:assert/strict';
import { callSummary } from './callSummary.js';

const s = (calls, out, oldest) => ({ tracked: 9, ahead: 4, calls, calls_playing_out: out, oldest_days: oldest });

// Under a week old: early days, whatever the score.
assert.equal(callSummary(s(3, 0, 4)).headline, 'Early days');
assert.equal(callSummary(s(3, 3, 6)).headline, 'Early days');
assert.equal(callSummary(s(3, 0, 4)).note, 'All your calls are under a week old; ideas usually take weeks to play out.');
assert.match(callSummary(s(1, 0, 1)).note, /^Your call is under a week old/);

// Old calls, none ahead: no longer "early days".
const none = callSummary(s(2, 0, 20));
assert.equal(none.headline, 'Not playing out yet');
assert.equal(none.line, '0 of 2 of your calls are playing out so far.');
assert.match(none.note, /too few to judge/);

// A handful can't earn "nice instincts".
assert.equal(callSummary(s(1, 1, 12)).headline, 'Playing out so far');
assert.equal(callSummary(s(1, 1, 12)).line, 'Your call is playing out so far.');
assert.match(callSummary(s(1, 1, 12)).note, /^1 call is too few/);
assert.equal(callSummary(s(4, 2, 12)).headline, 'Mixed so far');

// Enough calls: compared with a coin flip.
assert.equal(callSummary(s(5, 3, 30)).headline, 'Nice instincts so far');
assert.equal(callSummary(s(10, 5, 30)).headline, 'About half playing out');
assert.equal(callSummary(s(10, 4, 30)).headline, 'Mostly not playing out yet');
assert.equal(callSummary(s(10, 4, 30)).note, 'A coin flip would get about half.');

// No calls scored yet: picks, same rules.
const picks = callSummary({ tracked: 6, ahead: 0, calls: 0, calls_playing_out: 0, oldest_days: 15 });
assert.equal(picks.headline, 'Mostly not playing out yet');
assert.equal(picks.line, '0 of 6 picks are ahead of the S&P 500 in the direction you called.');

// An older server without oldest_days: falls through to the count rules, never a false "early days".
assert.equal(callSummary({ tracked: 2, ahead: 0, calls: 2, calls_playing_out: 0 }).headline, 'Not playing out yet');
assert.equal(callSummary(null), null);

console.log('callSummary ok');
