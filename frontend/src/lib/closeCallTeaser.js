// What a logged-out visitor sees on the welcome screen when they came for Close Call (/close-call?ref=tt lands on
// /welcome?next=/close-call): a few of the brain's real open questions with the market's odds, and the public record
// so far. Reads the public scorecard (backend yesno.scorecard); nothing here is invented or rounded up.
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
      odds: `${pcSide(r.market_p)} yes`,
      // The price and the odds are both from the moment the brain asked (once, in the morning), not live.
      spot: r.spot != null ? `${usd(Math.round(r.spot * 100) / 100)} when asked` : null,
    }));
}

// One plain line on how the odds have held up. Only once there are enough graded questions to say anything.
export function recordLine(sc, min = 20) {
  if (!sc || !(sc.graded >= min) || sc.market_side_right == null) return null;
  const days = sc.days ? ` over ${sc.days} closing days` : '';
  const brain = sc.brain_side_right != null ? ` and the brain's side ${pc(sc.brain_side_right)}` : '';
  return `On ${sc.graded} graded questions${days}, the side the market favoured came true ${pc(sc.market_side_right)} of the time${brain}.`;
}

export function teaser(sc, today, n = 3) {
  if (!sc) return null;
  const rows = pickQuestions(sc.recent, today, n);
  if (!rows.length) return null;
  const asked = (sc.recent || []).find((r) => r && rows[0].key === `${r.ticker}-${r.level}-${r.expiration}`)?.asked || null;
  const when = asked && asked === today ? 'today' : asked ? `on ${new Date(`${asked}T12:00:00`).toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' })}` : 'lately';
  return { rows, record: recordLine(sc), title: `Open questions the brain asked ${when}` };
}
