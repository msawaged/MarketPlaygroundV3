// What a logged-out visitor sees on the welcome screen when they came for Close Call (/close-call?ref=tt lands on
// /welcome?next=/close-call): a few of the brain's real open questions with the market's odds, and the public record
// so far. Reads the public scorecard (backend yesno.scorecard); nothing here is invented or rounded up.
import { earlyCloseDay } from './marketHours.js';

const pc = (p) => `${Math.round(Number(p || 0) * 100)}%`;
// Same rule as the Close Call page: odds near 50% keep one decimal so 49.8% and 50.2% don't both read "50%".
const pcSide = (p) => { const v = Number(p || 0) * 100; return Math.round(v) === 50 && Math.abs(v - 50) >= 0.05 ? `${v.toFixed(1)}%` : `${Math.round(v)}%`; };
const usd = (v) => `$${Number(v).toLocaleString('en-US', { minimumFractionDigits: v % 1 ? 2 : 0, maximumFractionDigits: 2 })}`;

export function wantsCloseCall(next) {
  return /^\/(close-call|yes-no)(\/|\?|$)/.test(String(next || ''));
}

// Up to `n` open questions from the newest day the brain asked, closest to a coin flip first (they're the close
// calls), one per ticker. Questions whose closing day has passed (not graded yet) are left out.
export function pickQuestions(recent, today, n = 3) {
  const open = (recent || []).filter((r) => r && r.result === 'open' && r.ticker && r.level != null && r.market_p != null
    && r.expiration && (!today || r.expiration >= today));
  if (!open.length) return [];
  const newest = open.reduce((m, r) => (String(r.asked || '') > m ? String(r.asked || '') : m), '');
  const day = open.filter((r) => String(r.asked || '') === newest);
  const seen = new Set();
  return day
    .slice()
    .sort((a, b) => Math.abs(a.market_p - 0.5) - Math.abs(b.market_p - 0.5) || a.ticker.localeCompare(b.ticker))
    .filter((r) => (seen.has(r.ticker) ? false : seen.add(r.ticker)))
    .slice(0, n)
    .map((r) => ({
      key: `${r.ticker}-${r.level}-${r.expiration}`,
      question: `${r.ticker} above ${usd(r.level)}`,
      expiration: r.expiration,
      // Graded at that day's close: 1 pm ET on an early-close day (Dec 24), which the row says.
      early: earlyCloseDay(r.expiration),
      odds: `${pcSide(r.market_p)} yes`,
      // The price and the odds are both from the moment the brain asked (once, in the morning), not live.
      spot: r.spot != null ? `${usd(Math.round(r.spot * 100) / 100)} when asked` : null,
    }));
}

// One plain line on how the odds have held up. Only once there are enough graded questions to say anything.
// "Came true 64%" alone can't be judged: a favourite is expected to win about as often as its odds say, so the line
// gives the odds beside it (odds_check.overall, the same questions) and whether the gap is more than luck, and says
// which way the brain's record points (scorecard verdict, Brier with each closing day counted once).
export function recordLine(sc, min = 20) {
  if (!sc || !(sc.graded >= min) || sc.market_side_right == null) return null;
  const days = sc.days ? ` over ${sc.days} closing days` : '';
  const o = sc.odds_check && sc.odds_check.overall;
  let yard = '';
  if (o && o.n === sc.graded && o.odds != null) {
    const gap = Math.round(Number(sc.market_side_right) * 100) - Math.round(Number(o.odds) * 100);
    const why = gap === 0 ? ''
      : o.verdict === 'fits' ? ', a gap luck can explain so far'
        : o.verdict === 'too_early' ? ', too early to say if the gap is real'
          : o.verdict === 'favourites_won_more' || o.verdict === 'favourites_won_less' ? ', a gap bigger than luck explains, on a short record'
            : '';
    yard = ` (its odds said ${pc(o.odds)} on average${why})`;
  }
  let brain = '';
  if (sc.brain_side_right != null) {
    const lean = sc.verdict === 'worse' ? `, and its odds have been further from what happened than the market's, by more than luck would explain`
      : sc.verdict === 'better' ? `, and its odds have been closer to what happened than the market's, by more than luck would explain`
        : sc.verdict === 'about_same' ? `, its odds about even with the market's` : '';
    brain = `; the brain's side came true ${pc(sc.brain_side_right)}${lean}`;
  }
  return `On ${sc.graded} graded questions${days}, the side the market favoured came true ${pc(sc.market_side_right)} of the time${yard}${brain}.`;
}

// Dec 28 (Builder): the newest closing day's settled questions, so a first-time visitor sees one get graded, not
// only open ones. Up to `n`, one per ticker, closest to a coin flip first, the same order as the open list: chosen
// by the odds, never by whether it came true. The answer is the backend's grade (yesno.grade: YES only if the
// official close is above the line, so a close exactly on it is NO), read from the brain's side and right/wrong.
// A question whose line moved after a split (split_note) is left out: its close and line aren't comparable here. Asked on several days for the same date,
// the newest asking (its odds are nearest the close) stands for that ticker.
export function settledQuestions(graded, n = 2) {
  const done = (graded || []).filter((r) => r && r.ticker && r.level != null && r.market_p != null && r.expiration
    && r.close_price != null && (r.side === 'yes' || r.side === 'no') && (r.result === 'right' || r.result === 'wrong') && !r.split_note);
  if (!done.length) return [];
  const day = done.reduce((m, r) => (r.expiration > m ? r.expiration : m), '');
  const newestAsk = {};
  for (const r of done) {
    if (r.expiration !== day) continue;
    const k = r.ticker;
    if (!newestAsk[k] || String(r.asked || '') > String(newestAsk[k].asked || '')) newestAsk[k] = r;
  }
  return Object.values(newestAsk)
    .sort((a, b) => Math.abs(a.market_p - 0.5) - Math.abs(b.market_p - 0.5) || a.ticker.localeCompare(b.ticker))
    .slice(0, n)
    .map((r) => {
      const yes = (r.side === 'yes') === (r.result === 'right');
      return {
        key: `${r.ticker}-${r.level}-${r.expiration}`,
        question: `${r.ticker} above ${usd(r.level)}`,
        expiration: r.expiration,
        early: earlyCloseDay(r.expiration),
        odds: `${pcSide(r.market_p)} yes`,
        asked: r.asked ? `asked ${new Date(`${r.asked}T12:00:00`).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })}` : null,
        closed: `closed ${usd(Math.round(Number(r.close_price) * 100) / 100)}`,
        answer: yes ? 'YES' : 'NO',
      };
    });
}

export function teaser(sc, today, n = 3) {
  if (!sc) return null;
  const rows = pickQuestions(sc.recent, today, n);
  if (!rows.length) return null;
  const settled = settledQuestions(sc.graded_recent, 2);
  const asked = (sc.recent || []).find((r) => r && rows[0].key === `${r.ticker}-${r.level}-${r.expiration}`)?.asked || null;
  const when = asked && asked === today ? 'today' : asked ? `on ${new Date(`${asked}T12:00:00`).toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' })}` : 'lately';
  const settledTitle = settled.length
    ? `Settled at the ${settled[0].early ? '1 pm ' : ''}close on ${new Date(`${settled[0].expiration}T12:00:00`).toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' })}` : null;
  return { rows, record: recordLine(sc), title: `Open questions the brain asked ${when}`, settled, settledTitle };
}
