// "Early reads flip": how often a call going the wrong (or right) way vs the S&P at an early check ended the other way
// at its own check (backend baserate._flips, served in /v4/base_rates as `flips`). Both directions every time, so it
// reads as "an early read says little", never as "hold your losers". No advice.

const EARLY = [7, 30];
const WHEN = { 7: 'after a week', 30: 'after a month' };

// Which early check this call's read is closest to: a graded early check if it has one, else by the call's age.
// null when the call has reached its own check, or its own check is the 7-day one (nothing earlier to compare).
export function earlyCheckFor(ageDays, ownCp, graded) {
  const own = Number(ownCp) || 0;
  if (graded && graded.checkpoint_days >= own) return null;
  let e = null;
  if (graded && EARLY.includes(graded.checkpoint_days)) e = graded.checkpoint_days;
  else e = (Number(ageDays) || 0) >= 30 ? 30 : 7;
  return e < own ? e : null;
}

const pct = (k, n) => Math.round((100 * k) / n);

// rightNow: true (going the right way), false (the wrong way) or null (not known: both sides said neutrally).
export function earlyReadLine(flips, direction, early, own, rightNow) {
  const c = flips?.[direction]?.[`${early}>${own}`];
  if (!c || !WHEN[early] || !(c.behind > 0) || !(c.ahead > 0)) return null;
  const wrong = `of ${c.behind.toLocaleString('en-US')} ${direction} calls going the wrong way vs the S&P ${WHEN[early]}, ${pct(c.behind_ahead, c.behind)}% ended the right way at the ${own}-day check`;
  const right = `of ${c.ahead.toLocaleString('en-US')} going the right way, ${pct(c.ahead_behind, c.ahead)}% ended the wrong way`;
  const rightFirst = `of ${c.ahead.toLocaleString('en-US')} ${direction} calls going the right way vs the S&P ${WHEN[early]}, ${pct(c.ahead_behind, c.ahead)}% ended the wrong way at the ${own}-day check`;
  const wrongSecond = `of ${c.behind.toLocaleString('en-US')} going the wrong way, ${pct(c.behind_ahead, c.behind)}% ended the right way`;
  const body = rightNow === true ? `${rightFirst}; ${wrongSecond}` : `${wrong}; ${right}`;
  return `Early read. ${body.charAt(0).toUpperCase()}${body.slice(1)}.`;
}

// A practice share position isn't a call, so it has no check date of its own: it is read against the app's usual
// 90-day check, as a bullish call (long) or a bearish one (short). Gone once the position has been held 90 days.
export const POSITION_CHECK = 90;

// { direction, early, own, rightNow } for useEarlyRead, or null. rightNow from the position's dollars vs the same money
// in the S&P (`vs_spy.ahead`); within 50 cents of even (how the Portfolio says "even with it") it's said neutrally.
export function positionEarlyRead(p, now = Date.now()) {
  const direction = p?.position_type === 'long' ? 'bullish' : p?.position_type === 'short' ? 'bearish' : null;
  const t = p?.opened_at ? new Date(p.opened_at).getTime() : NaN;
  if (!direction || !Number.isFinite(t)) return null;
  const age = (now - t) / 86400000;
  if (age < 0 || age >= POSITION_CHECK) return null;
  const early = earlyCheckFor(age, POSITION_CHECK, null);
  const a = Number(p.vs_spy?.ahead);
  const rightNow = p.vs_spy && Number.isFinite(a) && Math.abs(a) >= 0.5 ? a > 0 : null;
  return early ? { direction, early, own: POSITION_CHECK, rightNow } : null;
}
