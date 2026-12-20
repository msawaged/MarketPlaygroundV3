# Built for an expert reviewer

Prof. Daniel Brown reviews MarketPlayground in late December / early January. He worked on exotic contracts at
Credit Suisse. Assume he will price-check anything with an option in it. Every agent: hold the app to that bar.

What a derivatives desk will check first (fix or label honestly; never hide):
- **Close Call is a digital option.** Its odds must come from the market (call-spread price = skew included), not a
  single-vol N(d2). Done 2026-11-13: `yesno.digital_from_spread`, flat-vol only as a labelled fallback.
- **Risk-neutral vs real-world.** Option-implied odds are risk-neutral. Say so where they're shown.
- **Replication.** A call spread approximates a digital: partial payoff between strikes, wider strikes = blurrier
  line. Show strikes and the in-between zone (already on the screen).
  Done 2026-11-21 (Builder): a line on a listed strike trades the strikes either side of it (NVDA $185 on $2.50
  strikes: $182.50/$187.50, not $185/$187.50, which was a digital at $186.25 priced at 44% beside "50% odds").
  The spread is now the same pair the odds are read from, so YES's price is the odds and both breakevens sit at the line.
  Done 2026-11-21 later (Builder): uneven strike grids too. Live SPY Nov 27 listed $699/$700/$705 (nothing $701-704),
  so the nearest pair for a $700 line was $699/$705 (a digital at $702: YES 41% of payout beside 43% odds). Now it
  takes listed strikes the same distance either side ($695/$705), up to 2x the nearest pair's width; otherwise the
  nearest pair, and the spread note names the close it really bets on (the middle of the strikes).
  Done 2026-11-21 afternoon (Builder): thin $1 strikes. SPY's $695 line read 78% / 51% one $1 step apart (bid/ask
  blurs a $1 spread by ~9 pts), fell back to one-vol 48% beside a skew-included 50% at $700. Now a fine reading that
  is inverted or >10 pts off steps out to the narrowest centred pair whose quotes blur it by <= 3 pts ($690/$700).
  Note for reviewers: $700 at 50% with SPY $693.89 is skew, not an error (digital = N(d2) - vega * dsigma/dK).
  Also a put-call parity guard: if the quotes imply a stock price over 0.1 sd from the last price, one-vol is shown.
  Done 2026-11-21 evening (Builder): the smile. The sanity yardstick for a spread's reading is now the digital with
  its skew term, N(d2(sigma_L)) - e^{rT} vega dsigma/dK, from a straight line through our own IVs backed out of the
  OTM mids within 2% of the line (`yesno.skew_odds`; feed IVs aren't used: Alpaca's call/put IVs at one strike were
  ~10 vol pts apart while parity held). SPY's one-week skew lifts $690 ~12 pts over one vol, which the old one-vol
  yardstick called stale. Outside market hours, or when the trade's own spread can't be read, the smile sets the
  odds and prices both strikes at its vols (YES = the odds), so the ladder of lines falls as the line rises.
- **Is the vol rich or cheap?** Done 2026-12-15 (Builder): live option cards have a folded "Implied vs how it's moved"
  panel (`strategy.vol_context`): the card's ATM implied vol beside the stock's own close-to-close realized vol over
  20 and 60 sessions (`market.realized_vol`, adjusted daily closes, sqrt(252)), the 1-sd move to the first expiry at
  each (vol x sqrt(days/365)), implied/realized, and whether the trade is long or short vol (sign of its vega), with
  the variance risk premium and event caveats. Display only.
- **Costs and fills.** Practice prices use mid / model vol. Say "before bid/ask costs"; real orders use the
  natural/mid limit (`real_money_order`).
  Done 2026-11-18 (Builder): Close Call shows the listed bid/ask of the same YES/NO spreads beside the practice price
  (`yesno.listed_costs`), the odds needed to break even at the ask, the round-trip cost, and an amber note when the
  quotes are too wide to trade (ask at/above the payout, no bid, or gap over 20% of the payout).
  Done 2026-11-18 (Builder): option idea cards' Price check shows the card's own leg price beside the listed mid and
  bid/ask (`pricecheck.card_vs_listed`), says why they differ (one ATM vol for every strike = no skew; the stock moved
  since the card was priced; strike not listed), and totals the whole trade: card / listed mids / natural.
  Done 2026-11-18 (Builder): live idea cards price each strike at its own listed implied vol
  (`strategy.price_at_strike_vols`, OTM side per strike: puts below spot, calls at/above; all legs or none, within
  1% strike / 3 days expiry / half-to-twice the ATM vol), and premiums, max loss/gain, breakevens and Greeks follow.
  Checked first: grading never read card premiums (`grader` re-marks every pick at the stock's realized vol), so this
  is display pricing only. Cards without a full set of listed strikes keep one ATM vol, labelled "one number for
  every strike". Done 2026-11-18 (polish): a practice trade opened from a card reads each strike's vol the
  card's way (`practice_options._strike_vols`, same OTM-side / 1% / 3-day / half-to-twice rule), stores it on the
  leg (marks keep it) and opens at the card's debit; it used the AVERAGE of the legs' IVs (AAPL $350/$370 with a
  26%/23% smile: card $809, opened at $703).
  Done 2026-12-08 (Builder): marks have vega now. Open practice options trades were marked at their opening vols
  forever (sticky strike, frozen), so a change in implied vol never showed in the gain. `practice_options.mark_legs`
  re-marks a per-strike trade at each strike's listed IV today (same OTM-side / 1% / 3-day read, all legs or none,
  each within half to twice its opening vol, else the opening vols); closing pays that same mark. One-vol trades and
  Close Call spreads keep their vols (re-marking would book the skew, or noise between adjacent strikes, as P&L).
  Risk card and odds follow the marks; the S&P comparison keeps the opening vols. Portfolio says which, per trade.
- **American exercise, dividends, early assignment, pin risk** on short legs of spreads near expiry: mention in the
  options explainer; never claim European payoffs where they aren't.
  Done 2026-11-14 (Builder): every option card has an "Early exercise, assignment and pin risk" panel from
  `library.exercise_notes` (per short leg: who can assign, when, what covers it; pin risk; auto-exercise; prices
  assume no dividends).
  Done 2026-12-04 (Builder): the "no dividends" line is now each stock's own: live cards (shown, not backfill) read
  regular cash dividends from Alpaca corporate actions (`market.cash_dividends`, 12h cache), list the ex-dates
  declared or projected at the usual gap before expiry (`strategy.dividend_schedule`), and size what leaving them
  out does: about -(option legs' delta in shares) x dividends before expiry (`strategy.dividend_note`). Prices,
  Greeks and grading still leave dividends out; the Greeks line now names the 4.0% risk-free rate, and Price check's
  parity uses the same rate (it had used 3.8%).
  Done 2026-12-05 (Builder): American lower bound for puts. Cards and practice marks priced puts as European, so a
  deep in-the-money put read below its exercise value ($60 stock, $100 put, 1y, 40% vol: $37.84 vs $40), an
  arbitrage. `strategy.option_value` = max(Black-Scholes, K - S) for puts (calls need none with no dividends); Greeks,
  `unit_delta` and the chart's today-curve follow (a floored put = -100 shares). A bound, not a full American price:
  the early-exercise premium above the floor is left out and the card's exercise note says so. Close Call (settles at
  the close) and research grading (`structure_return`) keep plain Black-Scholes.
  Done 2026-12-14 (Builder): the left-out premium is sized, not called "small". `strategy.early_exercise_premium` =
  American minus European on one CRR tree (400 steps, same vol / 4% / escrowed dividends; Hull's S=K=50, r=10%, 40%,
  5-month put checks at 4.28). Each live card's early-exercise panel says what it adds a share per leg and for the
  trade (`with_early_exercise`). Legs priced at their own listed IV (per-strike cards, OTM side) already hold it (the
  feed's IVs are European fits to American prices) and are named as such. Reporting only: prices unchanged.
- **Portfolio risk with options.** Done 2026-12-05 (Builder): the risk card counts option trades at their delta
  exposure (delta shares x stock price x the stock's beta) in beta and volatility, and for the 10% market fall reprices
  each trade at spot x (1 + beta x -10%) with the Portfolio's own marks instead of a straight-line delta, so a long
  spread never shows losing more than it's worth; the footnote shows the straight-line figure beside it.
  Done 2026-12-05 later (Builder): "You vs the S&P 500" no longer compares an options trade with the same cash in
  SPY (that counts leverage as skill). Each options trade's S&P leg is its delta at the open x the opening stock
  price x the stock's beta: a static hedge set at the start, labelled as a first-order match.
  Done 2026-12-14 (Builder): each open practice options trade in the Portfolio shows its Greeks today
  (`practice_options._greeks`, same model/vols/dividends as its mark; vega flagged where marks keep opening vols) and
  a line adds up the book (delta as $ of stock, theta and vega in $).
  Done 2026-12-15 (Builder): P&L explain. Each open trade's gain since the open is split by re-pricing in steps on the
  same model (time at the opening price and vols, then the stock's move, then vols to today's marks, plus dividends on
  its shares; `practice_options.pnl_explain`), adding up to the shown gain to the cent; the order is stated.
  Done 2026-12-15 later (Builder): scenario grid. Greeks are local, so each open practice options trade also has a
  folded "What if <ticker> moves?" panel (`practice_options.scenarios`): the whole trade re-priced with the same
  `unit_value` as its mark at +/- about 0.5, 1 and 2 sd moves to expiry (rounded to plain percents), "if today"
  (sticky strike) and at the first expiry (intrinsic, plus dividends its shares would still be paid), plus a +/- 5
  vol-point shift. The 0% "if today" cell is the gain shown.
  Done 2026-12-15 evening (Builder): bad days. The Portfolio's risk card gives today's holdings a one-day 95% VaR and
  97.5% expected shortfall (FRTB's level) by historical simulation over the past 252 sessions (`risk.bad_days`,
  `risk._replay_usd`): shares at their own daily return, options fully re-priced at each day's stock move (same
  marks and vols, not delta-normal), k-th worst with k = ceil(5% n), ES the mean of the worst ceil(2.5% n). Labelled:
  past year only, vols held. Display only.
  Done 2026-12-16 (Builder): stress tests. Because a calm year understates the tail, the risk card also replays
  today's holdings through three S&P 500 peak-to-trough falls fixed in code (`risk.STRESS_PERIODS`: 2022 bear
  Jan 3-Oct 12, 2023 rate scare Jul 31-Oct 27, 2025 tariffs Feb 19-Apr 8), all at once: each stock at its own
  adjusted move over the period, beta x SPY's move if it didn't trade then (named), options fully re-priced at the
  moved price (same vols and days: no vol spike, said so). Skipped if our data doesn't reach it or SPY didn't fall 5%
  in it. Display only. Also: Close Call's one-vol N(d2) (`yesno.prob_above`) now uses RISK_FREE (it had a stray 3.8%).
- **Probability of profit.** Done 2026-12-05 (Builder): option cards show the risk-neutral chances of ending with a
  gain, at max gain and at max loss (`strategy.expiry_odds`), read from the card's own vols: one-vol cards are lognormal
  at that vol; per-strike cards use a straight line through the legs' vols (flat outside) with the digital's skew term,
  N(d2(sigma_x)) - e^{rT} vega dsigma/dK, so e^{-rT} x the chance integrated between two strikes reproduces the card's
  own call-spread price (tested). Labelled risk-neutral, not a forecast, no dividends, held to expiry; display only.
  Done 2026-12-05 later (Builder): open practice options trades show the same chances from today to expiry in the
  Portfolio (`strategy.position_odds`), with a gain measured against what the trade cost to open and the marks' own vols.
- **The rate.** Every option price uses a flat 4% (`strategy.RISK_FREE`). Done 2026-12-14 (Builder): /methods shows
  the rate SPY's and QQQ's own quotes imply (put-call parity across strikes = the box-spread rate, `ratecheck.py`, once
  a trading day while open) beside it, and what the gap does to a 1-month ATM call and Close Call's odds. Reporting only.
  Done 2026-12-15 (Builder): the plain yardstick too. The options reading needs an early-exercise correction too big
  to trust to a point, so /methods also shows the Treasury's own 1- and 3-month CMT bill yields (`billrate.py`, the
  Treasury's free daily yield-curve CSV, fetched every 6 h by the hourly job), the 3-month as a continuous rate
  (ln(1 + y t) / t), the gap to 4% and its effect on a 30-day ATM call and Close Call's odds, and that box-spread rates
  run a few tenths above bills. Reporting only.
- **Statistics.** Out-of-sample only, embargoed, risk-matched; overlapping 90-day windows inflate t-stats (see the
  Newey-West proposal in feature_ideas.md). Never round a coin-flip into an "edge".
  Done 2026-12-05 (Builder): edge decay is monitored, not assumed away. Every dated research result carries `decay`
  (OLS slope of per-date mean lift on time, overlap-honest Bartlett errors over the 90-day window, half-life only at
  |t| >= 2) and `cusum` (Page's lower CUSUM at k = half the result's own edge; h from a moving-block bootstrap of its
  own per-date lifts so a steady edge alarms about once in 7 years; the false-alarm share for a test of that length is
  shown). Brain page: a "Not fading over time" glance row and an "Is the lead fading?" paragraph. Reporting only.
- **Greeks and payoff diagrams** on option ideas must match the numbers on the card (max loss, max gain, breakeven).
  Done 2026-11-14 (Builder): every option card has a "Greeks today" panel (`strategy.position_greeks`: delta in
  shares, gamma, theta $/day, vega $/vol pt, Black-Scholes at the card's own vol and expiry, scaled to the contract
  count); tested against finite differences of the same `bs_price` the card's premiums use.
- Plain words for users, but nothing a professional would call wrong.
- **One place to check the method.** Done 2026-12-08 (Builder): /methods ("How the numbers work", linked from the
  Brain page and the User Agreement) states every modelling choice and simplification above in plain words, with its
  thresholds served live from the code's own constants (`methods.facts()`). Keep its prose in step when a method changes.
- **Replicable.** Done 2026-12-18 (Builder): the live forward test can be rebuilt from a public CSV (`record.py`,
  `GET /v4/record.csv`), one row per call and checkpoint, with the totals it should give shown beside the link on the
  Brain page. People's own calls and the feed's prices are left out.
- **Trading costs.** Done 2026-12-19 (Builder): the live forward test's lead is also shown after a round trip at the
  quoted spread (`costs.py`): national best bid and offer read at fixed midday moments (first session on or after the
  5th at 11:00 and the 20th at 14:00 New York), median of a stock's last three, (ask - bid) / mid. The #1 pays its own,
  the average idea pays the ideas' average; calls with an unmeasured stock are left out (shown from 90% cover). Not in it:
  impact, commissions, borrow fees, wider quotes at the open or overnight. Reporting only.
- **Is the lead just beta?** Done 2026-12-19 (Builder): the live forward test's lead is also shown with each idea against
  the S&P at its own one-year beta as of the call (`betamatch.py`, the research scorecard's risk-matched definition).
  Not in it: the risk-free return on (1 - beta), and size, value and momentum tilts. Reporting only.
