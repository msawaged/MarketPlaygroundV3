// The summary card on My beliefs: a headline that's honest about how old and how many the calls are.
// "Early days" only while every scored call is under a week old; a handful of calls is too few to call anyone's
// instincts good or bad; with enough of them, the share playing out is compared with the half a coin flip would get.
export const EARLY_DAYS = 7;   // calendar days: younger than this, nothing has had time to play out
export const ENOUGH = 5;       // fewer scored calls than this is too few to judge instincts

export function callSummary(sum) {
  if (!sum) return null;
  const calls = !!sum.calls;
  const n = calls ? sum.calls : sum.tracked;
  const k = calls ? sum.calls_playing_out : sum.ahead;
  const noun = calls ? (n === 1 ? 'call' : 'calls') : (n === 1 ? 'pick' : 'picks');
  const line = calls
    ? (n === 1 ? (k ? 'Your call is playing out so far.' : "Your call isn't playing out yet.")
      : `${k} of ${n} of your calls are playing out so far.`)
    : `${k} of ${n} ${noun} ${n === 1 ? 'is' : 'are'} ahead of the S&P 500 in the direction you called.`;
  const old = sum.oldest_days;
  let headline, note = null;
  if (old != null && old < EARLY_DAYS) {
    headline = 'Early days';
    note = n === 1 ? `Your ${calls ? 'call' : 'pick'} is under a week old; ideas usually take weeks to play out.`
      : `All your ${calls ? 'calls' : 'picks'} are under a week old; ideas usually take weeks to play out.`;
  } else if (n < ENOUGH) {
    headline = k === 0 ? 'Not playing out yet' : k === n ? 'Playing out so far' : 'Mixed so far';
    note = `${n} ${noun} ${n === 1 ? 'is' : 'are'} too few to judge your instincts; luck alone swings a handful either way.`;
  } else {
    const r = k / n;
    headline = r >= 0.6 ? 'Nice instincts so far' : r <= 0.4 ? 'Mostly not playing out yet' : 'About half playing out';
    note = 'A coin flip would get about half.';
  }
  return { headline, line, note, k, n };
}
