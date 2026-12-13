// Regular trading hours for any sentence that states them (2026-12-13, Builder). NYSE closes at 1 pm on a few days
// (the day after Thanksgiving, Christmas Eve), and "outside 9:30 am–4 pm ET" read wrong at 2 pm on Dec 24.
// Keep EARLY_CLOSE in step with NYSE_EARLY_CLOSE in backend/v4/market.py: backend/v4/tests/test_early_close.py checks.
export const EARLY_CLOSE = ['2026-11-27', '2026-12-24', '2027-11-26'];

// The New York calendar day as YYYY-MM-DD.
export function nyDay(now = new Date()) {
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'America/New_York', year: 'numeric', month: '2-digit', day: '2-digit' }).format(now);
}

export const earlyCloseDay = (day) => EARLY_CLOSE.includes(String(day || '').slice(0, 10));

// "9:30 am–4 pm ET", or "9:30 am–1 pm ET today, an early close" on an early-close day in New York.
export function regularHours(now = new Date()) {
  return earlyCloseDay(nyDay(now)) ? '9:30 am–1 pm ET today, an early close' : '9:30 am–4 pm ET';
}
