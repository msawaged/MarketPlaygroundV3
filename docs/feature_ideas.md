# Feature ideas backlog

Proposals for Murad and the other Claude sessions: one well-sourced idea per entry for the app (users) or the brain
(ranking, grading, honesty). Written by the daily CTO scout routine; nothing here is built until someone picks it up.
Status: **proposed** → accepted / rejected / built (with the commit). Ideas that would loosen research gates, use
look-ahead, change real-money behaviour or claim more than the data shows are never proposed.

---

## 2026-11-11 — "How sure are you?": user-stated probability and a personal calibration score
- **Area:** app (learning loop), with a small brain benefit.
- **Status:** built 2026-11-14, commit 0801caf (Builder): one-tap 55/65/75/90% under the picks in chat and on
  My beliefs (settable until the day after the call, then locked), scored at the checkpoint matching the call's
  horizon; "How well-calibrated are you?" card on My beliefs (Brier, said-vs-right table, 10-call minimum, "leaning"
  until the gap is beyond 2 standard errors). Not built yet: brain's own label on the same scale, `user_prob` in
  pick features for research. 2026-11-15 (Builder): instead of the brain's High/Medium/Low (Claude's `conviction` is
  "medium" on ~97% of calls, so scoring it says nothing), the card compares the user with the outside view: Brier if
  they had said the base rate (baserate.py) on each call, paired 2-SE verdict, 10+ calls with a base rate.
- **Problem:** the only confidence the app records for a call is `beliefs.conviction`, which Claude infers from the
  wording, and it carries almost no information: since Oct 1, 33 of 34 real user calls and 5,801 of 6,039 seeded
  calls are "medium" (prod query, 2026-11-11). So the app grades *whether* a call beat the S&P 500 but never teaches
  the skill that matters most for practising calls: knowing how sure you should be. Overconfidence is the best-known
  investor error (Barber & Odean: overconfident investors trade more and earn less).
- **Evidence / sources:**
  - Mellers et al. (2014), "Psychological Strategies for Winning a Geopolitical Forecasting Tournament",
    Psychological Science 25(5): forecasters who gave probabilities and got scored feedback (Brier) improved, and a
    short probability-training module improved accuracy measurably:
    https://www.psychologicalscience.org/journals/psychological-science/0956797614524255/ ;
    open copy: https://escholarship.org/uc/item/4rg4n9vr
  - Barber & Odean (2001), "Boys Will Be Boys: Gender, Overconfidence, and Common Stock Investment", QJE 116(1)
    (overconfidence → excess trading → lower net returns).
  - Brier (1950) score: mean of (stated probability − outcome)², 0 = perfect, 0.25 = always saying 50%.
- **Build sketch (size M):**
  - Chat: after the belief is entered, an optional one-tap row "How sure are you it beats the S&P in N days?"
    with 55 / 65 / 75 / 90% (no free text, no default; skipping is fine).
  - `backend/v4/db.py`: migration `ALTER TABLE beliefs ADD COLUMN user_prob REAL` (keep the `ALTER TABLE t ADD COLUMN`
    shape the migration test expects). `router.py`: accept `user_prob` on the belief request (0.5-0.99, else null);
    `engine.py` stores it. Keep Claude's `conviction` untouched (it drives the strategy structure).
  - `grader.py` / a small `calibration.py`: for each graded user call with `user_prob`, outcome = 1 if the #1 pick
    beat the S&P (in the call's direction) at 90 days. Per user: Brier score, count, and a 4-bucket reliability table
    (said 55/65/75/90% → actually right X%), only shown with 10+ graded calls; below that, "N more graded calls
    until your calibration score".
  - `MyCallsPage.jsx`: a "How well-calibrated are you?" card (said vs actual per bucket, plain words: "When you said
    75%, you were right 58% of the time — a bit overconfident"). Same scoring for the brain's own High/Medium/Low
    label later, so users can compare themselves with the brain on equal terms.
  - Brain: store `user_prob` in the pick's `features` (`num`) so research can later test whether user certainty
    predicts anything — through the normal walk-forward gates only, never straight into rankings.
- **How we'd know it worked:** share of new user calls with a probability (target 40%+ after a month); the
  calibration card is opened; among users with 10+ graded calls, Brier score falls between their first and second
  10 calls (the Mellers effect). No change to ranking metrics expected or claimed.
- **Risks:** small samples look precise — hence the 10-call minimum and showing counts next to every percentage;
  the 90-day grading delay means the card stays empty for months for new users (show the countdown, and optionally
  a 30-day provisional read clearly labelled provisional); must never read as advice ("you should be 75% sure") —
  it only mirrors the user's own track record. No real-money or gate impact.

---

## 2026-11-12 — Luck bar for research: count every rule we test and show the multiple-testing threshold
- **Area:** brain (research honesty); a small app/brain-page benefit.
- **Status:** built 2026-11-12 (Murad: "build it"); see docs/brain_upgrades.md
- **Problem:** every `research:ranker` run scores 37 methods on the same 2,703 test beliefs (run 2026-11-12 10:03 UTC:
  37 entries in `results`), and the daily routine adds one more rule a day (9 so far). The idea log then reads each
  rule's t-stat against the usual 2.0 bar. With 37 tries, the biggest |t| from pure noise is expected to be around
  2.5-3, so "t 2.9" (frog in the pan, today) or "t 3.0" (intermediate momentum, today) can be luck; a Bonferroni 5%
  two-sided bar for 37 tests is |t| ≈ 3.20. Today 10 of 37 clear it: the app's #1 (4.54), the Amihud rule (3.98), plain
  gbm (3.68) and the seven "+ app (25%)" mixes; on the risk-matched t only the Amihud rule among fixed rules does. Nothing records how many rules were ever tried, including ones later dropped, so the
  number behind every claim on the brain page understates how much searching was done.
- **Evidence / sources:**
  - Harvey, Liu & Zhu (2016), "...and the Cross-Section of Expected Returns", Review of Financial Studies 29(1), 5-68:
    with hundreds of factors tried, a new factor needs t > ~3.0, not 2.0:
    https://ideas.repec.org/a/oup/rfinst/v29y2016i1p5-68..html ; NBER: https://nber.org/papers/w20592
  - Bailey & López de Prado (2014), "The Deflated Sharpe Ratio: Correcting for Selection Bias, Backtest Overfitting
    and Non-Normality", Journal of Portfolio Management: https://papers.ssrn.com/abstract=2460551 — the best of N
    backtests must be judged against the expected best of N noise strategies.
- **Build sketch (size S):**
  - `backend/v4/research.py` `run()`: after `results`, add `tests_run` (number of methods scored), `luck_bar`
    (Bonferroni two-sided 5% critical t for that count, via `statistics.NormalDist`), and per method `p` and
    `holm_ok` (Holm step-down at 5% on `lift_t`, and separately on `lift_adj_t`). Store a cumulative
    `research:tries` kv entry: the set of every method name ever scored (so dropped rules still count), and report
    its size as `tries_ever` and a second bar for that count. Pure reporting: `_passes`, `fit_production` and the
    ranker v2 gate stay exactly as they are (any tightening would be Murad's decision, written up in
    docs/brain_upgrades.md).
  - `docs/research_ideas.md`: each result line adds "clears the luck bar (|t| ≥ X for N tests): yes/no"; the daily
    routine reads it from the kv instead of eyeballing t ≥ 2.
  - `/v4/brain` (engine/router brain payload) and the brain page: one plain line under the ranker card, e.g.
    "We tested 37 ways to pick the #1; 10 cleared the bar for luck (t ≥ 3.2)." Numbers from the same kv, never typed.
  - Test: synthetic run with 37 pure-noise rules → Holm flags ≈ none; one planted rule at t 6 → flagged.
- **How we'd know it worked:** every research entry states whether it clears the bar; over the next month the count of
  "promising" rules quoted in docs falls to those that clear it, and their next-run results hold up more often than
  rules that didn't (track: share of rules with t ≥ 3.2 that keep t ≥ 2 on the next 30 days of new graded calls).
- **Risks:** Bonferroni/Holm assume roughly independent tests; ours are correlated (many momentum variants), so the
  bar is conservative — say so in the text and keep the raw t visible. A second, separate honesty gap worth its own
  entry later: 90-day outcomes of beliefs made on nearby dates overlap, so the plain t-stats are likely too large
  (date-clustered or Newey-West errors would fix it). Must not be read as loosening anything; it only adds a
  stricter lens.


---

## 2026-11-13 — Honest t-stats: count overlapping 90-day windows once (date-clustered / Newey-West errors)
- **Area:** brain (research honesty); feeds the luck bar and the brain page.
- **Status:** built 2026-11-14, commit "Honest t-stats: research reports..." (Builder): `research._se_overlap` (residuals summed per call date, date
  pairs weighted by window overlap 1 - gap/90 calendar days: Bartlett/Driscoll-Kraay style, nests date clustering);
  every result gets `lift_t_nw`, `lift_adj_t_nw`, `dates`, `n_eff`; `luck` adds `clear_nw` / `clear_adj_nw` /
  `app_clears_nw` and the app's t's; brain page luck card says it in plain words. Reporting only (gate untouched).
- **Problem:** every t-stat in `research:ranker` (`_metrics.tstat`) treats each test belief as an independent draw:
  se = std / sqrt(n) with n = 2,703. But those 2,703 beliefs sit on only 429 distinct dates (2024-12-03 to
  2026-07-24, prod query 2026-11-13), about 6 per date, and each is graded on a 90-day window, so calls made the same
  week share most of their market path. Beliefs on the same date are not independent (same market, often the same
  tickers: e.g. NVDA was an idea in 666 beliefs in 14 days, polish log 2026-11-12), and consecutive dates overlap by
  ~60 of 63 sessions. So the effective sample is far smaller than 2,703 and every t is too big, including the app's
  own 4.54, the Amihud rule's 4.04 and the luck bar's `clear` list. The luck bar (built 2026-11-12) fixed "how many
  tries"; this fixes "how many independent observations", the other half flagged in that entry and in
  docs/brain_upgrades.md ("overlapping 90-day windows likely also inflate the plain t-stats, not addressed").
- **Evidence / sources:**
  - Petersen (2009), "Estimating Standard Errors in Finance Panel Data Sets: Comparing Approaches", Review of
    Financial Studies 22(1), 435-480: with a time effect (observations on the same date correlated), OLS standard
    errors are biased down, often badly; clustering by time fixes it:
    https://econpapers.repec.org/RePEc:oup:rfinst:v:22:y:2009:i:1:p:435-480 ; author's page with code and test data:
    https://www.kellogg.northwestern.edu/faculty/petersen/htm/papers/standarderror.html
  - Newey & West (1987), Econometrica 55(3): autocorrelation-consistent standard errors, the standard fix for
    overlapping-horizon returns (lag = horizon - 1). Practitioner summary of why overlapping long-horizon tests
    overstate significance: https://quantpedia.com/problems-with-a-long-horizon-predictability/
- **Build sketch (size S):**
  - `backend/v4/research.py`: `_metrics` takes each pick's belief date (already in `b["date"]`; pass it through
    `_pick`/`_choose` as a 5th tuple element). Add `lift_t_nw` / `lift_adj_t_nw`: average the lift per date
    (one number per day), then a Newey-West t on that daily series with lag = 63 sessions (~the 90-day window),
    Bartlett weights; plain numpy, no new dependency. Also report `dates` (distinct test dates) and
    `n_eff` ≈ n · (se_plain / se_nw)². Keep the old `lift_t` / `lift_adj_t` exactly as they are.
  - `research.luck`: add `clear_nw` / `clear_adj_nw` (same Holm step-down, on the NW t's) next to the existing lists.
    Reporting only: `_passes`, `fit_production` and ranker v2's activation rules don't read any of it (tightening
    the gate with it would be Murad's separate, deliberate decision, written up in docs/brain_upgrades.md).
  - `/v4/brain` `skill.luck` + BrainPage scorecard line: "The 2,703 test calls were made on 429 days with overlapping
    90-day windows; counted honestly that's worth about N independent calls." Numbers from the kv, never typed.
  - `docs/research_ideas.md`: the daily routine quotes the NW t beside the plain t.
  - Test: synthetic run where every belief on a date shares one big random market shock → plain t large, NW t near
    noise level, and `n_eff` well below n; a planted real per-pick edge still shows up under NW.
- **How we'd know it worked:** every research run shows both t's and `n_eff`; rules whose NW t clears the bar keep
  their edge on the next 30-60 days of newly graded calls more often than rules that clear only on the plain t
  (track it in the log). The brain page and marketing "receipts" stop quoting t-stats that overstate certainty.
- **Risks:** NW with a 63-session lag on ~430 dates is itself noisy and can be unstable for short series — show it
  with the date count, and fall back to date-clustered (Petersen) errors if the two disagree wildly. It will make
  most current "wins" look weaker, likely including the app's #1; that's the point, but the campaign copy that
  quotes t's must be updated the same day. Must not be read as loosening anything; it only adds a stricter lens.

---

## 2026-11-14 — "I'm wrong if...": a one-line pre-mortem on each call, shown back at every checkpoint
- **Area:** app (learning loop); a small, later brain benefit.
- **Status:** built 2026-11-14, commit ccb4e74 (Builder): optional line + price line on one shown pick, set in chat
  under the picks or later on My beliefs; My beliefs shows it with "crossed on <date>" from daily closes after the
  call. "Did that happen?" built 2026-11-15 (Builder, commit "Did that happen?..."): yes / partly / not yet on the
  written line from a week after the call, changeable, cleared when the line changes, set beside how the call is doing.
  Not built yet: push alerts on a crossing, research use.
- **Problem:** the app records *what* a user believes but not *why* or *what would prove it wrong*. Since Oct 1 the 34
  real user calls (7 users) average 43 characters (prod query 2026-11-14, `beliefs.source = 'user'`), e.g. a ticker
  and a direction. When the call is graded at 7/30/90/180/365 days (`grader.CHECKPOINTS`), the user sees a number but
  has no record of their own reasoning to compare it with, so the lesson defaults to "I was right/lucky" or "the
  market was wrong": hindsight bias (people misremember what they expected once they know the outcome) and the
  disposition effect (holding losers, selling winners: Odean 1998) both feed on having no written exit condition.
  That's the core skill a practice app should teach, and nothing in the app, docs/feature_ideas.md or the polish /
  brain logs covers it (the 2026-11-11 calibration idea asks *how sure*, this asks *what would change your mind*).
- **Evidence / sources:**
  - Mitchell, Russo & Pennington (1989), "Back to the future: temporal perspective in the explanation of events",
    Journal of Behavioral Decision Making 2(1): imagining the outcome has already happened ("prospective hindsight")
    raised the ability to name correct reasons for it by about 30%. Summary with references:
    https://corporate.jasoncollins.blog/premortem
  - Klein (2007), "Performing a Project Premortem", Harvard Business Review: https://hbr.org/2007/09/performing-a-project-premortem
  - Veinott, Klein & Wiggins (2010), "Evaluating the effectiveness of the PreMortem technique on plan confidence",
    ISCRAM: the pre-mortem lowered overconfidence more than a pro/con review: https://researchr.org/publication/VeinottKW10
  - Odean (1998), "Are Investors Reluctant to Realize Their Losses?", Journal of Finance 53(5):
    https://econpapers.repec.org/RePEc:bla:jfinan:v:53:y:1998:i:5:p:1775-1798
- **Build sketch (size S-M):**
  - Chat, after the picks are shown: optional "I'm wrong if..." field (one line, 140 chars, skippable, no default),
    with 3 tap-to-fill starters that only use things the app can check later: "...it falls below $X", "...it trails
    the S&P by more than N% in 30 days", or free text. Plain-words hint: "Imagine it's 90 days from now and this
    call lost. Why?"
  - `backend/v4/db.py`: `ALTER TABLE beliefs ADD COLUMN wrong_if TEXT` and `wrong_if_px REAL` (optional price line;
    keep the `ALTER TABLE t ADD COLUMN` shape the migration test expects). `router.py` / `engine.py` accept and store
    them for user calls only (seeded calls never get one).
  - `grader.py`: at each checkpoint, if `wrong_if_px` is set, record whether the #1 pick's close crossed it (a
    yes/no from data we already fetch; no new feed). `MyCallsPage.jsx`: each graded call shows "You said you'd be
    wrong if: ..." next to the result, the tripwire status ("crossed on Nov 3" / "never crossed"), and one question:
    "Did that happen?" (yes / no / partly). An alert (existing push alerts, `AlertsCard`) when a price tripwire is
    crossed, worded as information, never "sell".
  - Later, research only: whether users who wrote a tripwire, or the tripwire crossing itself, says anything about
    the 90-day outcome goes through the normal walk-forward tests; it never feeds the ranking directly.
- **How we'd know it worked:** share of new user calls with a "wrong if" (target 30%+ after a month); share of graded
  calls where the user answers "Did that happen?"; among users with both, fewer repeat calls on the same ticker
  after a crossed tripwire without a new reason (a simple disposition-effect proxy), and better calibration on the
  2026-11-11 Brier card if that's built. No ranking metric change is expected or claimed.
- **Risks:** extra friction at call time (keep it optional, one line, after the picks); a price tripwire can read
  like a stop-loss instruction, so the copy must say it's the user's own test of their idea, not advice, and nothing
  trades; free text is user content (length-cap, store as text, render escaped, never send to Claude without the
  existing moderation path). No real-money, gate or look-ahead impact.

---

## 2026-11-14 (extra run) — Feature coverage in every research run: mark a result "provisional" until its data is filled in
- **Area:** brain (research honesty, data quality).
- **Status:** built 2026-11-14 late night, commit "Feature coverage..." (Builder): `research.coverage` / `provisional` / `rule_inputs`
  (a rule's inputs are traced from its own code), kv `research:ranker` keys `coverage`, `provisional`, `low_coverage`;
  brain page luck card "Still filling in". Not built: per-feature `remaining` from `research.enrich` (its batch query
  only sees a few hundred rows, so it can't give a true total; the run's coverage replaces it).
- **Problem:** when a new feature is added, older graded picks read it as 0 until `research.enrich` backfills them
  (`research.load` falls back to `NEUTRAL` or 0.0 for a key the pick never stored), so a rule scored on half-filled
  data is scored partly on placeholders. Today 5,279 graded picks still lack `seas` (prod query 2026-11-14), yet the
  06:47 UTC run reports the seasonality rule at t 2.73 with nothing in `research:ranker` saying the input is
  incomplete; `dbeta` (added today) starts at 0% filled. The only coverage number stored is `beta_coverage`. Every
  routine checks completeness with ad-hoc SQL over `picks.features` (a `LIKE` scan joined to `outcomes`), the kind
  of query that once caused an outage. The learned ridge / gbm / net also train on those placeholder zeros.
- **Evidence / sources:**
  - Breck, Polyzotis, Roy, Whang & Zinkevich (2019), "Data Validation for Machine Learning", MLSys: Google's TFX
    validates every training batch against an expected schema (presence, missing-value share, distribution drift)
    before a model sees it, because silent data gaps were a leading cause of bad models:
    https://research.google/pubs/data-validation-for-machine-learning/ ; summary:
    https://blog.acolyer.org/2019/06/05/data-validation-for-machine-learning/
  - Schelter et al. (2018), "Automating Large-Scale Data Quality Verification" (Amazon Deequ): completeness metrics
    as unit tests on data: https://cdn.amazon.science/9f/b6/15099d504c54bec20ec6a6c2eb3d/deequ-data-quality-validation-for-machine-learning-pipelines.pdf
- **Build sketch (size S):**
  - `backend/v4/research.py` `load()`: while building each candidate row (it already reads `num`), count per key in
    FEATS whether the pick stored it (and whether it's exactly 0.0). `run()` adds `coverage`: {feature: share of
    test-period candidates that stored it} plus `zero_share`, computed in the same pass (no extra query, a few
    hundred bytes in the kv). Each fixed rule gets the features it reads (a small dict next to `fixed`) and a
    `provisional: true` flag when any of them is under 99% covered.
  - `research.enrich` returns `remaining` per feature (already counts `missing`), stored in kv `research:enrich` by
    the hourly job, so routines read completeness from the kv instead of scanning `picks`.
  - `docs/research_ideas.md`: results quote coverage; the brain page lists provisional rules as "still filling in".
  - Reporting only: `_passes`, `fit_production`, `RISK_COVERAGE` and ranker v2's activation rules stay as they are.
    (Whether learned models should drop features under some coverage is a separate, deliberate decision for Murad,
    written up in docs/brain_upgrades.md.)
  - Test: synthetic data where half the picks lack a key → coverage 0.5, rule flagged provisional; full data → 1.0, not.
- **How we'd know it worked:** no idea-log result is recorded as final while its feature is under 99% covered; no
  routine needs the `LIKE` scan any more; a sudden drop in a feature's coverage or a jump in its zero share (e.g.
  a data-feed outage) shows up in the next run instead of quietly shifting results.
- **Risks:** tiny (reporting only); the "exactly 0" share is a heuristic, since some features can truly be 0; keep
  the payload small for the 512Mi jobs (counts only, no per-pick lists).

---

## 2026-11-14 (evening run) — "The outside view": show how often calls like this one have beaten the S&P before the user sets "How sure"
- **Area:** app (learning loop, honest expectations); no brain or ranking change.
- **Status:** built 2026-11-14, commit "The outside view: base rate..." (Builder): call-level (same `belief_right` the
  calibration card scores), direction x checkpoint, kv `baserate:v1`, cells under 100 calls hidden; theme cut not built.
- **Problem:** when a user makes a call, everything on screen is about *this* idea (Claude's picks, payoff chart,
  "How sure are you?", "I'm wrong if..."). Nothing tells them how often calls of the same kind have worked, which is
  the single most useful number for a beginner and the one people ignore by default (base-rate neglect). The app
  already knows it from its own grading: across 23,279 picks graded at 90 days (prod query 2026-11-14,
  `outcomes.checkpoint_days = 90` joined to `picks.direction`), bullish ideas beat the S&P only **46.8%** of the time
  (n 14,736, avg +0.58%), bearish ideas **59.0%** (n 7,923, avg +1.65%, a falling-market period), volatile 73.9%
  (n 620). Overall 7-365-day graded checks are right 51.7% of the time (`/v4/brain` counts: 58,966 of 113,960). A
  user tapping "90% sure" on a bullish 90-day call is betting against a ~47% base rate without knowing it; the new
  calibration card (built today) will tell them weeks later that they were overconfident, but never *what they
  should have started from*.
- **Evidence / sources:**
  - Kahneman & Lovallo (1993), "Timid Choices and Bold Forecasts: A Cognitive Perspective on Risk Taking",
    Management Science 39(1), 17-31: forecasts built from the case at hand ("inside view") are systematically
    overoptimistic; anchoring on the record of similar cases ("outside view") corrects it:
    https://econpapers.repec.org/RePEc:inm:ormnsc:v:39:y:1993:i:1:p:17-31 ; practitioner how-to (McKinsey, Lovallo &
    Sibony): https://www.mckinsey.com/business-functions/strategy-and-corporate-finance/our-insights/how-to-take-the-outside-view
  - Mellers et al. (2014), "Psychological Strategies for Winning a Geopolitical Forecasting Tournament", Psychological
    Science 25(5): a ~1-hour training whose core lesson was "start from base rates / reference classes" improved
    forecast accuracy (Brier) by about 10% over a year: https://escholarship.org/uc/item/4rg4n9vr
- **Build sketch (size S-M):**
  - `backend/v4/engine.py` (or a small `backend/v4/baserate.py`): `base_rate(direction, checkpoint)` = share of graded
    picks in that direction that beat the S&P at the call's checkpoint (`calibration.checkpoint_for(horizon_days)`),
    plus n and the date range, using the same `dir_excess > 0` definition the grader and calibration use. Computed by
    the existing hourly/grading job into one small kv row (`baserate:v1`, ~15 numbers: 3 directions x 5 checkpoints),
    never per request (a GROUP BY over `outcomes` is the kind of scan to keep off the request path). Optional second
    cut by the belief's top theme only when that cell has n ≥ 300; otherwise direction-only.
  - `router.py`: include `base_rate` {beat, n, since, checkpoint} with the picks response and in `my_beliefs` per call.
  - Frontend `chat/HowSure.jsx`: one plain line above the 55/65/75/90 buttons: "Calls like this (bullish, ~90 days)
    have beaten the S&P 47% of the time (14,736 graded, since <first date>)." With a `Term` for "base rate". On My
    beliefs, show it beside the user's own "sure" number and the result. No default selection, no nudge.
  - Copy rules: it's the app's own practice record, past not future; say when n is small; never "you should".
  - Test: synthetic graded picks → correct share per direction/checkpoint; cells under a minimum n return nothing.
- **How we'd know it worked:** among users who set "How sure", the average stated probability moves toward the base
  rate (less 90% on ~47% call types) and the Brier score on the calibration card improves versus users who made
  calls before the line shipped; share of 90% taps falls. No ranking metric is claimed.
- **Risks:** the base rate reflects one ~2-year market (bearish ideas did well because the period had drawdowns),
  so it must be labelled with its date range and can shift; it could discourage users ("why bother?"), so frame it
  as the bar to beat; mixing practice (seeded/shifted) calls and real user calls must be stated or split (use the
  same graded population the brain page already reports). No gate, look-ahead, real-money or research change.

## 2026-11-15 — "How wide it can go": show the spread of outcomes for calls like this, not just the hit rate

- **Status:** built 2026-11-15 night, commit "How wide it can go..." (Builder): call-level, not pick-level, so it is the
  same calls the base rate counts (each call's theme vs the S&P in the direction called; its sign is belief_right, 0
  mismatches on the live DB). Live 90-day bullish: worst 1 in 10 -12 pts, middle -2, best 1 in 10 +12. My beliefs
  marker built 2026-11-16, commit "My beliefs: where your graded call landed..." (Builder): each call's newest graded
  check (`engine._graded_checks`, same number as `baserate._spreads`) marked "You" on the spread bar for that check.
- **Area:** app (learning / honest framing); reuses the brain's own graded record. Extends "The outside view"
  (2026-11-14 evening, built in `backend/v4/baserate.py`).
- **Problem:** the outside-view line tells a user how *often* calls like theirs beat the S&P, but not how *far* they
  land either way, and the spread is the bigger lesson. Live DB (2026-11-15, all picks graded at 90 days, excess return
  vs the S&P in the call's direction): bullish ideas n 14,736, average **+0.6 pts** but median **-1.0 pts**, 1 in 10
  finished **18.6+ pts behind** the S&P and 1 in 10 **20.3+ pts ahead**; bearish n 7,923, median +3.0, 10th/90th
  percentile **-18.2 / +21.6 pts**; volatile n 620, -4.2 / +36.6. A beginner who sees "beats the S&P 47% of the time"
  reads a near coin-flip with small stakes; the real picture is a coin-flip whose sides are about ±20 points. Nothing
  on the call screen says that (the options card shows a worst case in dollars for options only).
- **Evidence / sources:**
  - Goldstein, Johnson & Sharpe (2008), "Choosing Outcomes versus Choosing Products: Consumer-Focused Retirement
    Investment Advice", Journal of Consumer Research 35(3), 440-456 (the "distribution builder"): people make better,
    more consistent risk choices when shown the range of outcomes rather than summary numbers:
    https://econpapers.repec.org/RePEc:oup:jconrs:v:35:y:2008:i:3:p:440-456 (paper:
    https://web.stanford.edu/~wfsharpe/retecon/GJSJCR08.pdf)
  - Kaufmann, Weber & Haisley (2013), "The Role of Experience Sampling and Graphical Displays on One's Investment Risk
    Appetite", Management Science 59(2), 323-340: showing the distribution of outcomes (and letting people sample from
    it) improved their understanding of risk and expected returns versus text-only descriptions:
    https://econpapers.repec.org/RePEc:inm:ormnsc:v:59:y:2013:i:2:p:323-340
- **Build sketch (size S):**
  - `backend/v4/baserate.py`: in `compute()`, add one more aggregate per direction x checkpoint: 10th, 50th and 90th
    percentile of `outcomes.dir_excess` (`percentile_cont` in Postgres; sort-and-pick fallback in SQLite for tests),
    stored in the same `baserate:v1` cells as `p10` / `p50` / `p90`. Same `MIN_N` rule (no cell under 100), same daily
    refresh, never on a request. One query over ~60k outcome rows, fine for the 512Mi job.
  - `router.py`: nothing new; `base_rate` already travels with the picks response, the new keys ride along.
  - Frontend `chat/HowSure.jsx`: under the existing outside-view line, one plain line plus a tiny bar: "Most land
    between 19 pts behind and 20 pts ahead of the S&P after ~90 days; the middle call finished 1 pt behind." `Term`
    for "percentile" avoided: say "1 in 10 did worse than..., 1 in 10 better than...". On My beliefs, once graded, mark
    where the user's own result fell on that bar.
  - Copy rules: the app's own practice record, past not future, with its date range; never "expected" or "will".
  - Test: synthetic graded outcomes -> correct p10/p50/p90 per cell; cells under MIN_N carry no spread.
- **How we'd know it worked:** fewer 90% taps on "How sure" and better Brier scores on the calibration card for users
  who saw the spread (compare calls made before and after it ships); fewer calls closed or abandoned in the first
  checkpoint after a large early drawdown, if that is tracked. No ranking metric is claimed.
- **Risks:** one ~2-year market (bearish ideas did well in a falling stretch), so the date range must be shown and the
  numbers will shift; percentiles of single picks overstate the spread a diversified user would face, so say "a single
  idea"; practice and live calls are mixed, as on the brain page, and should be labelled the same way. Information
  only: no gate, look-ahead, ranking, research or real-money change.

## 2026-11-16 — Ticker identity check: make sure the ticker still is the company the idea names

- **Status:** built 2026-11-16 night, commit "Ticker identity check..." (Builder), first part only: new ideas whose
  ticker isn't the company Claude named are dropped (`names.same_company`, checked on 1,439 live pairs: drops PARA,
  PMI/Philip Morris, BYD/Boyd Gaming, CAL, CATL, INTM, NOVZ and ~20 more misreads, keeps renames and initials);
  backfill calls skip tickers whose price on the call date is 200x off today's; `features.claude_name` stored; seeder
  counts `name_mismatch`. Enforced, not log-only, because the 1,439-pair check showed no false drops. Not done (Murad's
  call / brain upgrade): the audit of old picks and leaving flagged rows out of research.
- **Area:** brain (data quality / honest grading); small app effect (a wrong company is never shown).
- **Problem:** a ticker is not a company. Tickers get reused after mergers and delistings, and the app trusts the
  ticker alone. Live DB, 2026-11-16: **PARA** has 30 picks, every one stored with the name **"Parabolic
  Technologies, Inc. Class A Common Stock"**, not Paramount (Paramount merged with Skydance and left PARA in August
  2025). 25 of them are `seed_backfill` practice calls dated Dec 2023 to Jul 2026 that were meant as Paramount media
  calls; their entry prices run from **$215,128.56** (Dec 2023) down to $22.50, i.e. the new issuer's
  reverse-split-adjusted history pasted over Paramount's dates. 16 of the 90-day grades are -60% to -86% (a bearish
  "media is in trouble" call scores a ~70-point win that never happened), 4 of the 30 were the #1 pick, and the newest
  `seed_news` / `seed_live` picks (Nov 2026) are a $0.08-$3 penny stock. These rows feed research, ranker v2's
  training, the base rate / spread on the call screen and the brain page. Nothing in `engine.process_belief` compares
  the company Claude meant with the company Alpaca returns: `market.asset_info` only checks "active and tradable".
  (Other big price ranges in the picks table, e.g. SEZL, BYND, ASTS, look like real moves; PARA is the one clear
  identity break found with one small query, but nobody checks, so there may be others.)
- **Evidence / sources:**
  - CRSP, the standard U.S. research database, keys every security by a permanent number (PERMNO) precisely because
    tickers change and are reassigned; studies built on tickers silently splice different firms:
    https://www.crsp.org/wp-content/uploads/guides/CRSP_US_Stock_&_Indexes_Database_Knowledge_Base.pdf ; practitioner
    note on why quant data uses permanent IDs, not tickers: https://quantit.gitbook.io/finter/research-guide/data-science-for-finance/data-characteristics-and-methodologies/id-structures-quant-finance
  - Paramount-Skydance merger completed Aug 7, 2025 (Paramount Global's PARA stopped trading):
    https://www.advanced-television.com/2025/08/08/skydance-media-paramount-global-complete-merger/
- **Build sketch (size S-M):**
  - `backend/v4/engine.py` (candidate loop, where `asset_info` is called): compare Claude's `c["name"]` with
    `info["name"]` using a plain normalised-word overlap (drop "Inc", "Corp", "Class A", "Common Stock", "ETF" etc.);
    no overlap → skip the candidate and log `name_mismatch` (same path as an untradable ticker). Keep Claude's name in
    the pick record next to Alpaca's (e.g. `features.meta.claude_name`) so later checks can see both.
  - Backfill / shifted calls: also skip when the stock's bars are implausible for the dates used, e.g. any adjusted
    close above $20,000 or a 5-year max/min close ratio above 1,000 (`market.daily_closes` already has the series).
  - One-off audit job (read-only report first): list tickers whose stored pick names differ from today's
    `asset_info` name or whose history fails the plausibility check; write the list to `kv_cache` `audit:tickers`
    and show the count on /v4/brain. Then, as a separate deliberate step (Murad's call), mark those picks
    `data_flag` and leave them out of research, ranker v2 training and the base rate. No grade is rewritten in place.
  - Tests: synthetic candidate "Paramount Global" vs asset name "Parabolic Technologies" is dropped; "Apple Inc." vs
    "Apple Inc. Common Stock" kept; an ETF whose Alpaca name is the fund's long name kept (word overlap on the issuer
    or index name, so check a few real ETF names before shipping).
- **How we'd know it worked:** `name_mismatch` count in the seeder's log is small but non-zero; the audit lists PARA
  (and any others); after the flagged picks are excluded, research's raw lift and t for each rule move by less than a
  few hundredths on well-covered rules (if they move a lot, the bad rows were driving them, which is worth knowing).
- **Risks:** name matching can drop real tickers with very different legal names (e.g. "Alphabet" vs "Google",
  share-class names, ADRs), so start in log-only mode for a week and read the drops before enforcing. Excluding
  flagged rows changes the research sample, so it is written up in docs/brain_upgrades.md, and gates are untouched.
  No look-ahead: the name check uses what Alpaca says at pick time for live calls; for old backfill calls it only
  removes rows, never adds information.

## 2026-11-17 — Outlier check on every research result: does the lift survive without its few biggest calls?
- **Area:** brain (research honesty). Reporting only.
- **Status:** built 2026-11-17, commit e16f928 (Builder): `research.winsor_cuts` + `_metrics` lift_w /
  lift_w_t / lift_w_t_nw / lift_med / top10_share, `luck.clear_w` / app_lift_w / app_top10_share / winsor; Brain page
  "Without the extremes" line in the luck check. Gate unchanged. Numbers appear after the next research run.
- **Problem:** a research lift is a plain mean of 90-day excess returns, and those returns have fat tails. Live
  numbers (all graded 90-day outcomes, 2026-11-17): n = 23,279, mean directional excess +1.33% but median +0.53%,
  standard deviation 20.6%, 1st / 99th percentile -45% / +58%, **81 outcomes beyond ±100%** (max +500%, min -351%;
  e.g. ONDS +508%, SEZL +360%, plus the 30 mis-graded PARA rows). One +500% #1 pick moves the lift of a 2,703-call test
  by 0.18 points, about a seventh of the illiquidity rule's +1.21% (the only fixed rule that clears the plain luck
  bar). Today nothing tells us whether a rule's lift is broad (many calls a bit better) or comes from a handful of
  lottery tickets, or from bad data rows. The t-stat doesn't fully protect against this: a few huge values inflate the
  mean and the spread together, and a rule that happens to own two of them can look like skill. The research log keeps
  saying "a small number of bad rows in every result" without being able to say how much they matter.
- **Source:** Adams, Hayunga, Mansi, Reeb & Verardi (2019), "Identifying and treating outliers in finance", Financial
  Management 48(2): https://researchportal.unamur.be/en/publications/identifying-and-treating-outliers-in-finance
  (outliers routinely flip finance results; report results with and without them, winsorizing at 1%/99% is the
  common check). Bessembinder (2018), "Do stocks outperform Treasury bills?", JFE 129(3):
  https://econpapers.repec.org/RePEc:eee:jfinec:v:129:y:2018:i:3:p:440-457 (single-stock returns are extremely
  right-skewed: a few stocks account for most of the market's gains, so means over stock picks are fragile).
- **Build sketch (S):** in `research._metrics`, beside the existing numbers, add (reporting only):
  `lift_w` / `lift_w_t` = the same lift with each call's chosen and belief-mean excess winsorized at the 1st / 99th
  percentile of all test-period candidates (cut points fixed per run from the pooled outcomes, so every rule uses the
  same ones); `lift_med` = median per-call lift; `top10_share` = share of the total lift contributed by the rule's 10
  best calls. Brain page / research log quote `lift_w` beside `lift`; a new `luck.clear_w` list for rules whose
  winsorized t clears the bar. Files: backend/v4/research.py (+ a test in tests/test_v4.py), docs/research_ideas.md
  header (one line explaining the columns), optionally BrainPage.jsx (one "without the 1% extremes" number). Data
  needed: none new. Memory: one extra array per rule, negligible.
- **How we'd know it worked:** each run stores the new numbers; we can then say, for example, whether the illiquidity
  rule and the app's #1 keep most of their lift winsorized (broad edge) or lose it (a few big winners). A planted test
  where one rule owns two +500% calls and nothing else should show a large `lift`, a near-zero `lift_w` and
  `top10_share` near 1.
- **Risks:** must stay reporting only: `_passes` / `fit_production` keep reading the plain t (changing the gate is
  Murad's decision and goes in docs/brain_upgrades.md). Winsorizing hides real big winners, which a long-only user did
  earn, so it is shown as a check beside the real number, never instead of it. Cut points from pooled test outcomes
  are fine (no look-ahead into any rule's choice, they only rescale outcomes already graded), but must be computed
  per run, not hard-coded.

## 2026-11-18 — "Is it new?": how often each research rule picks the same #1 as the app, and its lift where they differ
- **Area:** brain (research honesty). Reporting only.
- **Status:** built 2026-11-21, bfbcdaa.
- **Problem:** the research log judges each of 46 fixed rules against zero and the luck bar, never against what the
  app already does. Today's run (2026-11-18 17:19 UTC, n = 2,703) shows why that matters: the strongest fixed rule
  yet, "avoid right-skewed stocks (-z_rskew)", has lift +1.45% / beat 53.4% / lift_w +1.26%, almost exactly the app's
  own #1 (+1.49% / 53.4% / lift_w +1.24%). If the two mostly choose the same stock, the rule is a re-description of
  the current ranking, not a new edge, and its clearing the risk-matched overlap-honest bar says little about whether
  ranker v2 should ever lean on it. The same question hangs over the illiquidity rule (+1.21%) and over "high vol" in
  `clear_w`. Nothing stored today can answer it: results hold each rule's own averages only.
- **Source:** Feng, Giglio & Xiu (2020), "Taming the Factor Zoo: A Test of New Factors", Journal of Finance 75(3),
  1327-1370: https://econpapers.repec.org/RePEc:bla:jfinan:v:75:y:2020:i:3:p:1327-1370 (working paper:
  https://www.nber.org/papers/w25481): a new factor should be judged by what it adds *given* the factors already in
  hand, and most of the hundreds proposed add nothing. Harvey & Siddique (2000) (idea 17's source) is itself an example:
  coskewness partly explains momentum rather than standing beside it.
- **Build sketch (S):** in `research.run`, for every rule record per test call whether its chosen #1 is the same pick
  as the app's #1 (both chosen within the belief's lead direction, as now). In `_metrics` (or a small helper beside
  it) add, reporting only: `same_as_app` = share of calls where the two #1s agree; `n_diff` = calls where they
  differ; `lift_diff` / `lift_diff_t` (and `_t_nw` via the existing `_se_overlap`) = the rule's #1 excess minus the
  app's #1 excess on those calls only, the direct head-to-head where it matters. Files: backend/v4/research.py, one
  planted test in backend/v4/tests/test_v4.py (a rule that copies the app should show `same_as_app` = 1 and no
  `n_diff`; a rule planted to beat the app on disagreements should show `lift_diff_t` > 3), one header line in
  docs/research_ideas.md; optionally one "agrees with the app N% of the time" note per row on the Brain page. Data
  needed: none new (the app's #1 per test call is already computed for the "app (current #1)" row). Memory: one
  boolean and one float per rule per call, negligible on the 512Mi job.
- **How we'd know it worked:** the next run says, for example, "rskew agrees with the app on X% of calls; where they
  differ it is +Y% (t_nw Z)". A high agreement with lift_diff near zero means the rule is the app restated; a
  meaningful lift_diff on disagreements is the first evidence a rule adds something the ranking doesn't have, which is
  what ranker v2's learned models would need to exploit. Research log entries quote it beside lift.
- **Risks:** must stay reporting only: `_passes` / `fit_production` and the luck bar are untouched (changing the gate
  is Murad's decision, written up in docs/brain_upgrades.md). `lift_diff` on few disagreements is noisy, so report
  `n_diff` with it and don't quote it under ~100 calls. The app's #1 baseline must be the same no-look-ahead version
  the "app (current #1)" row uses, or the comparison inherits its leak.

## 2026-11-21 — "Does it hold every year?": each research result split into time blocks, with a sign-consistency count
- **Area:** brain (research honesty). Reporting only.
- **Status:** built 2026-11-21, 4190d8e (Builder): `research._time_blocks` + `_metrics` blocks / pos_blocks /
  n_blocks / last_block_lift / block_spread, `luck.steady` / `steady_nw` / app_blocks / app_pit_blocks; Brain page
  "Through time." line in the luck check. Gate unchanged. Numbers appear after the next research run.
- **Problem:** every research number is one average over the whole test period (2024-12-03 on, 429 call dates,
  n = 2,703). An edge that lived in one stretch (one rally, one sell-off, one hot theme) and vanished since looks the
  same as one that held throughout, and the outlier check (lift_w, top-10 share) can't tell them apart because it
  clips single calls, not whole months. Today's numbers make it matter: the strongest fixed rule, "avoid right-skewed
  stocks (-z_rskew)", has lift +1.45% with n_eff only 922 of 2,703 calls (its calls cluster in time), and beats the
  app's #1 by +1.23% where they differ (t_nw 2.44); the learned neural net leads `is_new` (+1.23%, t_nw 2.83). Before
  anyone leans on either, the obvious question is "was it good in each part of the period, or in one?", and nothing
  stored answers it. A side observation for whoever builds this: the coskew row reports n_eff = n (2,703) with t_nw
  above t, unusual for overlapping 90-day windows, worth a glance at `_se_overlap` while in there.
- **Source:** McLean & Pontiff (2016), "Does Academic Research Destroy Stock Return Predictability?", Journal of
  Finance 71(1), 5-32 (CFA Institute digest: https://rpc.cfainstitute.org/research/cfa-digest/2016/06/does-academic-research-destroy-stock-return-predictability-digest-summary;
  author copy: https://ivey.uwo.ca/media/3775549/pontiff.pdf): across 97 published predictors, returns were about 26%
  lower out of sample and 58% lower after publication, so an average over a long window overstates what is left now.
  Bailey, Borwein, López de Prado & Zhu (2017), "The Probability of Backtest Overfitting" (J. Computational Finance)
  makes the same point with combinatorially split periods: a strategy chosen on the whole sample should keep its rank
  across sub-periods.
- **Build sketch (S):** in `research.run` / `_metrics`, split each method's test calls into K = 4 chronological blocks
  of equal call count by belief `as_of_date` (calls on one date stay in one block). Per block store `lift`, `n`,
  `beat`; per method add `blocks` (the list), `pos_blocks` (how many blocks have lift > 0), `last_block_lift`, and
  `block_spread` (max minus min block lift). `luck.steady` = methods that clear the luck bar *and* have lift > 0 in
  at least 3 of 4 blocks. Files: backend/v4/research.py, one planted test in backend/v4/tests/test_v4.py (a rule that
  only works in the first quarter of dates shows `pos_blocks` 1 and stays out of `luck.steady`; an even rule shows 4),
  one header line in docs/research_ideas.md; optionally a "held in 4 of 4 periods" note per row on the Brain page.
  Data: none new (dates are already loaded). Memory: four small sums per method, negligible on the 512Mi job.
- **How we'd know it worked:** the next run says, for example, "rskew positive in 4 of 4 blocks, latest block +X%", and
  research log entries quote pos_blocks / last_block_lift beside lift. A rule positive in only one block is read as an
  episode, not an edge, however high its t.
- **Risks:** must stay reporting only: `_passes` / `fit_production` and the luck bar's threshold are untouched
  (changing the gate is Murad's decision, written up in docs/brain_upgrades.md). Each block holds ~675 calls but only
  ~100 dates, so a block's lift is noisy: report block n and don't treat one negative block as a failure; the point is
  spotting rules carried by a single stretch. Blocks must be cut on dates, never on outcomes.

## 2026-11-21 (late) — "Would we have picked the winner?": probability of backtest overfitting across all research rules
- **Area:** brain (research honesty). Reporting only.
- **Status:** built 2026-11-22, commit "Research: would we have picked the winner? (probability of backtest overfitting)" (Builder). Built as sketched: `research.pbo` in `luck.pbo` / `luck.pbo_learned`, ranked on plain lift (not lift_adj); Brain page luck card line "Would we have picked the winner?".
- **Problem:** the research run now tries 47 ways to choose the #1 (48 after idea 19), and the honest question about the
  *process*, not any single rule, is: when we pick the best-looking way on one stretch of history, does it stay good on
  the rest? The luck bar (3.27 for 47 tries) and "Does it hold every year?" judge rules one at a time; neither measures
  how often the act of picking the winner fools us. Today's run shows why it matters: the no-look-ahead app #1 was
  ahead in its first three stretches (+1.54%, +1.20%, +1.01%) and then -1.65% in the latest (2026-02-27 to 2026-07-24,
  beat 43.5%); the stored app #1 and rskew, both near the top on the whole period (t 4.54 and 4.96), are also negative
  in the latest stretch (-0.74%, -0.39%), while the neural net, ridge, gbm and Amihud stayed positive (+0.6% to +1.7%).
  A rule chosen on the early data would not always have been the one that held up. Ranker v2 is live as the mlp
  alone, chosen exactly this way, so a single number for "how likely is the chosen one to be below median out of
  sample" is the most direct honesty check we don't have.
- **Source:** Bailey, Borwein, López de Prado & Zhu (2017), "The Probability of Backtest Overfitting", Journal of
  Computational Finance 20(4): https://papers.ssrn.com/abstract=2326253 (author copy:
  https://escholarship.org/content/qt4w1110bb/qt4w1110bb.pdf). Combinatorially symmetric cross-validation (CSCV): split
  the history into S equal blocks, and for every way of choosing S/2 blocks as "in-sample", pick the best strategy
  there and see where it ranks on the other half. PBO = share of splits where the in-sample winner ranks below the
  out-of-sample median. Also reports the slope of out-of-sample vs in-sample performance (performance degradation)
  and the chance the winner loses money out of sample.
- **Build sketch (S/M):** in `research.run`, after results are filled: cut the test-period call dates into S = 8
  chronological blocks of about equal call count (same date-cut rule as `_time_blocks`, a date never splits). For each
  method with n > 0, keep 8 (sum lift, count) pairs from the per-call lifts `_metrics` already sees (47 x 8 numbers,
  negligible on 512Mi). For each of the C(8,4) = 70 splits: IS score = pooled mean lift over its 4 blocks per method,
  winner = argmax, OOS = pooled mean over the other 4; record the winner's OOS rank fraction (logit as in the paper),
  its OOS lift, and the IS/OOS pair. Store `pbo` = {`pbo`, `n_splits`, `n_methods`, `oos_lift_med` (winner's median OOS
  lift), `p_loss` (share of splits with winner OOS lift < 0), `slope` (OOS on IS lift across splits), `winners`
  (method -> how many of the 70 splits it won)} in the research kv, and the same restricted to the learned candidates
  that `fit_production` chooses among (`pbo_learned`). Exclude the look-ahead "app (current #1)" row from the pool (use
  the no-look-ahead app row as a member). One Brain page line in the luck check: "If we had picked the best way on half
  the history, it ranked in the bottom half on the other half X% of the time." Files: backend/v4/research.py, one
  planted test in backend/v4/tests/test_v4.py (40 pure-noise rules give PBO near 0.5; one rule with a real planted edge
  plus noise rules gives PBO near 0 and wins most splits), a header line in docs/research_ideas.md,
  frontend/src/components/BrainPage.jsx. Data: none new.
- **How we'd know it worked:** the kv carries `pbo` after the next run, and the research log quotes it each day. A
  PBO well under 0.5 (the paper treats about 0.1 or less as reassuring) with the learned models winning most splits
  says our selection is picking real signal; a PBO near 0.5 says the leaderboard is mostly reshuffling noise and the
  log should say so plainly.
- **Risks:** must stay reporting only: `_passes`, `fit_production`, the luck bar and MIN_LIFT/MIN_T are untouched (any
  gate use is Murad's decision, written up in docs/brain_upgrades.md). Many rules are near-copies (momentum variants,
  gbm vs gbm-shifted), which makes PBO look better than it is; report `n_methods` and the winners table so this is
  visible. Each block holds only ~50 dates, so per-block lifts are noisy and PBO itself has sampling error; say so
  next to the number. Blocks must be cut on dates, never on outcomes, and only test-period calls (after the 90-day
  embargo) may enter.

## 2026-11-21 (night, extra run) — "I called it" cards: a share link with its own preview for every graded call, wins and misses alike
- **Area:** app (growth). Scouted on the HQ chair's sprint call (growth and launch readiness until 02:00 UTC).
- **Status:** built 2026-11-21, commit "Share: every call gets its own link with a preview card" (Builder). Built as sketched, with these differences: the link lives on the backend (`/c/<id>` on marketplayground-backend-18mm.onrender.com, since the static site can't serve per-call tags); only users' own calls (`source = 'user'`) get a card, seeded ones 404; the PNG is cached in memory (64 entries), not kv_cache; card views are counted in the backend log (`[share] card view`), not a table.
- **Problem:** the app has almost no one using it yet, and nothing inside it lets a user bring anyone else. Since Oct 1:
  34 calls from real users (`beliefs.source = 'user'`), from 7 distinct users, the last one on 2026-11-10; everything
  else (7,413) comes from our own seeders. There is no share button anywhere: the one site-wide preview
  (`frontend/index.html`, og.png "invest in what you believe") is the same for every link, so a user who wants to show
  a friend a good call has to screenshot it. Graded calls are exactly the thing worth showing: a dated, checkable
  prediction with a result against the S&P 500.
- **Evidence it works for similar products:** Wordle grew from about 90 players in November 2021 to about 2 million by
  January 2022 once the share button posted a spoiler-free grid of coloured squares; 1.2 million tweets carrying the
  grid went out on Jan 1-13, 2022 alone (BuzzFeed News: https://www.buzzfeednews.com/article/stefficao/how-wordle-went-viral-strategy;
  Smithsonian: https://www.smithsonianmag.com/smart-news/heres-why-the-word-game-wordle-went-viral-180979439/), and the
  New York Times said it brought "tens of millions" of new users after the purchase (TechCrunch:
  https://techcrunch.com/2022/05/04/wordle-new-york-times-user-growth). What carried it: one result per day, compact,
  same format for everyone, and the link leads straight into playing. Research on sharing points the same way: Berger
  & Milkman (2012), "What Makes Online Content Viral?", Journal of Marketing Research
  (https://faculty.wharton.upenn.edu/wp-content/uploads/2011/11/Virality.pdf), found useful and emotionally arousing
  content (surprise, excitement, even anxiety) is shared more; a call that beat or missed the market is both.
- **Build sketch (M):**
  - Backend (backend/v4/router.py, new backend/v4/share.py): `GET /c/{belief_id}` returns a tiny HTML page with
    per-call `og:title` / `og:description` / `og:image` / `twitter:card` tags and an instant redirect to
    `https://marketplayground-web.onrender.com/welcome?ref=card&c={belief_id}` (crawlers read the tags, people land in
    the app). `GET /c/{belief_id}.png` renders a 1200x630 card with Pillow (already in requirements.txt): the belief
    in quotes, the date it was made, the #1 pick and direction, the latest graded checkpoint ("90 days: +6.1% vs the
    S&P 500" or "Missed: -3.2% vs the S&P 500"), the user's stated "How sure" if set, and the footer "Practice call,
    graded against the S&P 500 at 30/60/90 days. MarketPlayground". Cache the PNG in kv_cache by belief id +
    checkpoint so it renders once. Data: what `engine.get_belief` already returns, nothing new.
  - Wordle-style copy text for chats where previews don't show: e.g. "My call: 'AI chips keep running' NVDA long,
    Nov 2 / 30d 🟩 60d 🟩 90d 🟥 vs S&P / marketplayground-web.onrender.com/c/<id>" (green = ahead of the S&P at that
    checkpoint, red = behind, grey = not graded yet).
  - Frontend: a "Share" button on each graded call in MyCallsPage.jsx and on the graded result view, using
    `navigator.share` on phones with a copy-link fallback; WelcomePage.jsx shows "<the shared call> — make your own
    call" above sign-up when `c` is present, and keeps `ref=card` with the sign-up so it can be counted.
  - Test (backend/v4/tests/test_v4.py): the share page carries the call's own og tags and the redirect; an ungraded
    call shows "not graded yet", never a result; a belief id that doesn't exist is a 404; the copy text marks each
    checkpoint from the stored grades only.
- **How we'd know it worked:** count shares (button taps), card visits (`/c/` hits), and sign-ups carrying `ref=card`
  per week. Worth keeping if real users' weekly calls rise above the current ~0 and at least some sign-ups come from
  cards within a month; the growth report already watches `ref` visits (docs/growth_plan.md).
- **Risks and guardrails:** honest by construction. Only graded checkpoints are shown, misses look the same as wins
  (no cherry-picked "I called it" for losing calls, no ungraded call shown as a win), returns always against the
  S&P 500 and always labelled practice, and no claim beyond the call itself (no "the AI beats the market"). Privacy:
  no user name or email on the card or page, just the call; sharing is opt-in per call and the link reveals only that
  belief, which `/v4/belief/{id}` already serves publicly. The PNG renderer must cap text length and handle any
  ticker or quote safely (escape in the HTML, wrap in the image). No posting on anyone's behalf: the user shares it
  themselves. Nothing touches real-money behaviour or research gates.

## 2026-11-22 — "Many weak signals, one vote": an equal-weight composite of the research rules, chosen inside each fold
- **Area:** brain (accuracy and honesty of research). Reporting only: a new research row, never the live ranking.
- **Status:** built 2026-11-22, commit "Research: many weak signals, one vote (equal-weight composite chosen in-fold)" (Builder). Built as sketched: `research.composite_members` / `composite_scores` / `composite_summary`, method "equal-weight composite (chosen in-fold)", `out["composite"]`, `luck.composite`, Brain page luck card line "Many weak signals, one vote.". Differences: each kept rule's scores are z-scored within the belief before averaging (several rules aren't single z's, e.g. the VP and MuLine blends); provisional rules (input still filling in) can't join.
- **Problem:** research now tests 49 single rules (50 with today's idea 21), and the leaderboard of which one is "best"
  reshuffles. Run 2026-11-22 17:21 UTC (n=2,703 test calls, test from 2024-12-03): PBO 0.343 over 48 methods, and the
  in-sample winner of the 70 splits was spread over 12 different rules (rskew 21, neural net 16, amihud 7, frog-in-the-
  pan 7, ldvol 6, high vol 6, ...), with a median out-of-sample lift of only +0.63%. Several rules each carry a little
  real, partly different information (rskew raw +lift, t above the 3.28 bar; amihud +1.21%, t 4.04, 4 of 4 stretches;
  coskew in `clear_adj_nw`; ldvol +0.81%, t 2.90), but every rule is judged alone, so nothing tests whether averaging
  them is steadier than betting on whichever is ahead. Meanwhile the app's own #1 was behind our other ideas in its
  latest stretch (Feb-Jul 2026 lift -0.74%, -1.65% without the peek), so a sturdier baseline matters.
- **Evidence:** in portfolio choice, the naive 1/N mix beat 14 optimized models out of sample on most datasets
  because estimated weights are too noisy (DeMiguel, Garlappi & Uppal 2009, "Optimal versus naive diversification: how
  inefficient is the 1/N portfolio strategy?", Review of Financial Studies 22(5), 1915-1953:
  https://ideas.repec.org/a/oup/rfinst/v22y2009i5p1915-1953.html). In forecasting the same "forecast combination
  puzzle" holds: a simple average of forecasts usually beats estimated "optimal" weights, and Claeskens, Magnus,
  Vasnev & Wang (2016), International Journal of Forecasting 32(3), 754-762
  (https://econpapers.repec.org/RePEc:eee:intfor:v:32:y:2016:i:3:p:754-762) explain why: estimating weights adds
  variance that eats the gain. Review: Wang, Hyndman, Li & Kang (2022), "Forecast combinations: an over 50-year
  review" (https://arxiv.org/pdf/2205.04216).
- **Build sketch (S-M):**
  - backend/v4/research.py, in run(): for each walk-forward fold, using only that fold's *training* calls (same
    embargo), score every fixed rule (not the learned ones, not "app (current #1)", which has look-ahead) and keep the
    ones with training lift > 0 and plain t >= 2 (a fixed, pre-stated cutoff; at most, say, 8, ranked by training t,
    and dropping a rule whose training-period #1 matches an already-kept rule's more than 70% of the time so near
    copies don't double-vote). On the fold's test calls the composite score is the plain average of the kept rules'
    scores (each already a z-score within the belief, so they're on the same scale); no fitted weights. If no rule
    qualifies, fall back to the app's no-look-ahead order. Report it as a new method "equal-weight composite (chosen
    in-fold)" with all the usual metrics (lift, t, t_nw, lift_w, blocks, same_as_app / lift_diff) plus
    `composite_members` = how often each rule was kept across folds.
  - It counts as one more try for the luck bar and joins the PBO pool like any rule.
  - Test (backend/v4/tests/test_v4.py): plant two weak independent signals each under t 3 alone; the composite should
    beat both; a rule that only works in the test period must never be selected (selection sees training calls only);
    with no qualifying rule it equals the app's no-look-ahead row.
  - Memory: reuses the per-rule scores already computed per fold; no new features, no new data. Fine on 512Mi.
- **How we'd know it worked:** on the same run, the composite has a higher lift_t_nw than the median single rule and
  at least the best single rule's pos_blocks (3+ of 4), and it is not just the app restated (lift_diff > 0 on a few
  hundred differing calls). If it beats every single rule out of sample it is evidence the brain should combine
  rather than pick one; if it doesn't, that's informative too (the rules share one source of edge).
- **Risks and guardrails:** the selection step is where cheating would hide, so it must use training calls only and
  the cutoff (t >= 2, max 8) is fixed in code before the run, never tuned on test results. Reporting only: it doesn't
  touch `_passes`, `fit_production` or ranker v2's activation rules; whether a composite could ever compete for the
  live #1 is a separate, deliberate decision for Murad written up in docs/brain_upgrades.md. Near-copy rules
  (rskew/max5, amihud/ldvol) are why the overlap filter is there.

## 2026-11-23 — "Put it on your home screen": a real install button, asked at the right moment, and counted
- **Area:** app (getting the phone app into people's hands; answers Murad's HQ message #1, "mobile app vs online app").
- **Status:** built 2026-11-24, commit "Home screen: offer the installable app after a first call, and count it" (Builder). Built as sketched, with these differences: offered on Home only once this device has made a call (recent beliefs), one ask at a time (Face ID, then this, then alerts); on iPhone the steps also mention Safari 26's ••• menu and other iPhone browsers get "open in Safari" as a fallback, not as the only path; counts live in a small `install_counts` table (day, kind, n), each device once per kind per day, capped per day, shown on Agent HQ as the last 7 days.
- **Problem:** the site is already an installable phone app (frontend/public/manifest.webmanifest, sw.js, icons, push
  alerts in AlertsCard), and the chair's HQ reply recommends staying on that path ("home-screen app") while
  invite-only, then an app-store wrapper later. But nothing ever *offers* the install: there is no install button
  anywhere, the only mention is an iPhone hint inside AlertsCard (Account page and the tool picker), and we can't tell
  how many people installed. Evidence from the database today: `push_subs` has **0** rows, and since Oct 1 there were
  only 7 real users making 34 calls. On iPhone, alerts only work after Add to Home Screen, so 0 alert subscribers is
  partly an install problem. Before paying for app-store accounts and a wrapper (path 2), we should know whether
  people install at all when asked well.
- **Evidence:** Google's PWA guidance (web.dev, "Patterns for promoting PWA installation",
  https://web.dev/articles/promote-install; "Installation prompt", https://web.dev/learn/pwa/installation-prompt;
  "How to define your install strategy", https://web.dev/articles/define-install-strategy): wait for the
  `beforeinstallprompt` event, call `preventDefault()`, keep it and show your own button; offer it after the user has
  shown interest or right after a "conversion" moment (sign-up, a completed action), never on first load and never
  inside a task; always dismissible, remembered, and re-offered only after the relationship changes; iPhone/iPad
  never fire the event (Chrome and Edge on iOS can't install either), so show Safari's Share -> Add to Home Screen
  steps only when `display-mode` is `browser`; measure with the `userChoice` outcome and the `appinstalled` event.
  Those pages are 2019-2022 and give no hard numbers of their own, so we should measure our own rate rather than
  borrow case-study figures.
- **Build sketch (S):**
  - New `frontend/src/lib/install.js`: listen for `beforeinstallprompt` once at startup (main.jsx), store the event;
    `canInstall()`, `isInstalled()` (`matchMedia('(display-mode: standalone)')` or `navigator.standalone`),
    `isIOS()`, `promptInstall()` (calls `prompt()` once, returns 'accepted'/'dismissed'); `appinstalled` listener.
  - New `frontend/src/components/InstallCard.jsx`: one card, two versions. Android/desktop: "Add MarketPlayground to
    your home screen: it opens full screen and can tell you when the market opens" + one button. iPhone in Safari:
    the same line with the two-step Share -> Add to Home Screen picture; iPhone in another browser: "open this page in
    Safari to add it". Hidden when already installed. "Not now" remembers for 30 days (localStorage, in try/catch).
  - Where: right after a user saves their first call (the conversion moment) and once in the Account page menu; not
    on the Welcome page, not over chat. AlertsCard reuses the iPhone steps from InstallCard instead of its own text.
  - Counting (tiny, no personal data): `POST /v4/install/event` with {kind: shown | accepted | dismissed |
    installed | opened_standalone}, stored as a daily count per kind in kv_cache (or a small table); the Brain or HQ
    page shows "installs this week". `opened_standalone` is sent once per day per device from main.jsx so we see
    actual home-screen use, not just installs. Test: the endpoint only accepts the five kinds and rate-limits.
  - No app-store work, no new accounts, no money; push and grading untouched.
- **How we'd know it worked:** after 2-4 weeks, of users who saw the card, what share accepted (Android) or later
  opened standalone (iPhone); `push_subs` above 0; and whether standalone users come back more often than browser
  users over the following weeks (compare return visits, with the caveat that keen users are the ones who install, so
  this is not proof the install causes it). If almost nobody installs even when asked at the right moment, that is
  a reason to rethink an app-store wrapper too, since a store listing mainly removes the "how do I install" step.
- **Risks:** nagging (one card, dismissible, remembered, never on first visit); Safari changes its Add to Home Screen
  flow from time to time, so the iPhone picture needs a check per iOS release; counts are rough (private mode and
  cleared storage double-count `opened_standalone`). No claims about results in the card copy.

## 2026-12-03 — "Does it hold up in real time?": every research rule scored on real-time calls, beside its practice score
- **Area:** brain (research honesty).
- **Status:** built 2026-12-03, commit "Brain page: does each research rule hold up in real time?" (Builder). Built as
  sketched, with these differences: stored under its own kv `research:realtime` by `research.realtime_store()` (run by
  the web service after research and by a new `realtime` phase at the end of the nightly grade-and-train job, each in
  its own step so the practice set is freed first); a verdict needs 20+ call dates AND a 30+ day checkpoint (7-day
  results are a preview only); the survivorship count covers practice picks at 90 days and real-time picks at 7/30/90
  (5 days' grading slack); the grader change for delisted tickers was built 2026-12-08 (Builder, commit "Grade picks on stocks that stopped trading": last close, S&P runs on to the checkpoint). Brain page: a "Does it hold up in real
  time?" block (the ways that cleared the bar on practice calls, our #1 as shown, then the strongest others by practice t).
- **Problem:** every number in the research table (55 rules, luck bar, PBO, composite) comes from the 2,703 graded
  **practice** calls (`seed_backfill`): beliefs written Oct 30 - Nov 2 2026 and dated back to 2023-2026. Two biases
  sit in that set that no rule-level number shows today:
  1. *Hindsight* (already known, docs/brain_upgrades.md): the ideas were written with today's knowledge.
  2. *Survivorship* (not logged anywhere yet): the candidate tickers were chosen from companies that still trade in
     2026. Read-only SQL today: of the 23,279 practice picks due a 90-day grade, **23,279 are graded and 0 are
     missing** — over ~2.7 years and 1,500+ companies not one candidate was later acquired, delisted or went bust
     before its grade, which can only happen if the universe was picked after the fact. In the academic data the
     missing exits are not neutral: Shumway (1997) found delisting returns for performance reasons are large and
     negative, and Shumway & Warther (1999) showed correcting for them largely removes the size effect on Nasdaq. The
     rules that clear our luck bar on practice calls lean exactly that way: illiquidity (z_amihud) and high
     volatility (z_vol60, clear_w) are where survivors of the risky end look best. McLean & Pontiff (2016) also found
     published anomalies earn ~26% less out of sample and ~58% less after publication, so some shrink is expected
     even without our biases.
  Real-time calls (source <> 'seed_backfill') have neither bias, and there are already enough to start reading:
  **3,616 beliefs graded at 7 days over 29 call dates, 508 at 30 days over 6 dates** (90-day grades start ~Jan 28,
  2027). Today only the app's #1 (forward test) and a ranker that is about to go live (`live_check`) are scored on
  them; the 54 other rules never are.
- **Evidence / sources:** Shumway (1997), "The Delisting Bias in CRSP Data", Journal of Finance 52(1):
  https://ideas.repec.org/a/bla/jfinan/v52y1997i1p327-40.html; Shumway & Warther (1999), "The Delisting Bias in
  CRSP's Nasdaq Data and Its Implications for the Size Effect", Journal of Finance 54(6):
  https://ideas.repec.org/a/bla/jfinan/v54y1999i6p2361-2379.html; McLean & Pontiff (2016), "Does Academic Research
  Destroy Stock Return Predictability?", Journal of Finance 71(1) (CFA digest:
  https://rpc.cfainstitute.org/research/cfa-digest/2016/06/does-academic-research-destroy-stock-return-predictability-digest-summary).
- **Build sketch (M):**
  - `research.py`: new `realtime_scores(days)` that loads `load(days=days, live_only=True)` (already exists) and
    scores every `fixed` rule with the same `_metrics` (lift, beat, t, date-clustered t_nw, n, call dates) against
    the app's stored #1, for days in (7, 30, 90) where at least 200 beliefs and 5 call dates exist. Rules are fixed
    formulas, so nothing is fitted on these calls; learned models stay with `live_check` as now.
  - In `run()`: store it under `realtime` in the `research:ranker` kv; add per rule `shrink` = real-time lift /
    practice lift and `sign_holds` (same sign), but only print a verdict when the real-time t_nw passes 2 *and* there
    are 20+ call dates, otherwise "too early". Memory: the live set is a few thousand rows, small next to the main run.
  - Survivorship count in the same kv: practice picks due a grade vs graded (today 23,279 / 23,279) and real-time
    picks whose ticker stopped returning prices (`grader` errors / skipped), so a vanished company is visible instead
    of silently ungraded. Real-time calls should also be graded through a delisting (last trade price, or flagged)
    rather than skipped; that grader change is separate and should go through brain_upgrades.
  - Brain page research table: a "real time" column (lift, n, dates, or "too early") next to each rule; a one-line
    note that practice calls were written with hindsight on today's surviving companies.
  - Test: plant rules whose edge exists only on seed_backfill rows; `realtime_scores` shows no lift for them, reads
    only source <> 'seed_backfill', and says "too early" under the date floor.
  - Reporting only: `_passes`, `fit_production`, the luck bar and live_check are untouched.
- **How we'd know it worked:** by late January the table shows, for each rule that cleared on practice calls,
  whether its sign and size held on 90-day real-time calls; the research log can then record a "real-time" line per
  idea. If the illiquidity / high-vol rules shrink far more than the momentum rules, that points to survivorship;
  if everything shrinks alike, to hindsight or plain decay.
- **Risks:** short real-time windows are dominated by a few market days (one regime, Nov-Dec 2026 "crisis"), so 7-day
  numbers must be shown as a preview, never as a verdict; 30+ call dates and date-clustered errors are the floor.
  Readers may take an early negative as proof a rule is dead; the copy should say "too early" until the floor is met.
  No gate, ranking or real-money path changes.

---

## 2026-12-04 — "After you sold": what each sold practice trade did next, and a sell-winners / keep-losers tally
- **Area:** app (learning loop, behavioral honesty); no brain, ranking or grading change.
- **Status:** built 2026-12-04, commit "Portfolio: After you sold" (Builder; tally compares winners sold vs losers sold, plus open positions at a gain / loss now; the start is the sale day's close and the window freezes 90 days after the sale, not after the buy; the HQ sold-trade counter is not built)
- **Problem:** Portfolio's "closed trades" list (`paper_trading.closed_trades`, `PracticePage.jsx` ClosedRow) shows
  what a sold practice position cost, what it sold for and the gain, and then the story ends. Two things a practice
  app should teach are invisible: (1) what the stock did *after* the user sold, measured the same way the app grades
  calls (vs the S&P, over the ~90 days the brain holds a pick), and (2) whether the user, like most investors, sells
  winners quickly and keeps losers (the disposition effect). The calls side already has calibration, "I'm wrong if"
  and the outside view; the trading side has nothing that looks back at a sell decision. Evidence from our own data
  is not reachable read-only today: practice trades live in the web service's SQLite (`closed_trades`, `positions`),
  not in Postgres, so step 1 of the build is a small count (sold trades, users, share sold at a gain) in the Agent HQ
  install-style counters so the next scout can quote real numbers.
- **Evidence / sources:**
  - Odean (1998), "Are Investors Reluctant to Realize Their Losses?", Journal of Finance 53(5): in 10,000 discount-
    brokerage accounts, investors realized 14.8% of their paper gains but only 9.8% of their paper losses (PGR vs
    PLR), and the winners they sold went on to beat the losers they kept, so the habit cost them:
    https://faculty.haas.berkeley.edu/odean/papers/disposition/disposition.html ; summary with the numbers:
    https://en.wikipedia.org/wiki/Disposition_effect
  - Frydman & Rangel (2014), "Debiasing the disposition effect by reducing the saliency of information about a stock's
    purchase price", Journal of Economic Behavior & Organization 107: in a randomized trading experiment, simply not
    putting the purchase price front and center cut the disposition effect (PGR-PLR 6.8% with it shown vs -9.0%
    without, p = 0.022), i.e. what the screen emphasizes changes how people sell:
    https://pmc.ncbi.nlm.nih.gov/articles/PMC4357845
  - Together: the bias is large and costly, and the display is a lever. Our sold-trade row today emphasizes exactly
    the purchase-price gain/loss and nothing about what came next.
- **Build sketch (size M):**
  - Backend (`backend/paper_trading.py` `closed_trades`, or a small helper in `backend/v4/` called from
    `routes/paper_trading_router._closed_trades`): for each sold *long or short* share trade with `closed_at`, add
    `after` = the stock's move from the exit price to today's close (or to `opened_at + 90 days` once that has passed,
    then frozen), the S&P's (SPY) move over the same dates, and the difference, from `market.daily_closes` (already
    cached; no new feed). Shorts flip the sign. Options are left out at first (their value depends on more than the
    stock).
  - A per-user tally over sold trades with a known cost (`pnl` not null) and at least ~10 trades: share of sales made
    at a gain vs at a loss, and the average `after` of winners sold vs losers kept still open (open positions already
    carry cost and price). Under 10 trades it says "too few sales to tell yet". This is Odean's PGR/PLR idea, cut down
    to what a practice account has; the copy must not call it a diagnosis.
  - Frontend (`PracticePage.jsx` ClosedRow): one line under each sold row, e.g. "Since you sold: NVDA +6.1%, S&P
    +1.2%" or, after 90 days from opening, "By 90 days after you bought: ...". A small card above the list: "You've
    sold 9 of 14 trades at a gain and 2 of 7 at a loss. The winners you sold have since gone +3.0% vs the S&P; the
    losers you kept, -1.4%." Wording stays descriptive: no "you should have held", no advice to sell or hold.
  - Tests: `after` uses closes after `closed_at` only and freezes at opened_at + 90 days; shorts flip; the tally needs
    10+ trades; legacy rows with no cost are skipped.
- **How we'd know it worked:** share of users with 3+ sold trades who open the closed list after this ships (counter),
  and, over a month or two, whether the gap between "share sold at a gain" and "share sold at a loss" narrows for
  users who have seen the card vs before. Honest caveat: with few users this will be anecdotal for a while; the main
  value is the lesson on each row, not a statistic.
- **Risks:** hindsight framing ("you sold too early") can feel like blame or push users to hold losers out of regret;
  keep it neutral and pair every number with the S&P over the same dates. Short windows are noise: say "since you
  sold (N days)" and only show the 90-day version once it is in. Practice money only; no real-money (`brokerage`,
  `exits`), grading, research gate or look-ahead impact; price data reads only closes after the sale, shown after
  they happen.

## 2026-12-05 — "Is the edge fading?": a decay trend and a CUSUM alarm on the live ranker's edge (reporting only)
- **Area:** brain (honesty of the Brain page, model monitoring). Reporting only: no change to `_passes`,
  `fit_production`, `live_veto` or ranker v2's activation rules; any use of it as a switch is Murad's call via
  docs/brain_upgrades.md.
- **Status:** built 2026-12-05, commit "Brain page: is the #1 pick's lead fading?" (backtest view: `decay` + `cusum` on every dated research result, Brain page
  glance row and paragraph; ARL 7 years, not 4: at 4 a steady edge alarmed in about half of simulated 3-year tests.
  The live view on real-time calls since `since` is not built yet: it has no 90-day grades until mid-March 2027)
- **Problem:** ranker v2 switched on today (`skill.ranker.since` 2026-12-05 17:27 UTC, model mlp, out-of-sample lift
  +1.39%, t 4.35, t_nw 3.32, n 2,703). Its four chronological test stretches read **+2.28%, +1.51%, +1.08%, +0.68%**:
  every one positive (pos_blocks 4/4, so it passes "does it hold every year?"), but shrinking every stretch, and the
  latest stretch's beat rate is 45.9%, under a coin flip. The old app's #1 shows the same shape (+3.14, +1.98, +1.57,
  -0.74%). Nothing on the Brain page or in the kv says whether that slide is noise or a trend, and once the ranker is
  live, `live_veto` is a fixed-sample check (after 300 real-time calls over 30 days, is the average at least the
  app's?), which can't say *when* an edge stopped and can take months to fire. A practice app that grades honestly
  should say plainly "the edge has been getting smaller" when its own numbers say so.
- **Evidence / sources:**
  - McLean & Pontiff (2016), "Does Academic Research Destroy Stock Return Predictability?", Journal of Finance 71(1):
    anomaly returns are ~26% lower out of sample and ~58% lower after publication: edges decay, so a monitor is part of
    running one. https://onlinelibrary.wiley.com/doi/10.1111/jofi.12365
  - Falck, Rej & Thesmar (2022), "When systematic strategies decay", Quantitative Finance 22(11): decay is predictable
    from publication year and overfitting measures (complexity, outlier sensitivity); later strategies decay more.
    https://arxiv.org/pdf/2105.01380 (RePEc: https://econpapers.repec.org/paper/arxpapers/2105.01380.htm)
  - Philips, Yashchin & Stein (2003), "Using Statistical Process Control to Monitor Active Managers", Journal of
    Portfolio Management 30(1): a CUSUM on excess returns flags a manager whose edge has gone to zero in about 40
    months instead of decades, faster for real underperformance, and for a given false-alarm rate no rule detects the
    change sooner (Page 1954 / Lorden optimality); it is robust to the shape of the return distribution.
    https://researcher.ibm.com/publications/using-statistical-process-control-to-monitor-active-managers ; CUSUM
    background: https://en.wikipedia.com/wiki/CUSUM
- **Build sketch (size S-M):**
  - `research._decay(picks)`: on the same test calls `_metrics` already sees, regress per-call-date mean lift on time
    (years since the first test date), slope with overlap-honest errors (`_se_overlap`, the same date clustering).
    Store `decay_slope` (lift per year), `decay_t_nw`, and `half_life` only when the slope is negative and |t_nw| >= 2.
    Added to `_metrics` for the fixed rules and to `skill.ranker.oos` / `old` / `old_pit`. Cheap: one pass over dates.
  - `research.cusum(lifts, k, h)`: Page's one-sided lower CUSUM S_t = min(0, S_{t-1} + (x_t - k)) on per-date mean
    lift x_t in date order, alarm when S_t < -h. Reference k = half the edge the ranker was switched on with
    (`oos.lift` / 2), h set so a ranker with exactly its tested edge would false-alarm about once in ~4 years of dates
    (calibrated by resampling its own test dates with replacement, fixed seed; no new data). Run (a) over the
    walk-forward test (backtest view: when, if ever, it would have alarmed) and (b) over real-time graded calls since
    `since` with 90-day outcomes (live view; empty until mid-March 2027). Stored in kv `research:ranker` as
    `luck.decay` and `skill.ranker.cusum` {s, h, k, alarm_date, n_dates}.
  - Brain page (`BrainPage.jsx`, luck card + ranker card): one line, e.g. "Is the edge fading? Its lead shrank in every
    stretch (2.3% → 0.7%); trend -1.0% a year (t -1.9): not yet clear." and, once live, "Real-time alarm: none
    (n dates)" or "Alarm on <date>: its real-time edge looks gone." Wording descriptive.
  - Tests: planted steady edge → slope ~0, no alarm at the calibrated h; planted edge that goes to zero halfway → alarm
    after the change, not before; dates only in order, outcomes only once graded (no look-ahead).
- **How we'd know it worked:** in the backtest view, the alarm fires on planted breaks and rarely on resampled steady
  edges (false-alarm rate near the calibration); on our data it tells Murad whether today's 2.3 → 0.7% slide is a
  trend (|t_nw| >= 2) or noise, and the live view gives a dated alarm months before 300 calls / 30 days would.
- **Risks:** a decay slope over 4-8 blocks of ~100 dates each is noisy; say "not yet clear" below |t_nw| 2. A CUSUM
  alarm is a flag for a human, not a switch: making it veto the ranker would change activation rules (Murad's call).
  Market regimes can mimic decay (the last stretch, Feb-Jul 2026, was weak for the old app too), so show the app's
  own trend beside the ranker's. No look-ahead (closes and grades in date order only), no real-money effect.

## 2026-12-06 — "Same yardstick before and after launch": grade practice and real-time calls on the same return basis
- **Area:** brain (grading honesty, data quality). Proposal only: no change to `_passes`, `fit_production`,
  `live_veto` or ranker v2's activation rules. Any switch of the official grade is Murad's call via
  docs/brain_upgrades.md.
- **Status:** built 2026-12-08, commit "Same yardstick: total-return grades beside price-only ones" (Builder). Built as sketched, with these differences: the dividend part comes from a second, split-only fetch of the same bars (`market.dividend_ratio` = all-adjusted / split-only close per date, refused unless both agree on the latest close); practice calls take TR straight from the history (entry date close to eval close), real-time ones scale the raw entry by the split factor and that ratio on the entry date (SPY likewise from `spy_entry`); the backfill is its own daily phase ("tr", 250 tickers a night, ~2,200 in all); the Brain page shows "Same yardstick?" for our #1 (lead and S&P hit rate both ways, same calls) and the most the lead moves for the other ways shown, not a column for every rule. `live_veto` and the official grade still read price-only `dir_excess`.
- **Problem:** the brain grades two kinds of calls with two different yardsticks, by accident of where the prices come
  from. `market.daily_closes` asks Alpaca for `"adjustment": "all"` (split *and* dividend adjusted), so:
  - **Practice calls** (`seed_backfill`, all 23,279 of today's 90-day grades, the whole walk-forward test): the entry
    price comes from that adjusted history (`engine` -> `market.price_on(as_of)`) and so does SPY's entry
    (`grader`: `market.price_on("SPY", entry)` when `spy_entry` is empty). Dividends paid between entry and grading are
    folded into the history, so these grades are roughly **total return vs total return** (both sides).
  - **Real-time calls** (19,719 graded at 7 days and 4,142 at 30 days since Oct 28; first 90-day grades due about
    Jan 26, 2027): the entry is a raw live price (`latest_price`, and `spy_entry` = SPY's live price), and the exit is
    the latest close, which no later dividend has adjusted yet. These grades are **price change vs price change**.
  - The gap is each stock's dividend yield minus SPY's (~1.2% a year), over the hold: about -0.5% for a 3.2%-yield
    stock over 90 days (and +0.3% for a no-dividend growth stock), the same size as the edges we argue about (ranker v2
    was switched on at +1.39% out of sample). It is not noise: it systematically favors growth names over payers in
    real-time grades only. So "Does it hold up in real time?", the Brain page's live hit rate and, from late January,
    `live_veto` (300 real-time calls at 90 days vs the practice-tested edge) would compare a total-return backtest with
    a price-only live score; if ranker v2 leans to low-yield momentum/volatility names, live will look better than it
    should, and the reverse for a rule that picks payers. Polish flagged the dividend side of this on 2026-12-06
    (agent_handoff, "S&P comparison is price-only on both sides"), for Portfolio only; grading was left open.
- **Evidence / sources:**
  - GIPS (CFA Institute), Guidance Statement on Benchmarks for Firms: benchmark returns "must be total returns", and it
    "can be misleading to compare a ... return that includes income" with a benchmark that leaves income out; a
    price-only benchmark may only be shown in addition, labeled:
    https://www.gipsstandards.org/wp-content/uploads/2023/08/gs_benchmarks_firms.pdf
  - Total return vs price index (why the two differ and by how much over time):
    https://en.wikipedia.org/wiki/Total_return_index ; dividends' share of S&P 500 returns by decade:
    https://www.nasdaq.com/articles/how-much-sp-500s-return-actually-came-dividends-vs-price-appreciation-decade
  - Hartzmark & Solomon (2019), "The Dividend Disconnect", Journal of Finance 74(5): investors treat dividends and
    price changes as separate things and judge performance on price changes alone, which misjudges payers. A practice
    app that teaches honest grading should not make the same slip:
    https://econpapers.repec.org/RePEc:bla:jfinan:v:74:y:2019:i:5:p:2153-2199
- **Build sketch (size M):**
  - `backend/v4/grader.py`: for each graded checkpoint also store `ret_tr` / `spy_ret_tr` / `dir_excess_tr`: the
    stock's and SPY's return from the entry date's close to the checkpoint close **within one fetched history** (both
    ends read from the same `daily_closes` call, so any dividend adjustment cancels consistently and both sides are
    total return), with the entry close on the entry date (practice) or, for real-time calls, the raw entry scaled by
    the history's adjusted/raw ratio on the entry date (`split_factor` already does this for splits; extend the
    ratio to "split and dividend" when `adjustment=all` and `adjustment=split` closes are both at hand). Price-only
    `ret` / `dir_excess` stay as they are. New nullable columns in `outcomes` (`db.py` migration list, same pattern as
    `spy_entry`).
  - A one-off backfill of `dir_excess_tr` for existing outcomes (closes only, chunked like `research.enrich`, never a
    long scan; ~47k rows across checkpoints).
  - `research.run` and the Brain page "real time" panel: report each method's lift on both bases side by side
    (`lift_tr`, reporting only), and a one-line "grading basis" note on the Brain page. If the two disagree by more than
    a rounding error for ranker v2, that is exactly what Murad needs to see before late January.
  - Tests: a dividend paid mid-hold moves `dir_excess_tr` by the yield gap and leaves `dir_excess` unchanged; practice
    and real-time copies of the same call (same dates) get the same `dir_excess_tr`; no closes after the checkpoint
    are read.
- **How we'd know it worked:** for practice calls `dir_excess_tr` ~ today's `dir_excess` (mean gap near zero); for
  real-time calls the gap per call tracks (stock yield - SPY yield) x days / 365; ranker v2's live and practice edges
  are then on one yardstick when the first real-time 90-day grades land.
- **Risks:** Alpaca's adjusted series is rebuilt after each ex-date, so storing both ends from one fetch matters
  (mixing fetches reintroduces the drift). Switching the *official* grade to total return would shift every stored
  result slightly and is Murad's call; this proposal only adds a column and reports it. Practice-trade Portfolio math
  stays price-only on both sides (Polish/Builder choice) and is untouched. No look-ahead, no real-money, no gate change.

---

## 2026-12-07 — "Same inputs live as in testing": a nightly training/serving skew check on the ranker's features
- **Area:** brain (data quality, honesty of the real-time checks). Proposal only, reporting only: no change to
  `_passes`, `fit_production`, `live_check` / `live_veto` or ranker v2's activation rules.
- **Status:** built 2026-12-07, commit "Brain page: same inputs live as in testing?" (Builder). Built as sketched, with these differences: samples 60 recent real-time *calls* (all their ideas, up to 400 picks) rather than 150 picks, so the #1 can be re-picked; the practice-way reference is the last close that was final when the call was made (that day from 4pm New York, else the day before), not always the day before entry, so after-close calls are not flagged for reading their own close; an input that only matches the later fill (research.enrich, day before entry) is counted apart as "filled later"; placeholder shares were not added (already rare, Dec 7 SQL). Runs as its own phase of the daily grading job ("skew").
- **Problem:** every rule and model is tested on features computed one way and run live on features computed another
  way, and nothing checks that the two agree.
  - Practice calls (the whole walk-forward test) get their features from `market.features(ticker, as_of)` with
    as_of = that day's close. Real-time calls get theirs from `engine` at the moment of the call with
    `as_of = market.today()`: `daily_closes` asks Alpaca for daily bars up to now, so during market hours the
    in-progress day may be in the history, and mom20, max5, rskew (the live rule's own input), vp_* and rvol would then
    read a partial day that no practice call ever saw. Whether Alpaca's IEX feed returns that bar mid-session is exactly
    what the check would measure; today nothing does.
  - Inputs added later are back-filled for real-time picks as of the day *before* entry (`research._enrich_as_of`,
    deliberately, to avoid look-ahead), while the inputs the engine stored at call time are as of the call day. So one
    real-time pick can mix two as-of dates across its features. Since Dec 4, `live_check` and `realtime_scores` (the
    real-time proof a ranker or fixed rule must pass) read these mixed rows.
  - This class of problem has already bitten once without any alarm: on Dec 4 the Builder found that all 3,399
    real-time picks graded at 30 days (and 45-71% of those graded at 7) lacked ~20 features, so the real-time checks had
    been scoring every model with those inputs stuck at the belief average for weeks (docs/research_ideas.md /
    research.py comment above `REALTIME_ENRICH_DAYS`). Today (read-only SQL, picks entered since Nov 16) placeholder
    values are rare (beta exactly 1.0 on 32 of 14,128 real-time picks, ldvol 15.0 on 58, amihud 0.0 on 59), so the
    missing-value side is fixed; the computed-differently side has never been measured.
  - It matters in late January: `live_veto` will judge ranker v2 on its first 300 real-time 90-day calls. If live
    features are systematically different from tested ones, a real edge could be vetoed, or a fake one kept, for a
    reason that has nothing to do with markets.
- **Evidence / sources:**
  - Breck, Cai, Nielsen, Salib & Sculley (Google, IEEE Big Data 2017), "The ML Test Score: A Rubric for ML Production
    Readiness and Technical Debt Reduction": monitoring tests "Training and serving features compute the same values"
    (training/serving skew, because the code that makes features at training and at serving time differs) and "Data
    invariants hold in training and serving inputs": https://research.google/pubs/pub46555/ ; checklist copy:
    https://gist.github.com/thinkhy/b5e79c55a0db61d2fc8243528b603115
  - Google ML crash course, production ML monitoring (training-serving skew, schema and distribution checks on live
    inputs): https://developers.google.com/machine-learning/crash-course/production-ml-systems/monitoring
- **Build sketch (size S-M):**
  - `backend/v4/research.py`: `serving_skew(sample=150)`, run once a day from the existing daily job (not hourly; a
    few hundred `daily_closes` calls, cached per ticker). Take a random sample of real-time picks entered in the last
    14 days (one small indexed query on `entry_date`, LIMIT, no scans). For each, recompute the features the way a
    practice call gets them: `market.features(ticker, entry_date - 1 trading day)` (the last close before the call,
    the same as-of `_enrich_as_of` uses). Compare with the stored `features.num`, per key in `research.FEATS`.
  - Store in kv `research:skew`: per feature, the share of picks whose stored value differs beyond a tolerance
    (|diff| > 1e-6 x scale), the median and 90th-percentile absolute difference in units of that feature's cross-belief
    sd, and a short list of example pick ids; plus "#1 agreement": the share of sampled calls where the live
    ranker's #1 (`score_candidates`) is the same with stored and recomputed features. Also each feature's
    placeholder share (value equal to its `NEUTRAL` fill) on real-time vs practice calls, the data-invariant half.
  - Brain page, under "Does it hold up in real time?": one line, e.g. "Live inputs match tested inputs on 97% of
    checked picks; the #1 would be the same on 99% of calls", or naming the worst feature when it doesn't. HQ health
    status can show the same number.
  - Tests: a pick stored with a partial-day mom20 is flagged and a clean one isn't; recompute never reads closes after
    the pick's entry date; the job reads at most `sample` picks.
- **How we'd know it worked:** the first run gives a number we don't have today. If #1 agreement is near 100% and
  feature differences are tiny, the real-time checks can be trusted as they are (and the Brain page can say so). If a
  feature like mom20 or rskew differs on many picks, the Builder can decide, before the late-January `live_veto`,
  whether the engine should compute features as of the last close (as practice does), and the brain upgrade log gets a
  measured reason instead of a guess.
- **Risks:** extra Alpaca calls once a day (bounded by the sample; the bars cache absorbs repeats) and some memory on a
  512Mi job (150 picks x one history each, freed per ticker). Recomputed values can differ for a harmless reason
  (Alpaca re-adjusts history after splits and dividends), so the report should separate "small, proportional across
  the whole history" from "differs only in the latest days". Reporting only: changing how live features are computed
  would change live picks and is a separate decision for Murad / the Builder. No look-ahead, no gate change, no
  real-money path.

## 2026-12-10 — "How much of that lead is likely real?": shrink each research rule's lift toward the pack (empirical Bayes)
- **Area:** brain (honesty of the research numbers; reporting only).
- **Status:** built 2026-12-10, see git log "Likely size" (phase 1: one grand mean; skips provisional rules; phase 2
  themes and the no-mirrors variant not built).
- **Problem:** the research leaderboard reports each rule's lift as measured, and the best rows are the ones luck helped
  most (the winner's curse). The luck bar, PBO and time blocks say *whether* a rule passes, but no number says *how big*
  its lead probably is. Rough check on the 2026-12-09 22:59 UTC run (41 fixed rules plus the no-look-ahead app row,
  n=2,703 calls each, se = lift / t_nw): the lifts spread with variance 5.4e-5, of which 3.5e-5 is what sampling noise
  alone would produce, so the true spread across rules is only about ±0.44 pts (tau). A plain normal-normal empirical
  Bayes estimate then keeps only ~45-50% of each top rule's lead: "avoid right-skewed stocks" +1.45% -> about +0.69%,
  illiquidity +1.21% -> +0.63%, high vol +1.05% -> +0.52%, intermediate momentum +1.03% -> +0.53%. That is the number
  a user or Murad should expect if the live #1 followed that rule, and it is not on the Brain page today.
- **Sources:** Efron & Morris (1975), "Data analysis using Stein's estimator and its generalizations", JASA 70(350)
  (the method). Chen & Zimmermann (2020), "Publication Bias and the Cross-Section of Stock Returns", Review of Asset
  Pricing Studies (empirical Bayes across 156 published predictors: bias-adjusted returns ~12% below in-sample):
  https://www.federalreserve.gov/econres/feds/publication-bias-and-the-cross-section-of-stock-returns.htm . Jensen,
  Kelly & Pedersen (2023), "Is There a Replication Crisis in Finance?", Journal of Finance (Bayesian hierarchical model
  that shrinks each factor's alpha toward its theme's mean; 13 themes; replication rate 82%):
  https://nber.org/system/files/working_papers/w28432/w28432.pdf . Our sample is far noisier than theirs (2 years of
  overlapping 90-day calls, not 50 years of monthly returns), which is why our shrink is ~50%, not ~12%.
- **Build sketch (S-M):**
  - `backend/v4/research.py`: new `shrink_lifts(results)` called at the end of `run()`. Uses the fixed rules plus "app,
    no look-ahead" (not the look-ahead "app (current #1)", not the learned models or mixes, which are fitted on the same
    data and would double count). For each: lift and se_nw = |lift / lift_t_nw| (skip |t_nw| < 0.05). mu = mean lift,
    tau2 = max(0, var(lift) - mean(se_nw^2)) (method of moments), B_i = tau2 / (tau2 + se_i^2), shrunk_i = mu + B_i x
    (lift_i - mu). Store `out["shrink"] = {"mu", "tau", "n_rules", "rules": {name: {"lift_eb", "keep": B_i}}}` and
    `lift_eb` on each result row. Pure arithmetic over ~45 numbers: no memory or SQL cost.
  - Phase 2 (M), as in Jensen-Kelly-Pedersen: shrink toward a theme's mean instead of one grand mean, themes fixed by
    hand in a dict (momentum, lottery/skew, liquidity, low-risk, volume, MuLine/VP), with a second tau across themes.
  - `frontend/src/lib/luck.js` + Brain luck card: one line under the leader, e.g. "Its measured lead is +1.45 pts; after
    allowing for luck across the 42 ways we tried, expect about +0.7." Plus a test in `luck.test.mjs`.
  - `backend/v4/methods.py` / MethodsPage: one sentence that the Brain page shows a luck-adjusted size.
  - Tests: planted data where all rules have zero true lift (shrink ~100%, lift_eb ~ mu) and where one rule has a big
    true lift with small se (keep ~1).
- **How we'd know it worked:** the shrunk lift predicts what a rule does next better than the raw lift. Check with the
  existing real-time scores (`realtime_scores`, ~Jan 26 for the first 90-day grades) and the CSCV splits: on each PBO
  split, compare out-of-sample lift with in-sample raw vs in-sample shrunk; the shrunk one should have lower squared error.
- **Risks:** rules are correlated (near-copies and mirror pairs like high vol / low vol), which the plain model treats
  as independent; mirror pairs inflate the spread and so make the shrink too mild, so report a variant without the
  "low vol"/"near highs"-style mirrors beside it. The estimate of tau is itself noisy with ~45 rules. Strictly reporting
  only: `_passes`, `fit_production` and any gate keep reading the raw lift and plain t; changing that is Murad's call.
  Never shown as a forecast of a user's returns.

## 2026-12-11 — "How many independent stretches back this?": a block t-test that can't be fooled by a few call days
- **Area:** brain (honesty of the research and real-time numbers; reporting only).
- **Status:** built 2026-12-11, commit "Brain page: how many separate stretches back each lead (block t-test)" (Builder).
  Built as sketched, with these differences: stretches are fixed window-long bins from the first call date (a stretch
  under 10 calls joins its neighbour), not "at least one window apart"; the forward test (brain._forward) carries the
  stretch count too; shown for today's #1 in the luck card, under the live forward test, and in the real-time "too
  early" line; no per-rule column. `lift_diff_t_nw` got the same floor.
- **Problem:** the overlap-honest t (`_se_overlap`, Newey-West in calendar time) only works when the calls span many
  grading windows. When they span less than one window it doesn't shrink the t, it blows it up: the residuals sum to
  zero and every pair of dates gets a weight near 1, so the variance cancels. Live numbers today:
  - `ranker:v2.live` (the real-time proof the live rule passed): 1,553 calls on 14 call days (Oct 28 - Nov 10), graded
    at 30 days, so every call shares most of one 30-day market path. Stored: the rule `lift_t` 7.37, `lift_t_nw`
    **30.93**; the app `lift_t` 2.68, `lift_t_nw` 8.04. `research._metrics` has no floor (brain.py's scorecard and
    `realtime_store` do, after the Nov 17 "t -3.5 vs -0.1" case).
  - `/v4/brain` `skill.realtime.by_days.30`: same 14 days, 1,561 calls; `lift_t_nw` 40.98 for low dollar volume, 17.88
    for avoid right-skewed stocks, -24.55 for exponential-regression momentum. The page shows the floored plain t
    (9.42, 7.38, -6.69) under "too early", but even the plain t treats 1,561 calls as independent when they are about
    one market stretch.
  - On the 90-day research, the floor isn't the issue but the stretch count is: test calls run 2024-12-03 to 2026-07-24,
    about 6-7 non-overlapping 90-day windows. A t-test across the 4 time blocks already stored (Ibragimov-Müller, below)
    gives the live rule "avoid right-skewed stocks" block lifts +2.50 / +1.18 / +2.48 / -0.39% -> t **2.11** on 3 df
    (5% bar 3.18: not significant), against its t_nw 2.90 and plain t 4.96; "illiquidity premium" +0.96 / +1.49 /
    +0.67 / +1.73% -> t **5.01** (clears). Different story from the ranking by plain t.
- **Sources:** Ibragimov & Müller (2010), "t-Statistic Based Correlation and Heterogeneity Robust Inference", Journal
  of Business & Economic Statistics 28(4), 453-468: https://collaborate.princeton.edu/en/publications/t-statistic-based-correlation-and-heterogeneity-robust-inference/
  (slides: https://www.princeton.edu/~umueller/tstat_slides.pdf). Split the data into q roughly independent groups,
  estimate in each, and run a plain t-test on the q estimates with q-1 degrees of freedom; valid (conservative at 5%)
  even with heavy dependence inside groups and different variances across them, for q as small as 2. Cameron & Miller
  (2015), "A Practitioner's Guide to Cluster-Robust Inference", Journal of Human Resources 50(2), 317-372:
  https://econpapers.repec.org/RePEc:uwp:jhriss:v:50:y:2015:i:2:p:317-372 (with few clusters, cluster-robust errors are
  biased down and over-reject; use small-sample corrections and t(G-1) critical values).
- **Build sketch (S):**
  - `backend/v4/research.py`: `_block_t(lift, dts, window)` = cut the calls into consecutive stretches at least one
    grading window apart in call date (each stretch's calls are graded over market days mostly not shared with the next),
    q = number of stretches; if q >= 2: block means, t = mean / (sd / sqrt(q)), df = q - 1, two-sided p from Student t
    (scipy is already installed; else a small table). `_metrics` adds `lift_t_im`, `im_q`, `im_p` (and the same for
    lift_adj) beside lift_t_nw. With q < 4, add `im_note: "too few independent stretches"`.
  - Same floor `_metrics` lacks: `se_h = max(se_h, se_p)` and `overlap_floor`, exactly as brain.py and realtime_store,
    so stored `lift_t_nw` can never exceed the plain t (fixes `ranker:v2.live`'s 30.93).
  - Brain page (`frontend/src/lib/luck.js`, `BrainPage.jsx`): one line in the luck card and the real-time card, e.g.
    "Backed by 6 separate 90-day stretches: t 2.1 across them (needs about 2.6 with 6)." and for 30-day real-time
    calls "All 1,561 calls fall in one 30-day stretch: too early to tell, whatever the t." Tests in luck.test.mjs.
  - `methods.py` / MethodsPage: one sentence on what a "separate stretch" is.
  - Tests: planted data with 1,500 calls on 14 days sharing one random market shock per call (true lift 0): plain and
    NW t must not reach 3 in most seeds, IM must report q = 1 / too few; and planted data with a real lift over 8
    stretches: IM t clears.
- **How we'd know it worked:** no stored t_nw above the plain t; a Monte Carlo in the tests (shared shock per date,
  zero true lift) rejects about 5% of the time with IM vs far more with plain t on few dates; and as real-time 90-day
  grades arrive (~Jan 26), rules flagged "few stretches" are the ones whose leads move most.
- **Risks:** with q = 4-7 the test has low power, so a true edge may read "not yet" for a long time; that is the honest
  answer, but say it in words, not as a failure. Stretch cut points are a choice; fix the rule (window-length gaps) and
  don't tune it. Strictly reporting only: `_passes`, `fit_production`, `live_check` and the luck bar keep reading what
  they read today. Whether the rule-activation proof should require q >= some number of stretches is Murad's call via
  docs/brain_upgrades.md, and only in the stricter direction.

## 2026-12-12 — "Early reads flip": show how often a call that's behind (or ahead) after a week ends the other way
- **Area:** app (learning loop; My beliefs and the practice Portfolio). Information only.
- **Status:** built 2026-12-12, commit "My beliefs: say how often early reads ended the other way". Built on My beliefs (under the live chip, and in the graded-check box). Portfolio line on share positions: built 2026-12-13, commit "Portfolio: early-read line on share positions held under 90 days".
- **Problem:** every call shows a live chip from day one ("✓ Your call is playing out" / "Not playing out yet", with
  "x% vs S&P"), and early graded checks add only "An early read: your call is judged at the 90-day check." Nothing
  says how little an early read predicts. The app's own grades show it predicts little (read-only query on `outcomes`,
  2026-12-12, all 23,279 picks graded at both the 7-day and 90-day checks; pick level, mostly the app's practice calls):
  - after **7 days**, 49.2% of picks trailed the S&P in their called direction; **43.6% of those** (21.5% of all) were
    ahead at 90 days, and 40% of those ahead at 7 days ended behind (20.3% of all). The 7-day and 90-day excess returns
    correlate only 0.25.
  - after **30 days**, 48.5% trailed; 31.8% of those (15.4% of all) were ahead at 90 days. Even picks more than 5 pts
    behind at 30 days (23.8% of all) ended ahead 22.7% of the time.
  A person who checks the chip daily sees a coin-flip-like signal and is pushed to judge (and, in practice, to sell)
  long before the call is graded.
- **Sources:** Benartzi & Thaler (1995), "Myopic Loss Aversion and the Equity Premium Puzzle", Quarterly Journal of
  Economics 110(1), 73-92: https://ideas.repec.org/a/oup/qjecon/v110y1995i1p73-92..html (NBER w4369:
  https://www.nber.org/papers/w4369): loss-averse investors who evaluate often feel more losses and take less risk than
  their horizon warrants. Gneezy & Potters (1997), "An Experiment on Risk Taking and Evaluation Periods", QJE 112(2),
  631-645: https://ideas.repec.org/a/oup/qjecon/v112y1997i2p631-645..html (PDF:
  https://Rady.ucsd.edu/_files/faculty-research/uri-gneezy/evaluation-periods.pdf): people given frequent feedback bet
  less and earned less than people given the same bets with infrequent feedback. Haigh & List (2005, Journal of Finance
  60(1)) find the same, more strongly, in professional traders. The fix the literature points to is not hiding results
  but framing them at the horizon that matters: show early moves next to how often they reverse by the real check.
- **Build sketch (S):**
  - `backend/v4/baserate.py` (beside the outside-view cells, same call-level unit as `belief_right` / `YourSpot`, not
    pick level): a nightly cell per direction x early check (7, 30) x final check (the call's own checkpoint, usually 90):
    n, share behind early, share of those ending ahead, share ahead early ending behind, correlation; cells under 100
    calls hidden, like the base rate. Stored in kv (e.g. `baserate:flip`), served with the existing base-rate route.
    Uses only grades already made (no prices, no look-ahead: both checks are already graded outcomes).
  - `frontend/src/components/MyCallsPage.jsx`: under the "playing out / not yet" chip while the call is before its own
    check, one grey line, e.g. "Early read. Of 1,840 bullish calls behind the S&P after a week, 44% finished ahead at 90
    days." `YourSpot`'s "An early read" line gets the same number for its checkpoint. `PracticePage.jsx`: the same line
    on share positions held under 90 days (the stock's own call cell if the trade came from a call, else the overall cell).
  - `lib/` helper + `.test.mjs` for the wording; Methods page sentence; What's new line.
  - Backend test: planted outcomes where early and final are independent -> ~50% flip; perfectly persistent -> 0%;
    cells under 100 calls hidden.
- **How we'd know it worked:** the line appears on open calls with real counts; in the "After you sold" tally (built
  2026-12-04), the share of practice trades sold within 30 days of opening, and of losers sold before their call's
  check, falls over the following weeks (compare 4 weeks before and after; descriptive, small n, so read loosely).
- **Risks:** must not read as "hold your losers" (the opposite bias, the disposition effect, which "After you sold"
  already shows): state both directions (behind-to-ahead and ahead-to-behind) every time, and no advice. Pick-level
  numbers above mix in practice/seed calls; the built version should use calls, and say "calls like it: mostly the
  app's practice calls" as `YourSpot` does. Reporting only: nothing feeds ranking, research gates, grading or real money.

## 2026-12-13 — "Which prices are we grading on?": an IEX-vs-consolidated (SIP) check on the daily bars, then a switch if it matters
- **Area:** brain (data quality: grading, features, every research result). Proposal only. Measurement first; the
  switch is a separate decision for Murad. No change to `_passes`, `fit_production`, ranker v2's activation rules or any
  real-money path; no paid data plan.
- **Status:** check built 2026-12-13, commit "Methods: nightly IEX-vs-official-close check (feedcheck)" (Builder). Built as
  sketched (`backend/v4/feedcheck.py`, phase "feedcheck" of the daily grading job, also on web start when the report is
  over 20 h old; kv `feedcheck:v1`; paragraph on /methods "Where prices come from"), with these differences: sample is the
  20 most-picked tickers of the last 45 days + 20 others by a fixed hash, plus SPY; grades are re-read close to close
  from each feed (entry-date close to check-date close), not re-graded the grader's way, so "would change side" isolates
  the feed; features compared are beta and volatility only (the volume share is reported directly). If SIP is refused
  the last good report is kept with `last_error`. The switch stays Murad's call. Side note: the "extreme" movers betas
  are not a data error: Trefis reports WMT -0.06 (year to Nov 16) and MU 3.39 (year to Nov 12), the same as ours.
  Live report (Dec 13, 21:04 UTC, all 7,754 grades of the last 30 days for the 40 tickers): median close gap 2.3 bps
  (p95 12.4; thin names p95 60), beta gaps median 0.01, but 91 grades (1.17%) change side, median move 0.04 pts: above
  this proposal's ~0.5% bar, so near-tie grades do depend on the feed. The switch stays Murad's call (status file).
- **Problem:** every grade, feature and research number is built from Alpaca daily bars on the **IEX** feed (live
  `/v4/methods` says `stock_feed: "iex"`; `market.daily_closes`, `daily_volumes`, `benchmark.py` all default to it).
  IEX is one exchange among ~16:
  - **Volume is a small slice.** Alpaca's own example (AAPL, 2023-09-29): IEX 923,134 shares vs 51,861,083 consolidated,
    about 1.8%. Our stored `ldvol` (log mean daily dollar volume) for V on Dec 10 is 18.54, i.e. ~$112M a day, against
    roughly $2B+ on the consolidated tape. Every volume input (rvol, vp_*, amihud, cvvol, ldvol, co, ear's volume spike,
    atv, cgo) reads IEX's slice, which for thin names can be a handful of trades a day.
  - **The close is IEX's last trade, not the official close.** Same example: IEX close 171.29 vs consolidated 171.21
    (about 5 bps). The official close is set in the listing exchange's closing auction, which IEX's bar doesn't see. For
    a liquid name that's small; for a thin small cap the last IEX trade can be minutes or hours old, and a call graded
    on it can be on the wrong side of a near-tie (the "early reads flip" numbers show many calls sit near zero).
  - Three sessions have already flagged it without a way to settle it: the Polish agent (Dec 6, polish_log) on betas
    that look stretched (stored beta V 0.33, MA 0.28, LLY 0.29 on Dec 10; KO -0.21 and JNJ -0.04 on Dec 11), idea 15's
    note that stale IEX closes for thin names would themselves look like "price delay", and "worth an IEX-vs-SIP look"
    in agent_handoff (Dec 6) and polish_log; on Dec 13 the Polish agent flagged stored movers betas (WMT -0.01,
    COST -0.18, MU 3.48). Nobody has measured it.
- **Source(s):** Alpaca Market Data FAQ (IEX vs SIP daily bars side by side; SIP history is available without a
  subscription when the query's `end` is at least 15 minutes old): https://docs.alpaca.markets/docs/market-data-faq .
  ML practice: data used to
  grade and train should match the data of record; the 2026-12-07 "same inputs live as in testing" check (built) covers
  live-vs-practice skew, not source quality.
- **Build sketch (S for the check; M for a switch):**
  - Check (S): `backend/v4/feedcheck.py`, one phase of the daily grading job (like "skew"): ~40 tickers sampled from the
    last month's picks (thin and liquid, SPY included), daily bars from both feeds for the last ~300 sessions with
    `end` = now minus 20 minutes. Report: median and 95th-percentile |close difference| in bps, share of sessions with
    an IEX bar missing, median IEX/SIP volume ratio; the same features (beta, vol60, max5, rskew, ldvol, rvol) on both
    feeds; and for the sample's 90-day outcomes graded in the last month, the share whose `dir_excess` changes sign
    and the mean absolute change. Stored in kv `feedcheck:v1`; a line on the Methods page ("Prices: closes from IEX
    differ from the official close by a median of x bps; y% of grades would change side"). Read-only toward everything
    else. Test with planted bars for both feeds.
  - Switch (M, only if the check says it matters; Murad's call): `ALPACA_HISTORY_FEED=sip` read by `daily_closes` /
    `daily_volumes` / `benchmark` with `end` 16+ minutes old (live quotes stay IEX). Grades already made stay as they
    are, with the switch date recorded; volume-level features would need a one-time re-enrich (levels change ~20x,
    within-belief z-scores much less) and the skew check watched for a week.
- **How we'd know it worked:** the check runs nightly and answers the open question with numbers. If the median close
  gap is a few bps and under ~0.5% of grades change side, we write that on the Methods page and close the three notes.
  If thin names show large gaps or many flips, the switch is justified, and afterwards the feedcheck gap reads ~0.
- **Risks:** SIP history without a subscription requires `end` 15+ minutes old; a call without it fails, so the code
  must set it (and fall back to IEX, flagged, if SIP is refused). Twice the bar requests for the sample (keep it small;
  512Mi jobs). A switch changes feature levels mid-stream: training/serving skew until re-enriched, so never switch
  without the re-enrich and a note in brain_upgrades. Nothing here changes grades retroactively.

## 2026-12-14 — "Settled yet?": an always-valid range on the live rule's real-time lead, so nightly re-checks can't fool us
- **Area:** brain (honesty of the live proof). Proposal only, reporting only. No change to `_passes`, `fit_production`,
  `live_check`'s `ok`, `live_veto`, ranker v2's activation rules or any real-money path.
- **Status:** built 2026-12-14, commit "Brain page: Settled yet? an always-valid range on the live rule's real-time lead" (Builder). Built as sketched (`research.conf_seq` / `gap_cs`, `live_check` stores `gap_cs`, `brain._live_summary` passes it, Brain page line via `lib/settled.js`), with these differences: no range under 5 units (a zero-gap simulation crossed 0 in 15% of runs from 2 units); "settled" is read on 30-day stretches only, and the per-date range is shown with a note that it is if anything too narrow; the 7-day preview was not changed.
- **Problem:** the real-time proof that keeps ranker v2's rule live is a point comparison re-run every night, and the
  numbers shown beside it look far more certain than they are.
  - `research.live_check` sets `ok` when the rule's mean excess on graded real-time calls is >= the app's #1 on the same
    calls (`mm.avg >= am.avg`), with no error bar, and it is re-checked at every refit (kv `ranker:v2.live.checked_at`).
    Looking at a running comparison every day and acting on the first look that crosses a line is the "peeking"
    problem: fixed-sample p-values and intervals stop meaning what they say (Johari, Pekelis & Walsh). Here it cuts both
    ways: a genuinely better rule gets vetoed on the first unlucky night, and a lead that crosses zero by chance reads as proof.
  - The live record today (kv `ranker:v2.live`, Dec 13 23:45 UTC): **1,701** graded 30-day calls, rule **+1.98%**
    vs the app's #1 **+0.85%**, lift t **7.68** and t_nw **7.68**, n_eff **1,701**. But those calls sit on only
    **15 call dates, Oct 28 to Nov 11**: one 30-day market stretch. `overlap_floor` is true, i.e. the overlap-honest
    error couldn't be measured and fell back to the plain one, so t_nw and n_eff are not overlap-honest here; the
    block t-test has `im_q` = 1 stretch. The paired gap (rule minus app's #1, same calls) has no interval at all.
    The Brain page and weekly notes quote these as "real-time proof" (brain_upgrades Dec 10-13).
  - The live rule's own first grades land from Dec 15, and the weekly session will be reading them daily: the moment
    repeated looks matter most.
- **Source(s):**
  - Johari, Pekelis & Walsh, "Always Valid Inference: Bringing Sequential Analysis to A/B Testing" (Optimizely; Operations
    Research 2022): https://arxiv.org/abs/1512.04922 — with continuous monitoring, standard p-values and confidence
    intervals become "wholly unreliable"; always-valid p-values / intervals stay valid whenever you stop.
  - Howard, Ramdas, McAuliffe & Sekhon, "Time-uniform, nonparametric, nonasymptotic confidence sequences", Annals of
    Statistics 49(2), 2021: https://projecteuclid.org/journals/annals-of-statistics/volume-49/issue-2/Time-uniform-nonparametric-nonasymptotic-confidence-sequences/10.1214/20-AOS1991.short
  - Waudby-Smith, Arbour, Sinha, Kennedy & Ramdas, "Time-uniform central limit theory and asymptotic confidence
    sequences": https://arxiv.org/abs/2103.06476 — a CLT-style confidence sequence (Gaussian-mixture boundary,
    mean +/- sigma * sqrt(2(t rho^2 + 1) / (t^2 rho^2) * log(sqrt(t rho^2 + 1) / alpha)), with t samples and a tuning
    rho; check the exact form against the paper before coding). This is the standard tool behind "always-valid" A/B
    dashboards (e.g. Eppo, Optimizely's stats engine).
- **Build sketch (S-M):**
  - `backend/v4/research.py`: a small pure function `conf_seq(x: list[float], alpha=0.05, rho=None) -> {lo, hi, mean,
    t, settled}` (asymptotic CS from Waudby-Smith et al.; rho picked once, fixed in code, for a planned ~100 units).
  - The unit is the **call date**, not the call: per date, the mean paired gap (rule's #1 excess minus the app's #1
    excess on the same calls), in date order. Dates are not independent either (30-day windows overlap), so also
    report it on non-overlapping stretches (one value per `LIVE_DAYS` window) and say which is shown; with 15 dates
    the range will be wide, which is the point.
  - `live_check` adds `gap_cs` (reporting only) next to `mix` / `app`; `ok` and `live_veto` unchanged. Same for the
    7-day preview the weekly session reads. Brain page (`luck.js` real-time block): one line, e.g. "Real-time lead
    +1.1 pts; range that holds however often we look: -0.9 to +3.1 — not settled yet (15 call days, one market stretch)."
  - `docs/brain_upgrades.md` note: what the range means, and that a future gate change based on it is Murad's call.
  - Test: simulated zero-gap stream checked after every new date for 1,000 runs: the CS excludes 0 at some look in
    under ~5% of runs, while a plain 95% CI re-checked the same way does so far more often; a real +1% gap gets
    "settled" eventually.
  - Data: only what `load(days=..., live_only=True)` already returns. No new feature, no new job (computed in the
    refit). Memory trivial.
- **How we'd know it worked:** the Brain page and weekly notes quote a range that stays honest under daily re-checks;
  when the live rule's own grades come in, the weekly session can say "settled ahead / settled behind / not settled"
  instead of reading a single number. Sanity: today's record should read "not settled" or barely settled once the
  per-stretch unit is used (one stretch), which matches the overlap_floor warning already in the data.
- **Risks:** a wide range may look like bad news; the wording must say it is about how much the record can tell, not
  about the rule. Picking the unit (date vs stretch) and rho after seeing the data would itself be peeking: fix them
  in code before the first run. The asymptotic CS is approximate with few dates; say so under ~30. Must not be wired
  into `_passes`, `live_check.ok` or `live_veto` without a deliberate brain_upgrades decision.

## 2026-12-18 — "After costs": what the #1 pick's lead is worth once you pay the bid/ask
- **Area:** brain (honesty of every lead we quote). Proposal only, reporting only. No change to `_passes`,
  `fit_production`, `live_check`, grades, picks or any real-money path.
- **Status:** built 2026-12-19, commit "Brain page: the live forward test's lead after trading costs" (Builder), for the
  live forward test. Differences from the sketch: spreads are **measured** (SIP best bid and offer at fixed midday
  moments, `backend/v4/costs.py`, table `quoted_spreads`), not estimated with Abdi-Ranaldo, whose zeroed negatives read
  too wide on liquid stocks (this note's own risk). Shown at 7 / 30 (later 90) days once 90%+ of calls have every idea
  measured. Not built: `cost` / `lift_net` per research rule (the thin-stock question), still open for anyone.
- **Problem:** every lead the app quotes is before trading costs, and the research never estimates them. /methods says
  practice trades pay no bid/ask and Close Call and option cards show theirs, but nothing under `research` or the Brain
  page does the same for the share picks. Two reasons it matters here:
  - **The real-time leads are small.** `/v4/brain` today: the #1 shown is ahead of its belief's average idea by +0.21%
    after 7 days (5,404 calls) and +0.39% after 30 days (2,470 calls). The live rule's own replay is +0.46% at 7 days and
    +1.14% at 30. A round trip costing a few tenths of a percent could take most of the 7-day figure; on a very liquid
    stock it would barely show. We can't say which, because we have not measured it.
  - **Some of the best-looking rules pick the stocks that cost most to trade.** "low dollar volume (-z_ldvol)" has the
    largest real-time 30-day lead of the rules checked for this note (+1.85%), and "illiquidity premium (z_amihud)" is
    +1.08%, one of five methods clearing the plain luck bar in practice. Both choose thin stocks by design. Since Dec 8,
    12.1% of bearish #1s were thinly traded (`ldvol` < 15, about $3.3M a day on our IEX slice) against 9.5% of the
    bearish ideas they were chosen over (bullish: 7.2% against 6.7%).
- **Source(s):**
  - Novy-Marx & Velikov (2016), "A Taxonomy of Anomalies and Their Trading Costs", Review of Financial Studies 29(1),
    104-147: https://www.nber.org/papers/w20721 . Costs reduce every strategy's profit and its statistical significance;
    most with under 50% monthly turnover keep a significant net return when designed to limit costs, few faster ones do.
  - Abdi & Ranaldo (2017), "A Simple Estimation of Bid-Ask Spreads from Daily Close, High, and Low Prices", Review of
    Financial Studies 30(12), 4437-4480: https://econpapers.repec.org/RePEc:oup:rfinst:v:30:y:2017:i:12:p:4437-4480. .
    Estimates the spread from daily bars alone; beats other low-frequency estimators against TAQ effective spreads and is
    most accurate for less liquid stocks, which is where the question is. Its edge shrinks for the largest stocks.
- **Build sketch (M):**
  - New `backend/v4/costs.py`: `spread(highs, lows, closes)`, the paper's two-day corrected estimator (close against the
    mid-range of that day and the next, negative two-day values set to 0, square root, then averaged). Take the exact
    formula from the paper's Eq. 11, not from this note. About 60 sessions ending at the pick's own date.
  - Data: daily high/low/close from the consolidated feed (SIP, as `feedcheck._bars` already requests; free when `end` is
    15+ minutes old). Not IEX: one exchange's thin high/low would misstate the spread. About 1,600 tickers: fetch in
    batches, keep one small per-ticker monthly table, never whole histories in memory (512Mi jobs). Run nightly.
  - Research: per method, `cost` = mean round-trip spread of its #1 (half in, half out), `cost_avg` = the same for the
    belief's average idea, `lift_net` = lift - (cost - cost_avg), and `avg_net` = avg - cost (the number a person would
    have kept against the S&P). Same for the real-time scores at 7 and 30 days. Show `cost_cover` (share of calls with
    an estimate) and treat the rest as unknown, never as zero.
  - Brain page: one line under the real-time record, e.g. "Trading the #1 would have cost about X% there and back, so the
    lead after costs is Y%." /methods: how it's estimated and what it leaves out.
  - Test: simulated prices with a known 1% spread come back near 1%, and wider spreads rank wider; a rule planted to pick
    wide-spread stocks shows a lower `lift_net` than `lift`; a missing estimate lowers `cost_cover`, not the cost.
- **How we'd know it worked:** every quoted lead has an after-cost figure beside it; the thin-stock rules show the largest
  drop, and SPY and mega-caps read close to zero. Check ~20 liquid tickers against live quoted spreads before showing it:
  if they read far above the quotes, report thin and liquid stocks separately or don't show the liquid ones.
- **Risks:** setting negatives to zero biases the estimate up, most for liquid stocks, so it could make the record look
  worse than it is: say "estimate", and do the check above first. It leaves out price impact, short-borrow fees on bearish
  calls and commissions, so it is not the full cost of trading. Estimates must use bars up to the pick's date only. A later
  wish to gate on `lift_net` would be a deliberate, separate decision written up in brain_upgrades.

## 2026-12-22 — "Why is the market's guess better?": a stable reliability diagram and score split for Close Call
- **Area:** brain (honesty of Close Call, and a lesson for users on what "calibrated" means). Proposal only, reporting
  only. No change to the learning gate (`min_t` 1.5, test share, min days), the starting rules, prices or grades.
- **Status:** built 2026-12-22, dc4ad68 (Builder). First live read: the gap is in sorting (DSC 0.013 vs 0.026, diff range -0.021 to -0.003), not calibration (MCB diff -0.002, range -0.009 to +0.006).
- **Problem:** Close Call says *that* the brain loses to the market's odds, not *why*, so nobody can tell what would fix
  it. `/v4/yesno/scorecard` today: 238 graded questions over 19 expiration days; Brier **0.2497** for the brain vs
  **0.2391** for the market (gain -0.0107, se 0.0031, verdict "worse"); the brain's side was right 56.7% of the time vs
  the market's 61.8%, and on the 50 questions where they disagreed the brain was right 19 times (38%). The learned
  stage tried and stayed off (test n 65, gain +0.0058, t 0.29). A Brier gap can come from two different faults with
  different cures: **miscalibration** (the brain's 60% happens 50% of the time, or it leans one way across the board:
  on the 12 newest open questions today brain_p is above market_p 10 times, by +3.3 points on average) or **poor discrimination** (its numbers
  don't sort what happens from what doesn't any better than a constant). The first is fixable by recalibrating; the
  second means the inputs carry no edge and the honest move is to say so. Users who see the "How well-calibrated are
  you?" card on My Calls also get no picture of what good calibration looks like on a real forecaster.
- **Source(s):**
  - Dimitriadis, Gneiting & Jordan (2021), "Stable reliability diagrams for probabilistic classifiers", PNAS 118(8),
    e2016191118: https://pmc.ncbi.nlm.nih.gov/articles/PMC7923594 (arXiv: https://arxiv.org/abs/2008.03033). The
    CORP approach: isotonic regression (pool-adjacent-violators) maps each forecast to a calibrated probability, with
    the bins chosen automatically, no tuning, and consistent, unlike binning-and-counting diagrams, which change shape
    with the number of bins. The mean score splits exactly as MCB - DSC + UNC (miscalibration, discrimination,
    uncertainty); for the Brier score these match Murphy's reliability and resolution terms. Resampled consistency
    bands show how far from the diagonal a calibrated forecaster could land by chance at this sample size.
  - Murphy (1973), "A New Vector Partition of the Probability Score", Journal of Applied Meteorology 12, 595-600 (the
    classic split; named for readers, not needed for the build).
- **Build sketch (S-M):**
  - `backend/v4/yesno.py`: `corp(ps, ys)` → PAV fit (numpy, ~25 lines; no new dependency), and MCB, DSC, UNC for the
    Brier score. Run it for brain_p and market_p on the same graded questions (UNC is shared). Store in the scorecard
    as `reliability: {brain: {mcb, dsc, curve}, market: {...}, n, days}` (curve = the PAV step points, a few dozen).
  - Error bars: resample whole expiration days (the scorecard already clusters by day because 15 stocks move together),
    ~500 resamples, report a 90% range for each term and for the brain-minus-market difference in MCB and in DSC.
  - Close Call page: a small reliability chart (forecast on x, what happened on y, diagonal, consistency band) for the
    brain and the market, and one sentence chosen from the numbers: "The brain loses mostly on calibration (its 60%s
    came true about X%)" or "The brain loses mostly on discrimination: its numbers sort outcomes no better than ..." or
    "Too few questions to tell" when the ranges overlap zero. /methods: two paragraphs on what MCB and DSC mean.
  - Optional later, separate decision: the same chart for the user's own "How sure are you?" calls on My Calls.
  - Test: a planted forecaster that is the truth plus a constant +0.1 shows high MCB and the same DSC as the truth; a
    constant forecaster shows DSC 0; MCB - DSC + UNC equals the mean Brier to 1e-12; PAV output is non-decreasing.
- **How we'd know it worked:** the Close Call verdict comes with a reason that matches the curve, and the next brain
  upgrade can target the right fault (e.g. if MCB carries the gap, a recalibration tested through the existing learning
  gate; if DSC does, stop tuning and say the inputs don't help). The terms should be stable from one night to the next
  (CORP's point), not jump as a few questions grade.
- **Risks:** 238 questions on 19 days is small: the bands will be wide, so the page must say "too few to tell" when they
  are and never pick a cause the ranges don't support. Questions on the same day share one market move, so iid
  bootstraps would understate the error: resample days. Reporting only: any recalibration that follows must go through
  the existing learning gate unchanged and be written up in brain_upgrades.md.

## 2026-12-24 — "Today's call": guess whether SPY closes up, flat or down, graded after the close (Murad's request)

- **Status:** waiting for Murad's OK, do not build. Planned by the Builder at Murad's request (Dec 23 evening, event
  calendar chat: "tell me how you plan to do it before you do it"). No agent should start this until Murad says yes;
  when he does, the Builder builds the first version and marks this "built <date>, <commit>".
- **The idea:** each trading day, before the open, a signed-in user picks Up, Flat (within 0.25%) or Down for SPY's
  close and may write one line on why. After the close it is graded; they see a score and streaks, so there is a reason
  to come back on ordinary days, not only on big ones.
- **Fit with what exists (checked in the code):**
  - Close Call (`yesno.py`, `/close-call`) is the same family: a question about one close, graded after it, with a
    record and an honest "is this luck?" verdict. Daily call belongs on that page, as the top card ("Today's call"),
    not as a new screen or a new bottom-nav tab. It must not reuse `yesno_calls`: Close Call is two-way, priced from
    options and opens a practice trade; this is three-way, has no trade and no price. Own table, own endpoints.
  - My calls (`/my`) is for beliefs and their picks; the daily call only gets a one-line link there later.
  - The grader (`grader.py`, 12:13 AM ET) grades picks on IEX closes; the daily call grades on SPY's official close
    instead (below), in its own small phase of the hourly job, so it's graded within about an hour of the close.
  - Push (`push.py`): there is one web push a day, "Market's open" at 9:35 AM ET, which is after the lock. A reminder
    before the lock is a later step.
  - Not a bad fit, with one change from the request: the one-line "why" stays private (shown only to its writer, never
    on a public page or in the downloadable calls, never fed to the brain), like people's beliefs today.
- **How it would work (first version):**
  - **Where:** top of `/close-call` ("Today's call: will SPY close up, flat or down?"), plus a small card on Home linking
    to it. Three big buttons, an optional 140-character line, then "Locked at 9:30 AM ET".
  - **Which day / when it locks:** the call is for the next regular session (market._is_session, the NYSE holiday list).
    It opens when the previous session's close is in (4 pm ET, or 1 pm on an early-close day) and locks at the 9:30 AM
    ET open; one call per user per session, changeable until the lock. Weekends and holidays: the card names the next
    session ("Monday, Dec 28"). With trading now close to round the clock (23/5), SPY moves before 9:30, so we store
    SPY's price when the call was made and show "SPY was already +0.4% in early trading when you called"; the grade is
    still the full day, previous close to close.
  - **Grading:** move = today's official close / previous official close - 1, from the consolidated tape (SIP daily bar,
    free once 15 minutes old; feedcheck.py already reads it). Not the IEX bars: they sit a median 2 bps and up to ~12 bps
    off the official close, enough to flip calls near the band's edge. On SPY's ex-dividend days (four a year, ~0.3%) the
    cash dividend is added back, or every ex-day would lean "down". Rounded to 0.01%: Flat if -0.25% <= move <= +0.25%,
    so an exact 0.25% is Flat; Up above, Down below. Early closes are graded the same way on the 1 pm close. If the close
    can't be read, the call stays "waiting", never guessed; a session that never happens (sudden closure) voids its calls.
  - **Score and streaks:** score = calls right / calls graded. "Days in a row" = sessions in a row with a call (a missed
    trading day breaks it; weekends and holidays don't). "Right in a row" = graded calls in a row that were right.
  - **Next to a baseline (on the same days the user called):** "always Up" and "same as yesterday's move", plus how
    often each outcome happened. Below 60 graded calls the card says "Too few calls to tell skill from luck" and shows
    the range a pure guesser could land in; after that, the user's lead over "always Up" with that range.
  - **Stored:** new table `daily_calls (id, user_id, session_date, pick up|flat|down, note, spy_at_call, made_at,
    prev_close, close, move, outcome, graded_at)`, unique on (user_id, session_date). Nothing else changes.
  - **Signed-out visitor:** sees today's question, yesterday's result ("SPY closed +0.42%: Up") and how often each
    outcome came in over the last 60 sessions, then "Create a free account to make your call". No calls without an account
    (a streak needs to know who you are).
  - **Honest wording:** "Practice only. No money, prizes or rewards. Not investment advice." on the card; /methods gets
    a short section (band, which close, dividends, baselines, luck range).
- **Later steps (each its own decision):**
  1. Reminder push at about 8:45 AM ET to people who turned alerts on and haven't called ("Today's call locks at
     9:30"), and an "you were right / wrong" push after grading. Same web push as today; opt-in only.
  2. "What everyone called": after the lock, the share of Up / Flat / Down across players (shown from 20 calls a day).
  3. The market's own odds of Up / Flat / Down from SPY's same-day options (the Close Call method), as a second
     baseline. Harder: those options have thin quotes before the open.
  4. Event of the day from MuLabs Event Radar ("Today: CPI at 8:30 AM ET, Fed decision 2 PM"). It fits, but the demo's
     list is hard-coded in site/products/event-radar/demo (`E`, ends Mar 31 2027). Do it only with one shared list the
     Website manager refreshes weekly that the app reads too, and hide the line when the list is out of date.
- **Size:** first version M (one backend module + table + 3 endpoints + a grading step + the card + tests, one run).
  Each later step S.
- **Cost:** none. SPY closes come from the free data plan (SIP with a 15-minute delay), push is free web push, and no AI
  calls are needed. No new services; tiny memory use.
- **Risks:** a 0.25% band makes Flat roughly a fifth to a quarter of days, so "always Up" is a strong baseline; we
  show it so the score isn't flattering. Few calls are mostly luck, so the card never calls anyone skilled early. Streaks
  can push people to play daily for its own sake: no rewards, no "don't lose your streak!" nagging pushes. The NYSE
  holiday list in market.py ends with 2027 and needs adding to before then (already true for the rest of the app).
  Private notes are user text: capped length, plain text only, never shown to others.

## 2026-12-25 — "Why it's #1": say on the pick card what put this idea first (the brain's rule, not the story)
- **Area:** app (honesty, learning), with a brain benefit (users can see what the ranker is actually doing).
- **Status:** built 2026-12-25, see git log "Why it's #1" (Builder).
- **Problem:** the pick card shows "Why: <the AI's story for the idea>" right under the #1 (StrategyCard.jsx), so it
  reads as if the story is why the idea came first. Since ranker v2 went live, the order within the user's direction is
  set by a rule (`research.WEIGHT` 1.0)
  (now "avoid right-skewed stocks (-z_rskew)", per /v4/brain), not by the story. Read-only prod SQL, real-time calls
  (seed_news + seed_live) Dec 16-24 with the app's own score stored (`app0`): on **295 of 1,101 calls (27%)** the #1
  shown was also the idea the app's own score put first in the same direction; on the other ~73% the rule moved a
  different idea to the top (n ≈ 4.9 ideas per call). In the walk-forward test the rule's #1 matches the app's only
  25% of the time (`same_as_app` 0.25). Nothing on the card says any of this; the Brain page names the rule, but not
  per pick. A user who learns "the story was right/wrong" from a #1 the story didn't choose learns the wrong lesson.
- **Sources:**
  - Yeomans, Shah, Mullainathan & Kleinberg (2019), "Making sense of recommendations", Journal of Behavioral Decision
    Making 32(4): https://collaborate.princeton.edu/en/publications/making-sense-of-recommendations/ : a recommender beat
    friends and family at predicting what people would like, yet people were averse to relying on it, partly because
    they found the human process easier to understand; the authors conclude accuracy alone isn't enough, recommendations
    must be understood.
  - Bansal et al. (2021), "Does the Whole Exceed its Parts? The Effect of AI Explanations on Complementary Team
    Performance", CHI 2021: https://arxiv.org/abs/2006.14779 : explanations raised the chance people accepted the AI's
    recommendation *regardless of whether it was right*, without improving team accuracy. So the line must explain
    honestly and state the rule's limits, not persuade.
- **Build sketch (S-M, one Builder run):**
  - `engine.py`, where `rv2` is applied: for the shown picks, store `features.rank_note` = {ranker name, the rule's input
    key (`research.rule_inputs`), this idea's place on that input among the call's same-direction ideas (1 = what the
    rule likes most) and how many there were, `moved` = whether the shown #1 differs from the `app0` #1, and that
    #1's ticker}. Only for a single linear fixed rule; for a learned model or a mix store `{"kind": "learned"}` and
    say "ordered by a learned model; it has no single reason" (no made-up attributions).
  - `StrategyCard.jsx`: rename "Why:" to "Why it fits your belief:"; add one line under it, e.g. "Why it's #1: the
    brain prefers the idea whose recent daily moves were least lottery-like (fewest rare big jumps up). This one was 1st
    of 5 on that. Without the rule, NVDA would have been first." Plain words from `luck.js` INPUT_LABEL plus a short
    per-rule sentence. Then the rule's tested record from /v4/brain in the existing style ("in past calls it never saw,
    its #1 beat the call's average idea by +1.45% over 90 days; on any single call it is often wrong"), linked to
    /methods. Hidden when the ranker is off (then the app's own score decides and the story line is the honest why).
  - Data: all already stored per pick (`rskew` etc., `app0`, `rv2`); no new fetch, no model change.
  - Tests: engine stores the note with the right place / moved flag on a planted call (rule on, rule off, mixed
    directions, learned model); a node test for the card text.
- **How we'd know it worked:** every shown #1 while a rule is live carries the line (count in the nightly skew check);
  on a sample of calls the stated place matches a recomputation from stored features (100%). Behaviour: compare, on
  calls where `moved` is true, how often people open a practice trade on the #1 vs the AI's own first idea before and
  after; a jump in taking the #1 with no change in how those #1s grade would be the over-trust Bansal et al. warn of,
  and a reason to soften the wording.
- **Risks:** more text on a busy card (one line, collapsible on small screens). The rule can change at a refit, so the
  line must be built from the live ranker each time, never hard-coded. A mixed ranker blends the app's score with the
  model (`research.MIX_WEIGHT`), and the user's direction always leads, so "moved" must be computed from the stored
  scores, not assumed. Explaining can raise trust in a #1 that is still often wrong: the line always carries the record and the
  "often wrong on a single call" clause. No gate, grade, ranking or real-money behaviour changes.

## 2026-12-29 — "Does it add to the live rule?": score each research rule against ranker v2's own #1, not only the old app's
- **Area:** brain (research honesty). Reporting only.
- **Status:** built 2026-12-29, see git log "Research: does each rule add to the live rule?" (Builder). Built as
  sketched, plus a block t (`_t_im`) on both differences and `enc_same`; Brain page line "Does anything add to today's rule?"
  (frontend/src/lib/addsToLive.js), shown only while a fixed rule orders the live #1. First numbers after the next research run.
  Follow-up 2026-12-30 (Builder): the summary now ranks rules by likely size (shrink_lifts' lift_eb), not t: on the first
  live numbers the t order showed coskew (+0.83%) as "the strongest" and left out vxb (+1.39%, steady), this idea's own
  example. The verdict now says when today's rule is the one ahead where they differ.
- **Problem:** since ranker v2 went live, the #1 users see is chosen by "avoid right-skewed stocks (-z_rskew)", but every
  research row still measures novelty against "app (current #1)", the old ranking's stored #1 (`same_as_app`,
  `lift_diff`, `is_new`). That answers "is it different from what we used to do", not "would it improve what we do
  now". Today's run (2026-12-28 23:09 UTC, n = 2,703) makes the gap concrete: "aggregate volatility risk (-z_vxb)"
  (idea 35) is +1.39% raw (t 4.45), +1.05% risk-matched (block t 2.50), ahead in 4 of 4 stretches and the top fixed rule
  in PBO splits (20 of 70, rskew 11); it agrees with the old app's #1 on only 22.9% of calls and is +1.12% ahead where
  they differ. Nobody can tell from the stored results whether it mostly picks the same stock as rskew (then it adds
  little) or a different one (then a blend might beat either). The same question hangs over amihud (+1.21%) and
  "high vol" (+1.05%), the other rules in `clear` / `steady`. The composite (`beats_singles` 30) does not answer it
  either: it is chosen in-fold from many rules, not "live rule plus one".
- **Source:**
  - Harvey, Leybourne & Newbold (1998), "Tests for Forecast Encompassing", Journal of Business & Economic Statistics
    16(2), 254-259: https://econpapers.repec.org/RePEc:bes:jnlbes:v:16:y:1998:i:2:p:254-59 . Standard forecasting
    practice: forecast A *encompasses* B when the best combination puts no weight on B, i.e. B adds nothing given A.
    The paper's point is to test it robustly (the plain regression test over-rejects with fat-tailed errors, which ours
    are), e.g. with a mean-of-products statistic and HAC errors, which we already have (`_se_overlap`, block t).
  - Feng, Giglio & Xiu (2020), "Taming the Factor Zoo", Journal of Finance 75(3), 1327-1370 (already behind "Is it new?",
    2026-11-18): judge a new signal by what it adds *given* the ones already in use.
- **Build sketch (S):**
  - `backend/v4/research.py`: in `run`, with `LIVE_RULE` = the rule ranker v2 currently uses (read from the stored
    production pick, falling back to none), for every other fixed rule record per test call whether its #1 equals the
    live rule's #1. Report beside the existing fields: `same_as_live`, `n_diff_live`, `lift_diff_live` with `_t`,
    `_t_nw` and block t (the rule's #1 excess minus the live rule's #1 excess on disagreements only, same code path as
    `lift_diff`), and one encompassing number: `enc_live` = lift of the 50/50 z-score blend (live + rule) minus the live
    rule's lift, with its t_nw. Rules still `provisional` are skipped, like `shrink_lifts`.
  - `backend/v4/tests/test_v4.py`: a rule that copies the live rule shows `same_as_live` 1 and no `n_diff_live`; a rule
    planted to win on disagreements shows `lift_diff_live_t` > 3 and a positive `enc_live`.
  - docs/research_ideas.md header: quote `same_as_live` / `lift_diff_live` in each result from then on. Optional: one
    "agrees with today's #1 N% of the time" note on the Brain page's rule rows.
  - Data: none new (each rule's #1 per call is already computed). Memory: one bool and one float per rule per call.
- **How we'd know it worked:** the next run says, e.g., "vxb agrees with the live rule on X% of calls; where they differ
  it is +Y% (t_nw Z); the 50/50 blend adds W%". High agreement with near-zero difference = the live rule restated;
  a clear difference or a positive `enc_live` across stretches = the first evidence a second rule adds to what users see,
  which the weekly brain upgrade can then weigh through the *existing* gate.
- **Risks:** reporting only: `_passes`, `fit_production`, the luck bar and `live_check` stay untouched, and a blend
  that looks good here is one more try for the luck bar (count it in `tries_ever` if it is ever scored as a method).
  The live rule changes over time, so store which rule the numbers are against. The test calls end 2026-07-24, before
  ranker v2 went live: these are hindsight comparisons of rules, not of what users saw (say so wherever shown).

## 2027-01-01 — "Longs and shorts separately": every research rule scored on bullish and bearish calls apart
- **Area:** brain (research honesty). Reporting only.
- **Status:** built 2027-01-02 (Builder, commit "Research: score every rule on longs and shorts separately"): `research.by_direction` on every method (`results[*].by_dir`:
  bull / bear n, lift, t, t_nw, block t, thin under 500; `dir_gap` + `dir_gap_t_nw`), `luck.by_dir` (live rule + top 3 by
  |gap t|), Brain page line "Longs and shorts apart?" for today's rule. `lift_diff_live` per side not done yet.
- **Problem:** every fixed rule is applied the same way to both sides of a call (directional inputs flip sign on a
  bearish call, so "avoid right-skewed stocks" means "long the least skewed, short the most skewed"), and every research
  number (`lift`, `t_nw`, block t, `lift_diff_live`, ...) pools the two. Nobody can tell whether a rule's edge lives on
  the long side, the short side, or both. The question is already open in the app: the weekly brain upgrade
  (docs/brain_upgrades.md, 2026-12-31) found the live rule's real-time bearish stock #1s at **-0.09%** (746 calls;
  slightly negative on 8 of 12 dates since Dec 12) while bullish stock #1s are **+0.58%** (928) and bearish ETF #1s
  +1.37% (157), and wrote "look at whether 'avoid right-skewed' means the same thing for a short as for a long". The
  research run can't answer that today: the kv (run 2026-12-31 23:00 UTC, 2,703 test calls) has no per-direction field
  on any row.
- **Source:**
  - Stambaugh, Yu & Yuan (2012), "The short of it: Investor sentiment and anomalies", Journal of Financial Economics
    104(2), 288-302: https://econpapers.repec.org/RePEc:eee:jfinec:v:104:y:2012:i:2:p:288-302 (NBER w16898). Across 11
    anomalies the short leg earns more after high sentiment and the long leg doesn't vary with it; short-sale limits
    make overpricing more common than underpricing, so long and short sides need not behave alike.
  - Israel & Moskowitz (2013), "The role of shorting, firm size, and time on market anomalies", Journal of Financial
    Economics 108(2), 275-301: https://econpapers.repec.org/RePEc:eee:jfinec:v:108:y:2013:i:2:p:275-301 . Long
    positions give almost all of size's profits, ~60% of value's and ~half of momentum's: the split differs by anomaly,
    which is why it should be measured per rule rather than assumed.
- **Build sketch (S):**
  - `backend/v4/research.py`: in `run`, where each method's per-call excess is already collected, also record the call's
    direction (the `bearish` flag is in each candidate row). For each result add `by_dir` = {bull: {n, lift, t, t_nw,
    lift_adj}, bear: {...}} using the existing `_se_overlap` / block-t helpers on each subset, plus `dir_gap` (bull minus
    bear lift) with a t from the two subsets' standard errors. Neutral / non-directional calls stay out of both. Same for
    `lift_diff_live` if cheap (the weekly question is exactly "live rule vs app on bearish calls").
  - `luck.by_dir`: the 3 rules with the largest |dir_gap t_nw|, for the weekly upgrade and this log to quote.
  - `backend/v4/tests/test_v4.py`: a rule planted to win only on bullish calls shows bull lift_t > 3, bear lift ~0 and a
    positive dir_gap; a symmetric plant shows dir_gap ~0.
  - docs/research_ideas.md header: quote `by_dir` beside `lift` from then on. Optional later: one line on the Brain page
    ("works for longs / shorts / both").
  - Data: none new. Memory: one bool per call (direction), reused across rules.
- **How we'd know it worked:** the next run says, e.g., "rskew: longs +X% (t_nw), shorts +Y% (t_nw), gap Z". If a rule's
  short side is flat across stretches while its long side carries the edge, the weekly upgrade has evidence to weigh
  (through the existing gates, e.g. as a separately tested long-only variant counted in the luck bar) instead of two weeks
  of real-time noise.
- **Risks:** reporting only: `_passes`, `fit_production`, the luck bar and `live_check` stay untouched. Each side has
  about half the calls (bearish calls are the smaller share), so per-side t's are weaker: say so wherever shown and
  don't act on a single side under ~500 calls. Splitting invites cherry-picking (a "long-only rskew" is a new rule and
  must be counted as a try if ever scored). Test calls end 2026-07-24, so these are hindsight comparisons of rules.
