// The one-line verdict under "If you'd believed this a year ago".
// r.belief_right: the picks moved the way the belief called (up for a bullish call, down for a bearish one).
// r.beat_spy: they did better than the S&P 500 in that direction (ahead of it for bullish, behind it for bearish).
// The two can disagree (a bearish call's picks rose 40% while the S&P rose 73%), and calls in the app are graded
// against the S&P 500, so when they disagree the line says both instead of only the trade's result.
const pts = (a, b) => `${Math.abs((a - b) * 100).toFixed(1)} pts`;
const GRADED = ' Calls here are graded against the S&P 500.';

export function replayVerdict(r, bull) {
  const gap = pts(r.basket_return, r.spy_return);
  if (bull) {
    if (r.belief_right && r.beat_spy) return 'The belief would have paid off, and beaten the market.';
    if (r.belief_right) return `Right direction, but the S&P 500 did ${gap} better.${GRADED}`;
    if (r.beat_spy) return `Buying them would have lost money, though they did ${gap} better than the S&P 500.${GRADED}`;
    return "The belief wouldn't have paid off over that year.";
  }
  if (r.belief_right && r.beat_spy) return 'They fell, and did worse than the S&P 500, so the belief would have paid off.';
  if (r.belief_right) return `They fell, but the S&P 500 fell ${gap} more.${GRADED}`;
  if (r.beat_spy) return `They didn't fall, so betting against them would have lost money, though they did trail the S&P 500 by ${gap}.${GRADED}`;
  return "They didn't fall, so the belief wouldn't have paid off.";
}
