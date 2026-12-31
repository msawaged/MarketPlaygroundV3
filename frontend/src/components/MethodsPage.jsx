// /methods, "How the numbers work": every modelling choice and known simplification on one page, for users who want
// to check our work (and for an expert reviewer). The prose is fixed; every threshold comes from GET /v4/methods
// (backend/v4/methods.py), which reads the constants the code runs on, so the page can't drift from the app.
import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import Page, { Card } from './ui/Page';
import { request, API_BASE } from '../lib/api';
import { methodsView } from '../lib/methods';

function Section({ id, title, children }) {
  return (
    <Card className="mt-3" id={id}>
      <h2 className="font-display text-2xl leading-tight text-white">{title}</h2>
      <div className="mt-2 space-y-2 text-sm leading-relaxed text-slate-300">{children}</div>
    </Card>
  );
}

function Dot({ children }) {
  return (
    <li className="flex gap-2">
      <span aria-hidden className="mt-[0.55rem] h-1 w-1 shrink-0 rounded-full bg-slate-500" />
      <span>{children}</span>
    </li>
  );
}

export default function MethodsPage() {
  const [facts, setFacts] = useState(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let live = true;
    request('/v4/methods').then((f) => { if (live) setFacts(f); }).catch(() => { if (live) setFailed(true); });
    return () => { live = false; };
  }, []);
  // A link from another page to one part of this one (/methods#csv): the router doesn't scroll there itself. Again
  // once the thresholds are in, since they change the length of the text above it.
  const ready = Boolean(facts) || failed;
  useEffect(() => {
    const id = window.location.hash.slice(1);
    if (id) document.getElementById(id)?.scrollIntoView({ block: 'start' });
  }, [ready]);
  const v = methodsView(facts);

  return (
    <Page title="How the numbers work" subtitle="Every choice behind the prices, odds and grades, and what they leave out.">
      {failed && (
        <p className="mt-4 rounded-xl border border-amber-400/30 bg-amber-500/[0.07] px-3 py-2 text-xs text-amber-100">
          Couldn't load the live thresholds just now, so numbers show as "…". Try again in a moment.
        </p>
      )}
      <p className="mt-3 text-sm text-slate-400">
        Reviewing the app? <Link to="/review" className="text-blue-300 underline">Start here</Link>: six things to check and where it's weakest today.
      </p>
      <nav className="mt-4 flex flex-wrap gap-2 text-xs">
        {[['data', 'Prices'], ['ideas', 'Ideas'], ['grades', 'Grades'], ['gate', 'The gate'], ['options', 'Options'],
          ['closecall', 'Close Call'], ['practice', 'Practice account'], ['limits', 'Left out']].map(([id, label]) => (
          <a key={id} href={`#${id}`} className="rounded-full border border-slate-700 px-3 py-1 text-slate-300 hover:bg-slate-800">{label}</a>
        ))}
      </nav>

      <Section id="data" title="Where prices come from">
        <p>{v.stockFeed}</p>
        {v.feedCheck && <p>{v.feedCheck}</p>}
        <p>{v.optionsFeed}</p>
        <p>Daily price history is adjusted for splits and dividends. Stocks now trade 23 hours on weekdays, but practice
          share orders placed outside 9:30 am–4 pm ET wait for the next regular open (our feed has no overnight prices).
          On the market's early-close days (the day after Thanksgiving, Christmas Eve) regular hours end at 1 pm ET: that
          day's official close, which grades calls and settles Close Call and options trades, is the 1 pm one, and the
          screens give 1 pm wherever they state the hours.</p>
      </Section>

      <Section id="ideas" title="From a belief to ideas">
        <p>An AI model (Claude) reads the belief: which way it points (rising, falling, a big move either way, or
          sideways), over what time, and which stocks or funds it moves. Fixed rules decide which ways to trade it are
          allowed for that direction, your risk level and your choices (shares, or an option structure); the AI may
          suggest one of those, and the shared track record can swap in one that has clearly done better. Fixed rules
          set the strikes and the expiration: the first standard monthly date (the third Friday) on or after your time
          frame or {v.minDays} days out, whichever is later, so an option can run up to about five weeks past that. When
          you set an amount and one contract of a spread (or an iron condor) costs more, its strikes are moved closer together, one strike step at a time, until
          one contract fits: the widest that fits, since a narrower spread caps the gain as well as the cost. Only if
          even the narrowest doesn't fit does the card switch to another structure, or say nothing fits.</p>
        <p>The ideas are then put in order. The #1 comes from the app's own ranking unless another way of ranking has
          passed the gate below. The <Link to="/brain" className="text-blue-300 underline">Brain page</Link> names the
          way that sets the #1 today and shows its record.</p>
      </Section>

      <Section id="grades" title="How calls are graded">
        <p>Every idea is graded {v.checkpoints} after the call: the stock's return minus the S&amp;P 500's (SPY) over the
          same days, with the sign flipped for a bearish call. A big-move-either-way idea is graded on the size of the move:
          how far the stock moved, up or down, minus how far the S&amp;P moved. "Beat the S&amp;P" means that number is
          above zero.</p>
        <p>A ranking's "lead" is its #1's grade minus the average idea for the same belief. That separates picking well
          from the belief simply being right. A single stock beats the S&amp;P about half the time anyway, so the Brain
          page puts the #1's beat rate beside how often the average idea for the same beliefs beat it. Research reads the {v.researchDays}-day grade, on rising and falling ideas
          only: a single stock outmoves the index most of the time, so big-move ideas would look like skill.</p>
        <p>Calls made in real time start from the live price when the call was made, so their grades are price change
          only. Practice calls (below) are graded on the adjusted history, so dividends count. The Brain page's
          "Same yardstick?" box shows both ways on the same calls. The S&amp;P is priced at the same moment as the stock.
          If a thinly traded stock's last trade on our feed is from an earlier day (a call at noon Monday that finds only
          Friday's price), the S&amp;P is set to that day's close too, so the call isn't graded on a market move it never
          had (from Dec 24, 2026; same-day gaps are not caught).</p>
        <p>A company can stop trading before a checkpoint (bought out, delisted, gone bust). Its idea is then graded at
          its last price, as if the position turned to cash that day, while the S&amp;P runs on to the checkpoint. We
          call a stock stopped once it has had no trade for {v.stoppedWeeks} and our data provider no longer lists it.
          Leaving such ideas out would keep only the survivors. A stock that only changed its ticker can't be followed
          yet; the Brain page counts those.</p>
        <p>Early reads. Before a call reaches its own check, My beliefs says how often calls like it that were going the
          wrong way (or the right way) after a week or a month ended the other way at that check. It counts every call
          graded at both checks, one result per call (mostly the app's practice calls), and both directions are always
          shown. Only calls with at least 100 on each side are shown. The Portfolio shows the same line under a share
          position held under 90 days: a share position has no check of its own, so a long one is read as a bullish
          call and a short one as a bearish call, against the app's usual 90-day check, and whether it is going the
          right way is its gain against the same money in the S&amp;P. It is a record of past calls, not advice to
          hold or sell.</p>
        <p>An options idea is also graded as its structure: re-priced with Black-Scholes at the stock's past 60-day
          volatility on each checkpoint. That is a model value, not a price anyone traded at.</p>
        <p className="font-semibold text-white">Practice calls vs real-time calls</p>
        <p>Practice calls were written in autumn 2026 as of past dates (2023–2026) and graded at once. They have two known
          biases: the AI reading them may already know what happened next (hindsight), and they only use companies that
          still trade today (survivorship). Real-time calls were made before the result existed and have neither: a company
          that later stops trading stays in, graded at its last price. The
          Brain page shows real-time results beside practice ones, and only real-time calls can let a new way of ranking go live.
          That gate cuts both ways: a rule stays on only while it beats the old way on graded real-time calls, so its own
          score on those calls is after the fact and has some hindsight in it. The clean real-time numbers are the #1 each
          call showed when it was made (the live forward test) and the rule's #1 against the old #1 on calls the rule
          ordered itself (below).</p>
        <p id="h2h" className="scroll-mt-6 font-semibold text-white">The rule's #1 against the old #1</p>
        <p>Since Dec 5, 2026 a fixed research rule decides which idea is #1. From Dec 15, 2026, each call it orders also keeps
          the score our old way gave every idea, so the #1 the old way would have shown can be rebuilt exactly, among ideas
          pointing the same way as the belief. Both are graded on the same call at the same checkpoint: the rule's #1 minus
          the old #1, in points of return vs the S&amp;P (calls where both chose the same idea count as 0). Its t is the more
          cautious of two counts (each call alone, or calls made close together grouped), and the Brain page won't call a
          result clear of luck from fewer than 10 call days. Shown from 30 graded calls. Reporting only: the rule's own
          on/off check is separate and unchanged.</p>
        <p id="beta" className="scroll-mt-6 font-semibold text-white">Matched for market risk (beta)</p>
        <p>Stock minus S&amp;P treats every stock as if it moved one for one with the market. Beside the live forward test, the
          Brain page also shows the lead with each idea set against the S&amp;P at its own beta: the stock's return minus
          beta times the S&amp;P's, sign flipped for a bearish idea, then the #1 minus the average idea as before. Beta comes
          from a year of daily returns up to the call, never after it, and is kept between -1 and 4. A stock with under
          about 6 months of prices counts as 1, the plain grade.</p>
        <p>Not in it: the interest earned on (or paid for) the gap between beta and 1, about 0.03 points per 0.1 of beta over
          30 days at 4%, and other known tilts: small companies, cheap stocks, recent winners (size and recent winners are
          matched in the next check). So a matched lead isn't yet proof of skill. It doesn't change any grade or pick.</p>
        <p id="tilts" className="scroll-mt-6 font-semibold text-white">Matched for size and the past year's trend</p>
        <p>The next check sets each idea against stocks like it, the way Daniel, Grinblatt, Titman &amp; Wermers (1997) benchmark
          fund managers. For each market day and checkpoint we take every stock our real-time calls named that day (each once),
          split them into thirds by size and each third into thirds by past-year return, and use the average return of the
          idea's group of the nine as its benchmark: the idea's return minus that average, sign flipped for a bearish idea,
          then the #1 minus the average idea as before. Size is the average dollars traded a day over the year up to the call
          (from our IEX feed, a slice of all trading, close enough to rank stocks by), which goes closely with company size;
          past-year return is the last 250 sessions up to the call. Both are as of the call, never after it. A stock with under
          about 6 months of prices, or a day with fewer than 45 named stocks, isn't matched, and a figure shows only once 90%
          of calls are.</p>
        <p>The "bet" columns say where an idea's stock ranks among that day's, from -50 to +50, counted + when the call rides
          it: bullish on a bigger company or on a past winner, bearish on a smaller one or a past loser. Not in it: value
          (cheap or dear on earnings or book; we don't keep those), and the benchmark is stocks we named, not the whole market,
          so it asks whether the #1 beat stocks like it that we also named that day. Reporting only.</p>
        <p id="costs" className="scroll-mt-6 font-semibold text-white">After trading costs</p>
        <p>Grades are before costs. Beside the live forward test, the Brain page also takes off what trading each idea would
          have cost: buying at the ask and selling at the bid (the other way round for a bearish idea) costs the stock's
          whole quoted gap once, as a share of its price. The gap is the national best bid and offer across US exchanges,
          read at the same moments for every stock: around the 5th of each month at 11 am ET and around the 20th at 2 pm,
          since November 2026. A stock's cost is the middle of its last three readings, not the quote at the moment
          each call was made.</p>
        <p>The lead after costs takes the #1's cost off the #1 and the average idea's cost off the average idea. A stock with
          no usable quote is left out, with its call, never counted as free. Not in it: commissions, fees to borrow shares for
          bearish ideas, the price moving against a larger order, and wider quotes near the open or overnight.</p>
        <p id="csv" className="scroll-mt-6 font-semibold text-white">Check it yourself</p>
        <p>The Brain page's live forward test can be rebuilt from a file:{' '}
          <a href={`${API_BASE}/v4/record.csv`} target="_blank" rel="noopener noreferrer" className="text-blue-300 underline">download the real-time calls (CSV)</a>.
          It has one row per call and checkpoint, for the same calls the test counts: rising and falling ideas only, with
          at least two ideas graded. All returns are in percent.</p>
        <ul className="space-y-1">
          <Dot>The #1's beat rate is the share of rows where <code className="whitespace-nowrap text-[13px]">pick1_vs_sp500_pct</code> is above
            zero; its average is the mean of that column. It's <code className="whitespace-nowrap text-[13px]">stock_return_pct</code> minus{' '}
            <code className="whitespace-nowrap text-[13px]">sp500_return_pct</code>, with the sign flipped for a bearish call.</Dot>
          <Dot>The lead is the mean of <code className="whitespace-nowrap text-[13px]">lead_pct</code>: the #1's result minus{' '}
            <code className="whitespace-nowrap text-[13px]">avg_idea_vs_sp500_pct</code>, the average of all the call's ideas, the #1
            included. The other ideas' own results are in <code className="whitespace-nowrap text-[13px]">other_ideas_vs_sp500_pct</code>.</Dot>
          <Dot>The stock's return runs from its live price at <code className="whitespace-nowrap text-[13px]">called_at_utc</code> (the last
            price if the market was closed) to the close on <code className="whitespace-nowrap text-[13px]">graded_on</code>, splits allowed for.
            A close-to-close check will land near it, not on it.</Dot>
          <Dot><code className="whitespace-nowrap text-[13px]">ordered_by</code> says what put the #1 first: the app's own score, or the
            ranker that passed the gate below.</Dot>
          <Dot><code className="whitespace-nowrap text-[13px]">pick1_beta</code> is the #1's beta, and the mean of{' '}
            <code className="whitespace-nowrap text-[13px]">lead_beta_matched_pct</code> is the lead matched for market risk. Both are blank
            on the newest rows until the hourly job has filled them in.</Dot>
        </ul>
        <p>Left out: calls that came from people, which are theirs (the Brain page says how many), and the prices
          themselves: they come from a data feed that isn't ours to pass on in bulk.</p>
      </Section>

      <Section id="gate" title="The gate: when a new way of ranking goes live">
        <p>Research tests ways of ranking walk-forward by market date, with a {v.embargo}-day gap between the calls a
          way learns from and the calls it's tested on, so no outcome it learned from overlaps a test period.</p>
        <p>Every way must first pass this, on test calls it never saw:</p>
        <ul className="space-y-1">
          <Dot>its lead is at least {v.minLift} with a t-statistic of at least {v.minT};</Dot>
          <Dot>its #1 beats the S&amp;P at least as often as the app's own ranking's #1. Once each stock's beta is
            stored, that comparison is risk-matched (the plain beat rate may then trail by up to {v.slack}), and its lead
            on a risk-matched basis must also be above zero with t at least {v.minTRisk}.</Dot>
        </ul>
        <p>What else it needs depends on the kind of way. "Real-time proof" below means: on at least {v.liveCalls} calls
          made in real time and graded at {v.liveDays} days, its #1 does at least as well as the app's own ranking's #1
          on the same calls.</p>
        <ul className="space-y-1">
          <Dot>A fixed rule from our research list (today's #1 comes from one). A rule fits nothing to past results, but
            it is picked out of many tried, so it must also: clear the luck bar, which rises with every way ever tried
            (Holm, {v.alpha}; the Brain page shows today's bar), counting each call alone, both plain and risk-matched;
            be ahead of our average idea in at least {v.steadyMin} of {v.blocks} stretches of time; read no input that
            is still filling in; and have real-time proof before it can go live.</Dot>
          <Dot>A learned model blended into the app's own score needs real-time proof before it can go live.</Dot>
          <Dot>A learned model ranking on its own can go live on the test above, and is switched off once
            {` ${v.liveCalls}`} real-time calls show it doing worse than the app's own #1.</Dot>
        </ul>
        <p>Honest caveat: the gate's t-statistics are plain ones. Calls made days apart share most of a {v.researchDays}-day
          path, which makes a plain t look stronger than it is. So the Brain page also reports, without changing the
          gate: a t-statistic that counts overlapping windows once (Newey-West style, by call date, never smaller than
          the plain error); a t across separate stretches (the calls cut into stretches one grading window apart, each
          stretch's lead taken as one result, and a plain t-test run on those few results with one fewer degree of
          freedom than stretches: Ibragimov and Müller), which can't be fooled by thousands of calls that all ride the
          same few market moves; whether the lead
          survives clipping the top and bottom {v.winsor} of results; the chance the winner was picked by overfitting
          ({v.pbo}-block cross-validation); and whether the lead is fading. It shows the luck bar and
          the {v.blocks} stretches for learned models too, where they are reported only. When the #1 isn't
          clear of luck, the page says so. It also gives a likely size for the #1's lead: the best-looking rule is
          usually the one luck helped most, so each fixed rule's lead is pulled toward the average rule's by how noisy it
          is compared with how much rules truly differ (empirical Bayes, Efron and Morris; the same idea Chen and
          Zimmermann, and Jensen, Kelly and Pedersen apply to published factors). It uses only the fixed rules (and our
          #1 rebuilt without the peek), so it counts fewer than the luck bar: trained models and blends are fitted on the
          same calls and would count the same luck twice, the stored #1 peeked, and rules whose data is still filling in
          wait. The page names what it leaves out. That size is shown, never used to pick.</p>
      </Section>

      <Section id="options" title="Option prices on idea cards">
        <p>Black-Scholes with a risk-free rate of {v.riskFree} a year. The volatility is the best we have, and the card
          says which: each strike's own implied volatility from listed options (so the skew is in the price); otherwise
          the at-the-money implied volatility for every strike; otherwise the stock's past volatility.</p>
        {v.rateCheck && <p>{v.rateCheck}</p>}
        {v.billRate && <p>{v.billRate}</p>}
        <p>Is that volatility high or low? Each live card's "Implied vs how it's moved" panel sets the at-the-money implied
          volatility it is priced at beside how much the stock has actually moved: the standard deviation of its daily
          close-to-close log returns over the last 20 and 60 sessions, annualized (times the square root of 252), from
          the same adjusted daily closes the app grades on. It turns each into a typical move to expiry (one standard
          deviation, the volatility times the square root of the calendar days left over 365), and says from the sign of
          the trade's vega whether the trade owns volatility or is short it (or, when its options cancel most of each other's vega, as in a call spread, that it is mostly a bet on direction). Implied volatility has on average run above
          the moves that followed (the variance risk premium), and past moves leave out known events ahead such as
          earnings, so the panel is context, not a signal. Display only: prices, odds and grades are unchanged.</p>
        <p>Listed US options can be exercised early, so an option is never priced below what exercising it pays
          (the larger of Black-Scholes and, for a put, strike minus price; for a call, price minus strike, which matters
          only just before a large dividend). That is a floor, not a full American price. Each card sizes what it
          leaves out: a binomial tree (400 steps, the same volatility, rate and dividends) gives the American value, and
          the card's early-exercise panel says how much that adds a share and to the whole trade. A strike priced at its
          own listed volatility already has early exercise in it (the quote feed backs its volatilities out of American
          prices with a European formula), so only the other strikes are missing it. Reporting only: prices stay as
          above.</p>
        <p>Dividends are counted. The share price usually drops by the dividend on its ex-date, so each option is priced on
          the stock price less the dividends due before it expires, valued today (the escrowed-dividend model): calls
          cost less and puts more. Declared ex-dates count as announced; later ones are projected from the stock's usual
          schedule and latest amount. Our quote feed's implied volatilities are backed out of listed prices with no
          dividends, so the dividend is already inside them; each is converted to the volatility that gives the same
          listed price with the dividends counted (otherwise they'd be counted twice, and a call on a dividend payer
          would read below its listed price). Each card names the dividends and what leaving
          them out at the same volatilities would change. Greeks and the
          chances on the card come from the same volatilities and dividends as its prices. Those chances are risk-neutral: what option
          prices imply, not our forecast. "Price check" shows the listed mid and bid/ask beside the card's price.</p>
      </Section>

      <Section id="closecall" title="Close Call">
        <p>"Will it close above the line?" settles on the official close on expiration day. That is a digital option.
          Its odds come from the market's own call spread around the line, so the skew is included. When that spread
          can't be read, a smile fitted to out-of-the-money prices within {v.skewBand} of the line sets them; a single
          volatility is only a labelled last resort.</p>
        <p>When the stock goes ex-dividend before the date, its price drops by the dividend that day and option prices
          already know it. So every reading (the smile, the one volatility, the trade's two strikes) is made at the stock
          price less the dividends due by then, valued today (the escrowed-dividend model, as on idea cards), and YES and
          NO are priced and marked the same way; the card names the ex-dates. Read at the full price, puts and calls
          disagree and the smile shows a false step at the money: on a 0.4% dividend that put the odds about 4-6 points
          too high. A call spread's own price never needed it (it is read straight off listed prices). Close Call
          trades opened before Dec 11, 2026 keep pricing without dividends.</p>
        <p>YES and NO practice trades are those call and put spreads at the middle of bid and ask when the quotes on
          their two strikes are tight enough to use; otherwise each strike is priced at an implied volatility read from
          the smile (or the line's), and the Close Call card says which. A spread is a slightly blurred
          digital: between its two strikes it pays part of the payout. The listed bid/ask of the same spreads is shown
          beside, with the odds you'd need to break even at the ask. Wherever the stock closes, the two spreads pay the
          full payout between them, so by put-call parity YES + NO cost that payout valued today at the {v.riskFree}
          {' '}rate every option price uses: a little under it (about $998.69 for $1,000 twelve days out at 4%). The card
          shows the sum when the two practice prices land within 5 cents of that; a side held at its $1 floor or cap
          can't, and then nothing is claimed.</p>
        <p>Practice spreads settle in cash at the official close. Listed stock and ETF options are American-style and
          settle in shares, so a real spread can be assigned early (a short call most often the day before an
          ex-dividend date), ends holding shares when the close lands between the strikes (the long option is exercised
          automatically, the short one expires), and carries pin risk at the short strike, since holders can decide
          until about 5:30 pm ET while shares trade after the close. The card's "If you traded this for real" says what
          each of these means for its own strikes and ex-dates.</p>
        <p>The brain's lean is shown separately and labelled by its own graded record. Its nudge is capped at {v.tilt}. Dates reach
          up to {v.maxDays} days out.</p>
        <p>Once {v.learnMin} of its questions are graded, it fits how much each signal should move the market's odds on
          the older ones and tests that on the newest {v.learnTestPct}, which it never saw (none of the older ones still
          open when the test starts). The learned lean replaces the starting rules only if its Brier score there beats
          the market's with t of at least {v.learnMinT}, counting each closing day once (one market move settles most of a
          day's questions), on at least {v.learnMinDays} closing days. It's re-tested every night.</p>
        <p>The Close Call record's verdicts (the brain's odds vs the market's, your own record, whether the market's
          odds mean what they say, whether stocks swung as far as priced in) also count each closing day once, and wait
          for 5 closing days. With that few independent days the usual bar of 2 errors is too lax, so a gap must clear
          Student's t with one fewer degree of freedom than closing days: 2.78 errors at 5 days, 2.18 at 13, never below
          2 (Cameron, Gelbach and Miller, 2008). The odds check's bands (50-55%, 55-65%, 65% or more) are three looks at
          the same questions, and with three looks one of them clears a 5% bar by luck far more often than 1 time in 20,
          so each band is held to 5% split three ways (Bonferroni): 2.75 errors at 14 closing days instead of 2.16. The
          overall line is the one main test and keeps the single bar.</p>
        <p id="reliability" className="scroll-mt-6 font-semibold text-white">Where the gap with the market comes from</p>
        <p>A worse Brier score can mean two different things. Miscalibration: the odds are off (its 60%s come true 50% of
          the time, or it leans one way across the board), which re-tuning the percentages can fix. Poor sorting
          (discrimination): its odds don't separate what happens from what doesn't, which means its inputs add no
          information, and no re-tuning helps. Close Call splits each score exactly as Brier = miscalibration − sorting +
          uncertainty, by the CORP method (Dimitriadis, Gneiting and Jordan, PNAS 2021; the same split as Murphy's 1973
          reliability and resolution). Isotonic regression (pool-adjacent-violators) fits how often questions came true
          at each level of odds with a curve that can only rise, so no bins are chosen by hand; miscalibration is how
          much that refit improves the score, and sorting is how much the refit beats always saying the base rate.
          Uncertainty depends only on the questions, so it's the same for the brain and the market.</p>
        <p>The 90% ranges come from 400 resamples of whole closing days (a day's questions share one market move, so
          resampling questions one by one would make the ranges too narrow). The page names a cause only when the range
          of the brain-minus-market difference in that part clears zero, and waits for 5 closing days. It's reporting
          only: any re-tuning of the brain's odds would still have to pass the learning test above.</p>
      </Section>

      <Section id="practice" title="Practice account">
        <p>{v.cash} of pretend money and no commissions. Shares held into an ex-dividend date are paid the dividend in cash
          (a short is charged). Stock splits are applied the way a broker and the options exchange do, so a split is
          never a gain or a loss.</p>
        <p>Options trades open at the same model's price, re-read from the latest quotes at the moment you trade (so it
          can differ from the card if prices moved since it was built; the confirmation says so when it does), and
          are re-priced from the same model as the stock moves: estimates, not quotes. A trade opened with each strike at its own implied volatility is marked at each strike's listed
          implied volatility today, so a change in volatility shows in the gain; when a strike has no usable quote (or
          it moved more than twofold), the volatilities it opened at. A trade opened at one volatility for every strike
          keeps it, and so do Close Call's spreads. The Portfolio says which, under each trade.</p>
        <p>Each open options trade also shows its Greeks today (delta, gamma, theta, vega) for all its contracts, from the
          same Black-Scholes model, price, volatilities, dividends and days left as its estimated value, so they say how
          that value moves. A put marked at its exercise value counts as 100 shares short with no time value. Vega is
          what a 1-point rise in implied volatility does to a real trade; on a trade marked at the volatility it opened
          at, the value shown here won't move with it, and the trade says so. With two or more open trades, a line adds
          them up: delta as dollars of stock (shares of different stocks don't add), theta and vega in dollars.</p>
        <p>"Where the gain came from" splits each open options trade's gain since it opened by re-pricing it in steps
          with that same model: first the days passed, at the opening stock price and volatilities; then the stock's
          move to today's price; then the move in volatilities to today's marks (none for a trade kept at its opening
          volatilities); plus any dividends on its shares. The steps add up to the gain shown, to the cent. Changing
          one thing at a time is exact, but the split depends on the order (after a big move, time costs a different
          amount at the new price), so it is an explanation, not a second valuation. Trades opened before Dec 5, 2026
          stored no opening price and don't show it.</p>
        <p>"What if it moves?" re-prices each open options trade in full, with that same model, at a few stock prices:
          as if the stock jumped there today (each strike keeping today's volatility), and at the close on its first
          expiration (each option worth what exercising pays, plus dividends its shares would still be paid). Greeks are
          slopes at today's price, so they miss the curve on a big move; this doesn't. The moves are sized to the trade:
          about half, one and two standard deviations of the stock to expiration at its implied volatility, rounded to a
          plain percent. A line adds what a 5-point rise or fall in every strike's volatility would do today. Gains are
          since it opened; these are scenarios, not odds or a forecast.</p>
        <p>"How much risk you hold" also shows bad days, read the way a bank's risk desk does (historical simulation):
          each of the past year's trading days (up to 252) is replayed on what you hold now, shares at their own move
          that day and each options trade re-priced in full, with the same model and volatilities, at its stock's move
          that day (not by delta, so a spread's capped loss shows). The one-day 95% value at risk is the 13th-worst of
          252 days (1 in 20); the 97.5% expected shortfall is the average of the worst 7 (1 in 40). 97.5% is the level
          Basel's market-risk rules (FRTB) set for banks' expected shortfall, but banks measure it over 10 days or more
          (longer for harder-to-sell holdings) and calibrate it to a stressed period, so this one-day figure on the past
          year is not the number a bank would report. It only knows the past year: a calm year understates the tail, volatility
          that jumps on a bad day isn't modelled, and holdings with under 6 months of prices are left out, as for beta.</p>
        <p>Because a calm year understates the tail, the card also puts what you hold now through three big S&amp;P 500
          falls of the past five years, each from the index's closing peak to its low: the 2022 bear market (Jan 3 to Oct
          12, 2022), the 2023 rate scare (Jul 31 to Oct 27, 2023) and the 2025 tariff sell-off (Feb 19 to Apr 8, 2025).
          The periods are fixed in the code, the same for every account. Each is applied all at once, the way a risk desk
          runs a historical stress test: every stock moves by its own move over that period (adjusted closes, so
          dividends count), and a stock that didn't trade then moves by its beta times the S&amp;P's move, named on the
          card. The card's S&amp;P 500 column is SPY, the fund that tracks the index, on the same adjusted closes, so it
          includes dividends and falls a little less than the index's own price did (25.4%, 10.3% and 18.9%). Options
          trades are re-priced in full at the moved price with today's volatilities and days left. In a real
          fall implied volatility usually jumps, which would help options you own and hurt ones you're short; that isn't
          in these numbers. A period our price history doesn't reach is left out, not guessed.</p>
        <p>A practice close pays that estimate, with no bid/ask cost. Tapping Close on an options trade also shows what a
          real close would get on the listed quotes for the same contracts (each leg you own sold at its bid, each you're
          short bought back at its ask), what the middle of bid and ask would get, and how far each is from the estimate.
          Outside 9:30 am–4 pm ET those are the last session's quotes. Information only: the practice close is unchanged.</p>
        <p>Options trades opened from Dec 11, 2026 on allow for the dividends expected before expiry when they opened,
          as the card does (volatilities read from quotes are converted the card's way, at the open and when marked), and
          shares inside an options trade (a covered call, say) are paid the dividends declared
          while it's open. Trades opened earlier keep pricing without dividends, so nothing jumps.</p>
      </Section>

      <Section id="limits" title="What this leaves out">
        <ul className="space-y-1">
          <Dot>Bid/ask costs and slippage: never charged on practice trades or in grades (the Brain page shows the live forward test's lead after quoted bid/ask costs, Close Call and Price check show the listed bid/ask, and tapping Close on a practice options trade shows what the listed quotes would pay for it).</Dot>
          <Dot>The early-exercise value above an option's floor, and dividends in practice option and Close Call trades
            opened before Dec 11, 2026 (they keep the prices they opened with) and in the option-trade returns the app learns which structure to use from.</Dot>
          <Dot>Early assignment and settlement in shares: practice option trades settle in cash at the close (option cards and Close Call say what a real trade would do).</Dot>
          <Dot>Hindsight and survivorship in practice calls (real-time calls have neither).</Dot>
          <Dot>A plain t-statistic in the gate (the stricter ones are reported beside it).</Dot>
          <Dot>Overnight and pre-market prices: practice share orders fill at the regular open.</Dot>
          <Dot>Real-world odds: every chance shown from option prices is risk-neutral.</Dot>
        </ul>
        <p className="pt-1 text-xs text-slate-400">Practice money only. Past results don't predict future ones. Not investment advice.</p>
      </Section>
      <p className="mt-4 text-center text-xs text-slate-400">
        <Link to="/brain" className="underline text-blue-300">Brain page</Link>
        {' · '}<Link to="/review" className="underline text-blue-300">Reviewing the app?</Link>
        {' · '}<Link to="/terms" className="underline text-blue-300">User Agreement</Link>
      </p>
    </Page>
  );
}
