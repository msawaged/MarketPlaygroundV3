// MuLine's age in words (2026-12-25, polish). The trend comes from daily bars, and the newest bar is today's only while
// a session is under way: on a weekend, a holiday or before the open it is the last session's. The card used to say
// "since today" / "It only turned down today" on Christmas Day for a turn on Thursday's bar, and "turned 2 trading days
// ago" for a turn one bar before the newest (age counts the turn's own bar).
import { nyDay } from './marketHours.js';

const WEEKDAY = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
const MONTH = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

// 'YYYY-MM-DD' of the newest bar -> how to name that day, seen from `now` (New York calendar).
function dayName(asOf, now) {
  const today = nyDay(now);
  if (!asOf) return null;
  if (asOf === today) return { short: 'today', long: 'today' };
  const [y, m, d] = asOf.split('-').map(Number);
  const [ty, tm, td] = today.split('-').map(Number);
  const gap = Math.round((Date.UTC(ty, tm - 1, td) - Date.UTC(y, m - 1, d)) / 86400000);
  const wd = new Date(Date.UTC(y, m - 1, d)).getUTCDay();
  if (gap === 1) return { short: 'yesterday', long: 'yesterday' };
  if (gap > 1 && gap < 7) return { short: WEEKDAY[wd].slice(0, 3), long: `on ${WEEKDAY[wd]}` };
  return { short: `${MONTH[m - 1]} ${d}`, long: `on ${MONTH[m - 1]} ${d}` };
}

// { badge, note } for a trend { dir, age, as_of }. note is '' when the trend is more than 3 bars old.
export function trendAgeWords(t, now = new Date()) {
  const way = t.dir > 0 ? 'up' : 'down';
  const age = Number(t.age) || 0;
  if (age >= 60) return { badge: '60+ days', note: '' };
  if (age > 3) return { badge: `${age} days`, note: '' };
  if (age <= 1) {
    const day = dayName(t.as_of, now);
    if (!day) return { badge: '1 day', note: `It only turned ${way} on the latest trading day, so the trend isn't settled.` };
    return { badge: `since ${day.short}`, note: `It only turned ${way} ${day.long}, so the trend isn't settled.` };
  }
  return { badge: `${age} days`, note: `It has only pointed ${way} for ${age} trading days, so the trend isn't settled.` };
}
