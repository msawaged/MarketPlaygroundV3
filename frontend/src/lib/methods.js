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

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const pct2 = (r) => `${(r * 100).toFixed(2)}%`;
// The gap between two rates in points, from the figures as printed (to 0.01), so the sentence's subtraction checks out:
// live 2027-01-01 read "4.44% compounded continuously ... Our 4% is 0.43 points lower" (4.435 printed as 4.44, the
// unrounded 0.435 gap as 0.43).
const shownGap = (a, b) => Math.round((a * 100) * 100) / 100 - Number((b * 100).toFixed(2));

// The daily check of the flat risk-free rate against the one SPY's and QQQ's own options imply
// (backend/v4/ratecheck.py), as one paragraph, or '' until there's a report.
export function rateCheckText(rc, hasBills = false) {
  const c = rc || {};
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(c.day || ''));
  const when = m ? `On ${MONTHS[+m[2] - 1]} ${+m[3]}` : 'On the last check';
  if (c.unread && num(c.used) != null) {
    // no check has read a rate yet: say so, and why, rather than nothing
    const flat = `${+(c.used * 100).toFixed(2)}%`;
    const bar = +(num(c.max_se) ?? 0.01) * 100;
    const ranges = (Array.isArray(c.ranges) ? c.ranges : []).filter((r) => num(r.low) != null && num(r.high) != null);
    if (num(c.typical_move) != null && c.typical_move >= 0.01) {
      const spread = ranges.length ? ` After it, ${ranges.map((r) => `${r.n === 1 ? `${r.underlying}'s one reading was ${pct2(r.low)}` : `${r.underlying}'s readings ran from ${pct2(r.low)} to ${pct2(r.high)}`}`).join(' and ')}: ` : ' After it, ';
      return `How close is that to the market's rate? Once a trading day we read the rate SPY's and QQQ's own listed options imply (put-call parity across strikes near the money). Those options are American: the right to exercise early makes in-the-money puts dearer, which ${when.replace(/^On/, 'on')} pulled the readings down by about ${Math.round(c.typical_move * 100)} points. We take that value off each price first (a binomial tree at each strike's volatility), but a correction that size is only so exact, and we count part of it as possible error.${spread}not close enough to say how near ${flat} is (we want each reading within ±${bar} point${bar === 1 ? '' : 's'}). ${hasBills ? 'So that check gives no comparison yet.' : `So there's no comparison yet; the app keeps its flat ${flat}.`}`;
    }
    const se = num(c.typical_se) != null ? ` (each expiration's reading was uncertain by about ±${(c.typical_se * 100).toFixed(1)} points, against a bar of ±${bar})` : '';
    return `How close is that to the market's rate? Once a trading day we read the rate SPY's and QQQ's own listed options imply (put-call parity across strikes near the money, after taking off what early exercise adds to each price). ${when} their quotes were too scattered to read it to within a point${se}, ${hasBills ? 'so that check gives no comparison yet.' : `so there's no comparison yet. The app keeps its flat ${flat}.`}`;
  }
  const per = (Array.isArray(c.per) ? c.per : []).filter((p) => num(p.rate) != null && num(p.n) > 0);
  if (num(c.rate) == null || num(c.used) == null || !per.length) return '';
  const names = per.map((p) => p.underlying).join(per.length === 2 ? "'s and " : "'s, ") + "'s";
  const each = per.map((p) => `${p.underlying} ${pct2(p.rate)} on ${p.n} expiration${p.n === 1 ? '' : 's'} ${p.min_days === p.max_days ? `${p.min_days}` : `${p.min_days}–${p.max_days}`} days out`).join(', ');
  const gap = shownGap(c.used, c.rate);
  const usedTxt = `${+(c.used * 100).toFixed(2)}%`;
  const out = [`How close is that to the market's rate? ${when}, ${names} own listed options implied ${pct2(c.rate)} a year (put-call parity across strikes near the money, at the middle of bid and ask: the rate a box spread locks in; ${each}).`];
  const e = c.effect || {};
  if (Math.abs(gap) < 0.1) {
    out.push(`That's about the same as the ${usedTxt} we use.`);
  } else if (num(e.call_pct) != null && num(e.odds_pts) != null) {
    const odds = Math.abs(e.odds_pts) < 0.1 ? 'under 0.1 points' : `about ${Math.abs(e.odds_pts).toFixed(1)} points`;
    out.push(`Our ${usedTxt} is ${Math.abs(gap).toFixed(2)} points ${gap > 0 ? 'higher' : 'lower'}. That makes a ${e.days}-day at-the-money call about ${Math.abs(e.call_pct).toFixed(1)}% ${gap > 0 ? 'dearer' : 'cheaper'} (puts the other way) and moves Close Call's odds of a close above today's price by ${odds} (at ${Math.round(e.vol * 100)}% volatility).`);
  }
  const raws = per.filter((p) => num(p.raw) != null);
  const rawTxt = raws.length ? ` Read straight off the quotes, it would come out ${raws.map((p) => `${pct2(p.raw)} (${p.underlying})`).join(' and ')}.` : '';
  out.push(`Listed SPY and QQQ options are American, and the right to exercise early makes in-the-money puts dearer, which drags this reading down by several points.${rawTxt} So the check first takes each option's early-exercise value (a binomial tree at its own volatility, with the fund's dividends) off its price. The app keeps its flat rate; this is a check on it, re-read once a trading day.`);
  return out.join(' ');
}

// The plain yardstick for the flat rate: the Treasury's own 1- and 3-month bill yields (backend/v4/billrate.py),
// as one paragraph, or '' until there's a reading.
export function billRateText(br) {
  const b = br || {};
  if ([b.m1, b.m3, b.m3_cc, b.used].some((x) => num(x) == null)) return '';
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(b.day || ''));
  const when = m ? `On ${MONTHS[+m[2] - 1]} ${+m[3]}` : 'On the latest trading day';
  const usedTxt = `${+(b.used * 100).toFixed(2)}%`;
  const out = [`The plainer yardstick is the Treasury's own bills. ${when}, one-month bills yielded ${pct2(b.m1)} and three-month bills ${pct2(b.m3)} a year (the Treasury's daily yield curve, quoted as simple interest; ${pct2(b.m3_cc)} compounded continuously, the way the option model counts it).`];
  const gap = shownGap(b.used, b.m3_cc);
  const e = b.effect || {};
  if (Math.abs(gap) < 0.1) {
    out.push(`That's about the same as the ${usedTxt} we use.`);
  } else if (num(e.call_pct) != null && num(e.odds_pts) != null) {
    const odds = Math.abs(e.odds_pts) < 0.1 ? 'under 0.1 points' : `about ${Math.abs(e.odds_pts).toFixed(1)} points`;
    out.push(`Our ${usedTxt} is ${Math.abs(gap).toFixed(2)} points ${gap > 0 ? 'higher' : 'lower'}. That makes a ${e.days}-day at-the-money call about ${Math.abs(e.call_pct).toFixed(1)}% ${gap > 0 ? 'dearer' : 'cheaper'} (puts the other way) and moves Close Call's odds of a close above today's price by ${odds} (at ${Math.round(e.vol * 100)}% volatility).`);
  } else {
    out.push(`Our ${usedTxt} is ${Math.abs(gap).toFixed(2)} points ${gap > 0 ? 'higher' : 'lower'}.`);
  }
  out.push(`Bills are not quite the options market's own rate: traders fund positions nearer bank borrowing rates, and the rate a box spread locks in has tended to run a few tenths of a point above bills. Reporting only: the app keeps its flat ${usedTxt}, and this is re-read every trading day.`);
  return out.join(' ');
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
    rateCheck: rateCheckText(x.ratecheck, !!billRateText(x.billrate)),
    billRate: billRateText(x.billrate),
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
