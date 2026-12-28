// /review, "Reviewing the app?": a short start page for an expert reviewer. Where to check our work, what each check
// should show, and where the app is weakest today (lib/review.js, from the same public numbers the other pages show).
// Display only: nothing here changes a price, odds, pick or grade.
import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import Page, { Card } from './ui/Page';
import { request, API_BASE } from '../lib/api';
import { weakPoints } from '../lib/review';

const CHECKS = [
  {
    title: 'Price an option card',
    where: 'Free account, then type a belief in chat',
    to: '/chat',
    body: 'Type something like "AI chip demand keeps rising" and open an options idea. Each card shows its legs\' prices, breakeven, most it can lose and make, Greeks today, a Price check against the listed mid and bid/ask, what early exercise would add, and the implied volatility beside how much the stock has actually moved.',
  },
  {
    title: 'Close Call is a digital option',
    where: 'Close Call',
    to: '/close-call',
    body: 'A yes/no question on a close above a line. The odds come from the market\'s own call spread around the line, so the skew is in them; the screen names the strikes, the zone in between, and the listed bid/ask of the same spreads. YES and NO together cost the payout valued today at the app\'s rate (put-call parity), so a little under it; the card shows the sum.',
  },
  {
    title: 'The live forward test',
    where: 'Brain page, The full scorecard',
    to: '/brain',
    body: 'Calls made before the result existed, graded 7 and 30 days on against the S&P 500 and against the average idea for the same belief: with overlapping calls counted honestly, matched for each stock\'s beta and for size and past-year trend, after quoted bid/ask costs, and the research rule\'s #1 against the old #1 on the same calls.',
  },
  {
    title: 'Rebuild it from the file',
    where: 'Download the calls (CSV)',
    href: `${API_BASE}/v4/record.csv`,
    body: 'One row per call and checkpoint: what was called and when, the #1 idea, the day it was graded, its return and the S&P\'s. Check any row against public prices; the Brain page gives the totals the columns should add up to.',
  },
  {
    title: 'The luck check',
    where: 'Brain page, The full scorecard',
    to: '/brain',
    body: 'Every way of picking the #1 we ever tried is counted, so the bar is raised for the number of tries; errors are clustered by call date because calls made close together share one market. Also: the chance the best-looking way was luck (backtest overfitting), shrinkage toward the pack, time blocks, a fade trend and a CUSUM alarm.',
  },
  {
    title: 'Risk on a practice account',
    where: 'Free account, then Portfolio',
    to: '/portfolio',
    body: 'Open an options trade from a card, then look at the Portfolio: each trade\'s Greeks, where its gain since the open came from, a price-and-volatility grid, the past year\'s bad days replayed on what you hold now (95% VaR, 97.5% expected shortfall), and three past S&P sell-offs.',
  },
];

export default function ReviewPage() {
  const [data, setData] = useState({});
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    let live = true;
    const get = (path) => request(path).catch(() => null);
    Promise.all([get('/v4/brain'), get('/v4/yesno/scorecard'), get('/v4/methods')]).then(([brain, yesno, methods]) => {
      if (live) { setData({ brain, yesno, methods }); setLoading(false); }
    });
    return () => { live = false; };
  }, []);
  const weak = weakPoints(data);

  return (
    <Page title="Reviewing the app?" subtitle="Where to check our work in about 15 minutes, and where it is weakest today. Practice money only.">
      <Card className="mt-5 border-amber-400/40 bg-amber-500/[0.06]">
        <h2 className="font-display text-2xl leading-tight text-white">Where it's weakest</h2>
        <p className="mt-1 text-xs text-slate-400">Read from the live numbers the other pages show, so it changes as calls are graded.</p>
        {loading ? (
          <div className="mt-3 h-40 rounded-xl bg-slate-800/50 animate-pulse" />
        ) : (
          <ol className="mt-3 space-y-3">
            {weak.map((w, i) => (
              <li key={w.key} className="flex gap-2.5">
                <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-amber-400/20 text-[11px] font-bold text-amber-200">{i + 1}</span>
                <div className="min-w-0 text-sm leading-relaxed text-slate-300">
                  <span className="font-semibold text-white">{w.title}.</span> {w.text}{' '}
                  <Link to={w.link} className="whitespace-nowrap text-blue-300 underline">See it</Link>
                </div>
              </li>
            ))}
          </ol>
        )}
      </Card>

      <h2 className="mt-7 font-display text-2xl leading-tight text-white">Six things to check</h2>
      <div className="mt-2 space-y-3">
        {CHECKS.map((c, i) => {
          const cls = 'mt-2 inline-block text-sm font-semibold text-blue-300 underline';
          return (
            <Card key={c.title}>
              <div className="flex items-baseline gap-2">
                <span className="text-xs font-bold tabular-nums text-slate-500">{i + 1}</span>
                <h3 className="font-bold text-white">{c.title}</h3>
              </div>
              <p className="mt-1 text-sm leading-relaxed text-slate-300">{c.body}</p>
              {c.href
                ? <a href={c.href} className={cls} download>{c.where} ↓</a>
                : <Link to={c.to} className={cls}>{c.where} →</Link>}
            </Card>
          );
        })}
      </div>

      <Card className="mt-5 text-sm leading-relaxed text-slate-300">
        Every modelling choice, threshold and simplification is on one page, with the thresholds read live from the code:{' '}
        <Link to="/methods" className="text-blue-300 underline">How the numbers work</Link>. Its last section lists what the app leaves out.
      </Card>
      <p className="mt-4 text-center text-xs text-slate-400">Practice money only. Past results don't predict future ones. Not investment advice.</p>
    </Page>
  );
}
