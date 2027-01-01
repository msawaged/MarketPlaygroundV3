# Ranker research ideas log

Each idea is added as a fixed scoring rule in `backend/v4/research.run()` and tested walk-forward (90-day embargo,
calls never seen) against the current #1 pick. Nothing here goes into the live ranking directly; ranker v2
(`research.fit_production`) keeps its own out-of-sample gate.

Metrics: **lift** = #1 pick's 90-day excess return minus the belief's average idea; **beat** = share of #1 picks that
beat the S&P 500 in the belief's direction; **t** = t-stat of lift.
Since 2026-11-14 each result also has **t_nw** (`lift_t_nw`): the same lift's t with overlap-honest errors (calls on
the same or nearby dates share most of their 90-day market path; see `research._se_overlap`), plus `dates` and `n_eff`
(about how many independent calls the n is worth), and `luck.clear_nw`. Quote t_nw beside t in new results. Reporting
only: `_passes` / `fit_production` still read the plain t (changing that is Murad's call, see docs/brain_upgrades.md).
Since 2026-11-14 (late) each run also stores **coverage** (`coverage.share` / `zero_share` per feature on the test-period calls),
`provisional` ({rule: {feature: share}} for each fixed rule reading a feature under 99% filled) and `low_coverage`.
Read completeness from the kv instead of a `LIKE` scan over `picks`, quote coverage with each result, and don't record
a result as final while its rule is in `provisional`. Reporting only: gates unchanged.
Since 2026-11-17 (late) each result also has an **outlier check** (`research.winsor_cuts`): `lift_w` / `lift_w_t`
(/ `lift_w_t_nw`) = the same lift with every outcome clipped at the run's pooled test-period 1st / 99th percentile
(`winsor` {lo, hi} in the kv), `lift_med` (median per-call lift) and `top10_share` (share of the summed lift from the
10 best calls), plus `luck.clear_w`. Quote lift_w beside lift: a rule whose lift_w collapses is a few lottery tickets,
not a broad edge. Reporting only: gates unchanged.
Since 2026-12-29 each fixed rule (not provisional, not the live rule itself) also has **"adds to the live rule?"**
(`research._vs_live`), set against the fixed rule ranker v2 uses now (`live_rule` in the kv, read from the stored
production pick): `same_as_live`, `n_diff_live`, `lift_diff_live` (+ `_t`, `_t_nw`, `_t_im` block t) on disagreements,
and `enc_live` (+ t's) = the 50/50 within-belief z-blend's #1 excess minus the live rule's, over every call
(`enc_same` = share where the blend keeps the live #1). `luck.vs_live` lists the 3 strongest. Quote same_as_live and
lift_diff_live in new results. Hindsight comparisons of rules; reporting only, the blend is not a scored method.
Since 2026-11-21 each result (except the app's no-look-ahead row) also has **"is it new?"** (`research._vs_app`,
Feng, Giglio & Xiu 2020): `same_as_app` = share of test calls where the rule's #1 is the app's no-look-ahead #1;
`n_diff` = calls where they differ; `lift_diff` / `lift_diff_t` / `lift_diff_t_nw` = the rule's #1 excess minus the
app's #1 excess on those calls only. `luck.is_new` lists the 3 strongest methods with these. Quote same_as_app and
lift_diff (with n_diff; not under ~100) beside lift: high agreement with lift_diff near zero is the app restated.
Reporting only: gates unchanged.

Since 2026-11-21 (evening) each result with call dates also has **"does it hold every year?"** (`research._time_blocks`,
McLean & Pontiff 2016): the test calls split into 4 chronological stretches of about equal call count, cut on call dates
(one date never splits). `blocks` = per-stretch from/to/n/lift/beat, `pos_blocks` (of `n_blocks`) = stretches with
lift > 0, `last_block_lift`, `block_spread` = best minus worst stretch; `luck.steady` (/ `steady_nw`) = methods that
clear the bar and are ahead in 3+ of 4; `luck.app_blocks` / `app_pit_blocks` for the app as stored / without the peek.
Quote pos_blocks and last_block_lift beside lift: a rule ahead in one stretch is an episode, not an edge. Each stretch
has only ~100 dates, so one negative stretch alone is not a failure. Reporting only: gates unchanged. (On the coskew
row's n_eff = n with t_nw > t: `_se_overlap` can come out below the plain se when residuals on nearby dates lean
opposite ways; n_eff is capped at n, so that reads as n_eff = n. Not a bug.)

Since 2026-11-22 each run also stores **"would we have picked the winner?"** (`research.pbo`, probability of backtest
overfitting by CSCV, Bailey, Borwein, Lopez de Prado & Zhu 2017) in `luck.pbo`: the test calls cut on dates into 8
chronological blocks; for each of the 70 ways to call 4 blocks in-sample, the method with the best pooled lift there is
the winner and is ranked on the other 4. `pbo` = share of splits where it ranks at or below the median out of sample,
`oos_lift_med`, `p_loss` (winner's out-of-sample lift < 0), `slope` (out-of-sample on in-sample lift), `winners`,
`n_methods` (methods with calls in all 8 blocks; the look-ahead "app (current #1)" row is left out).
`luck.pbo_learned` = the same among the ranker v2 candidates and their mixes. Quote pbo with n_methods: about 0.1 or
less is reassuring, near 0.5 means the leaderboard is reshuffling noise; near-copy rules flatter it and each block is
small, so it is a rough guide. Reporting only: gates unchanged.

## Baseline (kv_cache `research:ranker`, run 2026-11-02 08:13 UTC, 3,676 beliefs, test from 2024-12-03, n=2,256)

| Method | Lift | Beat | t |
|---|---|---|---|
| app (current #1) | -0.01% | 52.2% | -0.03 |
| 1y trend (z_mom250) | +0.63% | 50.8% | 1.59 |
| high vol (z_vol60) | +1.55% | 53.7% | 3.18 |
| low vol (-z_vol60) | -1.01% | 49.0% | -4.23 |
| near highs (z_dist_high) | -1.06% | 51.1% | -2.62 |
| ridge (learned) | +1.23% | 53.1% | 2.91 |
| gbm (learned) | +1.49% | 52.9% | 3.48 |

Random pick beat rate: 51.8%. Momentum (60d), relative strength, mom+rs blend, volume-profile rules, rvol and
regime-aware styles were all within ±0.5% lift (|t| < 1.3).

## Ideas

### 1. 12-1 month momentum (Jegadeesh & Titman)
- **Added:** 2026-11-02
- **Source:** Jegadeesh & Titman (1993), "Returns to Buying Winners and Selling Losers"; practitioner summary:
  https://alphaarchitect.com/how-to-measure-momentum/ ; momentum vs short-term reversal:
  https://www.quantpedia.com/an-important-analysis-of-stock-momentum-and-reversal-factors/
- **Why:** the standard academic momentum signal ranks on the past 12 months but skips the latest month, because
  1-month returns tend to reverse. Our "1y trend" (mom250) includes that month.
- **Computed as:** `mom_12_1 = close[t-20] / close[t-250] - 1` (= (1+mom250)/(1+mom20) - 1). Stored for new picks
  via `market.features`; derived for older picks from their own stored mom250/mom20 (as of each pick's date, no
  look-ahead). Directional (flipped for bearish beliefs). Research rule: `12-1 momentum (z_mom_12_1)`; also
  available to the learned ridge/gbm.
- **Result (run 2026-11-03 10:58 UTC, 4,396 beliefs, test from 2024-12-03, n=2,707):** lift **+0.79%**, beat
  **50.1%**, t **2.21**. Better than plain 1y trend (+0.59%, t 1.67), so skipping the latest month helps the lift, but
  its beat rate is below the app's 52.3% and below random (51.6%), so on its own it would not pass the ranker v2 gate.
  Same run: app +0.02% / 52.3% / t 0.08; high vol +1.55% / 53.6% / t 3.52; ridge +1.01% / 52.4% / t 2.74;
  gbm +1.99% / 53.6% / t 5.41.

### 2. Frog in the pan: smooth 12-1 momentum (Da, Gurun & Warachka)
- **Added:** 2026-11-03
- **Source:** Da, Gurun & Warachka (2014), "Frog in the Pan: Continuous Information and Momentum", Review of
  Financial Studies 27(11); practitioner summary:
  https://alphaarchitect.com/frog-in-the-pan-identifying-the-highest-quality-momentum-stocks/
- **Why:** investors under-react to news that arrives in many small steps, so momentum built from steady small gains
  keeps going for months, while momentum built from a few big jumps tends to fade. Fits the ~90-day hold. Builds on
  idea 1, which had positive lift but a weak beat rate.
- **Computed as:** information discreteness over the same 12-1 window (closes t-250 to t-20):
  `fip_id = sign(12-1 return) * (% down days - % up days)`, from -1 (steady, continuous) to +1 (a few jumps).
  `market.fip_id` / `market.fip_features`; stored for new picks via `market.features` and `nn.make_features`;
  backfilled for older picks by `research.enrich` using closes up to each pick's own date only (the other enrich
  features are not recomputed). Not directional (low = steady in whichever direction the stock moved). Research
  rule: `smooth 12-1 momentum (frog in the pan)` = `z_mom_12_1 - z_fip_id`; `z_fip_id` is also available to the
  learned ridge/gbm.
- **Note:** until the hourly enrich finishes backfilling older picks, those picks read `fip_id = 0`, so the first
  run or two after deploy will understate the rule; trust the result once enrich reports nothing remaining.
- **Result (run 2026-11-04 18:15 UTC, 4,396 beliefs, test from 2024-12-03, n=2,707; enrich backfill complete, all
  23,279 graded picks carry fip_id):** lift **+0.62%**, beat **50.3%**, t **1.88**. Slightly worse than plain 12-1
  momentum in the same run (+0.79% / 50.1% / t 2.21), so tilting toward smooth momentum does not add anything here;
  the learned ridge gives z_fip_id a small negative weight (-0.004, i.e. it mildly prefers smooth). Not a candidate
  for the ranker v2 gate (beat below the app's 52.3% and random 51.6%). Same run: app +0.02% / 52.3% / t 0.08;
  high vol +1.55% / 53.6% / t 3.52; ridge +0.92% / 52.1% / t 2.46; gbm +2.00% / 53.3% / t 4.93.

### 3. Residual momentum (Blitz, Huij & Martens)
- **Added:** 2026-11-04
- **Source:** Blitz, Huij & Martens (2011), "Residual Momentum", Journal of Empirical Finance 18(3), 506-521:
  https://econpapers.repec.org/RePEc:eee:empfin:v:18:y:2011:i:3:p:506-521 ; working paper: https://repub.eur.nl/pub/22252
- **Why:** plain momentum partly just rides market exposure: in a rising market the high-beta stocks top the 12-1
  ranking, and they crash when the market turns. Ranking on the part of the return the market does not explain,
  scaled by its own volatility, earned about twice the risk-adjusted return of total-return momentum in the paper,
  with much smaller drawdowns. Builds on idea 1 (positive lift, weak beat rate), and is a direct test of whether our
  "high vol" winner is really just beta.
- **Computed as:** market-model version over the 12-1 window (daily returns from t-250 to t-20): fit the stock's SPY
  beta on that window, residuals `e = r - beta * r_SPY` (alpha kept in), `resid_mom = sum(e) / (std(e) * sqrt(n))`,
  clipped to ±10; 0 with under 150 matched days. (The paper uses a 3-factor model on 36 months of monthly returns;
  we only have SPY and ~a few years of daily bars, so this is the closest faithful version.) `market.resid_mom` /
  `market.resid_features`; stored for new picks via `market.features` and `nn.make_features`; backfilled for older
  picks by `research.enrich` using stock and SPY closes up to each pick's own date only. Directional. Research rule:
  `residual 12-1 momentum (z_resid_mom)`; `z_resid_mom` is also available to the learned ridge/gbm.
- **Note:** until the hourly enrich finishes backfilling (~23k picks), older picks read `resid_mom = 0`, so the first
  runs after deploy understate the rule; trust the result once every graded pick has `resid_mom`.
- **Result (preliminary, run 2026-11-05 02:34 UTC, 4,396 beliefs, test from 2024-12-03, n=2,707):** lift **+0.69%**,
  beat **52.4%**, t **2.17**. The first momentum variant whose beat rate matches the app's (52.3%) and beats random
  (51.6%), with lift close to plain 12-1 (+0.79% / 50.1% / t 2.21). Caveat: this run came ~8 hours after deploy, so
  only part of the ~23k older picks had `resid_mom` yet (the rest read 0); by 2026-11-05 all 23,279 graded picks
  carry it (and `beta`), and the research rerun triggered by the idea-4 deploy is the first fully backfilled one,
  including the new risk-matched (beta-adjusted) lift/beat. Same run: app +0.02% / 52.3% / t 0.08; high vol
  +1.55% / 53.6% / t 3.52; ridge +0.95% / 52.1% / t 2.56; gbm +1.84% / 53.1% / t 4.62. Risk-matched columns were
  not meaningful yet (beta_coverage 0.0).
- **Result (fully backfilled, run 2026-11-05 18:48 UTC, 4,396 beliefs, test from 2024-12-03, n=2,707, beta_coverage
  1.0):** lift **+0.39%**, beat **51.4%**, t **1.16**; risk-matched lift **+0.50%**, beat_adj **52.8%**, t **1.59**.
  With real values for every pick the raw edge shrinks (the preliminary number was flattered by zeros), but it is
  one of the few rules whose edge holds up once risk is matched (12-1 momentum: +0.39% adj, t 1.15; high vol: +0.15%
  adj, t 0.35). Not significant on its own; worth keeping as a learner input.

### 4. Betting against beta (Frazzini & Pedersen)
- **Added:** 2026-11-05
- **Source:** Frazzini & Pedersen (2014), "Betting Against Beta", Journal of Financial Economics 111(1), 1-25:
  https://econpapers.repec.org/RePEc:eee:jfinec:v:111:y:2014:i:1:p:1-25 ; publisher's version:
  https://research-api.cbs.dk/ws/portalfiles/portal/60082899/lasse_heje_pedersen_et_al_betting_against_beta_publishersversion.pdf ;
  critique (BAB partly overlaps low volatility and depends on how beta is built): Novy-Marx & Velikov,
  https://mysimon.rochester.edu/novy-marx/research/BABAB.pdf
- **Why:** many investors can't or won't use leverage, so they reach for high-beta stocks to get more return; that
  bids high-beta stocks up and leaves them with lower risk-adjusted returns (a flatter security market line than
  CAPM predicts). Low-beta longs and high-beta shorts earn positive alpha across US and international stocks. This
  differs from the "low vol" rule already tried (total volatility, which lost) because beta is only the market part of
  risk. With the new risk-matched scoring (`beat_adj` / `lift_adj`, vs an S&P scaled to each stock's beta) we can
  finally test the claim the way the paper states it: does the low-beta side win once risk is matched?
- **Computed as:** the pick's stored `beta` (`market.beta_value`: OLS beta of daily returns vs SPY over the last 252
  sessions up to the pick's own date, clipped to [-1, 4], 1.0 with under 120 matched days), already stored for new
  picks and backfilled for all 23,279 graded picks by `research.enrich`. The paper uses a shrunk beta
  (0.6 * time-series beta + 0.4); shrinking toward 1 is linear, so the within-belief z-score and the ranking are the
  same. Added to `research.FEATS` and `DIRECTIONAL` (bearish calls flip it, so the rule picks the high-beta stock to
  short); a pick without a stored beta reads 1.0 (market-like). Research rule: `betting against beta (-z_beta)`;
  `z_beta` is also available to the learned ridge/gbm.
- **What to look at:** raw lift will likely be negative (high vol, and probably high beta, wins raw lift in this
  sample's rising market). The test is `lift_adj` / `beat_adj` and whether "high vol"'s edge survives risk matching.
- **Result (run 2026-11-05 18:48 UTC, 4,396 beliefs, test from 2024-12-03, n=2,707, beta_coverage 1.0):** raw lift
  **-1.61%**, beat **50.5%**, t **-4.66**; risk-matched lift **+0.02%**, beat_adj **54.0%**, t **0.06**. As expected,
  it loses badly on raw returns in this rising-market sample. Against a beta-matched S&P its #1 picks beat the
  benchmark most often of any rule (54.0% vs app 52.7%), but its lift over the belief's average idea is zero, so
  there's no alpha from choosing low beta within a belief: no BAB edge here. The bigger finding is the mirror image:
  "high vol"'s +1.55% raw lift (t 3.52) falls to +0.15% (t 0.35) once risk is matched, so most of that winner was
  market beta, not skill. The learned ridge gives z_beta a small positive weight (+0.005, mildly prefers higher beta
  in the call's direction). Not a ranker v2 candidate. Same run: app +0.02% / 52.3% / t 0.08 (adj +0.35% / 52.7% /
  t 1.28); ridge +1.32% / 52.4% / t 3.31 (adj -0.10%, t -0.26); gbm +2.01% / 53.3% / t 4.91 (adj +0.47%, t 1.19);
  gbm (risk-adjusted) +0.33% / 52.1% / t 0.96 (adj +0.36% / 53.1% / t 1.13); random beat 51.6%.

### Re-run after "volatile ideas left out" (run 2026-11-06 16:15 UTC, 4,391 beliefs, test from 2024-12-03, n=2,703)
Since commit e0f186d, 'volatile' calls (graded on |move|) are excluded from research and ranker v2, so every number
moved a little. Raw lift / beat / t, then risk-matched lift / beat_adj / t:

| Method | Lift | Beat | t | Lift adj | Beat adj | t adj |
|---|---|---|---|---|---|---|
| app (current #1) | +0.39% | 52.3% | 1.41 | +0.33% | 52.9% | 1.24 |
| 12-1 momentum (idea 1) | +0.69% | 49.5% | 1.97 | +0.43% | 51.3% | 1.29 |
| frog in the pan (idea 2) | +0.81% | 49.7% | 2.49 | +0.69% | 52.1% | 2.24 |
| residual momentum (idea 3) | +0.49% | 50.9% | 1.49 | +0.57% | 53.2% | 1.81 |
| betting against beta (idea 4) | -1.27% | 50.4% | -3.75 | +0.04% | 54.0% | 0.12 |
| high vol (z_vol60) | +0.87% | 51.9% | 2.04 | +0.49% | 52.7% | 1.19 |
| ridge (learned) | +0.81% | 51.1% | 2.37 | +0.27% | 51.9% | 0.82 |
| gbm (learned) | +1.41% | 51.9% | 4.16 | +0.96% | 52.8% | 2.94 |
| gbm (risk-adjusted) | +0.72% | 51.4% | 2.17 | +0.76% | 53.5% | 2.39 |

Random beat 51.0%. Frog in the pan now has the best risk-matched lift of the fixed rules (t 2.24), a change from its
earlier middling result; its raw beat rate is still below the app's. Residual momentum's beat_adj (53.2%) is above
the app's (52.9%).

### 5. MAX effect: avoid lottery stocks (Bali, Cakici & Whitelaw)
- **Added:** 2026-11-06
- **Source:** Bali, Cakici & Whitelaw (2011), "Maxing Out: Stocks as Lotteries and the Cross-Section of Expected
  Returns", Journal of Financial Economics 99(2), 427-446:
  https://econpapers.repec.org/RePEc:eee:jfinec:v:99:y:2011:i:2:p:427-446 ; NBER working paper:
  https://econpapers.repec.org/RePEc:nbr:nberwo:14804 ; practitioner summary:
  https://alphaarchitect.com/hot-off-the-jfe-press-maxing-out-your-returns/
- **Why:** investors overpay for stocks with lottery-like payoffs (a few huge up-days recently), so those stocks earn
  lower returns afterwards; in the paper, the high-MAX decile lagged the low-MAX decile by over 1% a month, and MAX
  also explains the "idiosyncratic volatility puzzle". It's a sharper question than "high vol vs low vol" (already
  tried, high vol won raw but mostly on beta): is it the *upside spikes* that hurt? Caveat: the paper's holding period
  is one month; our test is 90 days, so the effect may be diluted.
- **Computed as:** `max5` = average of the 5 largest daily returns over the last 21 sessions up to the pick's own
  date (the MAX5 variant from Bali, Brown, Murray & Tang 2017, more robust than the single biggest day), clipped to
  [-0.5, 1]; 0 with under a month of history. `market.max5` / `market.max_features`; stored for new picks via
  `market.features` and `nn.make_features` (not MODEL_NUMERIC); backfilled for older picks by `research.enrich`
  using closes up to each pick's own date only (other features untouched). Directional (bearish calls flip it, so
  the rule shorts the lottery stock). Research rule: `avoid lottery stocks (-z_max5)`; `z_max5` is also available to
  the learned ridge/gbm.
- **Note:** until enrich finishes backfilling older picks they read `max5 = 0` (looks like "no lottery"), so the first
  runs after deploy understate or distort the rule; trust the result once every graded pick has `max5`.
- **Result (run 2026-11-09 17:05 UTC, 4,391 beliefs, test from 2024-12-03, n=2,703; all 23,279 graded picks carry
  max5):** raw lift **-0.87%**, beat **49.4%**, t **-2.40**; risk-matched lift **-0.32%**, beat_adj **50.8%**,
  t **-0.95**. No MAX effect at our 90-day horizon: avoiding lottery stocks hurts raw returns and is flat once risk is
  matched, and the learned ridge gives z_max5 a small positive weight (+0.004, mildly prefers the spiky stock in the
  call's direction). Consistent with high vol winning raw. Not a ranker v2 candidate.
  Same run (first one scoring the real 0-based app #1, see handoff 2026-11-08): app **+1.49% / 53.4% / t 4.54**
  (adj +1.24% / 54.3% / t 3.89), now ahead of every fixed rule; frog in the pan +0.80% / 49.7% / t 2.47 (adj +0.69%,
  t 2.22); residual momentum +0.49% / 50.9% / t 1.49 (adj +0.57% / 53.2% / t 1.81); BAB -1.28% / 50.4% (adj +0.03% /
  54.0%); high vol +0.87% / 51.9% / t 2.04 (adj +0.49%, t 1.19); gbm +1.32% / 51.8% / t 3.89; gbm + app (25%)
  +1.87% / 53.2% / t 5.75 (adj +1.47%, t 4.67); random beat 51.0%.

### 6. Intermediate-horizon momentum, the "echo" (Novy-Marx)
- **Added:** 2026-11-09
- **Source:** Novy-Marx (2012), "Is Momentum Really Momentum?", Journal of Financial Economics 103(3), 429-453:
  https://econpapers.repec.org/RePEc:eee:jfinec:v:103:y:2012:i:3:p:429-453 ; practitioner debate:
  https://alphaarchitect.com/when-academics-disagree-on-momentum-investing/ ; critique (the echo is weaker outside
  the US and partly a 12-month seasonality): Goyal & Wahal (2015), "Is Momentum an Echo?", JFQA 50(6):
  https://econpapers.repec.org/RePEc:cup:jfinqa:v:50:y:2015:i:06:p:1237-1267_00
- **Why:** Novy-Marx found that momentum's profits come mainly from returns 12 to 7 months back, not from the most
  recent six months, so "stocks that went up a while ago" beat "stocks that went up recently". Our 12-1 rule mixes
  both legs; this isolates the older one. Slow signal, suits the ~90-day hold.
- **Computed as:** `mom_12_7 = close[t-125] / close[t-250] - 1` (trading days; 0 without a year of history).
  `market.mom_12_7` / `market.echo_features`; stored for new picks via `market.features` and `nn.make_features`
  (not MODEL_NUMERIC); backfilled for older picks by `research.enrich` using closes up to each pick's own date only
  (other features untouched). Directional. Research rule: `intermediate momentum (z_mom_12_7)`; `z_mom_12_7` is also
  available to the learned ridge/gbm/net.
- **Note:** until enrich finishes backfilling older picks they read `mom_12_7 = 0`; trust the result once every
  graded pick has `mom_12_7`.
- **Result (run 2026-11-10 14:45 UTC, 4,391 beliefs, test from 2024-12-03, n=2,703; all 23,279 graded picks carry
  mom_12_7):** lift **+0.77%**, beat **50.0%**, t **2.20**; risk-matched lift **+0.38%**, beat_adj **51.9%**,
  t **1.12**. About the same as plain 12-1 momentum in the same run (+0.69% / 49.5% / t 1.97; adj +0.43%, t 1.29), so
  the older 12-7 leg alone is not better than the full 12-1 window here: no echo effect beyond ordinary momentum.
  Beat rate is below random (51.0%) and well below the app's; the learned ridge gives z_mom_12_7 almost no weight
  (+0.0007). Not a ranker v2 candidate. Same run: app +1.49% / 53.4% / t 4.54 (adj +1.24% / 54.2% / t 3.87);
  app, no look-ahead +0.53% / 52.2% / t 1.71; frog in the pan +0.78% / 49.6% / t 2.38 (adj +0.66%, t 2.13);
  gbm +1.16% / 52.1% / t 3.38; gbm (+ shifted) + app (25%) +1.87% / 53.0% / t 5.82 (adj +1.47%, t 4.74);
  random beat 51.0%.

### 7. Moving average distance (Avramov, Kaplanski & Subrahmanyam)
- **Added:** 2026-11-10
- **Source:** Avramov, Kaplanski & Subrahmanyam (2021), "Moving Average Distance as a Predictor of Equity Returns",
  Review of Financial Economics 39(2), 127-145: https://ideas.repec.org/a/wly/revfec/v39y2021i2p127-145.html ;
  working paper: https://anderson-review.ucla.edu/wp-content/uploads/2021/03/Avramov-Kaplanski-Subra_2018_SSRN-id3111334.pdf ;
  practitioner summaries: https://alphaarchitect.com/moving-average-distance/ ,
  https://www.cxoadvisory.com/technical-trading/distance-between-fast-and-slow-price-smas-and-stock-returns
- **Why:** investors anchor on a stock's long-run average price and under-react when the recent price drifts far
  from it, so stocks whose 21-day average is well above their 200-day average keep outperforming for months, and
  those far below keep lagging. The paper reports the MAD long-short spread survives controls for 12-1 momentum and
  the 52-week high (both tried here), and is stronger in hard-to-value stocks. It is a trend-strength signal rather
  than a point-to-point return, which is a different shape from ideas 1-3 and 6; monthly rebalancing in the paper
  fits our ~90-day hold better than daily technical rules.
- **Computed as:** `mad = mean(close[t-20..t]) / mean(close[t-199..t]) - 1`, clipped to [-0.9, 3]; 0 with under 200
  days of history. (The paper uses the ratio MA21/MA200; subtracting 1 doesn't change the within-belief z-score.)
  `market.mad` / `market.mad_features`; stored for new picks via `market.features` and `nn.make_features` (not
  MODEL_NUMERIC); backfilled for older picks by `research.enrich` using closes up to each pick's own date only
  (other features untouched). Directional (bearish calls flip it, so the rule shorts the stock furthest below its
  200-day average). Research rule: `moving average distance (z_mad)`; `z_mad` is also available to the learned
  ridge/gbm/net.
- **Note:** until enrich finishes backfilling older picks (~23k, 300 per hourly run, so about 3-4 days) they read
  `mad = 0`; trust the result once every graded pick has `mad`.
- **Result (run 2026-11-10 22:56 UTC, 4,391 beliefs, test from 2024-12-03, n=2,703; checked 2026-11-11: no graded
  pick is missing `mad`):** lift **-0.73%**, beat **51.1%**, t **-2.41**; risk-matched lift **-0.67%**, beat_adj
  **50.9%**, t **-2.33**. The opposite of the paper: within a belief, picking the stock furthest above its 200-day
  average (furthest below, for shorts) did *worse* than the belief's average idea, raw and risk-matched. Close to
  "near highs (z_dist_high)" in the same run (-0.61%, t -1.67), so on our 90-day horizon stretched trends tended to
  give some back rather than keep going. The learned ridge gives z_mad a small negative weight (-0.0023), consistent.
  Not a ranker v2 candidate (and the reverse, -z_mad, is not tested out of sample; noted only). If backfill finished
  only shortly before that run, the post-deploy re-run of 2026-11-11 is the clean read. Same run: app +1.49% / 53.4% /
  t 4.54 (adj +1.24%, t 3.87); app, no look-ahead +0.53% / 52.2% / t 1.71; 12-1 momentum +0.69% / 49.5% / t 1.97;
  frog in the pan +0.81% / 49.7% / t 2.50 (adj +0.69%, t 2.24); gbm +1.19% / 52.4% / t 3.51;
  gbm (risk-adjusted) + app (25%) +1.89% / 52.9% / t 5.75 (adj +1.65%, t 5.20); random beat 51.0%.

### 8. Illiquidity premium (Amihud)
- **Added:** 2026-11-11
- **Source:** Amihud (2002), "Illiquidity and Stock Returns: Cross-Section and Time-Series Effects", Journal of
  Financial Markets 5(1), 31-56: https://www.cis.upenn.edu/~mkearns/finread/amihud.pdf ; follow-up with newer data:
  Amihud & Noh (2021), "Illiquidity and Stock Returns II: Cross-section and Time-series Effects", Review of Financial
  Studies 34(4), 2101-2123: https://econpapers.repec.org/RePEc:oup:rfinst:v:34:y:2021:i:4:p:2101-2123.
- **Why:** investors want to be paid for holding stocks that are costly to trade, so stocks whose price moves a lot
  per dollar traded (illiquid) have earned higher later returns. A slow, annual signal that fits the ~90-day hold,
  and a different family from the momentum/trend ideas 1-3, 6 and 7 and the risk ideas 4-5. Our candidates are
  mostly liquid large caps, so the spread within a belief is smaller than in the paper's full cross-section; this
  tests whether it still helps choose among them.
- **Computed as:** `amihud = log(1 + 1e8 * mean(|r_d| / (close_d * volume_d)))` over the last 252 sessions up to the
  pick's date (needs 120+ days with volume, else 0), clipped to [0, 15]. Uses our feed's volume (IEX by default, a
  slice of total volume; fine for ranking stocks against each other, not an absolute dollar figure).
  `market.amihud` / `market.amihud_features`; stored for new picks via `market.features` and `nn.make_features` (not
  MODEL_NUMERIC); backfilled for older picks by `research.enrich` using closes and volumes up to each pick's own date
  only (other features untouched). Directional (bearish calls flip it, so the rule shorts the most liquid stock,
  the side the premium says should lag). Research rule: `illiquidity premium (z_amihud)`; `z_amihud` is also
  available to the learned ridge/gbm/net.
- **Note:** until enrich finishes backfilling older picks they read `amihud = 0` (same as "most liquid"); trust the
  result once every graded pick has `amihud`.
- **Result (run 2026-11-12 10:03 UTC, 4,391 beliefs, test from 2024-12-03, n=2,703; checked 2026-11-12: no graded
  pick is missing `amihud`; first run with the "#1 within the belief's own direction" rule, `lead_only`, so every
  fixed rule moved vs earlier runs):** lift **+1.20%**, beat **52.7%**, t **3.98**; risk-matched lift **+1.00%**,
  beat_adj **54.2%**, t **3.44**. The strongest fixed rule logged so far and the first whose risk-matched edge holds
  up at t > 3: close to the app's own #1 in the same run (+1.49% / 53.4% / t 4.54; adj +1.24% / 54.2% / t 3.87) and
  ahead of ridge (+0.96% / 51.7% / t 2.94; adj +0.63%, t 1.97). Raw beat rate is still below the app's, so on its own
  it would not pass the ranker v2 gate; the learned ridge gives z_amihud almost no weight (+0.0001), so the learners
  are not yet using it. Caveat: 37 methods are scored each run, so a t near 3 is the bar for "not luck" (Bonferroni
  5% two-sided ≈ 3.20); this one clears it, raw and risk-matched. Same run: 12-1 momentum +0.66% / 50.5% / t 1.94; frog in the pan +0.91% /
  50.9% / t 2.89 (adj +0.78%, t 2.58); intermediate momentum +1.03% / 51.7% / t 3.02 (adj +0.65%, t 1.97); MAD
  +0.12% / 49.5% / t 0.36; gbm +1.20% / 52.1% / t 3.68; gbm (risk-adjusted) + app (25%) +1.92% / 53.5% / t 5.98
  (adj +1.74% / 54.8% / t 5.59); random beat 51.0%.

### 9. Continuing overreaction: volume-confirmed trend (Byun, Lim & Yun)
- **Added:** 2026-11-12
- **Source:** Byun, Lim & Yun (2016), "Continuing Overreaction and Stock Return Predictability", Journal of Financial
  and Quantitative Analysis 51(6), 2015-2046: https://ideas.repec.org/a/cup/jfinqa/v51y2016i06p2015-2046_00.html ;
  publisher: https://www.cambridge.org/core/journals/journal-of-financial-and-quantitative-analysis/article/continuing-overreaction-and-stock-return-predictability/A97DDAC507CBDBAEBD4CCB50A84D3577
- **Why:** overconfident investors with biased self-attribution keep overreacting in the same direction, and trading
  volume shows how strongly. The paper's CO measure (a weighted average of *signed volume*) buys stocks with upward
  continuing overreaction and sells downward, and predicts returns better than past returns alone; the effect is
  stronger where such investors hold the stock. A volume-price confirmation signal over a 12-month window, monthly
  rebalanced, which fits our ~90-day hold, and a different shape from the return-only momentum ideas 1-3 and 6 (here
  a quiet up month counts for little, a heavy-volume up month for a lot).
- **Computed as:** split the last 252 sessions (up to the pick's own date) into 12 blocks of 21 sessions; block j
  (1 = latest) contributes `w_j * sign(block return) * block volume` with `w_j = 13 - j`;
  `co = sum / (mean block volume * sum of weights)`, from -1 (heavy volume on down months) to +1 (on up months);
  0 without a year of priced volume. (The paper uses monthly turnover; dividing by the stock's own mean volume plays
  the same role, and the extra constant doesn't change the within-belief z-score.) Volume is our feed's (IEX by
  default), fine for comparing a stock's months with each other. `market.co` / `market.co_features`; stored for new
  picks via `market.features` and `nn.make_features` (not MODEL_NUMERIC); backfilled for older picks by
  `research.enrich` using closes and volumes up to each pick's own date only (other features untouched). Directional
  (bearish calls flip it, so the rule shorts the stock with heavy-volume down months). Research rule:
  `continuing overreaction (z_co)`; `z_co` is also available to the learned ridge/gbm/net.
- **Note:** until enrich finishes backfilling older picks they read `co = 0`; trust the result once every graded pick
  has `co`.
- **Result (run 2026-11-13 18:02 UTC, 4,391 beliefs, test from 2024-12-03, n=2,703; checked 2026-11-13: no graded
  pick is missing `co`):** lift **+0.09%**, beat **50.6%**, t **0.32**; risk-matched lift **+0.29%**, beat_adj
  **52.7%**, t **1.05**. No edge: weighting past moves by their volume adds nothing over plain 12-1 momentum in the
  same run (+0.66% / 50.5% / t 1.94; adj +0.45%, t 1.37), and the learned ridge gives z_co a small negative weight
  (-0.0027). Does not clear the luck bar (|t| ≥ 3.21 for 38 tries; `luck.clear` lists only the app's #1, the Amihud
  rule, the plain neural net and the "+ app (25%)" mixes). Not a ranker v2 candidate. Same run: app +1.49% / 53.4% /
  t 4.54 (adj +1.24% / 54.2% / t 3.87); illiquidity premium +1.21% / 53.1% / t 4.04 (adj +1.00% / 54.5% / t 3.44,
  clears the bar both ways); neural net (learned) +1.25% / 52.1% / t 3.82; MAD now +0.12% / 49.5% / t 0.36 (was
  -0.73%, t -2.41 before the `lead_only` change); gbm (risk-adjusted, + shifted) + app (25%) +1.70% / 53.4% / t 5.40
  (adj +1.53% / 54.9% / t 5.00); random beat 51.0%.

### 10. Return seasonality: the same season in past years (Heston & Sadka)
- **Added:** 2026-11-13
- **Source:** Heston & Sadka (2008), "Seasonality in the Cross-Section of Stock Returns", Journal of Financial
  Economics 87(2), 418-445: https://econpapers.repec.org/RePEc:eee:jfinec:v:87:y:2008:i:2:p:418-445 ; follow-up
  across asset classes and factors: Keloharju, Linnainmaa & Nyberg (2016), "Return Seasonalities", Journal of
  Finance 71(4), 1557-1590: https://econpapers.repec.org/RePEc:bla:jfinan:v:71:y:2016:i:4:p:1557-1590 ; practitioner
  summary: https://hedgefundalpha.com/strategies/return-seasonalities-a-stock-selection-strategy/
- **Why:** a stock's return in a given calendar month predicts its return in the same month of later years (the
  effect shows up at annual lags for up to ~20 years and is not explained by size, industry, earnings timing or
  dividends); Keloharju et al. find the same pattern in industries, countries and factors and argue it comes from
  seasonal swings in risk premia. A new family for the log: not momentum (ideas 1-3, 6, 7, 9), risk (4, 5) or
  liquidity (8), and it uses only the calendar, which nothing in FEATS captures.
- **Computed as:** for each of up to 4 past years y, the stock's return over the 63 sessions (~3 months, our hold)
  starting on the last session on or before (pick date - 365*y days); `seas` = the average of those returns,
  clipped to [-0.9, 3]; a year is skipped if the data has a >7-day gap at its start or doesn't reach that far; 0
  without any past-year window. Every window ends at least ~9 months before the pick's date, so no look-ahead. The
  papers use the same single calendar month over many years of monthly data; with 5 years of daily bars and a
  90-day hold, the same ~3-month season over up to 4 years is the closest faithful version (older picks from
  2023-24 have only 1-2 past years, so the signal is noisier for them). `market.seas` / `market.seas_features`;
  stored for new picks via `market.features` and `nn.make_features` (not MODEL_NUMERIC); backfilled for older picks
  by `research.enrich` using closes up to each pick's own date only (other features untouched). Directional (bearish
  calls flip it, so the rule shorts the stock with the worst past seasons). Research rule:
  `same season, past years (z_seas)`; `z_seas` is also available to the learned ridge/gbm/net.
- **What to look at:** raw and risk-matched lift, and whether it clears the luck bar (`luck.clear` / `clear_adj`,
  now 39 tries). Expect a weak effect: the papers' edge is monthly and small, and ours is averaged over 3 months.
- **Note:** until enrich finishes backfilling older picks they read `seas = 0`; trust the result once every graded
  pick has `seas`.
- **Result (preliminary, run 2026-11-14 06:47 UTC, 4,391 beliefs, test from 2024-12-03, n=2,703; checked 2026-11-14:
  5,279 graded picks still missing `seas`, so not final):** lift **+0.89%**, beat **52.7%**, t **2.73**; risk-matched
  lift **+0.54%**, beat_adj **53.9%**, t **1.73**. Promising raw, weaker risk-matched; does not clear the luck bar
  (|t| ≥ 3.22 for 39 tries; `luck.clear` lists only the app's #1, the Amihud rule, the plain neural net and the
  "+ app (25%)" mixes). Learned ridge weight on z_seas +0.0035. Re-check once enrich reports nothing remaining.
  Update (run 2026-11-14 17:19 UTC, 3,779 graded picks still missing `seas`): lift +0.62% / beat 52.2% / t 1.86
  (t_nw 0.94); risk-matched +0.26% / 53.5% / t 0.81 (t_nw 0.44). Fading as the backfill fills in. Same
  run: app +1.49% / 53.4% / t 4.54 (adj +1.24% / t 3.89); illiquidity premium +1.21% / 53.1% / t 4.04 (adj +1.00% /
  t 3.44); random beat 51.0%.
- **Result (final, run 2026-11-15 17:16 UTC, 4,391 beliefs, test from 2024-12-03, n=2,703; coverage `seas` 100%, not in
  `provisional`):** lift **+0.79%**, beat **52.3%**, t **2.29** (t_nw **1.32**); risk-matched lift **+0.45%**, beat_adj
  **53.8%**, t **1.36** (t_nw **0.81**). n_eff 902. Mildly positive raw, mostly gone risk-matched and on honest errors;
  under the luck bar (3.24 for 42 tries). Not a usable rule here. Ridge weight on z_seas +0.0028.

### 11. Downside risk premium: relative downside beta (Ang, Chen & Xing)
- **Added:** 2026-11-14
- **Source:** Ang, Chen & Xing (2006), "Downside Risk", Review of Financial Studies 19(4), 1191-1239:
  https://econpapers.repec.org/RePEc:oup:rfinst:v:19:y:2006:i:4:p:1191-1239 ; working paper (NBER w11824):
  https://econpapers.repec.org/RePEc:nbr:nberwo:11824
- **Why:** investors care more about losses than gains, so a stock that falls hardest exactly when the market falls
  is worth less to them and must offer a higher return. The paper finds stocks with high downside beta (beta
  measured only on days the market is below its average) earned about 6% a year more, and that *relative* downside
  beta (downside beta minus plain beta) carries the premium on its own, so it isn't just the beta trade (idea 4,
  which lost raw and was flat risk-matched). A new family for the log: asymmetric risk, from daily returns over a
  12-month window, which suits our ~90-day hold.
- **Computed as:** daily returns of the stock and SPY over the last 252 sessions up to the pick's own date; beta on
  all days, and beta on the days SPY's return was below its window average; `dbeta` = downside beta minus beta,
  clipped to [-3, 3]; 0 without 120 matched days including 50 below-average market days. `market.dbeta` /
  `market.dbeta_features`; stored for new picks via `market.features` and `nn.make_features` (not MODEL_NUMERIC);
  backfilled for older picks by `research.enrich` using closes up to each pick's own date only (other features
  untouched). Directional (bearish calls flip it, so the rule shorts the stock least exposed to market drops, the
  weak side of the premium, as with the Amihud rule). Research rule: `downside beta premium (z_dbeta)`; `z_dbeta` is
  also available to the learned ridge/gbm/net.
- **What to look at:** raw and risk-matched lift (the risk-matched benchmark uses plain beta, so `dbeta` is
  deliberately the part plain beta misses), and whether it clears the luck bar (now 40 tries). Later work finds the
  premium weaker in recent decades, so expect a small effect.
- **Note:** until enrich finishes backfilling older picks they read `dbeta = 0`; trust the result once every graded
  pick has `dbeta`.
- **Result (preliminary, run 2026-11-14 17:19 UTC, 4,391 beliefs, test from 2024-12-03, n=2,703; checked 2026-11-14
  evening: 6,779 of 23,279 graded picks still missing `dbeta`, so not final):** lift **+0.71%**, beat **52.9%**, t
  **2.18** (t_nw **2.05**); risk-matched lift **+0.76%**, beat_adj **54.0%**, t **2.44** (t_nw **2.21**). Positive and
  steadier than most (n_eff 2,371 of 2,703: little overlap), but under the luck bar (3.23 for 41 tries). Learned ridge
  weight on z_dbeta +0.0020. Re-check once filled.
- **Result (final, run 2026-11-15 17:16 UTC, 4,391 beliefs, test from 2024-12-03, n=2,703; coverage `dbeta` 100%, not in
  `provisional`):** lift **+0.57%**, beat **52.4%**, t **1.74** (t_nw **2.09**); risk-matched lift **+0.70%**, beat_adj
  **53.2%**, t **2.22** (t_nw **2.38**). n_eff 2,703 (picks barely overlap, so t_nw is not below t). One of the steadier
  small positives in the log, and stronger risk-matched than raw, as the paper would predict (plain beta is already
  in the benchmark); still under the luck bar (3.24 for 42 tries), so not a rule on its own. Ridge weight on z_dbeta
  +0.0040.

### 12. Short-term reversal: last month's losers (Jegadeesh 1990; Lehmann 1990)
- **Added:** 2026-11-14 (extra run)
- **Source:** Jegadeesh (1990), "Evidence of Predictable Behavior of Security Returns", Journal of Finance 45(3),
  881-898: https://econpapers.repec.org/RePEc:bla:jfinan:v:45:y:1990:i:3:p:881-98 ; practitioner summary:
  https://alphaarchitect.com/quantitative-momentum-research-short-term-return-reversal/
- **Why:** a stock's return over the past month tends to reverse the next month (liquidity provision and
  overreaction to short-term news), the reason the 12-1 momentum rules (ideas 1-3) skip the latest month. We have
  never tested it on its own: `mom20` is stored for every pick but only appears with a *positive* sign in the
  "mom+rs blend". A cheap, clean check of whether the latest month should count against an idea.
- **Computed as:** the stored 20-session return `mom20` (as of the pick's date, already on every graded pick, so no
  backfill and no new feature). Directional (bearish calls flip it, so the rule shorts last month's biggest
  winner). Research rule: `short-term reversal (-z_mom20)`.
- **What to look at:** raw and risk-matched lift and the luck bar (now 41 tries). The effect is about one month and
  our hold is ~90 days, so expect it to be weak; a negative result would say the latest month should not be held
  against an idea in our setting.
- **Result (final, run 2026-11-14 17:19 UTC, 4,391 beliefs, test from 2024-12-03, n=2,703; `mom20` on every graded
  pick):** lift **+0.60%**, beat **51.0%**, t **1.96** (t_nw **1.32**); risk-matched lift **+0.66%**, beat_adj
  **52.8%**, t **2.27** (t_nw **1.99**). Mildly positive: last month's loser was a slightly better #1 than its
  belief's average idea, so the latest month shouldn't count *for* an idea, but it doesn't clear the luck bar (3.23
  for 41 tries) and isn't a usable rule on its own. Ridge weight on z_mom20 +0.0001 (≈ none). Same run: app +1.49% /
  t 4.52 (t_nw 1.91); illiquidity premium +1.21% / t 4.04 (t_nw 2.63); `luck.clear` = app + illiquidity,
  `clear_nw` = none; random beat 51.0%.

### 13. Idiosyncratic volatility puzzle: the calmest stock beyond the market (Ang, Hodrick, Xing & Zhang)
- **Added:** 2026-11-14 (evening run)
- **Source:** Ang, Hodrick, Xing & Zhang (2006), "The Cross-Section of Volatility and Expected Returns", Journal of
  Finance 61(1), 259-299: https://business.columbia.edu/faculty/research/cross-section-volatility-and-expected-returns
  (working paper: https://users.nber.org/~confer/2003/apf03/ang.pdf); international and further U.S. evidence, same
  authors (2009), Journal of Financial Economics 91(1), 1-23:
  https://econpapers.repec.org/RePEc:eee:jfinec:v:91:y:2009:i:1:p:1-23
- **Why:** stocks whose daily returns swung the most over the past month *beyond what the market explains* went on
  to earn strikingly low returns (about 1% a month less for the top fifth in the paper), the "IVOL puzzle"; it holds
  across 23 developed markets. Different from what we've tried: the vol rules (high/low vol) use total volatility,
  beta (idea 4) and downside beta (11) use the market part, and MAX (5) uses the 5 biggest days. IVOL is the
  stock-specific part. Our own "high vol" rule was positive, so this is a real test of which side wins here.
- **Computed as:** daily returns of the stock and SPY over the last 21 sessions (~1 month, as in the paper) up to
  the pick's own date; market model fitted on that window; `ivol` = std of residuals x sqrt(252), clipped to [0, 3];
  0.30 (neutral, also `research.NEUTRAL`) without 15 matched days. The paper uses Fama-French 3-factor residuals; we
  only have SPY, so this is the market-model (CAPM) version (a common simplification; IVOL against different factor
  models is highly correlated, but this is a choice, not the paper's exact measure).
  `market.ivol` / `market.ivol_features`; stored for new picks via `market.features` and `nn.make_features` (not
  MODEL_NUMERIC); backfilled for older picks by `research.enrich` using closes up to each pick's own date only (other
  features untouched). Directional (bearish calls flip it, so the rule shorts the wildest stock). Research rule:
  `low idiosyncratic vol (-z_ivol)`; `z_ivol` is also available to the learned ridge/gbm/net.
- **What to look at:** raw and risk-matched lift, t and t_nw, and the luck bar (now 42 tries). Later work (Bali &
  Cakici 2008; Fu 2009) finds the effect sensitive to weighting and breakpoints and partly tied to last month's
  reversal (idea 12), and it is strongest among small, hard-to-short stocks, so expect it to be small on our mostly
  large-cap ideas. Overlap with high/low vol is large, so compare it against those rows, not just against zero.
- **Note:** until enrich finishes backfilling older picks they read the neutral 0.30; trust the result once every
  graded pick has `ivol` (`p.features LIKE '%"ivol"%'`).
- **Result (final, run 2026-11-15 17:16 UTC, 4,391 beliefs, test from 2024-12-03, n=2,703; coverage `ivol` 100%, zero share 0.2%,
  not in `provisional`):** lift **-1.28%**, beat **46.2%**, t **-4.00** (t_nw **-1.58**); risk-matched lift **-0.64%**,
  beat_adj **49.0%**, t **-2.09** (t_nw **-0.98**). n_eff 421. The puzzle runs the *other* way here: picking the calmest
  stock was clearly worse than the belief's average idea (raw t past the luck bar, but on overlap-honest errors it is
  -1.58), the same side as our "high vol" / "low vol" rows. About half the gap goes away risk-matched, so much of it is
  that wild stocks rose more in this market, not stock-specific skill. Read as: don't hold idiosyncratic volatility
  against an idea in our setting; it is not a reason to prefer wild stocks either. Ridge weight on z_ivol -0.0017.
  Same run: app +1.49% / 53.4% / t 4.52 (t_nw 1.91); illiquidity premium +1.21% / t 4.04 (t_nw 2.63); `luck.clear` =
  app, neural net, gbm, illiquidity, ridge, gbm (+ shifted); `clear_nw` = gbm (+ shifted) only; random beat 51.0%.

### 14. Long-term reversal: losers of the past three years, skipping the latest (De Bondt & Thaler)
- **Added:** 2026-11-15
- **Source:** De Bondt & Thaler (1985), "Does the Stock Market Overreact?", Journal of Finance 40(3), 793-805:
  https://econpapers.repec.org/RePEc:bla:jfinan:v:40:y:1985:i:3:p:793-805 ; practitioner summary:
  https://alphaarchitect.com/quantitative-momentum-research-long-term-return-reversal/ ; Fama & French (1996) show the
  long-term reversal (months -60 to -13) is one of the anomalies their 3-factor model captures through value, so it
  is a well-known, durable pattern, not a fresh claim.
- **Why:** portfolios of the biggest losers over the past three to five years beat the biggest winners over the
  next three to five years (about 25% cumulative in the paper over 36 months), read as investors overreacting to
  long runs of bad or good news. It is the long-horizon opposite of momentum: our momentum rules (1-3, 6, 7, 9) all
  look at the last year or less, and the short-term reversal (12) at the last month. Nothing in FEATS sees prices
  more than a year back except seasonality (10), which looks at the same season, not the whole run. Also a rough,
  price-only stand-in for "value" (long-term losers tend to be cheap), which we cannot test directly without
  fundamentals.
- **Computed as:** `ltr` = close one year (252 sessions) before the pick's date over the close up to three years (756
  sessions) before it, minus 1, clipped to [-0.95, 10]. The latest year is skipped, as in Fama-French's -60 to -13
  version, so 12-month momentum is not mixed in. We hold 5 years of daily bars, so picks from late 2024 have only about
  three years of history: when fewer than three years are available the formation period starts at the first close,
  as long as it covers at least one year (0 otherwise). Shorter than the paper's 3-5 years: a choice forced by the
  data. `market.ltr` / `market.ltr_features`; stored for new picks via `market.features` and `nn.make_features` (not
  MODEL_NUMERIC); backfilled for older picks by `research.enrich` using closes up to each pick's own date only (other
  features untouched). Directional (bearish calls flip it, so the rule shorts the biggest long-term winner). Research
  rule: `long-term reversal (-z_ltr)`; `z_ltr` is also available to the learned ridge/gbm/net.
- **What to look at:** raw and risk-matched lift, t and t_nw, and the luck bar (now 43 tries). The effect is slow
  (years) and our hold is ~90 days, the paper's losers were mostly small stocks and the edge concentrated in
  Januaries, so expect a weak result; compare against 1y trend (z_mom250) since a long-term loser is often also a
  recent loser.
- **Note:** until enrich finishes backfilling older picks they read `ltr = 0`; trust the result once `ltr` is out of
  `provisional` in the research kv (coverage share ≥ 99%). Picks with under two years of data will stay at 0 by
  design, so check `coverage.zero_share.ltr` too.
- **Result (preliminary, run 2026-11-16 06:59 UTC, 4,391 beliefs, test from 2024-12-03, n=2,703; coverage `ltr` 77.0%,
  still in `provisional`, so not final):** lift **+0.32%**, beat **51.0%**, t **1.08** (t_nw **0.65**); risk-matched
  lift **+0.39%**, beat_adj **52.0%**, t **1.38** (t_nw **0.85**). n_eff 997. Weak, as expected; well under the luck bar
  (3.25 for 43 tries). Ridge weight on z_ltr +0.0013. Re-check once `ltr` leaves `provisional`.
- **Result (final, run 2026-11-17 17:40 UTC, 4,391 beliefs, test from 2024-12-03, n=2,703; coverage `ltr` 100%, zero
  share 0.5%, not in `provisional`):** lift **+0.53%**, beat **50.3%**, t **1.78** (t_nw **1.32**); risk-matched lift
  **+0.72%**, beat_adj **51.7%**, t **2.52** (t_nw **1.76**). n_eff 1,480. Small and positive, a bit stronger once
  risk-matched (long-term losers here were not just high-beta names), but under the luck bar (3.25 for 44 tries) on
  every t and not in `luck.clear`. Read as: a faint long-horizon reversal, not a reason to change the ranking. Ridge
  weight on z_ltr +0.0008. Same run: app +1.49% / 53.4% / t 4.54 (t_nw 1.91); illiquidity premium +1.21% / t 4.04
  (t_nw 2.63; risk-matched t_nw 2.42); `clear_nw` empty; random beat 51.0%. Idea 15 (`delay`) coverage 0% at this run
  (enrich had not started on it yet).

### 15. Price delay premium: stocks that take in market news late (Hou & Moskowitz)
- **Added:** 2026-11-16
- **Source:** Hou & Moskowitz (2005), "Market Frictions, Price Delay, and the Cross-Section of Expected Returns",
  Review of Financial Studies 18(3), 981-1020: https://econpapers.repec.org/RePEc:oup:rfinst:v:18:y:2005:i:3:p:981-1020
  (also https://ideas.repec.org/a/oup/rfinst/v18y2005i3p981-1020.html)
- **Why:** some stocks respond to market-wide news days or weeks late (few analysts, few institutions, little
  attention). The paper's delay measure, from regressions of weekly returns on the market's current and lagged weekly
  returns, finds the most delayed stocks earned a large premium that size, liquidity and value don't explain, read as a
  neglect / friction premium. A new family for the log: it is about *how* a price follows the market, not its level
  (beta, idea 4; downside beta, 11), its own noise (IVOL, 13) or its liquidity (Amihud, 8). Built from a year of weekly
  returns, which suits our ~90-day hold.
- **Computed as:** non-overlapping 5-session returns of the stock and SPY over the last 52 weeks up to the pick's own
  date; regress the stock's weekly return on SPY's same-week return (R2 same) and on SPY's same-week plus previous 4
  weeks' returns (R2 full); `delay` = 1 - R2 same / R2 full (the paper's D1), clipped to [0, 1]; 0.20 (neutral, also
  `research.NEUTRAL`) without 40 usable weeks or a degenerate fit. `market.delay` / `market.delay_features`; stored for
  new picks via `market.features` and `nn.make_features` (not MODEL_NUMERIC); backfilled for older picks by
  `research.enrich` using closes up to each pick's own date only (other features untouched). Directional (bearish
  calls flip it, so the rule shorts the stock that reacts at once, the weak side of the premium, as with Amihud).
  Research rule: `price delay premium (z_delay)`; `z_delay` is also available to the learned ridge/gbm/net.
- **What to look at:** raw and risk-matched lift, t and t_nw, and the luck bar (now 44 tries). Compare against the
  illiquidity rule (z_amihud), the one fixed rule that has cleared the plain luck bar: delay and illiquidity are
  correlated, so a delay result that only repeats Amihud's adds little. The paper's premium sits mostly in small,
  neglected stocks and our ideas are mostly large caps, so expect a small effect. Caveat: our bars come from Alpaca's
  IEX feed, whose closes can be stale for thinly traded names, which itself looks like delay; one more reason to read
  it next to Amihud.
- **Note:** until enrich finishes backfilling older picks they read the neutral 0.20; trust the result once `delay` is
  out of `provisional` in the research kv (coverage share ≥ 99%). Data caveat for every rule: PARA picks are a
  reused ticker (Parabolic Technologies, not Paramount; see docs/feature_ideas.md 2026-11-16), a small number of bad
  rows in every result until they are flagged.
- **Result (final, run 2026-11-18 17:19 UTC, 4,391 beliefs, test from 2024-12-03, n=2,703; coverage `delay` 100%, zero
  share 0.2%, not in `provisional`):** lift **-0.20%**, beat **50.1%**, t **-0.67** (t_nw **-0.59**); risk-matched lift
  **+0.21%**, beat_adj **52.5%**, t **0.72** (t_nw **0.59**). Outlier check: lift_w -0.44% (t -1.82), median per-call
  lift -0.48%. n_eff 2,062. Nothing: the slow-reacting stock was no better a #1 than its belief's average idea, and
  it adds nothing beside the illiquidity rule (same run +1.21% / t 4.04 / t_nw 2.63 / lift_w +0.73%). Read as: price
  delay is not a usable signal on our mostly large-cap ideas. Ridge weight on z_delay +0.0013.

### 16. Realized skewness: avoid lottery-shaped return distributions (Amaya, Christoffersen, Jacobs & Vasquez)
- **Added:** 2026-11-17
- **Source:** Amaya, Christoffersen, Jacobs & Vasquez (2015), "Does realized skewness predict the cross-section of
  equity returns?", Journal of Financial Economics 118(1), 135-167:
  https://econpapers.repec.org/RePEc:eee:jfinec:v:118:y:2015:i:1:p:135-167 (working paper:
  https://ideas.repec.org/p/aah/create/2013-41.html)
- **Why:** stocks whose recent returns were strongly right-skewed (long quiet stretches with rare big up days) went on
  to earn clearly less than left-skewed ones; the paper finds a long-short weekly spread of about 19 basis points,
  read as investors overpaying for lottery-like payoffs (in line with skewness-preference theory, e.g. Barberis &
  Huang 2008). Not the same as the MAX effect (idea 5), which looks at the *size* of the biggest days, or volatility
  (ideas 13, high/low vol): skewness is the *shape*, how lopsided the up and down days are, scaled by volatility.
- **Computed as:** `rskew` = sample skewness of daily log returns over the last 63 sessions (~3 months) up to the
  pick's own date, clipped to [-5, 5]; 0 without 40 returns or with no variation. The paper uses 5-minute intraday
  returns over a week; we only have daily closes, so this is the daily-return version (a common simplification), over
  a longer window so it isn't three or four days' noise and to suit our ~90-day hold: a choice, not the paper's
  exact measure. `market.rskew` / `market.rskew_features`; stored for new picks via `market.features` and
  `nn.make_features` (not MODEL_NUMERIC); backfilled for older picks by `research.enrich` using closes up to each
  pick's own date only (other features untouched). Directional (bearish calls flip it, so the rule shorts the most
  right-skewed stock). Research rule: `avoid right-skewed stocks (-z_rskew)`; `z_rskew` is also available to the
  learned ridge/gbm/net.
- **What to look at:** raw and risk-matched lift, t and t_nw, and the luck bar (now 45 tries). Compare against
  "avoid lottery stocks (-z_max5)" and the vol rows: in this sample wild stocks have done better (ideas 5 and 13 ran
  the "wrong" way), so a skewness rule that only repeats them adds little. The paper's effect is short-horizon
  (weekly rebalancing) and decays over a month, so on a 90-day hold expect it to be weak.
- **Note:** until enrich finishes backfilling older picks they read `rskew = 0`; trust the result once `rskew` is out
  of `provisional` in the research kv (coverage share >= 99%). Idea 15 (`delay`) is backfilled first in the same loop
  order, so `rskew` fills in alongside or just after it.
- **Result (final, run 2026-11-18 17:19 UTC, 4,391 beliefs, test from 2024-12-03, n=2,703; coverage `rskew` 100%, zero
  share 0%, not in `provisional`):** lift **+1.45%**, beat **53.4%**, t **4.96** (t_nw **2.90**); risk-matched lift
  **+1.51%**, beat_adj **55.0%**, t **5.43** (t_nw **3.38**). Outlier check: lift_w **+1.26%** (t 5.01, t_nw 2.57),
  median per-call lift +1.13%, top-10 share 24%. n_eff 922. The strongest fixed rule in the log so far: it is in
  `luck.clear`, `clear_adj`, `clear_w` and, alone among fixed rules, `clear_adj_nw` (risk-matched t_nw 3.38 over the
  3.26 bar for 45 tries); not a few lottery tickets (lift_w barely moves, median well above zero). The paper's side
  wins here, unlike MAX (5) and IVOL (13), which ran the other way: the shape of the returns, not their size, is what
  helped. Caveats before reading it as an edge: (a) its raw numbers sit almost on top of the app's own #1 (app +1.49% /
  53.4% / t 4.54 / t_nw 1.91 / lift_w +1.24%), so part of it may be the same picks; there is no agreement measure yet
  (proposed in docs/feature_ideas.md 2026-11-18); (b) 45 rules tried, so one clearing the bar by a small margin is
  still possible luck; (c) fixed rules do not go live; only ranker v2's learned models can use z_rskew, and only through
  `fit_production`'s gate (ridge weight on z_rskew -0.0037, mid-sized: z_max5 +0.0059, z_beta +0.0041).
  Same run: `clear_nw` = gbm, gbm (+ shifted); `clear_adj_nw` = gbm (risk-adjusted), this rule, neural net
  (risk-adjusted); random beat 51.0%. Idea 17 (coskewness) tests whether the market-linked part of skewness carries it.

### 17. Coskewness: stocks that fall hardest when the market swings (Harvey & Siddique)
- **Added:** 2026-11-18
- **Source:** Harvey & Siddique (2000), "Conditional Skewness in Asset Pricing Tests", Journal of Finance 55(3),
  1263-1295: https://econpapers.repec.org/RePEc:bla:jfinan:v:55:y:2000:i:3:p:1263-1295 (author copy:
  https://people.duke.edu/~charvey/Research/Published_Papers/P56_Conditional_skewness_in.pdf)
- **Why:** investors dislike stocks that add left tail to a portfolio, ones that do worst exactly when the market makes
  its biggest moves; the paper finds those negatively coskewed stocks earn a premium (about 3.6% a year in its
  momentum and size portfolios) and that systematic skewness explains part of the momentum effect. The natural
  follow-up to idea 16: realized skewness (`rskew`) is the stock's *own* lopsidedness and was the strongest fixed rule
  yet; coskewness is the *market-linked* part. If coskewness carries the effect, rskew is a priced risk; if it doesn't,
  rskew is more likely the lottery-preference story (or overlap with the app's own #1).
- **Computed as:** daily simple returns of the stock and SPY over the last 252 sessions (~1 year) up to the pick's own
  date; residuals e from a market-model fit on that window, m = SPY's demeaned return; `coskew` = mean(e * m^2) /
  (sqrt(mean(e^2)) * mean(m^2)) (the paper's standardized coskewness, beta_SKD), clipped to [-3, 3]; 0 without 150
  matched days or with no variation. The paper uses 60 monthly returns; we use a year of daily returns (data and
  hold-length choice, not the paper's exact measure). `market.coskew` / `market.coskew_features`; stored for new picks
  via `market.features` and `nn.make_features` (not MODEL_NUMERIC); backfilled for older picks by `research.enrich`
  using closes up to each pick's own date only (other features untouched). Directional (bearish calls flip it, so the
  rule shorts the most positively coskewed stock). Research rule: `negative coskewness premium (-z_coskew)`;
  `z_coskew` is also available to the learned ridge/gbm/net once its coverage passes (learn_keys).
- **What to look at:** raw and risk-matched lift, t, t_nw, lift_w and the luck bar (now 46 tries); compare against
  idea 16 (rskew) and betting against beta (4) / downside beta (11), which also read how a stock moves with SPY. Daily
  coskewness is noisy and the paper's premium is modest, so expect it to be weak; a weak result plus a strong rskew
  points toward the lottery reading of idea 16.
- **Note:** until enrich finishes backfilling older picks they read `coskew = 0`; trust the result once `coskew` is out
  of `provisional` in the research kv (coverage share >= 99%).
- **Result (final, run 2026-11-21 17:36 UTC, 4,391 beliefs, test from 2024-12-03, n=2,703; coverage `coskew` 100%, zero
  share 0.2%, not in `provisional`):** lift **+0.83%**, beat **52.2%**, t **3.00** (t_nw **3.12**); risk-matched lift
  **+0.87%**, beat_adj **53.6%**, t **3.26** (t_nw **3.95**). Outlier check: lift_w **+0.70%** (t 2.86, t_nw 2.62),
  median per-call lift +0.90%, top-10 share 35%. Is it new: same_as_app **24.5%**, n_diff 2,040, lift_diff **+0.40%**
  (t 0.76, t_nw 0.58). Luck bar 3.27 for 46 tries: in `clear_adj` and top of `clear_adj_nw` (risk-matched t_nw 3.95),
  not in `clear` / `clear_nw` / `clear_w` (raw t 3.00 and 3.12 under the bar). Reading: the paper's side wins, about
  half the size of idea 16 (rskew +1.45%), and where it disagrees with the app's #1 it adds nothing measurable
  (lift_diff t 0.58), so it looks like a weaker restatement of what the app already finds rather than a new edge.
  Coskewness does not carry rskew's effect: rskew's own is-it-new numbers (same run: same_as_app 25.2%, n_diff 2,023,
  lift_diff **+1.23%**, t 2.24, t_nw 2.44) are much stronger, which leans toward the stock's own lopsidedness (lottery
  preference), not market-linked tail risk. Caveats: the kv reports n_eff = n (2,703) for this rule and its t_nw sits
  above the plain t, unusual for 90-day overlapping windows (rskew's n_eff is 922), so treat t_nw here with care;
  46 rules tried. Ridge weight on z_coskew -0.0017 (small). Fixed rules do not go live.
- **Also answers idea 16's caveat (a):** rskew picks the same #1 as the app on only 25% of calls and beats the app's #1
  by +1.23% where they differ (t_nw 2.44, under the 3.27 luck bar), so it is mostly *not* the app's picks restated;
  promising but not yet clear of luck on the head-to-head.

### 18. Variability of trading activity: avoid stocks whose trading swings the most (Chordia, Subrahmanyam & Anshuman)
- **Added:** 2026-11-21
- **Source:** Chordia, Subrahmanyam & Anshuman (2001), "Trading activity and expected stock returns", Journal of
  Financial Economics 59(1), 3-32: https://research.iimb.ac.in/fac_pubs/1268 (working paper:
  https://rodneywhitecenter.wharton.upenn.edu/wp-content/uploads/2014/03/0121.pdf)
- **Why:** the paper expected stocks with jumpier liquidity to pay a premium, and found the opposite: a strong
  *negative* link between the variability of dollar volume (and turnover) and later returns, even after controlling for
  the level of trading, size, book-to-market and momentum. A volume-only idea the log hasn't tried: Amihud (8) is the
  *level* of price impact, rvol is the last few weeks' volume, continuing overreaction (9) signs volume by price moves;
  none reads how *unsteady* trading has been.
- **Computed as:** `cvvol` = coefficient of variation (sample std / mean) of daily dollar volume (close x volume) over
  the last 252 sessions (~1 year) up to the pick's own date, clipped to [0, 5]; 0 without 120 priced sessions or with no
  volume. The paper uses monthly dollar volume over 36 months; we use a year of daily data from our feed (IEX by
  default, a slice of total volume, fine for ranking stocks against each other): a data and hold-length choice, not the
  paper's exact measure. Daily CV also rises with event spikes (earnings days), which the monthly version smooths.
  `market.cvvol` / `market.cvvol_features`; stored for new picks via `market.features` and `nn.make_features` (not
  MODEL_NUMERIC); backfilled for older picks by `research.enrich` using closes and volumes up to each pick's own date
  only (other features untouched). Directional (bearish calls flip it, so the rule shorts the stock whose trading swings
  most). Research rule: `steady trading activity (-z_cvvol)`; `z_cvvol` is also available to the learned
  ridge/gbm/net once its coverage passes (learn_keys).
- **What to look at:** raw and risk-matched lift, t, t_nw, lift_w, same_as_app / lift_diff, and the luck bar (now 47
  tries); compare with illiquidity (8, `z_amihud`, which cleared `clear` and `clear_adj` on 2026-11-21) and high vol:
  jumpy trading goes with small, volatile names, and in this sample those have done *well*, so the paper's side may run
  the wrong way here as MAX (5) and IVOL (13) did.
- **Note:** until enrich finishes backfilling older picks they read `cvvol = 0`; trust the result once `cvvol` is out of
  `provisional` in the research kv (coverage share >= 99%).
- **Result (run 2026-11-22 17:21 UTC, 4,391 beliefs, test from 2024-12-03, n=2,703, `cvvol` coverage 100%, out of
  `provisional`):** no edge. Raw lift -0.48% (beat 50.7%, t -1.55, t_nw -0.76); risk-matched lift -0.24% (beat 52.4%,
  t -0.81). lift_w +0.07%; ahead in 2 of 4 stretches (latest +0.49%); picks the app's #1 24% of the time and is -1.32%
  behind it where they differ (t -2.26). Far below the luck bar (3.28 over 49 tries). The paper's "steady trading"
  side does not help here, in line with jumpy, volatile names doing well in this sample. Not a candidate.

### 19. Timing of the 52-week high: stocks that set their high recently (Bhootra & Hur)
- **Added:** 2026-11-21 (late)
- **Source:** Bhootra & Hur (2013), "The timing of 52-week high price and momentum", Journal of Banking & Finance
  37(10), 3773-3782: https://ideas.repec.org/a/eee/jbfina/v37y2013i10p3773-3782.html (also
  https://econpapers.repec.org/RePEc:eee:jbfina:v:37:y:2013:i:10:p:3773-3782)
- **Why:** stocks whose 52-week high was set recently beat stocks whose high was set long ago, by about 0.70% a month
  top decile vs bottom, and the classic "near the 52-week high" strategy (George & Hwang 2004) earns about twice as
  much among recent-high stocks. Read as recency bias: investors anchor on a fresh high and under-react to the news
  that made it, while an old high has faded from view. New to the log: the baseline "near highs (z_dist_high)" reads
  *how far* the price is from its high (and ran the wrong way here, -1.06% on 2026-11-02); this reads *when* the high
  was set. Two stocks 10% below their highs can have set them last week or last year. A position-length idea (the
  paper holds for months), so it suits our ~90-day hold.
- **Computed as:** `hi_age` = sessions since the highest close of the last 252 sessions (~1 year) up to the pick's own
  date, divided by 251 (0 = the high is today, 1 = a year ago); ties take the latest day; 0.5 (neutral, also
  `research.NEUTRAL`) without 200 priced sessions. The paper counts days since the 52-week high; dividing by the window
  only rescales it (rules are z-scored within a belief). `market.hi_age` / `market.hi_age_features`; stored for new
  picks via `market.features` and `nn.make_features` (not MODEL_NUMERIC); backfilled for older picks by
  `research.enrich` using closes up to each pick's own date only (other features untouched). Directional (bearish
  calls flip it, so the rule shorts the stock whose high is the most distant). Research rule:
  `recent 52-week high (-z_hi_age)`; `z_hi_age` is also available to the learned ridge/gbm/net once its coverage passes
  (learn_keys).
- **What to look at:** raw and risk-matched lift, t, t_nw, lift_w, same_as_app / lift_diff, pos_blocks /
  last_block_lift, and the luck bar (now 48 tries). Compare with "near highs (z_dist_high)" and the momentum rows
  (12-1, MAD, echo): a fresh high goes with strong recent momentum, so a result that only restates momentum adds
  little; lift_diff against the app tells whether it picks different stocks.
- **Note:** until enrich finishes backfilling older picks they read the neutral 0.5; trust the result once `hi_age` is
  out of `provisional` in the research kv (coverage share >= 99%). `cvvol` (idea 18) is backfilled first in the same
  loop, so `hi_age` fills in alongside or just after it.
- **Result (run 2026-11-22 17:21 UTC, n=2,703, `hi_age` coverage 100%):** no edge. Raw lift -0.18% (beat 49.9%,
  t -0.53, t_nw -0.43); risk-matched lift -0.09% (beat 51.4%, t -0.28). Ahead in 2 of 4 stretches (latest -1.05%);
  same #1 as the app 27% of the time, -0.97% behind it where they differ (t -1.61). Better than "near highs
  (z_dist_high)" (raw -1.30%, t -3.94) but still nothing. Not a candidate.

### 20. Level of trading activity: low dollar volume (Brennan, Chordia & Subrahmanyam)
- **Added:** 2026-11-21 (night, extra run)
- **Source:** Brennan, Chordia & Subrahmanyam (1998), "Alternative factor specifications, security characteristics,
  and the cross-section of expected stock returns", Journal of Financial Economics 49(3), 345-373:
  https://ideas.repec.org/a/eee/jfinec/v49y1998i3p345-373.html
- **Why:** after Fama-French and Connor-Korajczyk risk adjustment, size and book-to-market, the paper finds a strong
  *negative* link between a stock's dollar trading volume and its later returns, read as a liquidity premium (heavily
  traded stocks are cheap to trade, so investors accept less). Idea 18 (`cvvol`) reads how *unsteady* trading is, and
  Chordia, Subrahmanyam & Anshuman control for the level; this tests the level itself. Amihud (idea 8) is price
  impact per dollar, which mixes volume with volatility; this is volume alone. Also a rough size proxy, since we have
  no market caps. Slow-moving, so it suits our ~90-day hold.
- **Computed as:** `ldvol` = log of mean daily dollar volume (close x volume) over the last 252 sessions (~1 year) up
  to the pick's own date; 15.0 (neutral, also `research.NEUTRAL`) without 120 priced sessions with volume. Our feed is
  IEX by default, a slice of total volume, so the level is not an absolute size but ranks stocks against each other.
  `market.ldvol` / `market.ldvol_features`; stored for new picks via `market.features` and `nn.make_features` (not
  MODEL_NUMERIC); backfilled for older picks by `research.enrich` using closes and volumes up to each pick's own date
  only (other features untouched). Directional (bearish calls flip it, so the rule shorts the most heavily traded
  stock). Research rule: `low dollar volume (-z_ldvol)`; `z_ldvol` is also available to the learned ridge/gbm/net once
  its coverage passes (learn_keys).
- **What to look at:** raw and risk-matched lift, t, t_nw, lift_w, same_as_app / lift_diff, pos_blocks /
  last_block_lift, and the luck bar (now 49 tries). Read it next to illiquidity (z_amihud, which cleared `clear`, is in
  `luck.steady` and was ahead in its latest stretch, +1.73%): if ldvol repeats Amihud, the price-impact part adds
  nothing; if Amihud beats it clearly, volatility per dollar traded is what carries that rule.
- **Note:** until enrich finishes backfilling older picks they read the neutral 15.0; trust the result once `ldvol` is
  out of `provisional` (coverage share >= 99%). Backfilled after `cvvol` and `hi_age` in the same loop.
- **Result (run 2026-11-22 17:21 UTC, n=2,703, `ldvol` coverage 100%):** positive but under the bar. Raw lift +0.81%
  (beat 52.1%, t 2.90, t_nw 1.43); risk-matched lift +0.71% (beat 53.7%, t 2.67). lift_w +0.69%; ahead in 3 of 4
  stretches, latest +2.44%. Same #1 as the app 19% of the time, +0.34% where they differ (t 0.64). Below the luck bar
  (3.28) on every t; not in `clear`, `clear_adj` or `steady`. Picked as the in-sample winner in 6 of 70 PBO splits.
  As expected it reads as a weaker copy of illiquidity (z_amihud: raw +1.21%, t 4.04, t_nw 2.63, risk-matched +1.00%,
  t 3.44, 4 of 4 stretches): price impact per dollar carries more than volume alone. Not a candidate on its own.

### 21. Volatility of volatility: stocks whose own risk has been steadiest (Baltussen, van Bekkum & van der Grient)
- **Added:** 2026-11-22
- **Source:** Baltussen, van Bekkum & van der Grient (2018), "Unknown unknowns: uncertainty about risk and stock
  returns", Journal of Financial and Quantitative Analysis 53(4), 1615-1651:
  https://ideas.repec.org/a/cup/jfinqa/v53y2018i04p1615-1651_00.html (author copy:
  https://personal.eur.nl/vanbekkum/2018JFQA_unknown_unknowns.pdf)
- **Why:** stocks whose volatility itself swings the most ("uncertainty about risk") earn *lower* later returns, by
  about 10% a year top vs bottom quintile in the paper, beyond volatility, idiosyncratic volatility, skewness and
  other known effects; read as investors overpaying for stocks whose risk is hard to pin down. New to the log: the vol
  rows (high/low vol60, IVOL 13) read the *level* of risk, rskew (16) and MAX (5) its *shape*; none reads how
  *unstable* the risk has been. Slow-moving (built from a year), so it suits our ~90-day hold.
- **Computed as:** `vov` = coefficient of variation (sample std / mean) of the annualized realized volatility of 12
  consecutive non-overlapping 21-session blocks ending on the pick's own date (closes up to that date only), clipped
  to [0, 3]; 0.35 (neutral, also `research.NEUTRAL`) without 9 full blocks. The paper uses the daily *implied*
  volatility of at-the-money options over a month; we have no implied-vol history, so this is a realized stand-in: a
  data choice, not the paper's measure, and it partly mixes in volatility clustering around events. `market.vov` /
  `market.vov_features`; stored for new picks via `market.features` and `nn.make_features` (not MODEL_NUMERIC);
  backfilled for older picks by `research.enrich` (other features untouched). Directional (bearish calls flip it, so
  the rule shorts the stock whose volatility swings the most). Research rule: `steady volatility (-z_vov)`; `z_vov` is
  also available to the learned ridge/gbm/net once its coverage passes (learn_keys).
- **What to look at:** raw and risk-matched lift, t, t_nw, lift_w, same_as_app / lift_diff, pos_blocks /
  last_block_lift, and the luck bar (now 50 tries). Compare with "low vol (-z_vol60)" and IVOL: if vov only restates
  low volatility it adds nothing; this sample has rewarded volatile, jumpy names (MAX, IVOL and cvvol all ran the
  wrong way or flat), so the paper's side may fail here too.
- **Note:** until enrich finishes backfilling older picks they read the neutral 0.35; trust the result once `vov` is
  out of `provisional` (coverage share >= 99%).
- **Result (run 2026-11-23 18:06 UTC, n=2,703, `vov` coverage 100%, nothing provisional):** no edge, slightly the
  wrong way. Raw lift -0.50% (beat 50.5%, t -1.77, t_nw -0.99); risk-matched lift -0.42% (beat 51.8%, t -1.54,
  t_nw -0.85). lift_w -0.30% (t -1.26). Ahead in 2 of 4 stretches, latest -0.44%. Same #1 as the app 23% of the time,
  -1.34% behind it where they differ (n_diff 2,070, t -2.48, t_nw -1.17). Milder than "low vol (-z_vol60)" (raw
  -0.87%, t -4.04), so part of it is the low-vol tilt this sample punishes. Not a candidate.
  Also in this run: the equal-weight composite (docs/feature_ideas.md 2026-11-22) came in at raw +0.56% (t 1.68,
  t_nw 0.97), risk-matched +0.38% (t 1.18), 3 of 4 stretches, lift_diff +0.04% (n_diff 1,799): no better than the app.

### 22. Risk-adjusted momentum: the MSCI Momentum Index score (MSCI; momentum per unit of risk)
- **Added:** 2026-11-23
- **Source:** MSCI Momentum Indexes Methodology (July 2025), Sect. 2.2-2.2.2:
  https://www.msci.com/indexes/documents/methodology/2_MSCI_Momentum_Indexes_Methodology_20250725.pdf. The idea of
  scaling momentum by volatility is also studied in academic work, e.g. "Momentum and the cross-section of stock
  volatility" (Queen's University Belfast): https://pure.qub.ac.uk/en/publications/momentum-and-the-cross-section-of-stock-volatility-2/
- **Why:** the index behind the largest momentum ETFs (e.g. MTUM) does not rank on raw past return: it divides the
  6- and 12-month return (both skipping the latest month) by each stock's 3-year volatility, so a steady climber
  beats a wild one with the same gain. Our momentum rows (12-1, frog in the pan, residual, echo, MAD) are all raw
  or path-shape measures, and the vol rows read risk alone; none tests return *per unit of* risk. Slow-moving
  (quarterly rebalance in the index), so it suits our ~90-day hold.
- **Computed as:** `rmom` = average of (P[t-21] / P[t-147] - 1) / sigma and (P[t-21] / P[t-273] - 1) / sigma, where
  sigma = annualized (x sqrt 52) standard deviation of non-overlapping 5-session log returns over the last 756
  sessions (~3 years) up to the pick's own date; only the 6-month part without 12+1 months of history (as MSCI does
  when 12M is missing); clipped to [-10, 10]; 0.0 (neutral) without 6+1 months of history or 50 weekly returns.
  Differences from MSCI, both data/scope choices: no risk-free rate subtracted (the same for every candidate of a
  belief), and the two ratios are averaged raw instead of each being z-scored across a universe first (research
  z-scores the blend within each belief). `market.rmom` / `market.rmom_features`; stored for new picks via
  `market.features` and `nn.make_features` (not MODEL_NUMERIC); backfilled for older picks by `research.enrich`
  using closes up to each pick's own date only (other features untouched). Directional (bearish calls flip it, so the
  rule shorts the stock with the worst return per unit of risk). Research rule: `risk-adjusted momentum (z_rmom)`;
  `z_rmom` is also available to the learned ridge/gbm/net once its coverage passes (learn_keys).
- **What to look at:** raw and risk-matched lift, t, t_nw, lift_w, same_as_app / lift_diff, pos_blocks /
  last_block_lift, and the luck bar (now 51 tries). Read it next to "12-1 momentum (z_mom_12_1)" (same window, raw)
  and "high vol (z_vol60)": this sample has rewarded volatile names, so dividing by volatility may *hurt* here; if it
  beats raw 12-1, scaling by risk carries information; if it tracks low vol, it is the low-vol tilt in disguise.
- **Note:** until enrich finishes backfilling older picks they read the neutral 0.0; trust the result once `rmom` is
  out of `provisional` in the research kv (coverage share >= 99%). Backfilled after `vov` in the same loop.
- **Result (run 2026-12-03 17:50 UTC, n=2,703, `rmom` coverage 100%, nothing provisional):** positive, under the bar.
  Raw lift +0.88% (beat 51.0%, t 2.66, t_nw 1.93); risk-matched lift +0.90% (beat 53.7%, t 2.81, t_nw 1.87).
  lift_w +0.47% (t 1.78), so part of it rides on a few big calls. Ahead in 3 of 4 stretches, latest -0.69%. Same #1
  as the app 33% of the time, +0.52% where they differ (n_diff 1,809, t 0.83). Below the luck bar (3.31, 54 tries)
  on every t; not in `clear`, `clear_adj`, `steady`; never the in-sample winner in the 70 PBO splits. It does beat
  raw "12-1 momentum (z_mom_12_1)" on the same window (+0.66%, t 1.94; risk-matched +0.45%, t 1.37), so scaling by
  3-year risk added a little, and it did not turn into the low-vol tilt this sample punishes ("low vol" stays
  negative, "high vol" +1.05%, t 2.52). Picked into the in-fold equal-weight composite in 3 of 5 folds. Not a
  candidate on its own.

### 23. Exponential-regression momentum: steepest, cleanest 90-day trend (Clenow, "Stocks on the Move")
- **Added:** 2026-12-03
- **Source:** Andreas F. Clenow (2015), *Stocks on the Move: Beating the Market with Hedge Fund Momentum Strategies*,
  ch. "Measuring momentum"; summary with the formula: https://quant-investing.com/blog/how-to-find-stocks-on-the-move-with-a-better-momentum-indicator-exponential-regression
  (an open implementation discussed at https://www.quantconnect.com/forum/discussion/16578). A widely used
  practitioner ranking for swing/position momentum (rebalanced weekly, held for weeks to months).
- **Why:** ranks on the slope of a log-price regression over ~90 sessions, annualized, times the fit's R^2, so a stock
  climbing steadily beats one that got to the same place in a few jumps. Our momentum rows either read a return
  (mom60, 12-1, echo, MAD, rmom per unit of risk) or the *sign pattern* of daily moves over a year (frog in the pan,
  12-1 window skipping a month); none reads how *straight* the recent ~4-month trend is, measured on the price path
  itself and including the latest month. 90 sessions is about our ~90-day hold.
- **Computed as:** `eslope` = (exp(252 * b) - 1) * R^2, where b and R^2 come from an OLS fit of ln(close) on time over
  the last 90 sessions ending on the pick's own date (closes up to that date only); clipped to [-1, 5]; 0.0
  (neutral) without 90 positive closes or a flat series. Clenow also screens out stocks below their 100-day average
  or with a recent 15% gap and sizes by ATR; those are filters and sizing, not the ranking score, and are left out.
  `market.eslope` / `market.eslope_features`; stored for new picks via `market.features` and `nn.make_features`
  (not MODEL_NUMERIC); backfilled for older picks by `research.enrich` (other features untouched). Directional
  (bearish calls flip it, so the rule shorts the stock with the steepest, cleanest decline). Research rule:
  `exponential-regression momentum (z_eslope)`; `z_eslope` is also available to the learned ridge/gbm/net once its
  coverage passes (learn_keys).
- **What to look at:** raw and risk-matched lift, t, t_nw, lift_w, same_as_app / lift_diff, pos_blocks /
  last_block_lift, and the luck bar (now 55 tries). Read it next to "momentum (z_mom60)" (similar window, raw return)
  and "smooth 12-1 momentum (frog in the pan)": if it beats mom60, the R^2 (path quality) carries information; if it
  only matches it, it is recent momentum by another name. Short-term reversal (-z_mom20) runs against the latest
  month, which this score includes.
- **Note:** until enrich finishes backfilling older picks they read the neutral 0.0; trust the result once `eslope`
  is out of `provisional` (coverage share >= 99%). Backfilled after `rmom` in the same loop.
- **Result (run 2026-12-04 17:33 UTC, n=2,703, `eslope` coverage 100%, nothing provisional):** no edge. Raw lift
  +0.35% (beat 49.8%, t 1.02, t_nw 0.54); risk-matched lift +0.58% (beat 51.7%, t 1.76, t_nw 1.18). lift_w +0.14%
  (t 0.54). Ahead in only 2 of 4 stretches (-2.02%, +1.41%, +2.07%, latest -0.07%), the same up-down pattern as
  "momentum (z_mom60)" (raw -0.14%, t -0.42; risk-matched 0.00%), so it is recent momentum with a slightly better
  path filter, nothing more. Same #1 as the app 28% of the time, -0.25% behind it where they differ (n_diff 1,949,
  t -0.43). Well under the luck bar (3.31, 55 tries); not in `clear`, `clear_adj`, `steady`. It won 3 of the 70 PBO
  splits and joined the in-fold composite in 3 of 5 folds, but it is not a candidate on its own. The smoother 12-1
  version ("frog in the pan": raw +0.88%, t 2.81) remains the better momentum read in this sample.

### 24. Post-earnings drift via the earnings announcement return (Chan, Jegadeesh & Lakonishok; Brandt et al.)
- **Added:** 2026-12-04
- **Source:** Chan, Jegadeesh & Lakonishok (1996), "Momentum Strategies", Journal of Finance 51(5) (the 3-day return
  around the latest earnings report predicts the next ~6 months); Brandt, Kishore, Santa-Clara & Venkatachalam
  (2008), "Earnings Announcements are Full of Surprises" (EAR drift is at least as strong as the classic SUE drift);
  and Lerman, Livnat & Mendenhall (2008), "The High-Volume Return Premium and Post-Earnings Announcement Drift", whose
  EAR (days -1..+1 buy-and-hold return minus a benchmark) and abnormal-volume (days -1..+1 over days -63..-8)
  definitions we follow: https://archive.nyu.edu/bitstream/2451/27578/2/SSRN-id1122463.pdf . Overview of the
  anomaly: https://quantpedia.com/strategies/post-earnings-announcement-effect/
- **Why:** post-earnings-announcement drift is one of the oldest and most robust anomalies: prices keep moving for
  weeks to months in the direction of the market's first reaction to an earnings report. The drift runs over about
  one quarter, which matches our ~90-day hold. Nothing in our 23 rows reads earnings events: momentum rows average
  them away over 3-12 months, and rvol / cvvol read volume without the direction of the reaction.
- **Computed as:** we have no earnings calendar, so the report day is proxied by volume. For each session d in the
  last 63 sessions (~one quarter) whose day d+1 is on or before the pick's own date, abnormal volume = mean volume
  over d-1..d+1 / mean volume over d-63..d-8 (positive volumes, at least 30 baseline days). Take the d with the
  highest ratio; if it is under 2x, there is no clear event (typical of ETFs) and `ear` = 0.0 (neutral). Otherwise
  `ear` = (close[d+1] / close[d-2] - 1) - the same for SPY over the same dates, clipped to [-0.5, 0.5]; 0.0 without
  ~6 months of history or SPY on those dates. Closes and volumes up to the pick's own date only. Differences from the
  papers, all data choices: the event day is the biggest volume spike, not a reported date (for single stocks this is
  almost always the earnings day, but it can be other news such as an index add, guidance or M&A); the benchmark is
  SPY, not a size/book-to-market portfolio; our volumes are the IEX slice, fine for a stock's own ratio.
  `market.ear` / `market.ear_features`; stored for new picks via `market.features` and `nn.make_features` (not
  MODEL_NUMERIC); backfilled for older picks by `research.enrich` (other features untouched). Directional (bearish
  calls flip it, so the rule shorts the stock with the worst reaction to its latest report). Research rule:
  `earnings announcement drift (z_ear)`; `z_ear` is also available to the learned ridge/gbm/net once its coverage
  passes (learn_keys).
- **What to look at:** raw and risk-matched lift, t, t_nw, lift_w, same_as_app / lift_diff, pos_blocks /
  last_block_lift, and the luck bar (now 56 tries). Read it next to "heavy recent volume (rvol)" (volume without
  direction) and "short-term reversal (-z_mom20)": a fresh report in the last month is part of mom20, so if EAR only
  mirrors last month's return with the sign flipped, it is reversal by another name. zero_share for `ear` tells how
  many calls had no clear event; if it is high (many ETFs), the rule mostly ties and the lift will be small.
- **Note:** until enrich finishes backfilling older picks they read the neutral 0.0; trust the result once `ear` is
  out of `provisional` (coverage share >= 99%). Backfilled after `eslope` in the same loop.
- **Result (run 2026-12-06 17:43 UTC, n=2,703, `ear` coverage 100%, nothing provisional for it; zero_share 32.1% =
  calls with no clear volume spike):** no edge. Raw lift -0.12% (beat 49.8%, t -0.37, t_nw -0.49); risk-matched lift
  0.00% (beat 51.9%, t 0.00, t_nw -0.01). lift_w -0.47% (t -1.88): clipping the outliers makes it slightly worse, and
  the median call is -0.51%. Ahead in 3 of 4 stretches but all tiny (+0.11%, +0.22%, -0.92%, latest +0.14%). Same #1
  as the app 24% of the time and -0.85% behind it where they differ (n_diff 2,048, t -1.58, t_nw -1.05). Not near the
  luck bar (3.32). Read beside "heavy recent volume (rvol)" (raw -0.15%, t -0.52) and "short-term reversal (-z_mom20)"
  (raw +0.60%, t 1.96, t_nw 1.32): the earnings reaction adds nothing over plain volume, and does not mirror reversal
  either. Likely reasons: the volume-spike proxy catches non-earnings news, a third of calls have no event, and a
  belief's ideas often report at different points of the quarter, so their reactions are of different ages. Not a
  candidate.

### 25. Return acceleration: momentum that is speeding up (Ardila-Alvarez, Forro & Sornette)
- **Added:** 2026-12-05
- **Source:** Ardila-Alvarez, Forro & Sornette (2021), "The acceleration effect and Gamma factor in asset pricing",
  Physica A 569 (SSRN 2645882, 2015): https://ideas.repec.org/p/chf/rpseri/rp1530.html ; summaries with the
  definition and numbers: https://cxoadvisory.com/momentum-investing/return-acceleration-more-effective-than-momentum
  and https://rpc.cfainstitute.org/blogs/enterprising-investor/2016/dumb-alpha-accelerating-momentum . US stocks
  1963-2013: a decile long/short on acceleration earned ~12% a year (Sharpe ~0.46 vs ~0.09 for momentum), beat
  momentum in 12 of 13 sectors and in about two-thirds of the parameter variants; momentum-sorted portfolios are
  explained by the Gamma factor but not the reverse. Best variant: 6-month ranking, 6-month holding. Caveats from the
  sources: gross of costs, some parameter snooping, weaker in the first half of the sample; Wes Gray (Alpha
  Architect) found it weaker than frog-in-the-pan momentum in their tests.
- **Why:** every momentum row we have reads a *level* (a return over some window, its smoothness, or its risk-adjusted
  size). Acceleration reads the *change*: is the latest half-year better than the half-year before it? A stock up 30%
  in both halves scores 0; one up 5% then 30% scores high. Our echo row (mom_12_7) reads only the older half and
  12-1 reads both together, so neither captures the difference. 6-month windows fit our ~90-day hold.
- **Computed as:** `acc` = (close[i] / close[i-126] - 1) - (close[i-126] / close[i-252] - 1), i = the pick's own date
  (closes up to it only), clipped to [-2, 2]; 0.0 (neutral) without 252 sessions of positive closes. Simple returns,
  as in the paper's "first difference of successive returns". `market.acc` / `market.acc_features`; stored for new
  picks via `market.features` and `nn.make_features` (not MODEL_NUMERIC); backfilled for older picks by
  `research.enrich` (other features untouched). Directional (bearish calls flip it, so the rule shorts the stock whose
  trend is slowing the most). Research rule: `return acceleration (z_acc)`; `z_acc` is also available to the learned
  ridge/gbm/net once its coverage passes (learn_keys).
- **What to look at:** raw and risk-matched lift, t, t_nw, lift_w, same_as_app / lift_diff, pos_blocks /
  last_block_lift, and the luck bar (now 57 tries). Read it next to "momentum (z_mom60)", 12-1 momentum and the echo
  (z_mom_12_7): acceleration is roughly "recent half minus older half", so if it just mirrors mom60 it adds nothing;
  if the echo row is positive and this is too, they contradict each other (one rewards the older half, the other
  penalizes it), and the stronger one tells which half carries the information in our sample.
- **Note:** until enrich finishes backfilling older picks they read the neutral 0.0; trust the result once `acc` is
  out of `provisional` (coverage share >= 99%). Backfilled after `ear` in the same loop (cheap: closes only).
- **Result (run 2026-12-07 17:31 UTC, n=2,703, `acc` out of provisional):** no edge. Raw lift -0.36% (beat 50.6%,
  t -1.11, t_nw -0.54); risk-matched lift 0.00% (beat 51.5%, t 0.00, t_nw 0.00). lift_w -0.19% (t -0.73), median call
  -0.19%. Ahead in only 2 of 4 stretches (-2.61%, +0.60%, +1.00%, latest -0.43%); the decay trend rises (slope +1.9%,
  t_nw 1.72) only because the first stretch was so bad. Same #1 as the app 23% of the time and -1.15% behind it where
  they differ (n_diff 2,077, t -2.03, t_nw -0.90). Not near the luck bar (3.32). Read beside "momentum (z_mom60)" (raw
  -0.14%, t -0.42, same 0.00% risk-matched) it looks like a noisier copy of plain medium-term momentum, which also has
  no edge in our calls; acceleration adds nothing over it. Not a candidate.

### 26. Betting against correlation: the stock least tied to the market (Asness, Frazzini, Gormsen & Pedersen)
- **Added:** 2026-12-06
- **Source:** Asness, Frazzini, Gormsen & Pedersen (2020), "Betting against correlation: Testing theories of the
  low-risk effect", Journal of Financial Economics 135(3), 629-652 (Fama-DFA best paper prize):
  https://econpapers.repec.org/RePEc:eee:jfinec:v:135:y:2020:i:3:p:629-652 ; AQR summary:
  https://www.aqr.com/Insights/Perspectives/Betting-Against-Correlation ; practitioner write-up:
  https://alphaarchitect.com/low-volatility-investing-insight-bet-against-correlation/ . BAC (long low-correlation,
  short high-correlation stocks with volatility held equal) earns a Fama-French 5-factor alpha of about 0.6% a month
  (t 5.25) in US stocks and about 0.4% (t 3.47) globally; the paper splits betting against beta into BAC (the
  leverage-constraint part) and betting against volatility (the lottery-demand part).
- **Why:** beta = correlation with the market x (stock vol / market vol). Our rows already test the whole of beta
  (idea 4, BAB: no lift once risk is matched), total volatility (low vol lost) and idiosyncratic volatility (idea 13),
  but never correlation on its own, which is the part the paper argues carries the leverage-constraint premium and
  which is unrelated to how volatile the stock is. Within a belief's ideas (often stocks of one theme with similar
  volatility), the one that moves least with the S&P is a cleaner test of that claim than beta was.
- **Computed as:** `corr` = Pearson correlation of the stock's overlapping 3-day log returns with SPY's over the same
  dates, from the last 1,260 sessions (~5 years) up to the pick's own date (closes up to that date only), as in
  Frazzini & Pedersen's (2014) beta construction; clipped to [-1, 1]; 0.5 (neutral, a typical stock, also the
  `research.NEUTRAL` fill) with under 250 matched returns. Differences from the paper: it ranks on correlation inside
  volatility quintiles and uses at least 750 days; we rank within a belief's few ideas without a volatility sort and
  accept 1 year (young listings). `market.corr` / `market.corr_features`; stored for new picks via `market.features`
  and `nn.make_features` (not MODEL_NUMERIC); backfilled for older picks by `research.enrich` (other features
  untouched). Directional, like beta (bearish calls flip it, so the rule shorts the most market-correlated stock).
  Research rule: `betting against correlation (-z_corr)`; `z_corr` is also available to the learned ridge/gbm/net once
  its coverage passes (learn_keys).
- **What to look at:** the risk-matched lift and beat (`lift_adj` / `beat_adj`, vs an S&P scaled to each stock's beta)
  more than raw lift: like BAB, low correlation means low beta, which trails in a rising market. Read it next to
  "betting against beta (-z_beta)" and "low idiosyncratic vol (-z_ivol)": a low-correlation stock with normal vol has
  high idiosyncratic vol, so if BAC loses where -ivol wins, it is the idiosyncratic-vol effect showing through. Also
  t_nw, lift_w, same_as_app / lift_diff, pos_blocks / last_block_lift and the luck bar (now 58 tries).
- **Note:** until enrich finishes backfilling older picks they read the neutral 0.5; trust the result once `corr` is
  out of `provisional` (coverage share >= 99%). Backfilled after `acc` in the same loop (closes only; up to ~1,260
  returns per pick, cheap).
- **Result (run 2026-12-09 22:59 UTC, n=2,703, `corr` coverage 100%, out of provisional):** no edge. Raw lift +0.33%
  (beat 51.1%, t 1.13, t_nw 1.00); risk-matched +0.62% (beat 53.9%, t 2.20, t_nw 1.75). The raw lift is a few big
  winners: lift_w -0.22% (t -0.92), median call -0.32%, top10_share 1.23 (the 10 best calls carry more than the whole
  lift). Ahead in 3 of 4 stretches, latest -0.55%; decay slope -0.8% (t_nw -1.37), no CUSUM alarm. Same #1 as the app
  17% of the time and -0.24% behind it where they differ (n_diff 2,235, t -0.47). Not near the luck bar (3.33). The
  risk-matched lift is the low-beta effect again (correlation is part of beta): like BAB (idea 4) it looks better
  against a beta-scaled S&P, but not enough to matter and not robust to outliers. Not a candidate.

### 27. Salience theory: avoid the stock whose standout days were up days (Cosemans & Frehen)
- **Added:** 2026-12-07
- **Source:** Cosemans & Frehen (2021), "Salience theory and stock prices: Empirical evidence", Journal of Financial
  Economics 140(2), 460-483: https://econpapers.repec.org/RePEc:eee:jfinec:v:140:y:2021:i:2:p:460-483 ; working paper
  with the definitions: https://www.cfr-cologne.de/download/kolloquium/2017/CosemansFrehen.pdf ; built on Bordalo,
  Gennaioli & Shleifer's salience theory of choice. US stocks: the high-minus-low ST decile spread earns -1.91% a month
  equal-weighted (Newey-West t -13.1) and -0.80% value-weighted (t -5.2); five-factor alphas -2.04% / -1.01%. It
  survives controls for MAX (shrinks but stays significant), skewness, idiosyncratic skewness and short-term reversal,
  and a 14-characteristic Fama-MacBeth regression (all t above 3.0). Caveat: the paper tests one month ahead (it holds
  when ST is lagged a further month, longer horizons not reported), so our 90-day hold is a stretch of its horizon.
- **Why:** salient thinkers overweight the days a stock stood out most from the market. If its standout days were up
  days the stock looks like a lottery ticket and gets overbought (low later returns); if they were down days it looks
  riskier than it is and gets oversold. Our lottery-style rows read the *size* of big days (MAX, idea 5) or the shape
  of the whole distribution (realized skew, idea 16, our live rule; coskewness, idea 17); none weights days by how far
  they stood out *from the S&P that day*, which is the paper's point (a 5% day when the market rose 5% is not salient).
- **Computed as:** `st` = over the last 21 daily simple returns up to the pick's own date (closes up to that date
  only), salience of day s = |r_s - m_s| / (|r_s| + |m_s| + 0.1) with m_s = SPY's return that day; days ranked by
  salience (1 = most salient, ties in date order) get weight 0.7^rank rescaled to average 1; ST = salience-weighted
  mean return minus the plain mean (= cov(weight, return)); clipped to [-0.5, 0.5]; 0.0 (neutral, also the default
  fill) with under 15 matched returns. theta 0.1 and delta 0.7 are the paper's baseline. Difference from the paper:
  SPY (value-weighted) as the reference return instead of the equal-weighted CRSP index (the paper reports the
  value-weighted reference gives the same picture). `market.st` / `market.st_features`; stored for new picks via
  `market.features` and `nn.make_features` (not MODEL_NUMERIC); backfilled for older picks by `research.enrich` (other
  features untouched). Directional (bearish calls flip it, so the rule shorts the stock with the most salient upside).
  Research rule: `avoid salient upside (-z_st)`; `z_st` is also available to the learned ridge/gbm/net once its
  coverage passes (learn_keys).
- **What to look at:** raw and risk-matched lift, t, t_nw, lift_w, same_as_app / lift_diff, pos_blocks /
  last_block_lift and the luck bar (now 59 tries). Read it next to "avoid right-skewed stocks (-z_rskew)" (the live
  rule), "avoid lottery stocks (-z_max5)" and "short-term reversal (-z_mom20)": a high-ST stock usually also had a big
  up day and a good month, so if -z_st only mirrors -z_rskew or reversal, same_as_app and lift_diff against those rows
  will show it. A useful result is a lift that holds where it picks a different #1 from -z_rskew.
- **Note:** until enrich finishes backfilling older picks they read the neutral 0.0; trust the result once `st` is out
  of `provisional` (coverage share >= 99%). Backfilled after `corr` in the same loop (21 returns per pick, cheap).
  `corr` is still filling in (96% today), so `st` will lag it by a day or two.
- **Result (run 2026-12-09 22:59 UTC, n=2,703, `st` coverage 100%, out of provisional):** a modest, broad, steady
  effect that does not clear the luck bar. Raw lift +0.74% (beat 51.4%, t 2.32, t_nw 2.13); risk-matched +0.83% (beat
  52.9%, t 2.72, t_nw 2.80). Not a few lottery tickets: lift_w +0.74% (t 2.90, t_nw 2.73), median call +0.39%,
  top10_share 0.51. Ahead in 3 of 4 stretches, latest +0.53%, block spread 1.9% (one of the narrowest); no decay (slope
  +0.06%, t_nw 0.05), no CUSUM alarm. Same #1 as the app 26% of the time and +0.28% ahead of it where they differ
  (n_diff 2,003, t 0.53, t_nw 0.40). Below the luck bar (3.33 at 57 tests / 59 tries ever), so not in `clear`/`steady`.
  Next to the live rule "avoid right-skewed stocks (-z_rskew)" (raw +1.45%, t 4.96, t_nw 2.90) it is about half the
  size; both lean against lottery-shaped recent returns, so most of it is probably the same effect seen another way
  (the kv has no rule-vs-rule same-#1 share to confirm). Not a candidate on its own; worth keeping as a learned-model
  input (z_st is in learn_keys).

### 28. Short-term momentum: last month's move continues if it came on heavy trading, reverses if light (Medhat & Schmeling)
- **Added:** 2026-12-10
- **Source:** Medhat & Schmeling (2022), "Short-term Momentum", Review of Financial Studies 35(3), 1480-1526:
  https://econpapers.repec.org/RePEc:oup:rfinst:v:35:y:2022:i:3:p:1480-1526. ; working paper:
  https://repec.cepr.org/repec/cpr/ceprdp/DP15857.pdf ; practitioner summary: https://alphaarchitect.com/short-term-momentum/ .
  US stocks 1963-2018, double sort on last month's return and last month's share turnover: winners-minus-losers earns
  +1.37% a month in the highest-turnover decile (t 4.74; continuation) and -1.41% in the lowest (t 7.13; the classic
  reversal). Short-term momentum is strongest among large, liquid stocks, survives trading costs, does not reverse
  within 12 months (the reversal leg fades after ~2 months), and holds in 22 developed markets and back to 1926.
- **Why:** our plain short-term reversal row (idea 12, -z_mom20) mixes two opposite effects. The paper's point is that
  turnover tells them apart: a month's move made on heavy trading carries information and keeps going; one made on
  light trading is liquidity noise and snaps back. Its 12-month persistence fits our 90-day hold better than most
  one-month signals. None of our rows conditions last month's return on last month's trading.
- **Computed as:** `atv` (abnormal turnover) = log(mean daily volume over the last 21 sessions up to the pick's own date
  / mean daily volume over the 231 sessions before them), volumes up to that date only; zero-volume days skipped;
  clipped to [-3, 3]; 0.0 (neutral) with under 120 base or 15 recent usable days. Rule `short-term momentum (z_mom20 x
  z_atv)` = z_mom20 x z_atv: high for the heavy-volume winner and the light-volume loser (a long), the mirror image for a
  bearish call (mom20 is directional, atv is not, so the product flips with the call). Differences from the paper: it
  sorts on the level of share turnover (volume / shares outstanding) across all stocks; we have no share counts, so we
  use each stock's turnover against its own past ~11 months (shares outstanding barely move within a year, so the
  volume ratio equals the turnover ratio). That is "unusually heavy for this stock", not "heavily traded stock", so it
  is closer to the abnormal-volume reading of the effect; and we rank a belief's few ideas, not deciles. Uses the
  stored 20-session return (`mom20`), so only `atv` is new. `market.atv` / `market.atv_features`; stored for new picks
  via `market.features` and `nn.make_features` (not MODEL_NUMERIC); backfilled for older picks by `research.enrich`
  (other features untouched). `z_atv` is also available to the learned ridge/gbm/net once its coverage passes.
- **What to look at:** raw and risk-matched lift, t, t_nw, lift_w, same_as_app / lift_diff, pos_blocks /
  last_block_lift and the luck bar (now 60 tries). Read it next to "short-term reversal (-z_mom20)" and "heavy recent
  volume (rvol)": if this row beats reversal while picking a different #1 often, the turnover split adds something; if
  it only mirrors -z_mom20 (or rvol on its own), it doesn't.
- **Note:** until enrich finishes backfilling older picks they read the neutral 0.0; trust the result once `atv` is
  out of `provisional` (coverage share >= 99%). Backfilled after `st` in the same loop (volumes only, cheap).
- **Interim (run 2026-12-11 17:36 UTC, n=2,703, `atv` coverage 98.8%, still provisional; not final):** nothing there.
  Raw lift +0.06% (beat 50.6%, t 0.18, t_nw 0.22); risk-matched +0.09% (beat 51.2%, t 0.28, t_nw 0.32); lift_w +0.09%
  (t 0.38), median call +0.16%, top10_share 7.1 (the sum is near zero, so a few calls dominate it). Ahead in 2 of 4
  stretches (-0.36%, +0.15%, -0.06%, latest +0.49%); decay slope +0.86% (t_nw 1.83), no CUSUM alarm. Same #1 as the app
  22% of the time and -0.61% behind it where they differ (n_diff 2,097, t -1.09). The last 1.2% of calls can't move
  this much; record as final once `atv` is out of `provisional`.
- **Result (run 2026-12-12 17:34 UTC, n=2,703, `atv` coverage 100%, out of provisional):** nothing there; the turnover
  split adds nothing to last month's return in our calls. Raw lift +0.08% (beat 50.6%, t 0.25, t_nw 0.25, block t 0.53
  on 7 stretches); risk-matched +0.10% (beat 51.4%, t 0.32, t_nw 0.32). lift_w +0.12% (t 0.48), median call +0.21%,
  top10_share 4.9 (sum near zero). Ahead in 2 of 4 stretches (-0.22%, +0.24%, 0.00%, latest +0.32%), the narrowest
  block spread on the board (0.5%) because it is close to random; decay slope +0.69% (t_nw 1.48), no CUSUM alarm. Same
  #1 as the app 22% of the time and -0.58% behind it where they differ (n_diff 2,099, t -1.03, t_nw -0.66). Plain
  short-term reversal (-z_mom20) is +0.60% (t 1.96, t_nw 1.32) on the same calls, so conditioning on unusual volume
  took a weak signal to zero rather than sharpening it. Far below the luck bar (3.34 at 59 tests / 61 tries ever).
  Not a candidate; z_atv stays available to the learned models.

### 29. Left-tail momentum: avoid the stock with the biggest recent crash days (Atilgan, Bali, Demirtas & Gunaydin)
- **Added:** 2026-12-11
- **Source:** Atilgan, Bali, Demirtas & Gunaydin (2020), "Left-tail momentum: Underreaction to bad news, costly
  arbitrage and equity returns", Journal of Financial Economics 135(3), 725-753:
  https://econpapers.repec.org/RePEc:eee:jfinec:v:135:y:2020:i:3:p:725-753 ; practitioner summaries:
  https://alphaarchitect.com/left-tail-risk-and-left-tail-momentum/ ,
  https://www.cxoadvisory.com/equity-premium/underestimating-left-tail-persistence-among-individual-stocks/ . US stocks
  1962-2014 (price >= $5) plus international 1988-2014: each month-end, left-tail risk from the past 250 daily returns
  (1% / 5% VaR, 1% / 5% expected shortfall); the highest-minus-lowest decile earns about -0.94% a month in alpha
  (t -4.42), driven by the high-risk decile lagging; the negative relation lasts up to ~6 months. It survives controls
  for idiosyncratic volatility, betting against beta and lottery demand (MAX), and is strongest in retail-held,
  low-attention, hard-to-arbitrage stocks. The authors' reading: investors underestimate how persistent left-tail risk
  is, so stocks with big recent losses stay overpriced (underreaction to bad news). Caveat: gross of costs; the effect
  sits mostly in the top one or two deciles.
- **Why:** our risk rows read total volatility (vol60), stock-specific volatility (ivol, idea 13), systematic downside
  (dbeta, idea 11; coskew, idea 17), the right tail (max5, idea 5) and the shape of the whole distribution (rskew, idea
  16, the live rule; it rewards *left*-skew). None reads the size of a stock's own worst days. The paper says big left
  tails predict *low* returns, while rskew's live result says left-skewed stocks did *well*; a stock can have a fat left
  tail and still be left- or right-skewed, so this row asks whether crash-prone stocks lag once the shape is set aside.
  The ~6-month persistence fits our ~90-day hold.
- **Computed as:** `ltail` = the 5% expected shortfall of the last 250 daily simple returns up to the pick's own date
  (closes up to that date only), as a positive loss: minus the mean of the worst round(5% x n) returns (12-13 days);
  days with a missing or non-positive close skipped; clipped to [0, 0.5]; 0.045 (neutral, a typical stock; also the
  `research.NEUTRAL` fill) with under 200 usable returns. ES5 rather than VaR1 because it uses more days (less noise)
  and the paper reports all four measures give the same picture. Differences from the paper: decile sorts across all
  stocks, monthly rebalancing; we rank a belief's few ideas. `market.ltail` / `market.ltail_features`; stored for new
  picks via `market.features` and `nn.make_features` (not MODEL_NUMERIC); backfilled for older picks by
  `research.enrich` (other features untouched). Directional (bearish calls flip it, so the rule shorts the stock with
  the biggest left tail). Research rule: `avoid left-tail risk (-z_ltail)`; `z_ltail` is also available to the learned
  ridge/gbm/net once its coverage passes (learn_keys). Brain page label: "its worst days over the past year".
- **What to look at:** raw and risk-matched lift, t, t_nw, lift_w, same_as_app / lift_diff, pos_blocks /
  last_block_lift and the luck bar (now 61 tries). Read it next to "low vol (-z_vol60)" / "high vol (z_vol60)" (ES5
  tracks volatility closely; if -z_ltail only mirrors low vol it adds nothing, and high vol has led low vol in our
  calls), "low idiosyncratic vol (-z_ivol)" and the live rule "avoid right-skewed stocks (-z_rskew)": if -z_ltail and
  -z_rskew are both positive they lean opposite ways on the left tail, and the risk-matched numbers say which holds.
- **Note:** until enrich finishes backfilling older picks they read the neutral 0.045; trust the result once `ltail` is
  out of `provisional` (coverage share >= 99%). Backfilled after `atv` in the same loop (closes only, cheap).
- **Interim (run 2026-12-12 17:34 UTC, n=2,703, `ltail` coverage 98.8%, still provisional; not final):** the paper's
  direction loses in our calls. Raw lift **-1.92%** (beat 46.0%, t -5.86, t_nw -1.91, block t -1.51 on 7 stretches);
  risk-matched -0.96% (beat 49.2%, t -3.07, t_nw -1.29); lift_w -1.01% (t -4.18, t_nw -1.44), median call -0.48%.
  Behind in all 4 stretches (-3.74%, -2.35%, -0.44%, latest -1.17%). Same #1 as the app 17% of the time and -2.96%
  behind it where they differ (n_diff 2,234, t -5.71, t_nw -1.76). n_eff only 287 of 2,703: the calls that drive it
  share market stretches, so the plain t overstates it about threefold. Read: avoiding crash-prone stocks mostly means
  avoiding volatile ones, and "high vol (z_vol60)" led in our test period (+1.05%, t 2.52); risk-matching halves the
  gap, as expected if it is mostly that. The mirror rule (pick the biggest left tail) is not tested and would be an
  after-the-fact flip, so it isn't added. Record as final once `ltail` is out of `provisional`.
- **Result (run 2026-12-13 17:35 UTC, n=2,703, `ltail` coverage 100%, out of provisional):** the paper's direction
  loses in our calls, and most of that is volatility. Raw lift **-1.92%** (beat 46.0%, t -5.86, t_nw -1.91, block t
  -1.51 on 7 stretches); risk-matched **-0.96%** (beat 49.2%, t -3.06, t_nw -1.28, block t -1.01). lift_w -1.02% (t
  -4.18, t_nw -1.43), median call -0.48%. Behind in all 4 stretches (-3.73%, -2.32%, -0.48%, latest -1.16%); decay slope
  +1.44% (t_nw 0.75), so the gap has narrowed but not closed. Same #1 as the app 17% of the time and -2.97% behind it
  where they differ (n_diff 2,231, t -5.71, t_nw -1.75). n_eff only 286 of 2,703: the plain t overstates it about
  threefold. "low vol (-z_vol60)" is -0.87% on the same calls and "high vol (z_vol60)" +1.05% (t 2.52), and
  risk-matching halves the gap, so avoiding big left tails here mostly means avoiding volatile stocks in a period when
  they led. Under the luck bar's 3.34 on t_nw and block t. Not a candidate; the mirror rule is not added (an
  after-the-fact flip). z_ltail stays available to the learned models.

### 30. Capital gains overhang: holders sitting on gains (Grinblatt & Han)
- **Added:** 2026-12-12
- **Source:** Grinblatt & Han (2005), "Prospect theory, mental accounting, and momentum", Journal of Financial
  Economics 78(2), 311-339: https://ideas.repec.org/a/eee/jfinec/v78y2005i2p311-339.html (working paper:
  https://econpapers.repec.org/RePEc:ysm:wpaper:amz2533). Investors who hold on to losers and sell winners too early
  (the disposition effect, from prospect theory and mental accounting) keep prices from reaching value; the gap closes
  slowly, which looks like momentum. A turnover-weighted proxy for holders' unrealised gain (capital gains overhang,
  CGO) predicts returns, and past returns lose their predictive power once CGO is controlled for. Same measure used by
  Wang, Yan & Yu (2017, JFE 123(2)), 1964-2014: Fama-MacBeth coefficient on CGO 1.18 (t 7.48):
  https://www.pbcsf.tsinghua.edu.cn/__local/9/08/79/DAC6460A5597513BE0C72991D32_F2904059_C0A4B.pdf . Related: Frazzini
  (2006), "The Disposition Effect and Underreaction to News", Journal of Finance (NBER w8734).
- **Why:** our momentum rows measure the path of the price (12-1, smooth, residual, echo, risk-adjusted, Clenow,
  acceleration) and our volume-profile rows measure where the most shares traded over 120 days (vp_poc_dist). None
  measures the price against what current holders actually paid, with old purchases fading out as shares change hands,
  which is the paper's channel. If the disposition effect drives our momentum results, this should match or beat them
  where it picks a different #1. Its horizon (months) fits our ~90-day hold.
- **Computed as:** `cgo` = 1 - RP / P, both as of 5 sessions before the pick's date (the paper lags a week to keep bid-ask
  bounce out); RP = sum_k w_k P_k / sum_k w_k over the last 750 sessions (~3 years) up to then, w_k = V_k x prod_{j>k}
  (1 - V_j), with V_k the day's turnover. We have no share counts, so V_k = 0.8% x (day's volume / the stock's mean
  volume in the window), capped at 0.5: the shape of the weights follows the stock's own trading, the overall speed is a
  typical US stock's (~200% a year; at that speed purchases from 3 years back keep under 1% weight). Days with a missing
  close or zero volume are skipped; 0.0 (neutral, also the default fill) with under 250 usable days; clipped to [-1, 1].
  Differences from the paper: weekly data over 5 years with real turnover; daily over 3 years with the proxy; we rank a
  belief's few ideas, not the cross-section. `market.cgo` / `market.cgo_features`; stored for new picks via
  `market.features` and `nn.make_features` (not MODEL_NUMERIC); backfilled for older picks by `research.enrich` (other
  features untouched). Directional (bearish calls flip it, so the rule shorts the stock with the biggest unrealised
  loss). Research rule: `capital gains overhang (z_cgo)`; `z_cgo` is also available to the learned ridge/gbm/net once its
  coverage passes (learn_keys). Brain page label: "its price vs what holders paid".
- **What to look at:** raw and risk-matched lift, t, t_nw, block t (lift_t_im), lift_w, same_as_app / lift_diff,
  pos_blocks / last_block_lift and the luck bar (now 62 tries). Read it next to "12-1 momentum", "intermediate momentum
  (z_mom_12_7)" (+1.03%, t 3.02 today) and "near most-traded price (vp)": if it only restates momentum, its lift will
  track z_mom_12_7 closely; the paper's claim is that it should do at least as well.
- **Note:** until enrich finishes backfilling older picks they read the neutral 0.0; trust the result once `cgo` is out
  of `provisional` (coverage share >= 99%). Backfilled after `ltail` in the same loop (closes and volumes, ~750 days a
  pick, cheap).
- **Interim (run 2026-12-13 17:35 UTC, n=2,703, `cgo` coverage 98.5%, still provisional; not final):** leaning
  negative, not significant on the honest errors. Raw lift **-0.74%** (beat 49.5%, t -2.25, t_nw -1.08, block t -1.05
  on 7 stretches); risk-matched -0.67% (beat 51.3%, t -2.13, t_nw -1.09). lift_w -0.31% (t -1.17), median call -0.22%.
  Ahead in 2 of 4 stretches (-3.08%, +0.17%, +1.19%, latest -1.27%); decay slope +1.30% (t_nw 1.01). Same #1 as the app
  32% of the time and -1.87% behind it where they differ (n_diff 1,842, t -2.96, t_nw -1.36). n_eff 617. So far it does
  not restate intermediate momentum (z_mom_12_7 +1.03%, t 3.02, ahead in 4 of 4) and does worse than it. Record as
  final once `cgo` is out of `provisional`.
- **Result (run 2026-12-13 23:44 UTC, n=2,703, `cgo` coverage 100%, out of provisional):** the paper's direction loses
  slightly in our calls; nothing reliable. Raw lift **-0.70%** (beat 49.8%, t -2.12, t_nw -0.96, block t -0.93 on 7
  stretches); risk-matched **-0.64%** (beat 51.4%, t -2.02, t_nw -1.00, block t -0.99). lift_w -0.27% (t -1.01, t_nw
  -0.51), median call -0.22%. Ahead in 2 of 4 stretches (-3.23%, +0.37%, +1.23%, latest -1.19%); decay slope +1.43%
  (t_nw 1.09). Same #1 as the app 32% of the time and -1.80% behind it where they differ (n_diff 1,844, t -2.86, t_nw
  -1.25). n_eff 554. Shrunk toward the pack: -0.21%. It does not restate intermediate momentum (z_mom_12_7 +1.03%, ahead
  in 4 of 4), and does worse than it, so in our calls the disposition-effect reading of momentum does not carry over to
  ranking a belief's few ideas. Far under the luck bar (3.35). Not a candidate. z_cgo stays available to the learned
  models; it sits in 2 of 5 folds of the equal-weight composite.

### 31. New issues puzzle: avoid recent listings (Ritter; Loughran & Ritter)
- **Added:** 2026-12-13
- **Source:** Ritter (1991), "The Long-Run Performance of Initial Public Offerings", Journal of Finance 46(1), 3-27;
  Loughran & Ritter (1995), "The New Issues Puzzle", Journal of Finance 50(1), 23-51:
  https://ideas.repec.org/a/bla/jfinan/v50y1995i1p23-51.html (also https://econpapers.repec.org/RePEc:bla:jfinan:v:50:y:1995:i:1:p:23-51).
  Firms going public in 1970-1990 returned about 5% a year over the five years after listing; an investor needed 44%
  more money in issuers than in same-size non-issuers to be equally rich five years on; book-to-market explains only a
  modest part. Longer-run and pre-NASDAQ evidence: Gompers & Lerner (2003), NBER w8505:
  https://www.nber.org/papers/w8505 (the underperformance shrinks with value weighting and some factor models, so it
  is a debated, mostly small-cap effect). The 2020-2021 SPAC and IPO wave is a recent, large out-of-sample case.
- **Why:** no rule reads how long a stock has traded. Beliefs about themes (AI, energy, space, crypto) often list
  recent IPOs and de-SPACs next to established names, and the paper's horizon (years) is far longer than our 90 days,
  so the drag should be there at every checkpoint. Distinct from momentum, volatility and liquidity rows, though young
  listings tend to be volatile and illiquid, so read the risk-matched numbers.
- **Computed as:** `list_age` = calendar years from the first daily bar we have to the pick's own date, capped at 2.5;
  dates up to the pick's date only; 2.5 (neutral, also `research.NEUTRAL`) when there is no bar on or before it. Our
  history starts ~5 years before the day features are computed, so long-listed stocks read 2.5 for every test-period
  pick; 2.5 rather than 3 leaves a margin, because the earliest test picks (Dec 2024) have only ~3.07 years behind them
  when backfilled now, and a thin stock's first bar can come weeks after the window opens. `market.list_age` /
  `list_age_features`; stored for new picks via `market.features` and `nn.make_features` (not MODEL_NUMERIC);
  backfilled by `research.enrich` (other features untouched). Directional (bearish calls flip it, so the rule shorts
  the youngest). Rule `avoid recent listings (z_list_age)`. Most beliefs hold no recent listing, so all their ideas tie
  at z = 0; ties are broken by a pseudo-random draw (the 5th-8th digits of the stored log price, weight 1e-6), not by
  row order, which could hand the rule the stored #1 and its look-ahead. So on tied beliefs the row is a random pick,
  and its lift comes from the beliefs that contain a recent listing, diluted. Brain page label: "how long it has been
  listed". `z_list_age` is available to the learned models once coverage passes. Differences from the paper: it
  compares issuers with matched non-issuers over 3-5 years; we rank a belief's few ideas over 90 days, and "listing" is
  "first bar in our data".
- **Caveat:** a ticker change can restart a stock's history under its new symbol and make an old company read young
  (e.g. if Alpaca serves FB-era Meta bars only under FB). Once backfilled, spot-check a few renamed tickers' stored
  `list_age` (read-only SQL on a handful of picks, not a scan) before trusting a result.
- **What to look at:** raw and risk-matched lift, t, t_nw, block t, lift_w, same_as_app / lift_diff (lift_diff is the
  cleaner read here: it is the calls where the rule moved off the app's #1), pos_blocks and the luck bar (now 63
  tries). Read next to "high vol (z_vol60)" and "illiquidity premium (z_amihud)": young listings are both, and high vol
  led in our test period, so a negative raw lift with a near-zero risk-matched lift would be volatility again.
- **Note:** until enrich backfills older picks they read the neutral 2.5; trust the result once `list_age` is out of
  `provisional`. Backfilled after `cgo` in the same loop (dates only, very cheap).
- **Check (run 2026-12-13 23:44 UTC):** `list_age` coverage only 21.1% of test-period calls (still provisional), so no
  interim number is quoted. Backfill continues hourly with the other enrich work.
- **Result (run 2026-12-17 23:00 UTC, n=2,703, `list_age` coverage 100%, out of provisional):** no effect in our calls.
  Raw lift **-0.12%** (beat 51.0%, t -0.38, t_nw -0.38, block t -0.20 on 7 stretches); risk-matched **-0.09%** (beat
  51.8%, t -0.31, t_nw -0.31, block t -0.13). lift_w +0.05% (t 0.22), median call -0.03%. Ahead in 2 of 4 stretches
  (-0.54%, -0.71%, +0.30%, latest +0.48%); the decay slope is +1.05% (t_nw 2.26), one of ~60 slopes looked at, so not
  read as a trend. Same #1 as the app 24% of the time and -0.85% behind it where they differ (n_diff 2,052, t -1.47,
  t_nw -0.84). `overlap_floor` is true (t_nw fell back to the plain t, and n_eff = n says nothing here). Expected to be
  diluted: most beliefs hold no recent listing, so the row is mostly a random pick; it can't rule out an effect inside
  the few beliefs that do. Not a candidate.
- **Ticker-change spot check (read-only, picks since 2025-06):** renamed tickers read as old, as they should (META, XYZ =
  ex-Block, RTX all 2.5), and real new listings read young (SNDK 1.7-1.8 years on recent picks, GEV from 1.17 up to the
  cap). The caveat above did not bite on these five.

### 32. Information uncertainty: momentum counts for more in volatile stocks (Zhang)
- **Added:** 2026-12-14
- **Source:** Zhang (2006), "Information Uncertainty and Stock Returns", Journal of Finance 61(1), 105-137:
  https://econpapers.repec.org/RePEc:bla:jfinan:v:61:y:2006:i:1:p:105-137 (paper:
  https://www.cis.upenn.edu/~mkearns/finread/UncertaintyAndReturns.pdf). If price drift comes from investors
  under-reacting to news, it should be bigger where it is hardest to tell what the news is worth. With six proxies
  (size, age, analyst coverage, forecast dispersion, stock volatility, cash-flow volatility), momentum is stronger in
  the high-uncertainty stocks. For stock volatility (weekly excess returns over a year), winners-minus-losers earns
  2.63% a month in the most volatile quintile vs 0.63% in the calmest (difference 2.00%, t 5.62); most of it is on the
  loser side (volatile losers -1.47% a month vs calm losers, t -3.04; volatile winners +0.53%, t 1.01). Related: Jiang,
  Lee & Zhang (2005), "Information uncertainty and expected returns", Review of Accounting Studies.
- **Why:** we test 12-1 momentum (+0.66% raw today) and high vol (+1.05%) as separate rules, but never the paper's
  claim that the two interact: momentum should be trusted where the stock is volatile and mostly ignored where it is
  calm. No new data needed.
- **Computed as:** rule `uncertainty-weighted momentum (z_mom_12_1 x z_vol60)` = z_mom_12_1 x (1 + tanh(z_vol60)),
  both z-scored within the belief as usual. The weight runs from 0 (the belief's calmest stock) to 2 (its most
  volatile), so it scales momentum but never flips its sign. `mom_12_1` is directional and `vol60` is not, so for a
  bearish call the rule shorts the volatile losers, where the paper finds most of the effect. Existing stored features
  only (no new feature, no backfill, nothing for `research.enrich`). Differences from the paper: its volatility is a year
  of weekly returns, ours is 60 sessions of daily returns (`vol60`); it sorts the cross-section into quintiles and holds
  a month, we rank a belief's few ideas and hold ~90 days. Not linear (tanh), so `research.rule_weights` returns None:
  this rule can be studied but cannot compete to order the live #1 through `rule_candidates` as written (that would need
  a deliberate change).
- **What to look at:** raw and risk-matched lift, t, t_nw, block t, lift_w, same_as_app / lift_diff, pos_blocks and the
  luck bar (now 64 tries). Read it against "12-1 momentum (z_mom_12_1)" on the same calls: the paper's claim is that it
  should beat plain momentum. If raw lift is up but risk-matched lift is not, the gain is the volatility tilt (high vol
  led in our test period), not the interaction.
- **Note:** reads only `mom_12_1` and `vol60`, both 100% filled, so the first run after deploy is final.
- **Result (run 2026-12-17 23:00 UTC, n=2,703, `mom_12_1` 99.9% and `vol60` 100% filled; final):** the paper's
  direction holds, modestly, and is not clear of luck. Raw lift **+0.96%** (beat 51.7%, t 2.75, t_nw 2.09, block t 1.40
  on 7 stretches, needs 2.45); risk-matched **+0.67%** (beat 53.2%, t 1.97, t_nw 1.69, block t 1.03). lift_w +0.71% (t
  2.55, t_nw 1.77), median call +0.45%, top 10 calls 45% of the summed lift. Ahead in 4 of 4 stretches (+0.53%, +1.24%,
  +1.31%, latest +0.77%). Same #1 as the app 32% of the time and +0.64% ahead where they differ (n_diff 1,825, t 1.01,
  t_nw 0.87: not distinguishable). n_eff 1,562. Against its parts on the same calls: plain 12-1 momentum +0.66% (t
  1.94, t_nw 1.48), high vol +1.05% (t 2.52, t_nw 2.09). So it beats plain momentum as the paper says, but it does not
  beat the volatility tilt alone, and a third of the lift goes with risk-matching: part of the gain is the tilt, not
  the interaction. Under the luck bar (3.35). Not a candidate; it already sits in 4 of 5 folds of the composite.

### 33. Early-stage momentum: winners whose trading hasn't picked up (Lee & Swaminathan)
- **Added:** 2026-12-18
- **Source:** Lee & Swaminathan (2000), "Price Momentum and Trading Volume", Journal of Finance 55(5), 2017-2069:
  https://ideas.repec.org/a/bla/jfinan/v55y2000i5p2017-2069.html (paper:
  https://www.lsvasset.com/pdf/research-papers/Price-Momentum-Trad-Vol-2000.pdf). NYSE/AMEX, 1965-1995. The "momentum life
  cycle": winners on low volume and losers on high volume are early in their move and keep going; winners on high volume
  and losers on low volume are late and reverse sooner. Most of volume's predictive power is in its recent *change*, not
  its level. Table XII, Panel B (sorting on the change): simple momentum earns 8.38% in year 1, the early-stage version
  15.64% (t 6.65), the late-stage one 4.00% (t 1.63); early stage adds 7.26% over simple momentum (t 3.06). Sorting on
  volume four years back instead adds nothing significant. Stocks whose volume rose the most lag those where it rose least
  by 5.49% (winners, t -3.75) and 5.11% (losers, t -3.09) in year 1 (Table XI).
- **Evidence against:** a European replication finds the life cycle doesn't hold there (low-volume momentum still beat
  simple momentum, but high-minus-low volume was not significant at any horizon): Lopes (2018, Nova SBE thesis),
  https://run.unl.pt/bitstream/10362/49540/1/Lopes_2018.pdf . The original sample ends in 1995.
- **Why:** our volume rules look at last month (rvol, atv, idea 28) or the level and steadiness of trading (amihud,
  ldvol, cvvol). None asks whether interest in the stock has built up over the years behind the move. Beliefs come
  mostly from news, so many of their ideas are in-favour winners: the late-stage case the paper warns about.
- **Computed as:** rule `early-stage momentum (z_mom_12_1 - z_dvol)`, equal weights. New feature `dvol` = log(mean daily
  volume over the last 126 sessions / mean daily volume over the 252 sessions ending 504 sessions earlier), both up to the
  pick's own date; zero-volume days skipped; 0.0 (neutral) with under 90 recent or 120 base days; clipped to [-3, 3].
  `market.dvol` / `dvol_features`; stored for new picks via `market.features` and `nn.make_features` (not MODEL_NUMERIC);
  backfilled by `research.enrich`. Directional, like `mom_12_1`, so a bearish call shorts the past-year loser whose
  trading picked up most: the paper's own short leg.
- **Differences from the paper:** it compares turnover with four years earlier (three gives similar results, it says, and
  so does the percentage change). We have ~5 years of prices, so the earliest test picks (Dec 2024) have ~3 years behind
  them and the base is the third year back. Volume stands in for turnover (no share counts): big issues or buybacks over
  the gap blur it. It ranks the cross-section on 6-month returns; we rank a belief's few ideas on the 12-1 return.
- **What to look at:** raw and risk-matched lift, t, t_nw, block t, lift_w, same_as_app / lift_diff, pos_blocks, the luck
  bar (now 65 tries). The test is whether it beats "12-1 momentum (z_mom_12_1)" (+0.66%) on the same calls. Linear, so if
  it ever cleared the existing bar it could compete through `rule_candidates` like any other linear rule (gate untouched).
- **Caveat:** recent listings read the neutral 0 (no third year back). They can't be told apart from "no change".
- **Note:** until enrich backfills older picks they read 0.0; trust the result once `dvol` is out of `provisional`.
  Backfilled after `list_age` in the same loop (volumes only, cheap).
- **Result (run 2026-12-21 23:06 UTC, n=2,703, `dvol` coverage 100%, out of provisional):** small and not clear of
  luck; it does not beat plain momentum. Raw lift **+0.54%** (beat 52.0%, t 1.73, t_nw 1.25, block t 1.02 on 7
  stretches, needs 2.45); risk-matched **+0.32%** (beat 54.0%, t 1.08, t_nw 0.82, block t 0.52). lift_w +0.45% (t 1.77,
  t_nw 1.25), median call +0.25%, and the top 10 calls are 74% of the summed lift. Ahead in 3 of 4 stretches (-0.11%,
  +0.41%, +1.31%, latest +0.52%). Same #1 as the app 32% of the time and +0.01% ahead where they differ (n_diff 1,847,
  t 0.02): nothing new over the app. Plain "12-1 momentum (z_mom_12_1)" on the same calls: +0.66% (t 1.94, t_nw 1.48),
  so subtracting the change in volume made it slightly worse, not better: the paper's life-cycle effect doesn't show
  in our calls (as in the European replication). Under the luck bar (3.35). Not a candidate; it sits in 4 of 5 folds of
  the composite.

### 34. Nominal price illusion: avoid the lowest-priced shares (Birru & Wang)
- **Added:** 2026-12-22
- **Source:** Birru & Wang (2016), "Nominal price illusion", Journal of Financial Economics 119(3), 578-598:
  https://ideas.repec.org/a/eee/jfinec/v119y2016i3p578-598.html . Investors overestimate how much room low-priced
  shares have to grow: they expect more skewness from them than they later show (expected skewness jumps on split days,
  realized skewness falls). Companion paper, "The Nominal Price Premium" (Birru & Wang, 2016 working paper), summarized
  by Swedroe: https://www.etf.com/sections/index-investor-corner/swedroe-low-priced-stocks-no-bargain . Long high,
  short low (fitted) price earns a four-factor alpha of about 0.85% a month (1968-2013), larger after 1995; most of it
  is the short leg (-0.78% a month for the cheapest, +0.08% for the dearest), and it is stronger where arbitrage is
  hard and sentiment is high. Index providers and some fund managers (DFA, Bridgeway) have long screened out
  low-priced stocks.
- **Why:** no rule reads the share price itself. `log_price` is stored for every pick and fed to the learned models,
  but no fixed rule tests it. Beliefs about themes (AI, space, crypto, EVs) often mix $5-$20 names with $200+ ones.
  Related to the lottery and skewness rules (MAX, rskew) but a different input: the price tag, not the past returns.
- **Computed as:** rule `avoid low-priced stocks (z_log_price)` = z_log_price for a bullish call, -z_log_price for a
  bearish one, z-scored within the belief as usual. Reads only the stored `log_price` (the log of the pick's close on its
  own date), 100% filled: no new feature, no backfill, nothing for `research.enrich`, no memory cost. `log_price` is not
  in DIRECTIONAL (the models use it raw), so the rule flips it on the call's own direction (`f["bearish"]`); that makes
  it non-linear, so `rule_weights` returns None: it can be studied but cannot compete to order the live #1 as written.
- **Differences from the paper:** the paper sorts on a *fitted* price (from per-share assets, book, earnings and
  dividends) because the raw price also carries a discount-rate effect that works against the premium; we have no
  fundamentals, so we use the raw price and expect a weaker signal. It sorts the whole market monthly; we rank a
  belief's few ideas and hold ~90 days. ETF prices are arbitrary; they sit in the same z-score.
- **What to look at:** raw and risk-matched lift, t, t_nw, block t, lift_w, same_as_app / lift_diff, pos_blocks, and the
  luck bar (now 66 tries). Read next to "avoid lottery stocks (-z_max5)" (-1.35%), "avoid right-skewed stocks
  (-z_rskew)" (+1.45%) and "high vol (z_vol60)" (+1.05%): cheap stocks are volatile, and high vol led in our test period,
  so a negative raw lift with a near-zero risk-matched lift would be volatility again, not price.
- **Note:** reads only `log_price`, 100% filled, so the first run after deploy is final.
- **Result (run 2026-12-24 22:59 UTC, n=2,703, `log_price` coverage 100%, not provisional):** clearly the **wrong way
  round** in our calls: the cheapest share of a belief did *better*, not worse. Raw lift **-1.39%** (beat 48.8%, t -4.31,
  t_nw -4.31 with the overlap floor on, block t -2.94 on 7 stretches, needs 2.45); risk-matched **-1.18%** (beat 49.4%,
  t -3.81, t_nw -3.81, block t -3.06). lift_w -1.13% (t -4.35), median call -1.07%: broad, not a few lottery tickets.
  Behind in all 4 stretches (-1.16%, -1.92%, -0.73%, latest -1.77%). Same #1 as the app 24% of the time and -2.51%
  behind it where they differ (n_diff 2,065, t -4.47, t_nw -2.87). Not volatility again: "high vol (z_vol60)" is +1.05%
  raw but only +0.74% risk-matched, while this stays -1.18% after risk matching. So Birru & Wang's premium does not show
  in our 2024-26 calls; a likely reading is that cheap, speculative names (the period's small-cap themes) ran, which a
  raw price can't separate from the fitted price the paper uses. **Not a candidate** either way: the rule is non-linear
  (`rule_weights` None), and its mirror image ("prefer the cheapest share") would clear the luck bar (3.36) on raw t,
  but choosing a direction after seeing the result is a new idea tested on the same calls, so it is noted here, not
  added. If someone wants to test it properly, it needs a reason written down first and calls the rule hasn't seen
  (real-time grades from late January).

### 35. Aggregate volatility risk: avoid the stocks that rise when market fear jumps (Ang, Hodrick, Xing & Zhang)
- **Added:** 2026-12-25
- **Source:** Ang, Hodrick, Xing & Zhang (2006), "The Cross-Section of Volatility and Expected Returns", Journal of
  Finance 61(1), 259-299: https://econpapers.repec.org/RePEc:bla:jfinan:v:61:y:2006:i:1:p:259-299 (NBER working paper:
  https://www.nber.org/papers/w10852). The paper's first result (idea 13 tested its second, idiosyncratic volatility):
  stocks with high past sensitivity to daily changes in the VIX are a hedge against market turmoil, and investors
  accept lower returns for that. Each month, the daily regression r = b0 + b_mkt x market + b_vix x dVIX over the past
  month (17+ days); the top fifth by b_vix earned **1.04% a month less** than the bottom fifth (-0.83% FF-3 alpha),
  all significant at 1%. With 3- or 12-month formation windows the effect weakens and loses significance (the betas
  drift), which the authors read as time-varying exposure.
- **Why:** no rule asks how a stock behaves when market fear spikes. Beta (idea 4), downside beta (11), coskewness (17)
  and correlation (26) all read the stock against SPY's own moves; this reads it against changes in market volatility
  with SPY held fixed: a separate, well-cited risk.
- **Computed as:** rule `aggregate volatility risk (-z_vxb)`, equal weights. New feature `vxb` = b_vix from the
  daily regression of the stock's return on SPY's return and VIXY's return over the last 21 sessions up to the pick's
  own date (at least 17 days matched across all three; the paper's window and minimum), clipped to [-3, 3], 0.0 neutral.
  `market.vxb` / `vxb_features`; stored for new picks via `market.features` (left out, not zeroed, if VIXY can't be
  fetched, so enrich fills it later) and `nn.make_features` (not MODEL_NUMERIC); backfilled by `research.enrich` (a
  VIXY outage skips the pick for the hour, never stores a placeholder). Directional: a bearish call shorts the stock
  with the highest volatility beta. One extra daily series (VIXY) per process; no real memory cost.
- **Differences from the paper:** no VIX index in our data feed, so VIXY (short-term VIX futures ETF) daily returns stand
  in for dVIX: same sign and closely tied day to day, different scale (removed by the within-belief z-score), but VIX
  futures move less than spot VIX on spikes. The paper sorts the whole market monthly and holds a month; we rank a
  belief's few ideas and hold ~90 days, longer than the window over which the paper's effect is strongest, so a weaker
  result is the honest expectation. Value-weighted portfolios in the paper; equal-weight calls here.
- **What to look at:** raw and risk-matched lift, t, t_nw, block t, lift_w, same_as_app / lift_diff, pos_blocks, and the
  luck bar (now 67 tries). Read next to "betting against beta (-z_beta)" (-1.82%) and "low idiosyncratic vol
  (-z_ivol)" (-1.28%): VIX beta and market beta are entangled (a high-beta stock tends to have a negative VIX beta),
  so a result that mirrors -z_beta with a near-zero risk-matched lift would be market beta again, not volatility risk.
  Linear, so if it ever cleared the existing bar it could compete through `rule_candidates` like any linear rule
  (gate untouched).
- **Note:** until enrich backfills older picks they read 0.0; trust the result once `vxb` is out of `provisional`
  (needs SPY and VIXY closes only, cheap).
- **Result (run 2026-12-28 23:09 UTC, n=2,703, `vxb` coverage 100% (0.2% zeros), not provisional):** works in our calls,
  the right way round. Raw lift **+1.39%** (beat 52.5% vs 50.7% for the belief's average idea, t 4.45, t_nw 2.58 with
  the overlap floor off, block t 2.25 on 7 stretches, needs 2.45); risk-matched **+1.05%** (beat 52.7%, t 3.49, t_nw
  2.77, block t **2.50**, clears its 2.45). lift_w +1.07% (t 4.12, t_nw 3.18), median call +0.81%, top-10 share 29%:
  broad. Ahead in **all 4 stretches** (+3.21%, +1.08%, +0.47%, latest +0.81%), CUSUM quiet, decay not clear. Same #1
  as the app 22.9% of the time and +1.12% ahead of it where they differ (n_diff 2,084, t 2.01, t_nw 1.74). It is in
  `clear`, `clear_adj`, `clear_w` and `steady` (raw t and risk-matched t both above the luck bar of 3.36 over 65 tests,
  67 tries ever), not in `clear_nw` / `clear_adj_nw` (overlap-honest t 2.58 / 2.77 under the bar; only rskew clears
  those). It won the most PBO splits of any fixed rule (20 of 70; rskew 11). Empirical-Bayes shrunk lift +0.75%, level
  with amihud and behind rskew (+0.83%). Not market beta again: "betting against beta (-z_beta)" is -1.81% while this
  is +1.39%, and its risk-matched lift stays +1.05%. Not volatility: "high vol (z_vol60)" is +1.05% raw / +0.74%
  risk-matched. So Ang, Hodrick, Xing & Zhang's volatility-risk premium shows in our 2024-26 calls even at a 90-day
  hold. **A candidate in the ordinary way** (linear, so `rule_candidates` already scores it); whether ranker v2 ever
  uses it is for the unchanged gate. Open question for whoever reads next: how often it picks the same #1 as the live
  rule (rskew), which research does not report yet (see docs/feature_ideas.md, 2026-12-29).

### 36. Short-term residual reversal: last month's stock-specific move tends to reverse (Blitz, Huij, Lansdorp & Verbeek)
- **Added:** 2026-12-29
- **Source:** Blitz, Huij, Lansdorp & Verbeek (2013), "Short-term residual reversal", Journal of Financial Markets
  16(3), 477-504: https://econpapers.repec.org/RePEc:eee:finmar:v:16:y:2013:i:3:p:477-504 (working paper:
  https://www.efmaefm.org/0EFMSYMPOSIUM/2012/papers/017_update.pdf ; Robeco summary:
  https://robeco.com/en-int/insights/2011/11/short-term-residual-reversal). Plain short-term reversal (idea 12) carries
  dynamic factor exposures; ranking instead on last month's *residual* return (from a 36-month Fama-French regression,
  scaled by the residual's std) and buying losers / shorting winners earned 1.34% a month (t 11.2, Sharpe 1.28) vs
  0.97% (t 5.7) for plain reversal over 1929-2008, positive in every decade, and ~1.00% (t 3.55) among large caps after
  1990, where plain reversal had faded to 0.18% (t 0.42).
- **Why:** idea 12 ("short-term reversal (-z_mom20)", +0.60% raw) reads last month's whole return, which mixes in the
  market's month times the stock's beta. The paper's point is that the stock-specific part is the one that reverses;
  nothing in FEATS isolates it (resid_mom is the 12-1 window, the other way round).
- **Computed as:** rule `short-term residual reversal (-z_srev)`, equal weights. New feature `srev`: alpha, beta and
  residual std from a market model fitted on the 252 sessions that end before the last 21 (at least 120 matched days),
  then the summed residual r - alpha - beta x SPY over the last 21 sessions up to the pick's own date (at least 15),
  divided by std x sqrt(days); clipped to [-10, 10], 0.0 neutral. `market.srev` / `srev_features`; stored for new picks
  via `market.features` and `nn.make_features` (not MODEL_NUMERIC); backfilled by `research.enrich` as of each pick's own
  date. Directional: a bearish call shorts the residual winner. Needs SPY and the stock's closes only (already cached):
  no extra fetch, no memory cost. Label in frontend/src/lib/luck.js INPUT_LABEL.
- **Differences from the paper:** market model on SPY instead of Fama-French 3 factors (no size/value data); daily
  returns over ~a year for the fit instead of 36 monthly ones; a belief's few ideas instead of whole-market deciles. The
  paper rebalances monthly; we hold ~90 days, three times its horizon, so a weaker result is the honest expectation
  (reversal effects fade within weeks). Not tested in the paper at our horizon.
- **What to look at:** raw and risk-matched lift, t, t_nw, block t, lift_w, same_as_app / lift_diff, pos_blocks, and the
  luck bar (now 68 tries). Read next to "short-term reversal (-z_mom20)" (+0.60%): if the residual version beats it,
  the stock-specific part is what reverses here too; if both fade, reversal doesn't survive a 90-day hold.
- **Note:** until enrich backfills older picks they read 0.0; trust the result once `srev` is out of `provisional`
  (SPY + the stock's closes, cheap; every graded pick gets it once).
- **Result (run 2026-12-31 23:00 UTC, n=2,703, `srev` coverage 100% (0.2% zeros), not provisional):** works in our
  calls, the paper's way round, and more cleanly than plain reversal. Raw lift **+0.91%** (beat 51.5% vs 50.7%, t 2.82,
  t_nw 2.82 with the overlap floor on, block t **2.78** on 7 stretches, needs 2.45); risk-matched **+1.05%** (beat 53.7%,
  t 3.41, t_nw 3.20, block t 3.10). lift_w +0.66% (t 2.73), median call +0.68%, top-10 share 50%. Ahead in **3 of 4
  stretches** (+2.04%, -0.08%, +1.24%, latest +0.43%), CUSUM quiet, no decay (slope t_nw -0.34). Plain "short-term
  reversal (-z_mom20)" is +0.60% (t 1.96, t_nw 1.32, risk-matched +0.66%): taking out the market's part adds about
  +0.3% and makes it far steadier, as Blitz et al. found. Same #1 as the app 23.9% of the time, +0.50% ahead where they
  differ (n_diff 2,056, t 0.88). **Against the live rule (rskew):** same #1 on 30.9% of calls, **-0.78%** behind it
  where they differ (n 1,867, t -1.41, t_nw -1.41, block t -1.20), and the 50/50 blend is -0.56% vs rskew alone
  (t -2.24, t_nw -1.82): it does not add to today's rule. In `clear_adj` (risk-matched t 3.41 over the luck bar of 3.37,
  66 tests, 68 tries ever) but not `clear` (raw t 2.82), `clear_nw` or `steady`, so not a `rule_candidates` entrant
  (needs all three). Empirical-Bayes shrunk lift +0.71% (vs rskew +0.85%, vxb +0.77%). PBO 0.31 over 65 methods; it won
  no splits. Verdict: a real but smaller edge than the live rule's, mostly not the same stock, and it loses to rskew
  where they disagree. Nothing changes; the gate stays untouched.

### 37. Dividend yield: payers and higher yielders (Litzenberger & Ramaswamy; Conover, Jensen & Simpson)
- **Added:** 2027-01-01
- **Source:** Litzenberger & Ramaswamy (1979), "The effect of personal taxes and dividends on capital asset prices",
  Journal of Financial Economics 7(2), 163-195 (the classic yield-return relation). Conover, Jensen & Simpson (2016),
  "What Difference Do Dividends Make?", Financial Analysts Journal 72(6), 28-40: over 1941-2011 US dividend payers beat
  non-payers, with lower risk. Counter-evidence to read the result against: Boudoukh, Michaely, Richardson & Roberts
  (2007), "On the Importance of Measuring Payout Yield", Journal of Finance 62(2), 877-915
  (https://finance.wharton.upenn.edu/~mrrobert/resources/Publications/PayoutPredJF2007.pdf): 1984-2003 deciles on
  dividend yield earned 1.15% / 1.28% / 1.33% a month (low / middle / high), "little cross-sectional variation", Fama-
  MacBeth t 0.38; total payout yield (with buybacks) was the real predictor (t 2.24-4.14). And Ahn, Ham, Milbourn &
  Kaplan (2025), "Dividend Yield, Dividend Payers and Cross-Sectional Return Prediction"
  (https://scholar.smu.edu/business_finance_research/319): among payers, yield predicts returns better than other
  factors, more so from the latest declared dividend than the trailing one.
- **Why:** every one of the 36 earlier rules reads price and volume paths. This is the first reading of what the company
  pays its holders, a crude "mature, profitable" proxy (we have no fundamentals) and a new dimension for the luck bar's
  family. It also asks the practical question users ask: should a long lean to the payer?
- **Computed as:** rule `dividend yield (z_dyld)`, equal weights. New feature `dyld` = trailing 12-month dividend yield
  from `market.dividend_ratio` (dividend-adjusted close / split-only close, already used by the grader): ratio(d) is the
  product of (1 - dividend / prior close) over the ex-dates after d, so 1 - ratio(a year before the pick) / ratio(pick
  date) is the yield over the past year alone; dividends after the pick scale both ends alike and cancel (no look-ahead,
  tested). Clipped to [0, 20%]; 0.0 for a non-payer and for under a year of history. `market.dyld` / `dyld_features`;
  stored for new picks via `market.features` (left out, not zeroed, if the split-only history can't be read, so enrich
  fills it later) and `nn.make_features` (not MODEL_NUMERIC); backfilled by `research.enrich` (an outage skips the pick
  for the hour, never stores a placeholder). Directional: a bearish call shorts the lowest yielder. One extra daily
  history per ticker (split-only bars), cached per process; its dates now share the adjusted history's strings.
- **Differences from the papers:** trailing yield including specials (the papers use regular dividends; Ahn et al.
  prefer the latest declaration), no buybacks (Boudoukh et al.'s point, so the weak version of the signal), yearly
  sorts of the whole market vs a belief's few ideas held ~90 days. Our outcomes are total returns (dividends folded in),
  so the yield itself counts toward the lift, as it should for a holder. Many ideas are non-payers (0.0), so expect a
  high `coverage.zero_share` for `dyld`: that is data, not missing values.
- **What to look at:** raw and risk-matched lift (high yielders tend to be low-beta, so the risk-matched one matters
  most), t, t_nw, block t, lift_w, same_as_app / lift_diff, same_as_live / lift_diff_live, pos_blocks, the luck bar (now
  69 tries). Read next to "low vol (-z_vol60)" (about -1%) and "betting against beta (-z_beta)" (about -1.8%): if dyld
  mirrors them with a near-zero risk-matched lift, it is low risk again, not income. Linear, so if it ever cleared the
  existing bar it could compete through `rule_candidates` like any linear rule (gate untouched).
- **Note:** until enrich backfills older picks they read 0.0; trust the result once `dyld` is out of `provisional`.
- **Result:** pending.
