// Text for the /methods page from GET /v4/methods (backend/v4/methods.py). Pure, so it can be tested without a browser.
// Anything not loaded yet reads "…" rather than a guess.

const DOTS = '…';
const num = (x) => (typeof x === 'number' && Number.isFinite(x) ? x : null);
const pts = (x) => (num(x) == null ? DOTS : `${+x.toFixed(2)} ${x === 1 ? 'pt' : 'pts'}`);
const pct = (x) => (num(x) == null ? DOTS : `${+x.toFixed(2)}%`);

// [7, 30, 90, 180, 365] -> "7, 30, 90, 180 and 365 days"
export function listDays(days) {
  const d = (Array.isArray(days) ? days : []).filter((x) => num(x) != null);
  if (!d.length) return `${DOTS} days`;
  if (d.length === 1) return `${d[0]} days`;
  return `${d.slice(0, -1).join(', ')} and ${d[d.length - 1]} days`;
}

// Log-odds cap -> "0.3 in log-odds (about ±7 points near 50%)": how far that cap moves a 50% chance on the logistic curve.
export function tiltText(t) {
  if (num(t) == null) return DOTS;
  const near = Math.round((1 / (1 + Math.exp(-t)) - 0.5) * 100);
  return `${+t.toFixed(2)} in log-odds (about ±${near} points near 50%)`;
}

function feedText(feed, kind) {
  const f = String(feed || '').toLowerCase();
  if (kind === 'stock') {
    if (f === 'iex') return "Stock prices come from Alpaca's IEX feed: trades on one exchange (IEX), a small slice of all volume, so a price can differ slightly from the one most brokers show.";
    if (f === 'sip') return "Stock prices come from Alpaca's SIP feed: every US exchange's trades.";
    return f ? `Stock prices come from Alpaca's ${f.toUpperCase()} feed.` : `Stock prices come from Alpaca (${DOTS}).`;
  }
  if (f === 'indicative') return "Option quotes come from Alpaca's free \"indicative\" feed, which can lag the real market a little. Idea cards and practice options trades use model prices built from those quotes (see Options); only Close Call trades at the middle of bid and ask, when the quotes are tight enough to use. No trading costs either way.";
  if (f === 'opra') return "Option quotes come from Alpaca's OPRA feed (every US options exchange). Idea cards and practice options trades use model prices built from those quotes (see Options); only Close Call trades at the middle of bid and ask, when the quotes are tight enough to use. No trading costs either way.";
  return `Option quotes come from Alpaca${f ? ` (${f} feed)` : ''}. Idea cards and practice options trades use model prices built from those quotes (see Options); only Close Call trades at the middle of bid and ask, when the quotes are tight enough to use. No trading costs either way.`;
}

const bps = (x) => (x < 0.05 ? '0 bps' : `${+x.toFixed(1)} ${+x.toFixed(1) === 1 ? 'bp' : 'bps'}`);
const n0 = (x) => Math.round(x).toLocaleString('en-US');

// The nightly IEX-vs-official-close check (backend/v4/feedcheck.py) as one paragraph, or '' until there's a report
// (or when the app isn't reading IEX, or the check failed: then it says nothing rather than a guess).
export function feedCheckText(fc, feed) {
  const c = fc || {};
  if (String(feed || '').toLowerCase() !== 'iex' || c.error || !(num(c.tickers) > 1) || num(c.gap_med_bps) == null
      || num(c.gap_p95_bps) == null) return '';
  const day = typeof c.at === 'string' && c.at.length >= 10
    ? new Date(`${c.at.slice(0, 10)}T12:00:00Z`).toLocaleDateString('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' })
    : null;
  const parts = [];
  parts.push(`How far is that from the official close? Each night we fetch the same days from the consolidated tape (every US exchange, with the official closing price) for ${c.tickers - 1} stocks and funds our ideas named lately, plus the S&P 500 fund${day ? ` (last run ${day})` : ''}.`);
  let gap = `Over the last ${num(c.sessions) ?? 252} sessions, IEX closes sat a median ${bps(c.gap_med_bps)} from the official ones, and 95% were within ${bps(c.gap_p95_bps)}`;
  if (num(c.thin) > 0 && num(c.gap_p95_bps_thin) != null) {
    gap += `; for the ${c.thin} thinly traded ${c.thin === 1 ? 'one' : 'ones'} (under $${num(c.thin_usd_m) ?? 20}M a day), 95% within ${bps(c.gap_p95_bps_thin)}`;
  }
  parts.push(`${gap}.`);
  const extra = [];
  if (num(c.missing_pct) != null) {
    extra.push(c.missing_pct < 0.05 ? 'IEX traded every session' : `IEX had no trade at all on ${+c.missing_pct.toFixed(1)}% of sessions`);
  }
  if (num(c.iex_vol_pct) != null) extra.push(`carried a median ${+c.iex_vol_pct.toFixed(1)}% of each stock's volume`);
  if (extra.length) parts.push(`${extra.join(' and ')}, so inputs built from volume read a small slice of the market.`.replace(/^./, (m) => m.toUpperCase()));
  if (num(c.beta_diff_med) != null) parts.push(`Betas measured on the two differ by a median ${c.beta_diff_med.toFixed(2)}${num(c.beta_diff_max) != null ? ` (at most ${c.beta_diff_max.toFixed(2)})` : ''}.`);
  if (num(c.grades) > 0 && num(c.grade_flips) != null) {
    const pctFlip = c.grade_flip_pct == null ? '' : ` (${+c.grade_flip_pct.toFixed(2)}%)`;
    parts.push(`Of ${c.grades_capped ? 'the latest ' : ''}${n0(c.grades)} grades given in the last 30 days for these stocks, re-read close to close from each source, ${n0(c.grade_flips)}${pctFlip} would land on the other side of the S&P on the official closes${num(c.grade_diff_med_pts) != null ? `; the median grade moves ${+c.grade_diff_med_pts.toFixed(2)} pts` : ''}. Grades stay on IEX, as they were made.`);
  }
  return parts.join(' ');
}

export function methodsView(f) {
  const x = f || {};
  return {
    stockFeed: feedText(x.stock_feed, 'stock'),
    feedCheck: feedCheckText(x.feedcheck, x.stock_feed),
    optionsFeed: feedText(x.options_feed, 'options'),
    checkpoints: listDays(x.checkpoints),
    researchDays: num(x.research_days) ?? DOTS,
    stoppedWeeks: num(x.stopped_days) == null ? DOTS : `${Math.round(x.stopped_days / 7)} weeks`,
    embargo: num(x.embargo_days) ?? DOTS,
    minLift: pts(x.min_lift_pts),
    minT: num(x.min_t) ?? DOTS,
    minTRisk: num(x.min_t_risk) ?? DOTS,
    slack: pts(x.raw_beat_slack_pts),
    liveCalls: num(x.live_min_calls) == null ? DOTS : x.live_min_calls.toLocaleString('en-US'),
    liveDays: num(x.live_days) ?? DOTS,
    alpha: num(x.luck_alpha) == null ? DOTS : `${+(x.luck_alpha * 100).toFixed(1)}% false alarms`,
    winsor: pct(x.winsor_pct),
    blocks: num(x.time_blocks) ?? DOTS,
    steadyMin: num(x.steady_min) ?? DOTS,
    pbo: num(x.pbo_blocks) ?? DOTS,
    riskFree: pct(x.risk_free_pct),
    minDays: num(x.min_days_to_expiry) ?? DOTS,
    skewBand: pct(x.yesno_skew_band_pct),
    tilt: tiltText(num(x.yesno_max_tilt)),
    maxDays: num(x.yesno_max_days) ?? DOTS,
    learnMin: num(x.yesno_learn_min) ?? DOTS,
    learnTestPct: pct(x.yesno_learn_test_pct),
    learnMinT: num(x.yesno_learn_min_t) ?? DOTS,
    learnMinDays: num(x.yesno_learn_min_days) ?? DOTS,
    cash: num(x.starting_cash) == null ? DOTS : `$${x.starting_cash.toLocaleString('en-US')}`,
  };
}
