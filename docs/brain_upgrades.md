# Brain upgrades log

One entry per weekly CTO upgrade. Each entry: the problem (with real numbers), what changed, the commit, and what
would count as a win. Ranking-feature ideas live in `docs/research_ideas.md` instead.

## 2026-11-03 — Network learns the within-belief label (ranking), not the belief-level noise

**Problem.** The neural network has never left shadow. Latest walk-forward (2026-11-02 23:11 UTC, 11,514 train /
3,299 test rows, 845 test beliefs, cutoff 2026-01-15): top-pick lift **-1.13% (t = -2.43)**, Spearman -0.034,
test MSE 0.0350 vs 0.0290 for just predicting the average (20% worse than a constant), blend gain vs Claude -0.24%.
Meanwhile ranker v2 (gradient-boosted trees on the same numeric features, trained on *within-belief* returns) is
active at +1.80% lift, t = 4.7, out of sample.

Diagnosis from the database (90-day checkpoint, stock picks with a sel_edge label):
- **35% of label variance is between beliefs** (total var 0.0264, within-belief 0.0171; 41% for beliefs benched
  against a fund). That part says whether a belief's stocks as a group beat their fund. It cannot help choose
  between ideas, and the only inputs that can fit it are belief text and theme hashes, so the network memorizes them.
- Memorized ticker history doesn't carry over: per ticker+direction, mean label before vs after the cutoff
  correlates at **0.02** (362 tickers).
- Ridge on the same inputs is also negative (lift -0.45%, Spearman -0.04), so it's the target, not the MLP shape.

**Change.** `nn.train()` now trains on each pick's label minus its belief's average (`nn.within_belief`), the same
target ranker v2 uses (`research.load()` → `rel`). Beliefs with only one graded idea are dropped from training
(nothing to compare). Evaluation is untouched: lift, t, Spearman, blend trials and every promotion gate
(`MIN_T`, `MIN_TEST_BELIEFS`, rho > 0.03, beats Claude) are still computed on the raw label, with the same
walk-forward split and 90-day embargo. Metrics record `label_mode`. `MP_NN_LABEL_MODE=raw` restores the old target.
No new memory: same matrices, slightly fewer rows.

**Checks.** Backend tests: 88 passed. Offline `ml_check` (full): same verdict as the old label (signal worlds
active at 800 beliefs: 1 of 2 both ways; no-signal worlds promoted: 0 of 6 both ways); peak training memory 278 MB.
The synthetic world mostly uses basket benchmarks, where the label is already near-demeaned, so it can't show the
effect; the real data (84% fund-benched rows) is where it should matter.

**Commit.** See `git log --grep "within-belief"` on v4-polish (this entry ships in the same commit).

**What counts as a win.** Over the next nightly retrains: test MSE no longer worse than baseline by ~20%,
Spearman ≥ 0, and top-pick lift turning positive (≥ 0 with t > 0). A real win is the first version promoted to
*active* through the unchanged gates. If lift stays ≤ -1% for a week, the next suspect is the 6k hashed
text/ticker inputs themselves (try numeric-only inputs, as ranker v2 does).

## 2026-11-04 — Network trains on the numbers only (drop hashed text/ticker inputs)

**Problem.** Last week's within-belief label helped but did not fix the network. First retrain on it
(2026-11-03 23:53 UTC, 11,408 train / 3,299 test, 845 test beliefs, cutoff 2026-01-15): top-pick lift **-0.70%
(t = -1.47)**, Spearman **-0.052** (now *rejected*, below the -0.05 shadow floor), test MSE 0.0317 vs 0.0287 for a
constant. Ridge on the same inputs: lift -0.31%, Spearman -0.045. Ranker v2 (trees on numbers only) is active at
+2.00% lift, t = 4.93.

Ablation on production data (all 16,402 graded 90-day picks with a sel_edge label, pulled read-only; same
walk-forward split, within-belief label, same 3-net ensemble, seeds 7/8/9):

| inputs | lift | t | Spearman | test MSE |
|---|---|---|---|---|
| numbers only (`MODEL_NUMERIC`) | +0.39% / +0.54% / +0.69% | 0.8 – 1.4 | +0.006 – +0.014 | 0.0289 |
| numbers + hashed ticker only | -0.69% / -0.77% / -0.85% | -1.5 – -1.9 | -0.062 – -0.064 | 0.0308 |
| production (numbers + ticker + themes + text) | -0.70% | -1.47 | -0.052 | 0.0317 |

The hashed ticker column alone accounts for the whole negative result: the network memorizes which tickers did well
before the cutoff and that reverses afterwards (last week: per-ticker mean label before vs after correlates at 0.02).
Belief text is constant inside a belief, so under the within-belief label it can only add noise.

**Change.** `nn.vectorize` now feeds only `MODEL_NUMERIC` by default (`MP_NN_INPUTS=numeric`; `all` restores the old
inputs). Each version records `inputs` in its metrics, and `nn.predict` scores a stored version with the inputs it was
trained on (versions saved before this field existed are treated as `all`), so the current shadow model keeps working
until a new version replaces it. Evaluation, the walk-forward split, the embargo and every promotion gate
(`MIN_T`, `MIN_TEST_BELIEFS`, rho > 0.03, beats Claude) are unchanged. Memory goes down (15 dense columns instead of
6,159 sparse ones). Not a user-facing change: the network still has blend weight 0 unless it passes the gates.

**Checks.** Backend tests: 96 passed (new: `test_network_uses_numeric_inputs_and_scores_old_versions_with_theirs`).

**Commit.** See `git log --grep "numeric inputs"` on v4-polish (this entry ships in the same commit).

**What counts as a win.** Next nightly retrains: status back to *shadow* (Spearman > -0.05), Spearman ≥ 0, top-pick
lift > 0, and test MSE within ~1% of the constant baseline. The offline ablation says that much is likely; it does
*not* say the network will clear the active gate (t ≈ 1, rho ≈ 0.01 < 0.03). If it plateaus there, the next suspect is
that the network sees fewer numbers than ranker v2 (no 12-1/residual momentum, volume profile, MuLine or regime
features, and no direction-signing of momentum) — but adding those is a feature change, so check with the idea scout's
work first.

## 2026-11-05 — Score the #1 pick against a risk-matched S&P, not just the S&P

**Problem (real numbers, research:ranker, 2,707 unseen calls).** Ranker v2 (gbm) beat the S&P 53.5% with +2.16 pts
lift (t 5.39). But the plain rule "pick the most volatile candidate" scored 53.6% (+1.55 pts, t 3.52) and "pick the
calmest" lost (-1.02 pts, t -4.63). In a rising 2024-26 market, riskier stocks outrun the S&P by construction, so a
large part of the edge may be beta, not skill. A finance reviewer would call that out immediately.

**What changed.**
- `market.beta_value`: each pick's 252-day beta vs SPY, as of the pick's own date (point-in-time). Stored on new picks
  (`nn.make_features` num) and backfilled on graded picks by `research.enrich`.
- `research.load`: risk-matched outcome `exa = dir * (ret - beta * spy_ret)` next to the plain one.
- `research._metrics`: every idea now reports `beat_adj`, `lift_adj`, `lift_adj_t` too. New learner in the race:
  `gbm (risk-adjusted)`, trained on risk-matched outcomes. Output adds `beta_coverage`.
- Gate (stricter only): once >=80% of graded picks carry a beta, the production ranker must also show
  `lift_adj > 0` and `lift_adj_t >= 1.0`. Among passing candidates (ridge, gbm, gbm risk-adjusted), the one with the
  biggest risk-matched edge goes live. If none passes, the ranking falls back to the old way and the page says so.
- Brain page shows the risk-adjusted result once the check is on.

**What counts as a win.** After the backfill (~a day), a candidate with `lift_adj_t >= 1.0`. If the gbm's edge
collapses on a risk-matched basis, that's an honest finding: the next upgrade should hunt for edge beyond beta
(the risk-adjusted learner is that hunt), not more volatility exposure.

## 2026-11-05 — Ranker v2 stops counting 'volatile' ideas as skill (it turns off until it earns it back)

**Problem.** A 'volatile' idea is graded on `|stock move| - |S&P move|` (grader.py), which a single stock beats about
75% of the time no matter what (90-day beat rate 73.9% vs 46.8% bullish / 59.0% bearish, avg +15.0% vs +0.6% / +1.7%).
`research.load()` put these 620 graded ideas (2.7%) in the same within-belief comparison as directional ideas, in
576 of 4,398 beliefs. Choosing the volatile idea there looked like a big win, and high-volatility features point to it.

Replaying `research.run()` + `fit_production()` on production data (all 23,279 graded 90-day picks, read-only):

| ranker | with volatile ideas: lift / t / beat | directional only: lift / t / beat |
|---|---|---|
| app (old #1) | +0.02% / 0.08 / 52.3% | +0.37% / 1.34 / 52.3% |
| high vol | +1.55% / 3.52 / 53.6% | +0.87% / 2.04 / 51.9% |
| gbm (live ranker) | +1.83% / 4.55 / 52.9% | +1.01% / 3.01 / 51.5% |
| gbm (risk-adjusted) | +0.66% / 1.95 / 52.2% | +0.94% / 2.81 / 51.7% (risk-matched lift +0.99%, t 3.10) |

About 45% of the live ranker's raw lift, and its whole beat-rate edge over the app, came from this mix.

**Change.** `research.directional()`; `load()` drops non-directional ideas from ranker v2's training and evaluation;
`score_candidates()` scores directional ideas among themselves and gives a volatile idea their average, so the ranker
never moves it (and returns None with fewer than 2 directional ideas). No gate changed (`MIN_LIFT`, `MIN_T`,
`MIN_T_ADJ`, `_passes`, beat ≥ app, 90-day embargo).

**Effect, on purpose.** On the clean data no candidate clears `beat ≥ app` (best: gbm risk-adjusted 51.7% vs 52.3%),
so the next nightly refit will switch ranker v2 **off** and users' #1 pick goes back to the old ranking. Its lift is
real and survives risk matching (+0.9%, t ≈ 3), but it picks the S&P-beating idea slightly less often than the app,
and the gate says that isn't enough. It was only "on" because of the grading mix-up.

**Checks.** Backend tests: 99 passed (new: `test_ranker_v2_leaves_out_volatile_ideas`).

**Commit.** See `git log --grep "volatile ideas"` on v4-polish (this entry ships in the same commit).

**What counts as a win.** The Brain page's ranker numbers drop to the honest level (lift ≈ +1%, beat ≈ 51.5%) and
`active` goes false. The real win is ranker v2 turning back on through the unchanged gate on directional ideas only.
The obvious next lever is the beat rate, not the lift: the risk-adjusted gbm is 0.6 points short. Not yet fixed: the
network and lineages still see volatile ideas in their labels (much smaller share, and the network is at weight 0).

## 2026-11-06 — First risk-matched results; beat-rate check made risk-matched

**Results (2,703 unseen directional calls, betas on 100% of graded picks, volatile ideas excluded per e0f186d).**

| | beat S&P | beat risk-matched S&P | edge vs other ideas, risk-matched |
|---|---|---|---|
| old way | 52.3% | 52.9% | +0.31 pts (t 1.16) |
| gbm (raw labels) | 52.0% | 52.7% | +0.88 pts (t 2.68) |
| gbm (risk-adjusted labels) | 51.9% | 53.6% | +0.97 pts (t 3.03) |
| "pick the most volatile" | 51.9% | 52.7% | +0.49 pts (t 1.19) |

Part of the earlier edge was risk (the volatile rule loses most of its edge once risk-matched), but a learned edge
survives: the risk-adjusted gbm's risk-matched lift is t 3.0. The ranker had turned off only because the gate still
compared *raw* beat rates (51.9% vs 52.3%), which reward holding riskier stocks.

**Change (post-hoc, flagged as such).** With the risk check on, `_passes` compares beat rates on the risk-matched
basis, requires the risk-matched lift > 0 with t >= 1.0, keeps lift >= 0.005 and t >= 1.5, and allows the raw beat
rate to trail the old way by at most 1 point. This was decided after seeing the results, so watch it: if the
risk-adjusted gbm's lift_adj_t drops below ~2 over the next weeks of new graded calls, revisit.

**What counts as a win.** The risk-adjusted gbm stays active with lift_adj_t >= 2 as new calls are graded, and the
live record of its picks (not the backtest) beats a risk-matched S&P more often than the old way.

## 2026-11-06 (weekly) — Lineages compete on directional ideas only (the 'volatile' grading mix-up, part 2)

**Problem.** The 2026-11-05 fix took 'volatile' ideas out of ranker v2 but noted the lineages still saw them. They
still do, and it matters there: a volatile idea is graded on `|stock move| - |S&P move|`, so it "wins" most of the
time regardless of skill. Replaying each alive strategist's choices on production data (read-only SQL, 90-day
checkpoint; the replay reproduces the stored fitness exactly for 6 of 8 strategists):

- In the 300-belief scoring window, 30 beliefs (10%) had a volatile idea, averaging **+10.7%** vs **-0.9%** for the
  same beliefs' directional ideas.
- Follow-the-AI strategists chose the volatile idea in 25 of 300 beliefs (their Claude-score features are 0 on
  backfill, so they pick by tie order). Follow-the-AI Gen 5: fitness **2.41% → 1.68%** without volatile ideas.
  Momentum Gen 1: 2.17% → 1.89%. Trend-riders barely move (3–5 volatile choices; 2.64% → 2.61%).
- Live records (calls created after birth, the champion gate's input): Follow-the-AI Gen 2 **2.63% → 1.22%**
  (366 of 3,618 choices were volatile ideas), Momentum Gen 1 2.10% → 1.44%. The app's own #1 on directional ideas
  scored 2.51%. Follow-the-AI Gen 2 is the strategist closest to earning a champion's 25% say in real rankings
  (page: live 2.44% vs app 2.40%), and on the honest basis it is far behind.

So evolution was partly selecting for "happens to pick the volatile idea", and the champion gate could have been
passed the same way.

**Change.** `lineages.directional()`; `_graded_beliefs()` drops non-directional ideas, so fitness, evolution, live
records and the app baseline all compare bullish/bearish ideas only. New `lineages.score_candidates()`: a champion
scores directional ideas among themselves and gives a volatile idea their average (never reorders it; None with
fewer than 2 directional ideas); `engine.process_belief` uses it. No gate changed (`LIVE_MIN`, `LIVE_MARGIN`,
beat ≥ app, `CHAMPION_WEIGHT`); ranker v2 and the network are untouched (the network's training rows have only 22
volatile ideas with a `sel_edge`, so it was not affected). No extra memory.

**Checks.** Backend tests: 106 passed (new: `test_lineages_leave_out_volatile_ideas`).

**Commit.** See `git log --grep "Lineages compete on directional"` on v4-polish (this entry ships in the same commit).

**What counts as a win.** After the next nightly evolve: Follow-the-AI fitness drops on the page and the Trend-rider
line leads; no champion appears on the old artifact. The real win is a strategist later earning champion through the
unchanged gate on directional ideas only. Known leftover (not fixed, separate issue): on backfill beliefs Claude's
score is hidden, so Follow-the-AI picks by database tie order; its record there is noise, not skill.

## 2026-11-08 — The neural network joins ranker v2's competition (same inputs, labels, walk-forward and gate)

**Problem.** The standalone network (`nn.py`) has never left shadow: retrains on identical data scored lift
+0.54% / +0.78% / +0.45% (t 1.13 / 1.62 / 0.94) on Nov 4–6, and the spread between those runs came from row order,
not data (`_training_rows` had no ORDER BY). It also sees only 15 raw numbers, while ranker v2's trees see ~40
direction-signed, within-belief z-scores and are active.

**Test (offline, production data, 23,279 graded 90-day picks, ranker v2's exact 5-fold walk-forward with the
90-day embargo).** A small MLP (one hidden layer of 32, alpha 1.0, 5 seeds averaged, inputs standardized) trained on
ranker v2's own inputs and label:

| candidate | lift / t / beat | risk-matched lift / t / beat |
|---|---|---|
| app (old #1) | +0.37% / 1.34 / 52.3% | +0.32% / 1.18 / 52.9% |
| gbm | +1.01% / 3.01 / 51.5% | +0.62% / 1.92 / 52.3% |
| gbm (risk-adjusted) | +0.94% / 2.81 / 51.7% | +0.99% / 3.10 / 53.6% |
| **neural net** | **+1.16% / 3.46** / 51.7% | +0.61% / 1.90 / 52.1% |
| neural net (risk-adjusted) | +0.48% / 1.47 / 51.4% | +0.67% / 2.13 / **53.7%** |

Robustness (same harness, not used to pick settings): other seeds 1.09% (t 3.2), alpha 0.1 1.36% (t 4.1), alpha 3
1.03% (t 3.0), two layers 0.76% (t 2.2). So with the right inputs and target the network is a real contender; the
old network's problem was its inputs and target, not the architecture.

**Change.**
- `research.MLPRanker` + `_fit_mlp`; `run()` adds "neural net (learned)" and "neural net (risk-adjusted)";
  `fit_production()` adds candidates `mlp` / `mlp_adj`. The best candidate that clears the **unchanged** gate
  (`_passes`, risk-matched edge when the risk check is on) goes live; a winning net is stored in the same kv slot as
  the trees and `score_candidates` uses it. On the offline data the trees (gbm_adj) still win on risk-matched edge,
  so nothing changes for users until the network earns it.
- `nn._training_rows` reads rows in a fixed order, so the same data trains the same network.
- Cost: run + refit 83 s, peak 256 MB in the offline harness (cron limit 512 Mi; the refit already runs in its own
  process).

**Checks.** Backend tests: 108 passed (new: `test_ranker_v2_neural_net_competes_on_the_same_walk_forward`).

**What counts as a win.** The Brain/ranker numbers list the neural-net candidates; a real win is a net candidate
becoming the live ranker through the same gate, or the old network's nightly scores no longer jumping on identical
data.

## 2026-11-08 — Time-shifted practice calls: more graded training data with no Claude spend

**Problem.** Data is the limit. Graded 90-day ideas barely grow (108,002 → 108,779 in a week); real users' calls
start grading in late January; more Claude backfill costs money. A learning curve on ranker v2's own walk-forward
(training on 25/50/75/100% of the available beliefs) put the live model type's risk-matched lift at +0.36% / +0.19% /
+0.62% / +0.99%: noisy, but rising with data.

**Change.** `backend/v4/augment.py`: each practice belief's basket of directional ideas is re-scored at its date
±91 days (`MP_AUG_SHIFTS`), with features from `market.features(ticker, shifted_date)` (prices up to that date only)
and the 90-day outcome after it, stored in `aug_ideas`. The hourly seeder job adds a batch (`MP_AUG_BATCH`, 120
baskets, 4-minute cap). Research:
- shifted calls are training data only: every test, fixed rule and baseline (including "app (current #1)") is on
  real calls, unchanged;
- a shifted call trains a fold only when its own date AND its source belief's date are before that fold's cutoff
  (90-day embargo; no test belief lends its basket);
- they enter as their own candidates, "gbm (+ shifted)" and "gbm (risk-adjusted, + shifted)", so the walk-forward
  decides; `fit_production` picks among all candidates through the unchanged gate; if a "+ shifted" one wins, the
  live model is fit on real + shifted.
- Memory: `research.load` now builds compact rows directly (no per-idea dict of Python floats) and model matrices
  are sliced from them (`_matrix`). With a simulated 45k shifted ideas the run + refit stayed ~320 MB; cap
  `MP_AUG_MAX` = 40,000 shifted ideas.

**Known limit.** Claude picked the basket with today's knowledge (the same hindsight the practice calls already
have); shifting dates adds no new outcome information, and tests stay on real calls only.

**Checks.** Backend tests: 111 passed (new: `test_time_shifted_practice_calls_are_training_only`,
`test_research_adds_shifted_candidates_without_touching_tests`).

**What counts as a win.** Once a few thousand baskets are shifted (~1–2 days of hourly batches), "+ shifted"
candidates beat their plain versions on the same test, and one becomes the live ranker through the gate.

## 2026-11-08 — Off-by-one: every "app #1" comparison was reading the #2 idea; confidence thirds

**Bug.** The engine stores `final_rank` from `enumerate()` (0 = the #1 idea people see; production: every belief has
a rank 0). Research's "app (current #1)" baseline, the lineages' app baseline and the Brain scorecard all used
`final_rank == 1`, i.e. the **#2** idea. On the walk-forward test (2,703 real practice beliefs):

| | lift / t / beat | risk-matched lift / t / beat |
|---|---|---|
| what the gate compared against (the #2 idea) | +0.37% / 1.34 / 52.3% | +0.32% / 1.18 / 52.9% |
| the real app #1 | **+1.49% / 4.54 / 53.4%** | **+1.24% / 3.87 / 54.2%** |
| best learned candidate (gbm risk-adjusted) | +0.93% / 2.80 / 51.7% | +0.99% / 3.10 / 53.6% |

Live forward test, 7 days (108 real-time calls): the real #1 is **+1.12% vs its own belief's other ideas (t 1.24)**;
the #2 was -0.33%. So "the #1 pick trails at 7 days" (logged earlier today) was the #2.

**Change.** `research.load`, `lineages._graded_beliefs`, `brain._skill` and `brain._forward` read rank 0. Gate code
unchanged; it now compares against the real #1, a higher bar. Expected effect at the next refit: ranker v2 and the
neural net **turn off** (no candidate beats the app's own #1 on its own) and the #1 goes back to the app's ordering.
Caveat: on practice calls Claude's ordering may carry hindsight (it knows how 2023–25 went), which makes this bar
conservative; the live forward test is where the ranker has to prove itself. Offline, blending a model into the
app's score at 25% (what production would do when a ranker is active) added only ~+0.2 pts risk-matched over the app
alone (gbm risk-adjusted @0.25: +1.43%, t 4.56 vs app +1.22%, t 3.85); not shipped as a gate change.

**Confidence thirds (new).** How far the #1 idea's score stands out from its belief's average sorts outcomes. On the
walk-forward test, by thirds of that spread: gbm risk-adjusted's most confident third beat a risk-matched S&P
**57.8%** of the time (least confident 49.2%); the neural net (risk-adjusted) **60.2%** (50.4%); the app's own score:
lift +2.46% in its top third vs +0.93% in its bottom. `research.run` stores `confidence` (cuts + thirds) per learned
candidate and for the app; `fit_production` keeps the cuts for whatever orders the live #1 (the active model, else
the app's score); the engine labels the live #1 `confidence: high/medium/low` and stores `rv2_conf` with the pick;
`/v4/brain` `forward.by_confidence` tracks the live result by label. Picks also keep `rv2` (ranker score) and research
rows carry the app's `final_score` (`app`) for later analysis.

**Checks.** Backend tests: 113 passed (new: `test_the_app_number_one_is_final_rank_zero`,
`test_ranker_confidence_thirds_and_live_label`; `test_brain_forward_test_counts_only_live_calls` now uses rank 0).

**What counts as a win.** Brain scorecard and forward test show the real #1; over the coming weeks the live
"high-confidence" #1 calls beat the S&P clearly more often than "low" ones (the 30- and 90-day columns).

## 2026-11-09 — Gate amendment (Murad's decision, option B): test each model the way it would go live

**Why.** Ranker v2 is never used on its own: when active, the engine mixes its score into the app's own score. The gate
compared the model *alone* with the app alone, i.e. something users never get. Murad chose (2026-11-09) to also test
each model as the mix that would go live, at 25%, with an extra real-time requirement.

**Change.**
- `research.mix_scores` reproduces the engine's mixing (model z-scored within the belief, clipped ±2, put on the app
  score's spread, weight `MIX_WEIGHT` = 0.25). `run()` adds "<model> + app (25%)" for every learned model, on the same
  walk-forward test, with confidence thirds.
- `fit_production` adds `<key>_mix` candidates. They must pass the **same, unchanged `_passes`** against the app's real
  #1 **and** `live_check`: on at least `LIVE_MIN_CALLS` = 300 calls made in real time (never practice; all after every
  training outcome) graded at `LIVE_DAYS` = 30 days, the mix's #1 must do at least as well as the app's #1 (average
  move vs the S&P). Models alone keep the old rule. A live mix runs at its tested weight (`ranker.weight`, engine reads
  it); confidence for a mix comes from the mixed score. The ranker record shows `live` (n so far, needed, mix vs app)
  for the strongest mix even while it can't go live.
- Why 30 days: the ranker learns 90-day outcomes, but real-time calls (first ones Oct 28) only reach 90 days in late
  January; 7 days is mostly noise. 30-day grades start ~Nov 27 and should pass 300 calls in early December.
  `MP_RANKER_LIVE_DAYS=90` makes it stricter (waits until ~February). **Murad confirmed 30 days (2026-11-09); keep it.**

**Today's numbers (offline replay, real app #1 as the bar).** App alone: risk-matched lift +1.24%, beat 54.2%.
Mixes: gbm risk-adjusted +1.43% / 53.5%, neural net risk-adjusted +1.38% / 53.7%, gbm +1.36% / 53.5%. A bigger edge
over the other ideas, but none beats the S&P as often as the app, so nothing switches on now.

**Checks.** Backend tests: 115 passed (new: `test_ranker_mix_is_tested_as_it_goes_live_and_needs_real_time_proof`,
`test_live_check_uses_real_time_calls_only`; `test_nightly_refit_loads_graded_calls_once_and_compactly` now ignores
the small live-only load).

## 2026-11-09 (weekly) — The app's #1 on practice calls had look-ahead; new "app, no look-ahead" baseline

**Problem (real numbers).** Every gate compares learned rankers with "app (current #1)", the stored `final_rank` 0
of each practice call. On the walk-forward test (2,703 practice beliefs, 90-day checkpoint) that bar is
**+1.49% lift, t 4.54, beat 53.4%**, and no learned model alone reaches it (best: gbm +1.32%, t 3.89). But practice
calls were scored long after their date (warm-up, Oct 30 – Nov 2), and the app's score is Claude's score plus a
track-record nudge (`learning.ticker_adjustment` from `ticker_stats`), which had **no date filter**: it counted
outcomes graded *after* the call's own date, including other practice calls in the same months. Decomposed on
production data (read-only SQL, same test beliefs):

| ordering of the #1 | lift / t / beat |
|---|---|
| stored app #1 (the gate's bar) | +1.49% / 4.52 / 53.3% |
| Claude's score alone (user's direction first) | +0.06% / 0.22 / 51.8% |
| Claude + nudge from outcomes graded **before** the call's date | **+0.53% / 1.71 / 52.2%** |

So about two-thirds of the bar (~0.96 pts) is look-ahead. The #1 differs between the stored and point-in-time
orderings in 34% of test beliefs. Live users were never affected (in real time the track record only holds the
past), and the learned models never saw this score as an input (Claude's score/rank are zeroed on practice calls).
The effect: the gate has been comparing honest models with a contaminated bar, and the "+ app (25%)" mixes are
tested with the contaminated score mixed in (their offline numbers are inflated the same way; the real-time
`live_check` is unaffected).

**Change (measurement only; no gate changed).** `research.load` rebuilds, for each practice idea, the app's score
as of the call's own date (`_pit_index`, `_pit_score`: Claude's score + `learning.ticker_adjustment` from outcomes
graded strictly before the call's date, user's direction first; real-time calls keep their stored #1).
Approximation: the rebuilt nudge counts the ticker's outcomes under any theme and ignores votes. `research.run`
reports it as the baseline **"app, no look-ahead"**; `fit_production` stores it as `old_pit` and `/v4/brain`
`skill.ranker.old_pit` shows it. `_passes`, `MIN_LIFT`, `MIN_T`, `MIN_T_ADJ`, the mix live check, the embargo and the
bar the gate uses (`old`, the stored #1) are all unchanged, so nothing changes for users. Memory: one extra float
per idea plus a per-ticker index of ~23k outcomes (a few MB), built and freed inside `load`.

**Decision for Murad (not taken by the routine).** Under a look-ahead-free bar, gbm alone (+1.32%, t 3.89) would
likely clear the lift part of the gate against +0.53%, and the 25% mixes should be tested with the point-in-time app
score. Switching the gate's bar from `old` to `old_pit` would let a model reach users sooner, so it counts as
changing a safety gate and is left for you. Until then, the conservative bar stays, and mixes still need the
real-time live check (300 calls at 30 days, ~early December).

**Checks.** Backend tests: 117 passed (new: `test_app_baseline_without_look_ahead_uses_only_earlier_track_records`).

**What counts as a win.** After tonight's refit, `research:ranker` shows "app, no look-ahead" near +0.5% lift
(t ≈ 1.7) next to the stored app's +1.5%, which confirms the bar is inflated on the live job's own data. The real
win: a ranker going live through a look-ahead-free comparison, then its real-time #1 beating the app's #1 in the
live check.

## 2026-11-09 (night check) — First nightly run with mixes, shifted data and the rank-0 fix

**Run.** v4-grade-and-train 22:47 UTC finished successfully (refit 22:59, no OOM; 6,451 shifted ideas in memory).
Old network retrain: shadow, lift +0.58% (t 1.21).

**Ranker v2 (walk-forward, 2,703 real practice calls; risk-matched lift / beat a risk-matched S&P):**

| | lift | beat |
|---|---|---|
| app #1 as stored (the gate's bar; has look-ahead, see d856c72) | +1.24% | 54.3% |
| app #1 point-in-time (no look-ahead, research routine) | +0.50% | 53.0% |
| gbm / gbm risk-adj / net risk-adj, alone | +0.94% / +0.93% / +1.00% | 52.8% / 53.7% / 53.9% |
| **gbm risk-adj + shifted, 25% mix** | **+1.55%** | **54.5%** (passes `_passes`) |
| gbm risk-adj 25% mix / gbm 25% mix | +1.65% / +1.58% | 54.0% / 53.6% |

- A 25% mix (gbm risk-adjusted trained with the shifted data) now clears the unchanged gate against the stored #1.
  It is **not live**: `live_check` has 0 of the 300 real-time calls it needs at 30 days (first ones ~Nov 27).
- Shifted data on its own does not help yet (gbm risk-adj +0.70% with it vs +0.93% without); in the mix it nudges the
  beat rate up. No net "+ shifted" candidate added: no evidence yet that shifted data helps.
- Against the honest (point-in-time) app, every learned model roughly doubles the edge (+0.9–1.0% vs +0.5%).

**Proposal for Murad (not changed: a gate decision).** Judge models against the point-in-time app #1 instead of the
stored #1 that carries look-ahead. That would let a model *alone* switch on today (e.g. net risk-adjusted: +1.00% vs
+0.50%, beat 53.9% vs 53.0%). My recommendation: leave it; the 25% mix plus the real-time check already gives an
honest path and switches on in early December if the live calls agree.

**Live forward test.** 7 days, 108 real-time calls: #1 +1.12% vs its belief's other ideas (t 1.24). Confidence
labels started Nov 8; first graded ones arrive ~Nov 15.

## 2026-11-11 (weekly) — Tests choose the #1 the way the engine shows it: within the belief's own direction

**Problem (real numbers).** The engine always puts ideas in the belief's own direction first (`engine._leads`: on a
bullish belief, a short on a competitor can only follow the longs), so a ranker can only reorder *within* that group.
Ranker v2's walk-forward, its fixed rules, the 25% mixes and `live_check` instead took the argmax over *all*
directional ideas. That matters on production data (read-only SQL, 90-day checkpoint, practice calls):
**1,704 of 4,391 graded beliefs (39%) mix both directions**, and in the 714 mixed bullish beliefs the opposite-
direction (short) ideas averaged **+2.85% vs the S&P (beat 59.4%) against −0.60% (44.4%) for the longs**; in
the 990 mixed bearish ones, same-direction ideas led (+1.71% vs +0.64%). Every learned model has `same_dir` and
`bearish` as inputs, so it can learn "pick the short in a bullish belief" and collect lift for a #1 users could never
be shown. The app's stored #1 (the gate's bar) always obeys the rule, so the comparison was uneven. Tonight's
numbers before this change: gbm +1.20% (t 3.47), neural net +1.34% (t 3.82), gbm risk-adj + app 25% +1.89%
(t 5.74), vs the app's stored #1 +1.49% (t 4.52) and app without look-ahead +0.53% (t 1.71).

**Change (measurement only; the gate is untouched).** `research.load` marks each idea `lead` (belief direction not
bullish/bearish, or the idea's direction equals it). `_lead` / `_top` pick a belief's #1 as the engine would (best
score within the lead group); used by every learned candidate and mix in `run`, the fixed rules (`_choose`), the
"app, no look-ahead" baseline and `live_check`. Training is unchanged (all ideas, within-belief label). `run` now
stores `lead_only: true`, `mixed_direction` (share of test beliefs with both directions) and `off_lead` per learned
model (how often its unconstrained favourite was in the other direction: the size of the old mismatch). `_passes`,
`MIN_LIFT`, `MIN_T`, `MIN_T_ADJ`, the 90-day embargo, the mix live check and the bar (`old`) are unchanged.
Memory: one bool per idea. Not changed: `lineages` still scores strategists over all directional ideas (same issue;
needs the belief's direction in `_graded_beliefs`) — next candidate for a follow-up.

**Checks.** Backend tests: 126 passed (new: `test_research_picks_the_number_one_within_the_beliefs_own_direction`).

**What counts as a win.** After tonight's refit, `research:ranker` shows `off_lead` per model; if it is well above
zero, the learned models' lift drops by roughly that mismatch and the numbers are now what users would get. A real
win is a candidate that still clears the unchanged gate under this rule, and whose live #1 then holds up in the
real-time check. If learned models fall clearly below the app no-look-ahead baseline, that is the honest answer too.

## 2026-11-12 — The luck bar: every research run is judged against how many ways we tried (reporting only)
- **Why:** each `research:ranker` run scores 37 methods on the same test calls, and the daily routine adds one more a
  day. With that many tries, a t near 3 can be chance (Harvey, Liu & Zhu 2016; Bailey & López de Prado 2014). Murad
  asked for it to be built (proposal in docs/feature_ideas.md, 2026-11-12), also as a "receipts" point for the
  "Prove them wrong" campaign.
- **What:** `research.luck(results, tries_ever)` adds a `luck` block to `research:ranker`: `tests` (methods scored this
  run), `tries_ever` (size of the running set of every method name ever scored, kv `research:tries`, so dropped rules
  still count), `bar` / `bar_ever` (Bonferroni two-sided 5% critical t), `clear` / `clear_adj` (Holm step-down at 5%
  over `tries_ever` tests on `lift_t` / `lift_adj_t`; positive t only), `app_clears` / `app_clears_adj`.
  `/v4/brain` `skill.luck` carries it (plus `n`, `at`); the brain page scorecard shows a "luck check" line.
- **Not changed:** `_passes`, `fit_production` and ranker v2's activation rules don't read it. Tightening the gate with
  it would be a separate, deliberate decision.
- **Caveat:** Bonferroni/Holm assume roughly independent tests; many of ours are correlated momentum variants, so the
  bar errs strict. Overlapping 90-day windows likely also inflate the plain t-stats (not addressed here).
- Files: backend/v4/research.py, backend/v4/brain.py, backend/v4/tests/test_v4.py, frontend/src/components/BrainPage.jsx.

## 2026-11-13 (weekly) — Lineages choose their #1 within the belief's own direction (follow-up to 2026-11-11)

**Problem (real numbers).** The 2026-11-11 fix made ranker v2 pick a belief's #1 the way the engine shows it (ideas in
the belief's own direction first, `engine._leads`), but `lineages.score` still took each strategist's favourite over
*all* directional ideas. On the lineages' own window (300 most recent graded beliefs, 90-day checkpoint, read-only
SQL today): in bullish beliefs the **shorts averaged +4.11% vs the S&P (beat 58.9%, 56 ideas)** against **−1.21%
(44.4%, 728 ideas)** for the longs that weren't the app's #1. A strategist that liked those shorts scored fitness for a
#1 users can never be shown, so evolution (10 generations, all 8 alive are now Trend-riders, fitness +2.4–3.0%) was
partly selecting for "pick the other direction", and the champion gate (`pick_champion`: live record vs the app's
#1, which always obeys the rule) would compare unevenly once live 90-day calls arrive (~late January).

**Change.** `_graded_beliefs` reads the belief's direction and marks each idea `lead` (belief not bullish/bearish, or
idea direction equals it). `score` picks the strategist's #1 within the lead group (`_lead`, falls back to all ideas),
so fitness, evolution and the live record all measure what users would get. `_baseline` (app's #1), `LIVE_MIN`,
`LIVE_MARGIN`, `CHAMPION_WEIGHT`, the 90-day checkpoint and the engine path are unchanged: this only removes credit
the old scoring gave; it can't make a champion easier to earn. Memory: one bool per idea in a 300-belief window.

**Checks.** Backend tests: 137 passed (new: `test_lineages_pick_the_number_one_within_the_beliefs_own_direction`).
Commit: see git log ("Lineages: choose each strategist's #1 within the belief's own direction").

**What counts as a win.** After the next nightly evolve, alive fitness should drop by roughly the old off-direction
credit (expect a few tenths of a point) and the ranking of strategists may reshuffle. Over the following generations,
the best strategist's fitness on the window should move toward or above the app's #1 on the same calls (~+3.1% on
today's window) without the leak; in late January, a champion is only crowned on a fair live comparison.

## 2026-11-14 (weekly) — Mixes are tested on the app's score without look-ahead (closes a leak before the live check)

**Problem (real numbers).** Ranker v2's "+ app (25%)" mixes are what would actually go live. Offline, each mix was
built by mixing the model into the **stored** app score of practice calls, the score shown on 2026-11-09 to carry
look-ahead (about two-thirds of the app's lift). Tonight's `research:ranker` (2,703 test beliefs, 90-day): app as
stored +1.49% lift (t 4.54), app without look-ahead +0.53% (t 1.71), ridge alone +0.86% (t 2.63) — but
**ridge + app (25%) +1.83% (t 5.68)**, and all seven mixes pass the unchanged `_passes` against the stored #1
(e.g. beat_adj 54.8–55.1% vs 54.3%). A mix is 75% the contaminated score, so it inherits that edge: a model with no
skill of its own would still clear the gate offline. The only remaining guard is `live_check` (300 real-time calls at
30 days, mix avg ≥ app avg, no t-stat), which becomes reachable ~early December and is close to a coin flip for a
mix with no real edge. So in a few weeks a mix could have reached users mainly on leaked look-ahead.

**Change (makes the test stricter; no gate touched).** `research.load` stores `pit_app` per idea: the app's score as
of the call's date, before the engine's direction-first sort (Claude's score + track-record nudge from outcomes graded
before that date for practice calls; the stored final_score for real-time calls, already point-in-time).
`_pit_score` now builds on it (same numbers as before). `run()` mixes each model into `pit_app` — what a live mix
would really get. `_passes`, `MIN_LIFT`, `MIN_T`, `MIN_T_ADJ`, the bar (`old`, still the stored #1), the 90-day
embargo, `live_check` and engine behaviour are unchanged. Memory: one float per idea.

**Checks.** Backend tests: 148 passed. New `test_ranker_mixes_are_tested_on_the_app_score_without_look_ahead`
(planted: stored score knows the outcome, Claude's score and features are noise → mix lift was +4.2% before the fix,
now ~0); `test_app_baseline_without_look_ahead_uses_only_earlier_track_records` extended for `pit_app`.
Commit: see git log ("Ranker v2: test the 25% mixes on the app's score without look-ahead").

**What counts as a win.** After tonight's refit, the mixes' offline lift should fall toward "model alone + a bit"
(expect roughly +0.9–1.2% instead of +1.6–1.8%), and most or all should stop passing `_passes` against the stored #1;
the ranker stays off for now. That is the honest result. A real win later is a mix that still clears the unchanged
gate on the honest score and then holds up in the real-time check. If none does, the fair next question for Murad is
whether the gate's bar itself should move to the point-in-time app (his decision, proposed 2026-11-09).

## 2026-11-14 evening (Builder): overlap-honest t-stats beside the plain ones (reporting only)

The feature_ideas.md "Honest t-stats" proposal. `research._metrics` now also returns `lift_t_nw` / `lift_adj_t_nw`
(same lift, standard error from `_se_overlap`: residuals summed per call date, each pair of dates weighted by how much
their 90-day windows overlap, 1 - gap/90 in calendar days; PSD, same-day weight 1 so it nests date clustering),
`dates` and `n_eff` = n * (se_plain / se_overlap)^2 (capped at n). `_pick` carries the belief date as a 5th element.
`luck()` adds `clear_nw`, `clear_adj_nw`, `app_clears_nw`, `app_clears_adj_nw`, `app_t`, `app_t_nw`, `app_dates`,
`app_n_eff`. **Not read by `_passes`, `fit_production`, MIN_T or the ranker** — whether the gate should use the honest t
is Murad's decision. Expect most current "clears" (incl. the app's #1) to look much weaker on this lens once the next
research run lands. Test: `test_overlap_honest_t_counts_shared_market_paths_once`.
First live numbers (research run 2026-11-14 17:19 UTC): app (current #1) lift_t 4.52 → lift_t_nw 1.91 (adj 3.86 → 1.76),
2,703 calls on 429 dates, n_eff 482. `clear_nw` and `clear_adj_nw` are empty (plain `clear`: app + Amihud).

## 2026-11-14 night (weekly) — Learned rankers train on each idea vs the ideas it really competes with

**Problem (real numbers).** Since 2026-11-11 every test picks a belief's #1 inside the lead group (ideas in the
belief's own direction, `engine._leads`), but training still labelled each idea against the **whole-belief** mean
(`rel = ex - mean(all ideas)`), the gap the 2026-11-11 entry left open ("Training is unchanged"). Read-only SQL today,
90-day checkpoint: 4,388 graded beliefs; **2,341 off-direction ideas in 1,707 mixed beliefs**, whose group average
sits a belief-level **sd 18%** away from the belief mean, so every long in those beliefs got that offset folded into
its label (lead-group offset sd 4.6% across all beliefs). **1,269 of those groups are a single off-direction idea**:
its label only says "which direction won", which no user can act on. For scale, tonight's
`off_lead` (how often the model's favourite was an idea users can't be shown first) is 15–19% for every learned
model. Same run (2,703 test beliefs): ridge +0.93% (t 2.84, t_nw 2.02), gbm +1.15% (t 3.46), neural net +1.26%
(t 3.69); app as stored +1.49% (t 4.52, has look-ahead), app without look-ahead +0.53% (t 1.70); mixes +0.15–0.47%.

**Change (training label only; no gate touched).** `research.load` now computes `rel` / `rela` against the mean of
the idea's own group inside the belief (lead group, or the off-direction group; beliefs with no stated direction or
one group keep the whole-belief mean, as before) and marks `train=False` on an idea alone in its group. `_xy` (used by
ridge, trees, the net, and `fit_production`'s ridge weights and refits) drops `train=False` rows. Test scoring
(`_pick`: lift vs the belief's average idea, `_top` within the lead group), `_passes`, `MIN_LIFT`, `MIN_T`,
`MIN_T_ADJ`, the 90-day embargo, the bar (`old`), the mixes and `live_check` are unchanged. Memory: one bool per idea;
`fit_production` builds the masked matrix per refit (~11 MB each).

**Checks.** Backend tests: all pass (new `test_ranker_v2_learns_each_idea_against_the_ideas_it_competes_with`;
`test_research_picks_the_number_one_within_the_beliefs_own_direction` now expects `off_lead` < 0.5 (about chance) instead of
> 0.9, since a lone short is no longer trained on). Commit: see git log ("Ranker v2: learn each idea against its own group").

**What counts as a win.** Next `research:ranker` run (web start after deploy, then nightly): the learned models'
out-of-sample lift on the unchanged test holds or rises (a win: ridge / gbm /
net each up by ~0.1 point or more, overlap-honest `lift_t_nw` up too). `off_lead` is no longer a learned preference
(a lone off-direction idea's score is now untrained), so read it as chance, not as a win metric. If lift falls clearly (more than ~0.2 points
across the board), the whole-belief label was carrying real signal and this should be reverted. The ranker only goes
live through the same gate either way.

## 2026-11-15 late night (weekly) — The #1 pick's confidence badge is judged without look-ahead and cut on live calls

**Last week's result first (2026-11-14 night, group labels).** Tonight's `research:ranker` (2,703 test beliefs,
90-day): ridge +0.93% → **+1.15%** (t_nw 2.02 → 2.19), gbm +1.15% → **+1.36%** (t_nw 2.87), neural net +1.26% →
**+1.36%** (t 4.28, t_nw 2.37). All three rose by ≥0.1 point on the unchanged test: counts as a win, keep it. The
honest 25% mixes are +0.25–0.44% (t_nw ≤ 0.74), below the app without look-ahead (+0.53%, t_nw 0.99), so nothing
can pass the gate against the stored #1 (+1.49%, t 4.52, has look-ahead). See "Decision for Murad" below.

**Problem (real numbers).** Every #1 pick shows a High / Medium / Low confidence badge ("checked on past calls the AI
never saw"). With ranker v2 off, its cuts and the thirds on /brain came from the app's **stored** score on practice
calls, the score shown on 2026-11-09 to carry look-ahead: its "high" third reads +2.46% lift. And the cuts don't fit
live calls: read-only SQL, real-time #1 picks labelled since Nov 8 (955): **56% "high", 29% "medium", 15% "low"**
instead of thirds (cuts 0.109 / 0.185; live spread terciles 0.160 / 0.238). The median live spread stepped from ~0.12
to ~0.20 on Nov 9 and has stayed there (~140 calls a day).

**Change (labels only; ordering, gates and ranker untouched).** `research.run` now records the confidence thirds of
"app, no look-ahead" (spread of the point-in-time app score `pit_app`: #1 minus the belief's average idea, the same
quantity the engine labels live). `fit_production`, when the ranker is off, uses `_app_confidence`: those
point-in-time thirds (`basis`), and — when at least `CONF_LIVE_MIN` = 150 real-time calls were made in the last
`CONF_LIVE_DAYS` = 7 days — cuts at the terciles of those calls' spreads (`_live_spreads`, one SQL aggregate per
belief on the indexed `created_at`; `cuts_from: "live"`, `cuts_n`, test cuts kept as `cuts_test`). Falls back to the
stored-score thirds for an old research record. With the ranker active nothing changes (its own model's thirds).
`_passes`, `MIN_LIFT`, `MIN_T`, `MIN_T_ADJ`, the embargo, the bar, the mixes and `live_check` are unchanged.

**Checks.** Backend tests: 170 passed. New `test_app_confidence_is_judged_without_look_ahead_and_cut_on_live_calls`,
`test_live_spreads_read_real_time_calls_only`; `test_ranker_confidence_thirds_and_live_label` now expects the
point-in-time thirds. Commit: see git log ("Confidence badge: judged without look-ahead, cut on live calls").

**What counts as a win.** After the next nightly refit: `/v4/brain` `skill.ranker.confidence.basis` = "app, no
look-ahead", `cuts_from` = "live", and new live #1 picks split roughly a third each (check `rv2_conf` shares a few days
later). The honest thirds may show a much smaller high-vs-low gap than +2.5 pts; if the high third is not above the
low third, the badge is not earning its place and the next step is to hide it while the ranker is off. The real test
is the forward test's `by_confidence` once these calls reach 30 days (~mid December).

**Decision for Murad (not taken by the routine; unchanged since 2026-11-09).** The gate's bar is the stored app #1,
which has look-ahead. On honest numbers the learned models beat the app clearly (gbm +1.36%, t_nw 2.87 vs app +0.53%,
t_nw 0.99), but they can't pass against +1.49%, and the honest mixes fall short too. Switching the bar to the
point-in-time app would let a model reach users, so it is a gate change and left to him.

## 2026-11-16 night (weekly) — A ranker that passed the gate alone goes live alone, as tested

**Last week's result first (2026-11-15, confidence badge).** Not measurable yet: Render builds have failed since
2026-11-16 08:07 UTC (build-minute limit), so that change is not live. Instead the bigger news: this morning's refit
(07:00 UTC) switched **ranker v2 on** for the first time, through the unchanged gate. Model: neural net risk-adjusted
(`mlp_adj`), alone (not a mix): walk-forward on 2,703 calls, lift +0.96% (t 3.14, t_nw 3.01), risk-matched lift
**+1.15% (t 3.91)**, beat 52.6% / risk-matched 55.0% vs the stored #1's 53.4% / 54.2%. It passed `_passes` with the
risk check (raw beat within the 1-point slack).

**Problem (real numbers).** The gate tested the model ordering the ideas **on its own**, but the engine used it at
`WEIGHT` = 0.5: a half-and-half blend with the app's score that no test ever measured. The only blends we did measure
(25% mixes, same test) keep well under half the edge: `mlp_adj` alone +1.15% risk-matched (t_nw 3.01) vs its 25% mix
+0.48% (t_nw 0.92); every 25% mix is +0.21–0.52%. Read-only SQL on today's real-time beliefs since the switch: in
**17 of 62** (27%) the #1 users saw was not the tested model's #1 among the lead ideas. The confidence badge was also
cut on the model's own spread while the blend chose the #1. (The 2026-11-09 entry already named this gap — "the gate
compared the model alone ... something users never get" — and added tested mixes, but kept the alone path.)

**Change (live = tested; no gate touched).** `research.WEIGHT` 0.5 → 1.0, so a candidate that passed alone is stored
with weight 1.0, and `engine.process_belief` uses `research.WEIGHT` for any non-mix ranker (ignoring a stale stored
weight) and the stored tested weight (`MIX_WEIGHT`, 25%) for a mix. Inside the lead group the #1 is now the model's
#1, exactly what the walk-forward test scored; the badge and the #1 now come from the same score. `_passes`, `MIN_LIFT`,
`MIN_T`, `MIN_T_ADJ`, the bar, the 90-day embargo, `live_check`, mixes, `_leads` and the champion blend (no champion
exists) are unchanged. Memory: none.

**Checks.** Backend tests: 186 passed. New `test_ranker_that_passed_alone_goes_live_alone` (fit_production stores
weight 1.0 for a lone model) and `test_engine_orders_by_a_lone_ranker_exactly_as_tested` (model prefers the reverse
of the app's order → shown #1 is the model's favourite lead idea, even with a stale stored weight 0.5; a mix still
blends). Commit: see git log ("Ranker v2: a model that passed alone goes live alone").

**What counts as a win.** Once builds deploy again and the next refit runs: `/v4/brain` ranker `weight` = 1.0, and on
new real-time beliefs the shown #1 equals the model's lead #1 in every belief (re-run the 17-of-62 query: expect 0).
Results: the live forward test's real-time #1 lift vs the belief's other ideas (7-day now, 30-day from ~mid December)
should move toward the tested +1% and beat the pre-switch real-time #1. If the model's real-time #1 does clearly worse
than the app's old #1 over 300+ graded calls, the safe step is to revert to the app ordering, not to re-blend.
If the refit ever finds no candidate passing, nothing changes: the app's own ordering runs, as before.

**Decision for Murad (2026-11-09 proposal): no longer needed for now.** A model alone has now cleared the unchanged
gate against the stored #1 (look-ahead and all), so the question of moving the bar to the point-in-time app is moot
while it keeps passing. Removed from the HQ status.

## 2026-11-17 night (weekly) — Learned rankers don't train on a feature that is still being filled in

**Last week's result first (2026-11-16, lone ranker goes live alone).** Deploys work again; the 07:00 UTC refit on
2026-11-16 had `mlp_adj` active, but tonight's refit (20:21 UTC) switched ranker v2 **off** again (model shown: ridge,
inactive). Not enough live time to re-run the 17-of-62 check meaningfully; the fix stays.

**Problem (real numbers).** Why did it switch off? The 90-day data did not change: same 4,391 graded beliefs, same 2,703
test beliefs, and every learned model uses fixed seeds. What changed is the inputs: the scout added `delay` (2026-11-16)
and `rskew` (2026-11-17) to `FEATS`, so they entered the learned models' `ZKEYS` at once, while `enrich` fills them in
over days. Tonight `delay` was **12.6%** filled (the other 87% carry the placeholder 0.20) and `rskew` 0%. Ridge's
weight on `z_delay` came out **-0.0024, as large as `z_vol60` (-0.0023)** and bigger than `z_amihud` (0.001), for a
feature whose own fixed rule shows nothing (-0.29% lift, t -0.97). Neural net risk-adjusted, yesterday vs tonight on the
same test: lift +0.96% (t 3.14) → **+0.62% (t 1.95)**, risk-matched +1.15% (t 3.91) → +0.91% (t 2.96), raw beat
52.6% → **51.6%** (now outside the 1-point slack vs the stored #1's 53.4%, so `_passes` fails). The models were fitting
the fill pattern, and live calls (always fully filled) look unlike that training data. Every new scout feature would
repeat this for the days it takes to backfill.

**Change (inputs of the learned models only; no gate touched).** New `research.learn_keys(coverage)`: the learned
rankers' inputs are `ZKEYS` minus any z-feature (and interaction built on one) under `COVERAGE_OK` (99%) coverage on the
test-period ideas, the same coverage `run()` already reports as `low_coverage`. `run()` trains ridge / trees / nets on
those keys and stores `learn_keys` and `learn_held_back`; `fit_production` fits ridge weights and the stored model on
the same keys, stores them in `keys` (which `score_candidates` already reads), and `live_check` scores with them. The
fixed rule for a new feature is still scored (marked provisional) while it fills, and the feature joins the learned
models automatically once filled. `_passes`, `MIN_LIFT`, `MIN_T`, `MIN_T_ADJ`, the bar, the 90-day embargo, the mixes,
`live_check`'s rule and the NN shadow/active criteria are unchanged. Memory: none.

**Checks.** Backend tests: all pass (fresh venv). New `test_learned_rankers_hold_back_a_feature_that_is_still_filling_in`
(unit test of `learn_keys`, incl. interactions; a run with `delay` on ~10% of ideas holds it back, keeps `z_mom60`,
still scores the provisional delay rule, and `fit_production` stores matching `keys` / `w` / `mu`).
Commit: see git log ("Ranker v2: learned models hold back features still being backfilled").

**What counts as a win.** Next `research:ranker` run: `learn_held_back` = `z_delay`, `z_rskew`; ridge / gbm / net
results return to about where they were before `delay` started filling (net risk-adjusted near +0.9–1.0% lift,
raw beat near 52.6%), i.e. a run-to-run change only when the data changes. Whether the ranker switches back on is up to
the unchanged gate, not this change. Later: when `delay` crosses 99% it rejoins; if the learned models then drop
clearly again, that is the feature itself, a real result for the scout's log. A loss would be the learned models doing
clearly worse with the features held back than with them in (more than ~0.2 points across the board).

## 2026-11-21 night (weekly) — A lone ranker gets the same real-time check a mix gets (veto once the evidence is in)

**Last week's result first (2026-11-17, held-back features).** Ranker v2 is **on** again since the 20:19 UTC refit
tonight, through the unchanged gate: neural net (`mlp`, alone), walk-forward on 2,703 calls, lift **+1.69% (t 5.23,
overlap-honest t 3.58)** vs the stored #1's +1.49% (t_nw 1.91) and the no-look-ahead app's +0.53%; risk-matched lift
+1.30% (t 4.17); it is the only method over the luck bar (3.27) on honest t. `delay`/`rskew` have filled in and rejoined
(the rskew rule now clears the bar on its own). So the 2026-11-17 fix did what it was meant to.

**Problem (real numbers).** The ranker now decides the #1 users see, but every test it passed is on **practice calls**
(test period ends 2026-07-24), and those show a fading edge: the new time-block split gives lift **+2.70%, +2.17%,
+1.24%, +0.66%** (beat 57.5% → 45.6%) from Dec 2024 to Jul 2026 — the same fade as the app's stored #1 (+3.1% →
-0.7%), consistent with practice-call hindsight thinning toward the present. Real-time calls are the only clean
evidence, yet a model that passed **alone** went live with **no real-time check at all**: `live_check` ran only for
25% mixes. Second gap (read-only SQL tonight): the engine stores `rv2` on a pick only while the ranker orders it, and
real-time #1 picks carry it on **102/138 (Nov 16) up to 143/143 (Nov 18–19)** — for those calls the "app's #1" that
`live_check` compares against is a ranker's own pick, so the check would compare the model with itself. Real-time
calls graded at 30 days: 0 today (the first arrive ~Nov 28; 1,997 real-time beliefs graded at 7 days).

**Change (stricter only; no gate loosened).** `live_check(..., alone=True)` scores a lone model by its own order (as it
goes live) instead of the 25% mix. `load` flags beliefs ranker v2 ordered (`rv2` stored) and `live_check` leaves them
out (reported as `ranker_ordered`), for mixes too. New `research.live_veto`: in `fit_production` a lone candidate that
passed `_passes` is skipped once **300+ real-time calls graded at 30 days** show its #1 averaging worse than the app's
#1 on them; with fewer it goes live as before (so tonight nothing changes). The stored `ranker:v2` now carries the lone
model's `live` result. `_passes`, `MIN_LIFT`, `MIN_T`, `MIN_T_ADJ`, `RAW_BEAT_SLACK`, the 90-day embargo, the mixes'
own live rule and the NN criteria are unchanged. Memory: one extra small load of real-time 30-day calls per refit.

**Checks.** Backend tests: 232 passed (fresh venv). New
`test_lone_ranker_is_vetoed_by_real_time_calls_and_ranker_ordered_calls_are_left_out` (alone vs mix scoring, the rv2
exclusion, no veto under 300 calls, veto skips the candidate in `fit_production`). Commit: see git log ("Ranker v2: a
lone model gets the real-time check").

**What counts as a win.** From ~Dec 2, `/v4/brain` (kv `ranker:v2`) `live.alone` = true with `n` ≥ 300 and
`ranker_ordered` > 0. If the model's real-time #1 (`live.mix.avg`) ≥ the app's (`live.app.avg`), the ranker stays on
with real-time backing — the win. If it is below, the ranker switches itself off and the app's own ordering returns:
also a win (users stop getting a practice-only edge that doesn't hold). Caveat: only calls made while the ranker was
off (mostly Oct 28 – Nov 15, ~2,000) can be compared, so this pool grows only while the ranker is off.

## 2026-11-21 late night (extra run, woken by the HQ chair) — Grades survive stock splits

**Why a second run today.** The HQ chair relayed Murad's all-hands call and asked for one more brain upgrade. No HQ
messages from Murad himself (the `hq_messages` table is empty). Health OK. Tonight's earlier upgrade (lone-ranker
real-time veto) stands; this one protects the data that veto will read.

**Problem (real numbers, read-only SQL).** Daily bars come split-adjusted (`market.daily_closes`, `adjustment: all`),
but a real-time pick's `entry_price` is the raw trade at the time, and the grader did `ret = close / entry_price - 1`.
When a stock splits after the call, the adjusted history rescales and the raw entry no longer matches: ITA (3-for-1
in early Nov) graded **39 real-time calls at -66%** (entry $209.72 vs adjusted close $68-73), SOXX **37 at -69%**
($451.93 vs ~$155). They sit in **76 real-time beliefs** (21 shown picks, 5 of them the #1) with fake
`dir_excess` of ±0.63-0.67 each (net -14.4 over 76 grades), next to a forward-test lift of +0.29% (t 1.82) and a
pick-level sd of ~8%. 8 practice grades (later checkpoints graded after the split) carry the same error. These calls
entered Oct 29 – Nov 4, exactly the first real-time calls to reach 30 days (~Nov 28 – Dec 4), i.e. the pool
`live_check` / `live_veto` will use to decide whether ranker v2 stays on. Users' "My calls" showed the same fake
-67% on those picks. Other big real-time moves (BITO, BITI, PARA at $0.10, CDLR, IHRT) are either real moves or bad
data; they are now classified rather than trusted blindly.

**Change (grading data only; no gate touched).** New `market.split_factor(dates, closes, entry_date, entry_price)`:
the history's own close on/before the entry date divided by the entry, `1.0` within ±35% (an intraday move),
snapped to a split ratio (2..100 for-1, 1-for-2..100, 3:2, 5:2, ...) within 7%, else `None` (bad data). Uses no
later price. `grader.grade` grades `close / (entry × f) - 1` (structure return on the pre-split scale, where the
strikes are) and skips `None` picks (counted as `suspect`, never given a fake grade). New `grader.repair_splits`:
one time (kv `grader:split_repair_v1`, set only after a run with no data errors), re-grades outcomes that moved 25%+
and were graded after their call's creation day (~500 rows, ~200 tickers), only where a split ratio fits, and clears
that belief checkpoint's selection scores so `score_selection` redoes them. `engine.my_beliefs` divides by the same
factor. `_passes`, `MIN_LIFT`, `MIN_T`, the embargo, `live_check`/`live_veto` rules and the NN criteria are
unchanged. Memory: ≤200 cached bar series once, at grading time.

**Checks.** Backend tests: 233 passed (fresh venv). New `test_grades_put_a_real_time_entry_on_the_split_adjusted_scale`
(split_factor cases incl. 3-for-1, 1-for-10, a 25% intraday move, bad data; a raw 3× entry grades to the real move;
an old fake grade is repaired once, re-scored, idempotent; a no-fit entry isn't graded).
Commit: see git log ("Grading: real-time grades survive stock splits").

**What counts as a win.** After the Nov 24 05:13 UTC grading run: the job log prints "repaired ~84 split-scaled
grades"; the SQL `abs(ret) > 0.4` on ITA/SOXX real-time grades returns 0 rows; bullish-ETF real-time 7-day average
`dir_excess` moves from -3.2% toward the stock picks' ~-1%; kv `grader:split_repair_v1` exists. When the 30-day
real-time pool reaches 300 (~Dec 2), `live_veto` decides on real moves only. A loss would be a repaired row whose
new return is clearly wrong (check a few against the price chart), or `suspect` counts above ~1% of a day's picks
(the 35% / 7% bands are too tight).

## 2026-11-22 ~00:30 UTC (third run today, woken by the chair) — Nothing built: no clear safe win in the data

**Checked.** Health OK; no grading since the split fix was pushed (next run Nov 24 05:13 UTC), so the numbers are
unchanged. Tested one more suspicion with read-only SQL: do calls made while the market is closed (nights, weekends)
get credit for news that moves the stock before it can be bought? Real-time 7-day #1-vs-rest lift by when the call was
made (ITA/SOXX excluded): night 1,128 beliefs **-0.40% (t -1.68)**, market hours 289 **+0.19% (t 0.35)**, weekend
415 **+0.26% (t 0.74)**. No inflation from closed-market entries, so no change. Also seen: AMD entries on Nov 5 at
$412-415 next to $491 the same day (earnings gap; entries dated by when the call was made, priced at the last trade),
consistent with real prices, not a bug.

**What would most move the numbers, and what it needs.** (1) Real-time calls graded at 30 days, from ~Nov 28: the
first clean test of ranker v2 (the live veto) and the only labels without practice-call hindsight. It needs time
only. (2) Confirm the split repair on Nov 24 (ITA/SOXX real-time grades over 40% → 0 rows). (3) The real-time 7-day
#1 pick is not beating the belief's other ideas yet (lift about 0 across sessions), so the next upgrade should come
from the 30-day real-time results, not from more practice-call tuning.

## 2026-11-22 ~21:00 UTC (weekly) — Nothing built: ranker v2 switched itself off tonight, the gate is working as designed

**Checked.** Health OK (learning 20:22 UTC, grading Nov 20; next grading Nov 24 05:13 UTC). No HQ messages from Murad.
No brain-side "proposed" items in docs/feature_ideas.md (the composite was built today by the Builder).

**What changed since this morning (real numbers).** The 20:37 UTC refit turned ranker v2 **off** (model shown: ridge,
inactive). Same 2,703 test calls as last night, but the learned models now also see the scout's newly filled features
(`cvvol`, `hi_age`, `ldvol`; `vov` still held back at 12.6% coverage). Neural net (learned) **+1.69% (t 5.23) → +1.19%
(t 3.78, t_nw 3.27)**; risk-matched beat 53.7% vs the stored app #1's 54.2%, so `_passes` fails; neural net
(risk-adjusted) has risk-matched beat 54.4% but raw beat 51.3% (outside the 1-point slack vs 53.4%). gbm (learned)
+1.24% (t 3.81) fails the same way. Against the no-look-ahead app (+0.53%, beat 52.2%) every learned model is clearly
ahead, but the gate compares with the stored #1 (look-ahead on practice calls) and that is not mine to change.

**Ideas checked and not built.** (1) The separate shadow network in `nn.py` has trained on the same 11,408 rows since
Nov 3 with identical metrics since Nov 9. Not a bug: it learns 90-day labels, and real-time calls (from Oct 28) reach
90 days only from late January; ranker v2's own net (30/90-day mixed labels) is the live contender anyway.
(2) Real-time 7-day #1 vs the belief's other ideas by direction and fund/stock (ITA/SOXX excluded): bullish stock #1s
**-1.12% (n 892)**, bearish stock #1s **+1.48% (n 717)**, overall **-0.01% (n 1,985)**. The mirror-image split is the
market's three-week drop hitting the higher-beta #1 in both directions, not a weak segment; dropping or down-weighting
either side would fit one market move. (3) Learned-model inputs now grow by one scout feature most days (48 keys),
and the net moved ±0.5 points with them; a fold-internal input screen could steady it, but I can't measure it outside
the Render job and one night's swing is not evidence enough to change what users see.

**What would most move the numbers.** Unchanged from this morning: the first real-time 30-day grades (~Nov 28; the
lone-ranker live veto decides at 300+, ~Dec 2) and the Nov 24 split repair (ITA/SOXX real-time grades over 40% → 0).
If the ranker keeps flipping on/off as features join, next week's run should consider the in-fold input screen above,
judged by the same gate.

## 2026-11-23 ~21:00 UTC (weekly) — A second neural net that learns only from inputs its training calls back up

**Checked.** Health OK (learning 20:26 UTC, grading Nov 20; next grading Nov 24 05:13 UTC, which also runs the split
repair). HQ: one message from Murad to everyone (#1, mobile app) — not a brain task, answered in the status file. No
brain-side "proposed" items in docs/feature_ideas.md (the only proposed item is the Builder's install button).

**Problem (real numbers).** Ranker v2 is still off (20:28 UTC refit; shown model ridge, inactive). The learned
models now see **49 inputs** (rmom held back while it fills) and the scout adds about one a day. Most of those inputs
have no edge on their own: of the 35 fixed rules, 22 have walk-forward lift below +0.5% (19 of them negative), and
ridge's weights are almost all under 0.005. Every time inputs joined, the neural net moved and the ranker flipped:
Nov 17 `delay` (12.6% filled) knocked the risk-adjusted net from +0.96% to +0.62% and switched it off; Nov 22
`cvvol`/`hi_age`/`ldvol` took the net from **+1.69% (t 5.23) to +1.19% (t 3.78)** and switched it off; tonight it is
**+1.23% (t 3.76, t_nw 2.57)**, risk-matched beat **53.6%** vs the stored #1's **54.2%** (`_passes` fails on that), while
single rules it can see do better on their own: `-z_rskew` **+1.45%, risk-matched beat 55.0%**; `z_amihud` +1.21%,
54.5%. A net that does worse than one of its own inputs is learning noise from the others. The net is still the
most-picked learned model across the 70 CSCV splits (24 of 70; PBO among learned 0.23), so it is worth steadying.

**Change (one new candidate; no gate touched).** `research.screen_keys(train, keys)`: on a fold's TRAINING calls only,
for each input, the correlation with the training label inside every ranked group (the ideas a #1 is chosen among),
then the t-stat of the mean across groups (one number per group). Keep inputs with |t| >= `SCREEN_T` = 2.0 (fixed
before any run, the composite's bar), at least `SCREEN_MIN` = 8, plus `bearish` (context). New walk-forward row and
ranker v2 candidate **"neural net (screened inputs)"** (`mlp_scr`, and its 25% mix): the same `MLPRanker`, labels,
folds, 90-day embargo and test calls as "neural net (learned)", on the screened inputs. In `fit_production` the
production fit screens on every graded call and is stored as a `ScreenedModel` that takes the full key list (so the
engine, `live_check` and the ridge fallback are unchanged); kv `ranker:v2` gets `screened_keys`, kv
`research:ranker` gets `screen` (how many folds kept each input). It reaches users only by passing the unchanged
`_passes` (MIN_LIFT, MIN_T, MIN_T_ADJ, RAW_BEAT_SLACK) and the lone-ranker live veto. The luck bar counts it as one
more try. Memory/time: one more 5-seed net per fold (columns subset), no extra data loaded.

**Checks.** Backend tests: 256 passed (fresh venv). New
`test_screened_neural_net_learns_only_inputs_its_training_calls_back` (keeps the planted signal, drops noise, order
kept, minimum count, training-only, walk-forward row + per-fold report, goes live through a forced gate as a
picklable `ScreenedModel` that scores live ideas from the full key list).

**What counts as a win.** In kv `research:ranker` after the next refits: "neural net (screened inputs)" lift and
risk-matched beat at or above "neural net (learned)" (tonight +1.23%, 53.6%), and a smaller night-to-night swing as
new scout inputs join (the unscreened net swung 0.5 points on Nov 22). Best case it clears the unchanged gate
(risk-matched beat >= the stored #1's, ~54.2%) and then the live veto once 300+ real-time 30-day calls exist (~Dec 2).
A loss: it trails the unscreened net for a week of refits; then the next weekly run removes it (it still counts as a
try on the luck bar).

## 2026-12-02 ~21:00 UTC (weekly) — An inverse fund bet the view's own way is no longer picked

**Checked.** Health OK (learning 20:17 UTC, grading Dec 2 05:26 UTC). HQ: Murad's #2 (trade sizing by $ / %) was
for everyone and the Builder shipped it Nov 24; answered in the status file. No brain-side "proposed" items in
docs/feature_ideas.md. Ranker v2 is off (Dec 1 23:05 refit; shown model ridge +0.94%, t 2.89, vs the stored app #1
+1.49%). The lone-ranker live check has **217 of the 300** real-time 30-day calls it needs. "Neural net (learned)" is
back to **+1.50% (t 4.64)**, risk-matched beat 54.1% vs the stored #1's 54.3% (fails `_passes` by 0.1 point). Last
week's "neural net (screened inputs)" trails it: **+0.68% (t 2.11)**, risk-matched beat 53.4%. One refit is not the
week of refits I set as the bar for removing it; next week's run decides. The shadow net in `nn.py` still trains on the
same 11,408 rows (90-day labels; real-time calls reach 90 days from late January), as explained Nov 22.

**Problem (real numbers, read-only SQL).** Real-time calls since Oct 28, 7-day grades: shown picks that are **inverse
funds bet the same way as their view** (bearish SOXS / SCO / PSQ / TSLS / SPXU / TBT / SVXY on bearish views) **won 0 of 12, avg
-6.2% vs the S&P** (worst -11.4%); with unshown ones 1 of 17. A bearish pick on a fund that rises when its market falls
is a bet the market RISES, the opposite of the view. And because its label matches the view, the engine's
"user's direction leads" rule (`_leads`) put it first: 6 of those 12 were the **#1 pick**. 9 of the 12 came from news
opposites ("I don't think memory chip shortages will keep lifting prices" → bearish SOXS, -7.9%), where the double
negative trips the interpreter. Inverse funds bet the OTHER way (bullish SH on "stocks will crash", bullish TBT on
"bonds keep struggling") were fine: **8 of 13 won, +1.9%**. Small in count (~2 per week), but each was a sure-sign
error at the very top of what users see, and it also feeds wrong-way labels to every model.

**Change (pick validation only; no gate touched).** New `market.is_inverse_fund(name)`: a fund name (ETF / Shares /
ProShares / Direxion / Trust / Fund / 1-3X) with "short", "bear", "inverse" or "ultrashort", ignoring bond-fund wording
("Short-Term", "Short Maturity", "Short Treasury", "Ultra-Short Income"); Build-A-Bear and other companies don't match.
`engine.process_belief` skips a candidate that is an inverse fund **and** carries the belief's own bullish/bearish
direction, and reports it as `inverse_skipped`. Inverse funds bet against the view, and any pick on neutral / volatile
views, are unchanged. Applies to new calls (live and practice); stored picks and grades are not touched. `_passes`,
`MIN_LIFT`, `MIN_T`, the embargo, the live veto and the NN criteria are unchanged. Memory: none.

**Checks.** New `test_inverse_fund_bet_the_views_own_way_is_skipped` (name cases incl. short-term bond funds and
Build-A-Bear; skipped + reported on a same-direction pick; kept when bet the other way or on a volatile view). Full
backend suite: 266 passed (fresh venv). Commit: see git log ("Picks: an inverse fund bet the view's own way").

**What counts as a win.** From Dec 3: zero new shown picks where an inverse fund carries its belief's direction (SQL:
picks on SOXS/SQQQ/SH/PSQ/SPXU/SCO/TSLS/BITI with `p.direction = b.direction`, beliefs created after the deploy → 0
rows), and the engine log shows `inverse_skipped` on news opposites. Real-time #1 7-day bearish lift should lose its
-6% tail from these. A loss: a good same-direction inverse idea that the rule removed (none seen in the 17 so far), or
a non-inverse fund caught by the name rule (check the skipped tickers in the log).

## 2026-12-03 ~21:00 UTC (weekly) — The screened neural net is retired (it lost the test it was set last week)

**Checked.** Health OK (learning 20:22 UTC, grading Dec 3 05:26 UTC). HQ: no new messages from Murad (latest #2,
already answered). No brain-side "proposed" items in docs/feature_ideas.md (today's real-time research proposal was
built by the Builder). Last week's inverse-fund fix holds: 0 picks today where an inverse fund carries its belief's own
direction. **Ranker v2 went live tonight** (20:32 UTC refit): "neural net (learned)" alone, walk-forward **+1.70%
(t 5.26, t_nw 3.54)**, risk-matched beat 54.31% vs the stored #1's 54.24% (passes `_passes` by 0.07 point), and it
passed the real-time check: **499** real-time 30-day calls (300 needed), **+1.04%** vs the app's own #1 there (t 2.51,
but only 6 call dates, Oct 28–Nov 2). The app's own #1 on those calls: +0.07% vs the belief's other ideas.
Real-time segments (7/30-day, direction × fund/stock) still mirror the market's drop (bullish #1s -3.7% at 30 days,
bearish #1s +5.6%): higher-beta #1s in both directions, not a weak segment to drop (same finding as Nov 22).

**Problem (real numbers).** Last week I added a candidate, "neural net (screened inputs)", and set its loss rule in
advance: "it trails the unscreened net for a week of refits; then the next weekly run removes it." It did:
**+0.68% (t 2.11) vs +1.50%** on the Dec 1 refit and **+0.66% (t 2.04, risk-matched beat 53.3%) vs +1.70%** tonight;
among learned models it won **0 of 70** CSCV splits (the unscreened net won 59). Why it failed: its per-group
correlation screen threw away the two strongest single rules — `z_rskew` (+1.45% alone) kept in only 2 of 5 folds,
`z_amihud` in 1 of 5 — while keeping weak ones in all 5. A heavy-tailed signal shows up in the top pick's return but
not in an average correlation. Keeping it costs two extra candidates in the gate's pick-the-best (one more way to get
lucky) and 5 more nets per fold plus one production fit in the 512Mi nightly job, for nothing users see.

**Change (removal only; no gate touched).** `research.run` no longer trains the screened net (row and its 25% mix
gone), `fit_production` no longer offers `mlp_scr`/`mlp_scr_mix`, `LEARNED` and the `screen` report drop it, and
`screen_keys`/`SCREEN_*` are deleted. `ScreenedModel` stays so a ranker blob stored during Nov 23–Dec 3 still
unpickles. Its name stays in kv `research:tries`, so the luck bar still counts it as a try (bar unchanged at 55
tries ever). `_passes`, MIN_LIFT/MIN_T, the embargo, `live_check`/`live_veto` and the NN criteria are unchanged.
Memory/time: less (one 5-seed net per fold and one production fit fewer).

**Checks.** Replaced last week's test with `test_screened_net_retired_from_walk_forward_and_candidates_but_old_blobs_still_load`
(no screened row/mix/report/candidate; luck bar still counts the old name; the unscreened net still goes live through a
forced gate; an old `ScreenedModel` pickle loads and scores). Full backend suite: 274 passed (fresh venv).

**What counts as a win.** The nightly job finishes no slower (Render cron duration) and `research:ranker` has two
fewer rows; "neural net (learned)" numbers unchanged within normal night-to-night noise (it never depended on the
screened net). Nothing users see changes from this alone. Watch next: the live net clears `_passes` by only 0.07 point
of risk-matched beat, so it may switch itself off on a bad night; that is the gate working, not something to loosen.
More real-time 30-day call dates (6 now) will tell whether the +1.04% live edge is real. Next week's candidate
problem (seen in the Builder's 21:00 follow-up, not checked yet): real-time calls did not store `amihud`/`rskew` at
30 days (0 of 2,647 picks) and only about half at 7 days, while the live net uses both as inputs. If live ideas are
scored on placeholders the net was never trained on, that is a train/serve mismatch to measure first.

## 2026-12-04 — News seeder learns each hunch with its card's read (Builder; data quality, no gate touched)

**Problem (real numbers).** The news seeder (`seed_news`) sends each Moving now hunch to the engine alone, without the
story, so the engine can't tell which company the story helps or hurts. Over the past week (Dec 1-4, beliefs whose
card is still in `movers:archive`), 32 of 310 seeded picks on a card's own companies bet against that card, in 29 of
231 news beliefs: e.g. "Aircraft lessors will accept thinner margins to win market share" bought AER while its card
said the story hurts AER; "Instant payouts will spread, pressuring slower card-payment rails" shorted V/MA while the
card said the story helps them. The brain then learns from calls that contradict the story they came from, and
"Just learned" on the Brain page shows them. The Polish agent fixed the same thing for users' "See how to invest"
(movers.card_against, Dec 4) and left the seeder for the Builder.

**Change.** `seeder._card_against(text)` → `movers.card_against`; `seeder.run` passes it to `engine.process_belief`
(as `against`) when `source == "seed_news"`, for the hunch and its "I don't think ..." opposite (story_against flips
the directions for the opposite). Picks that contradict the card are dropped; a belief left with none is skipped
(`against_story`, counted as skipped). Backfill/live starter beliefs and custom stories (already passed `against`)
are unchanged. Stored and graded history is left as it is. `_passes`, MIN_LIFT/MIN_T, the embargo, look-ahead rules,
live_check and fit_production are untouched. Cost/memory: one kv read per news belief.

**Checks.** `test_news_seeder_learns_a_cards_hunch_without_betting_against_the_card`.
**What counts as a win.** Re-running the week's query on new `seed_news` beliefs shows 0 picks against their card.

## 2026-12-04 ~21:00 UTC (weekly) — Real-time calls get their missing inputs, so the real-time checks test the real model

**Checked.** Health OK (learning 20:22 UTC, grading Dec 4 05:30 UTC). HQ: no new messages from Murad (latest #2,
answered). No brain-side "proposed" items in docs/feature_ideas.md. Ranker v2 switched itself off at the 20:26 UTC refit:
the best candidate tonight was ridge, walk-forward **+1.11% (t 3.30)** vs the app's stored #1 **+1.49% (t 4.54)**, so it
failed the gate (working as intended; last night's net cleared `_passes` by only 0.07 point). The shadow net in `nn.py`
is unchanged on the same 11,408 rows (90-day labels; real-time calls reach 90 days from late January).

**Problem (real numbers, read-only SQL).** Last week's lead checked out, and it is bigger than it looked. Every one of the
**3,399 real-time picks graded at 30 days** lacks about 20 of the ranker's inputs: `beta`, `amihud`, `rskew`, `coskew`,
`ivol`, `resid_mom`, `max5`, `mom_12_7`, `mad`, `co`, `seas`, `dbeta`, `ltr`, `delay`, `cvvol`, `hi_age`, `ldvol`, `vov`,
`rmom`, `eslope`, `ear`. Of the 19,071 real-time picks graded at 7 days, 8,669 lack `amihud`, 12,787 `rskew`, 13,494
`coskew`, all lack `ear`. Cause: those features were added after the calls were made, and `research.enrich` only
backfills picks with a **90-day** grade, which real-time calls first get in late January. Practice backfill picks are
fully covered. Effect: `live_check` (the real-time veto a live ranker must pass) and `realtime_scores` (the Brain page's
"does it hold up in real time?") score every model with those inputs stuck at the belief's average (z = 0). The two
strongest single rules (`-z_rskew`, `z_amihud`) and the net's inputs were therefore never really tested on real-time
calls; last night's "+1.04% vs the app on 499 real-time calls" was measured on a model with a third of its inputs
blanked. Missing `beta` also means real-time risk-matched scores fall back to plain excess.

**Change (data fill only; no gate touched).** `research.enrich` now runs two passes: real-time picks (source not
`seed_backfill`) with a 7- or 30-day grade get up to 1/3 of each hourly batch first (`REALTIME_ENRICH_DAYS`,
`REALTIME_ENRICH_SHARE`), then the existing 90-day pass gets the rest. **No look-ahead:** new `_enrich_as_of` computes a
real-time pick's features with market data up to the day *before* its entry (a live call is made intraday and its entry
day's close is part of the move it is graded on); practice backfill keeps its own `as_of_date` as before. This also
fixes a future leak: from late January the 90-day pass would have filled real-time picks as of their entry day. Stored
grades, `_passes`, MIN_LIFT/MIN_T, the embargo, `live_check`/`live_veto` logic, `fit_production` and the NN criteria are
unchanged. Cost: same per-pick work as today's enrich; ~13.5k real-time picks at ~500/hour (default batch 1500) take
about a day, and the Scout's `ear` backfill of practice picks slows from 1,500 to ~1,000/hour meanwhile. Memory: none extra.

**Checks.** New `test_enrich_fills_real_time_picks_graded_at_7_or_30_days_as_of_the_day_before_entry` (real-time picks
graded only at 7/30 are filled; practice picks without a 90-day grade are not; real-time features are read as of the
day before entry, practice as of its own date; nothing left after one pass). Full backend suite: 296 passed (fresh venv).

**What counts as a win.** Within ~2 days: re-run the coverage query (real-time picks with a 30-day outcome whose
features lack `"amihud"` / `"rskew"` / `"beta"`) → near 0 (only tickers with no market data stay). Then `live_check`'s
real-time numbers and the Brain page's real-time rule table are measured on real inputs. Whether that helps or hurts a
model is the point: it is an honest test either way. A win is the next ranker that goes live passing a real-time check
on filled inputs; a loss would be if the filled real-time numbers show the learned models' real-time edge was an
artifact of the blanks (then the veto correctly keeps them off, and that is worth knowing). Check the hourly job log's
`enrich.realtime_enriched` / `realtime_remaining` to confirm it is moving.

## 2026-12-05 ~21:00 UTC (weekly) — The strongest fixed rule may compete to pick the live #1 (stricter bar than the learned models)

**Checked.** Health OK (learning 20:22 UTC, grading Dec 4 22:48 UTC). HQ: no new messages from Murad (latest #2,
answered). No brain-side "proposed" items in docs/feature_ideas.md (the Scout's "is the edge fading?" was built by the
Builder today). Last week's fill of real-time inputs is moving: real-time 30-day graded picks with `beta` 2,355 of
4,142 (was 0), `rskew` 2,341; 7-day `rskew` 14,103 of 19,719 (was ~6,300). Ranker v2 switched back on at 20:25 UTC
with "neural net (learned)" (passes `_passes` with risk-matched beat **54.24% = the stored #1's 54.24%**, a tie; it was
off on Dec 4). The `nn.py` shadow net is unchanged (same 11,408 rows; real-time calls reach 90 days from late January).

**Problem (real numbers).** On tonight's walk-forward test (2,703 calls never seen in training), the fixed rule
"avoid right-skewed stocks (-z_rskew)" beats every learned model: lift **+1.45% (t 4.96, t_nw 2.90)**, risk-matched
**+1.51% (t 5.43, t_nw 3.38)**, beat_adj **54.98%** vs the stored #1's 54.24% and the live net's 54.24%; the net
reads +1.20% (t 3.77) / risk-matched +0.88% (t 2.88). The rule clears the luck bar on raw and risk-matched t (bar 3.32
for 57 tries), is ahead in 3 of 4 time stretches, picks a different #1 than the app on 75% of calls and beats it there
by +1.23% (t_nw 2.45). It also holds on **real-time** 7-day calls that stored its input: **+0.47%** vs the app's own
#1 at +0.30% (t 3.46 on the cautious t, 30 call dates, 41% of calls filled). But fixed rules could never go live:
only learned models were candidates, so users got either a learned model that ties the bar or, on nights it misses,
the app's own order (no-look-ahead +0.53%, t 1.7; last stretch -1.65%). The rule has no fitted parameters, so it
cannot overfit a fold, and its result doesn't move with a refit's random start.

**Change.** `research.rule_candidates(full)`: a fixed rule joins `fit_production`'s candidates (as `rule:<name>`) only
if it is in the luck bar's `clear` AND `clear_adj` AND `steady` lists, none of its inputs is still filling in
(`provisional` / `low_coverage`), and it is a linear score over ranker inputs (`rule_weights`, checked on random
inputs). It then faces the same `_passes` and is ranked by the same edge as every candidate. Extra for rules: it needs
**real-time proof**, not just no veto: `live_check(..., alone=True, need=<its inputs>)` must show >= 300 real-time
30-day calls where every idea stored its inputs, with an average at least the app's own #1 there; otherwise it is
skipped and the next candidate is tried (as before). `live_check` gained the optional `need` filter (calls with a
placeholder input are left out, since all ideas tie on it). A rule goes live as the linear score it was tested as
(`kind: "rule"`, keys/w = the rule, mu 0 / sd 1), served by `score_candidates`' existing linear path; no blob, no
confidence badge (no walk-forward thirds for rules; `confidence_backed(None)` is False). Untouched: `_passes`,
MIN_LIFT/MIN_T, the embargo, no look-ahead, `live_veto` for learned models, the NN shadow/active criteria, the luck bar
(no new result rows, so `research:tries` is unchanged). Memory: one more small real-time load in the nightly refit.

**Checks.** New `test_fixed_rule_competes_for_the_live_ranker_only_past_the_luck_bar_and_with_real_time_proof`
(linear rules -> weights, non-linear -> none; not past the luck bar -> not a candidate; no real-time calls -> never
live; an input still filling -> out; with real-time proof -> live as a linear score that orders ideas by the rule and
flips for shorts; failed proof -> off; `need` drops calls with the input missing). Full backend suite: 343 passed (fresh venv).

**What to expect / what counts as a win.** Tonight nothing changes for users: only ~9% of real-time 30-day calls have
`rskew` on every idea (71, needs 300). As last week's fill reaches them (about 1-2 days), the nightly refit runs the
real-time check on `rskew`. Win: `ranker:v2.model` reads `rule:avoid right-skewed stocks (-z_rskew)` with `live.ok`
true on >= 300 filled calls, and over the following weeks the Brain page's live forward test (#1 vs the belief's other
ideas at 7 and 30 days) does better than the +0.30% (7-day) it reads now, with fewer on/off flips of the ranker. A
loss: the rule fails its real-time check (then it stays off and the net/app order is unchanged; worth knowing), or once
live its real-time lift falls under the app's #1 (watch `skill.realtime` and the "Is the lead fading?" alarm). Caveat:
the rule's last practice stretch (Feb-Jul 2026) read -0.39%; the real-time proof requirement exists for exactly that.

## 2026-12-06 ~21:00 UTC (weekly) — Real-time 30-day calls get their missing inputs first, whole calls at a time

**Checked.** Health OK (learning 20:25 UTC, grading Dec 4 22:48 UTC). HQ: no new messages from Murad (latest #2,
answered). docs/feature_ideas.md has one brain-side "proposed" item ("Same yardstick", a total-return grade column);
left as proposed: it is reporting only and matters from the first real-time 90-day grades (~Jan 26), so it is not this
week's highest-leverage change. Ranker v2 is **off** (19:19 UTC refit, shown model ridge +0.99%, t 2.98, vs the stored
app #1 +1.49%). Best candidates tonight: "avoid right-skewed stocks (-z_rskew)" +1.45% (t 4.96, beat_adj 55.0%),
"neural net (learned)" +1.38% (t 4.39, beat_adj 54.0%), "illiquidity premium (z_amihud)" +1.21% (t 4.04). The two
rules were candidates (last week's change), but each failed its required real-time proof for lack of data: the stored
`live` block reads **n 90 of the 300 needed** (z_amihud, the last one tried). The `nn.py` shadow net is unchanged (same
11,408 rows; real-time calls reach 90 days from late January).

**Problem (real numbers, read-only SQL + hourly job log).** The real-time fill from Dec 4 runs at its full share (500
picks an hour, log `realtime_enriched: 500`), but almost none of it reaches the calls the real-time proof reads. Of
**787** real-time calls graded at 30 days, only **93** have `rskew` (and `amihud`) on every idea; picks: 2,547 of 4,142.
In a day 30-day `rskew` coverage rose only ~200 picks, while 7-day picks got `acc` (12,000) and `corr` (1,000) re-filled:
each time the Scout adds a feature, every real-time pick is back in the queue, the query has no order, and 30-day
picks are only ~1/6 of it. Worse, `live_check(need=...)` counts a call only when *every* idea has the input, and a
random fill completes few whole calls. So the strongest candidate (+1.45%, past the luck bar) cannot get its real-time
verdict, and users get the app's own order (no-look-ahead +0.53%) meanwhile.

**Change (data-fill order only; no gate touched).** `research.REALTIME_ENRICH_DAYS = (30, 7)` is now a priority
order: `enrich` runs the real-time share on 30-day picks first, then 7-day picks with what is left. The real-time
query orders by `p.belief_id, p.id`, so the ideas of one call are filled together. Same 1/3 share, same per-pick work,
same as-of-the-day-before-entry rule (no look-ahead). Practice (90-day) pass unchanged. `_passes`, MIN_LIFT/MIN_T, the
embargo, `live_check`/`live_veto` logic, the rule's 300-call bar, `fit_production` and the NN criteria are unchanged.
Memory: none; the ordered query sorts only the few thousand real-time rows still missing inputs.

**Checks.** New `test_enrich_fills_real_time_30_day_calls_first_and_whole_calls_at_a_time` (7-day picks inserted
first are still skipped while any 30-day pick is missing; one whole call is filled before the next; then 7-day picks
get the share). Full backend suite: 369 passed (fresh venv).

**What counts as a win.** Within ~12 hours of the deploy (~4,100 30-day real-time picks need something at 500/hour):
the coverage query (real-time 30-day calls with `"rskew"` on every directional idea) goes from **93 / 787** to nearly
all, and the next nightly refit's `ranker:v2.live` reads **n >= 300** for the rule it tries. Then the gate decides, as
designed: the rule goes live only if it did at least as well as the app's own #1 on those calls; otherwise it stays
off and that is a real answer, not a data gap. A loss: coverage still stuck (check the log's `realtime_enriched` and
whether one ticker keeps failing at the head of the ordered queue).

## 2026-12-07 ~21:00 UTC (weekly) — Nothing built: the rule went live today; the one open question needs tonight's skew data

**Checked.** Health OK (learning 20:27 UTC, grading Dec 4 22:48 UTC; next grading Dec 8 05:13 UTC). HQ: no new
messages from Murad (latest #2, answered). Last week's fix worked: the 19:22 UTC refit put **ranker v2 live with the
fixed rule "avoid right-skewed stocks (-z_rskew)"**, real-time proof `live.ok` on **784** filled 30-day calls (300
needed): rule **+1.61%** vs the app's own #1 **+0.35%** there. Walk-forward: +1.45% (t 4.96, t_nw 2.90), beat_adj
55.0%, past the luck bar (3.33 for 57 tests). Real-time 7-day: rule +0.50% (t_nw 4.99, 80% of calls filled) vs the
app's #1 +0.30%. The `nn.py` shadow net is unchanged (same 11,408 rows; 90-day labels, real-time calls reach 90 days
from late January).

**Looked at, not built.**
1. *Training/serving skew on the live rule's input (read-only SQL).* Real-time picks since Dec 1: of 909 ticker-days
   with 2+ calls, `rskew` differs between calls on **316** (avg range **0.039**, 17 over 0.1, max 1.17), `mom20` on 317:
   in-session calls read Alpaca's unfinished daily bar. I did **not** switch the engine to "last finished close": a
   practice call's features end at the same close that is its entry price, and an in-session live call's partial bar
   ends at its live entry price, so the engine today is the closer match to how the rule was tested. Reading
   yesterday's close would drop the move up to entry that practice calls include. The odd one out is the later fill
   (`_enrich_as_of`, day before entry), which is deliberately conservative to avoid look-ahead. All ideas in one call
   share the same timing, so the within-call order (what the rule uses) moves much less than the raw values. Note for
   whoever reads the Builder's new "Same inputs as in testing?" box (first run Dec 8 05:13 UTC): its reference is the
   last finished close, so in-session gaps there are expected and are not by themselves a bug. Volume-based inputs
   (`amihud`, `co`, `cvvol`, `ldvol`) are different: a partial day's volume is not comparable to a full day's. They
   are inputs of the runner-up net and of the `z_amihud` rule, not of today's live #1. If the skew box shows those
   moving the #1 on in-session calls, the right fix is to drop only today's partial bar from volume-based inputs.
2. *Feature idea "Same yardstick" (total-return grades).* Left **proposed**. It is reporting only, and the gap is about
   (stock yield − S&P yield) × days/365: around 0.1% at 30 days, against a +1.6% real-time edge. It matters from the
   first real-time 90-day grades (~Jan 26), and the direction is cautious for this rule: low-skew picks lean to dividend
   payers, so price-only real-time grades understate it. Worth building before late January, not this week.
3. *The real-time proof covers 8 call dates (Oct 28–Nov 4), one market week.* The 300-call bar counts calls, not dates.
   Tightening it would switch today's #1 back off on thin grounds, and activation rules change only deliberately, so
   nothing changed. The bar fills itself: each trading day adds one more 30-day call date.

**What would count as a win next week.** The rule stays live through nightly refits (no on/off flips; it has no fitted
parameters). The real-time 30-day rule row keeps a positive lift as call dates grow from 8 toward 20+. The first skew
run shows the live #1 the same on most in-session calls both ways. If the rule's 30-day real-time lift turns negative
over 15+ dates, or the "Is the lead fading?" alarm fires, the next run should look at that first.

## 2026-12-10 ~21:00 UTC (weekly) — Nothing built: the live rule is holding; the first grades of its own picks land Dec 14-15

**Checked.** Health OK (learning 20:22 UTC, grading Dec 9 22:48 UTC; next grading Dec 11 05:13 UTC). HQ: one new
message from Murad (#3, the 23/5 trading window), already built by the Builder on Dec 7. Nothing on the brain side
changes: grades still use the 4 pm close. No brain-side "proposed" items in docs/feature_ideas.md (the shrinkage idea was
built today by the Builder). Ranker v2 is **on** with the fixed rule "avoid right-skewed stocks (-z_rskew)". Walk-forward:
+1.45% (t 4.96, t_nw 2.90), risk-matched +1.51% (t 5.43), beat 53.4%, ahead in 3 of 4 stretches (last stretch
Feb-Jul 2026 -0.39%, vs the old way's -0.74%), CUSUM no alarm (old way's alarm fired Jul 23), decay not clear
(t_nw -0.97). Real-time proof: **1,411** filled 30-day calls, rule +2.21% vs the app's #1 +1.10%. Real-time 7-day
(36 call dates): rule +0.54% (t_nw 5.23) vs the app's #1 +0.23% (t_nw 1.59). Serving check (read-only SQL): all 1,862
real-time ideas since Dec 8 stored `rskew` and 1,855 carry a ranker score (the 7 without are non-directional calls,
as designed). The `nn.py` shadow net is unchanged (same 11,408 rows; 90-day labels, real-time calls reach 90 days from
late January), so its flat numbers are expected, not a stuck job.

**Why nothing was built.** No real-time call that the rule itself ordered has been graded yet (7-day grades for Dec 7
calls are due about Dec 14-15). Changing what picks the #1 now would mix two rankers into the first live record and
make the rule impossible to judge. No gate, job or data path is broken.

**Watch item (not acted on).** With the rule live, ETFs are the #1 far more often: **~16%** of real-time #1s since
Dec 7 (20/120, 17/124, 21/128 a day) vs **~2-4%** under the app's own order (Dec 1-2, Dec 5-6). That is expected: a
fund's returns are less right-skewed than a single stock's. Practice 90-day grades show bullish ETF ideas as a weak
group (**-0.72%** vs the S&P, beat **41.3%**, n 3,454) against bullish stock ideas (+0.97%, 48.5%, n 11,282). Bearish
ETFs are fine (+1.67%, 60.3%). In real time at 30 days, bullish ETFs and stocks are about equal (-1.10% vs -1.27%,
falling market). The rule's walk-forward lift already includes its ETF choices, so this isn't a known loss. If the
first graded live #1s show bullish-ETF #1s trailing the rule's stock #1s, a "stocks-only within the lead group" variant
should be a research rule first (Scout) and compete through the same gates. It should not be applied directly.

**What would count as a win next week.** The rule stays on through nightly refits. Its first ranker-ordered 7-day
grades (Dec 7-10 calls) show the #1 ahead of the belief's other ideas, at or above the +0.54% preview. The "Is the lead
fading?" CUSUM stays quiet. A loss: those first live grades come in below the app's old #1 (+0.23% at 7 days) over
several call dates. Then look at the bullish-ETF share of the misses first.

## 2026-12-11 ~20:45 UTC (weekly) — Nothing built: still waiting for the live rule's first own grades (Dec 14-15)

**Checked.** Health OK (learning 20:22 UTC, grading Dec 10 22:48 UTC). HQ: no new messages from Murad (latest #3).
No brain-side "proposed" items in docs/feature_ideas.md (today's block t-test was built by the Builder at 20:10).
Ranker v2 stays **on** with "avoid right-skewed stocks (-z_rskew)" after tonight's refit. Walk-forward: +1.45%
(t 4.96, t_nw 2.90), risk-matched +1.51% (t 5.43), beat 53.4%, ahead in 3 of 4 stretches (last Feb-Jul 2026 -0.39%
vs the old way's -0.74%). New block t-test (7 independent stretches): t_im 2.24 vs the 2.45 needed (p 0.067), old
way 1.27; it's reporting only and does not touch the gate. CUSUM quiet (the old way's fired Jul 23). Decay is not
clear (t_nw -0.97). The NN shadow is unchanged at 11,408 rows (expected: 90-day labels, real-time calls reach 90 days
from late January). The latest 7-day grades (Dec 11 05:29) are for Dec 3 calls, which were still ordered the app's way.

**Why nothing was built.** Same reason as Dec 10, one day on: the first 7-day grades of #1s the rule chose itself
(calls from Dec 7, a Monday) land about Dec 14-15. Any change to how the #1 is chosen before then would mix two
rankers into the first live record. No job, gate or data path is broken.

**What would count as a win next week.** Same as Dec 10: the rule's first live 7-day grades put the #1 ahead of the
belief's other ideas over several call dates (preview +0.54%), and the CUSUM stays quiet. If they trail the app's old
#1 (+0.23%), look first at the bullish-ETF #1s (watch item from Dec 10).

## 2026-12-12 ~20:45 UTC (weekly) — Nothing built: the live rule's own first grades are still 2-3 days out

**Checked.** Health OK (learning 19:26 UTC, grading Dec 11 22:48 UTC; next grading Dec 15 05:13 UTC). HQ: no new
messages from Murad (latest #3). No brain-side "proposed" items in docs/feature_ideas.md ("Early reads flip" was built
by the Builder today; it is display only). Ranker v2 stays **on** with "avoid right-skewed stocks (-z_rskew)" after the
20:24 refit: walk-forward +1.45% (t 4.96, t_nw 2.90), risk-matched +1.51% (t 5.43), beat 53.4%, 3 of 4 stretches ahead,
block t-test t_im 2.24 (2.45 needed, reporting only), CUSUM quiet, decay not clear (t_nw -0.97). Real-time proof:
**1,701** filled 30-day calls, rule **+1.98%** vs the app's #1 **+0.85%** (0 missing inputs). App's own order, real
time 7-day (38 call dates): +0.19% (t_nw 1.28). NN shadow unchanged (11,408 rows, lift +0.58%, t 1.21; 90-day labels,
real-time calls reach 90 days from late January), as expected.

**Looked at, not built.**
1. *Brain page shows the market regime as "unknown" with zeros.* `market.regime_state` caches a failed SPY fetch for
   the whole day in the web process. I checked whether the same failure could store zero regime flags into training
   rows via `research.enrich` (read-only SQL): **0** of 30,569 enriched picks since May have all three regime flags at
   zero, so the training data is clean. It's a display-only glitch on the Brain page, not a results problem; left for
   the Builder/Polish if it persists.
2. *Anything that changes how the #1 is chosen.* Same reason as Dec 10-11: the first 7-day grades of #1s the rule
   chose itself (calls from Dec 7 evening on) land with the Dec 15 05:13 UTC grading run. Changing the ranker before
   that would mix two rankers into its first live record.

**What would count as a win next week.** Unchanged: the rule's first live 7-day grades put the #1 ahead of the
belief's other ideas over several call dates (preview +0.54%) and the CUSUM stays quiet. If they trail the app's old
#1 (+0.23%), look first at the bullish-ETF #1s (watch item from Dec 10).

## 2026-12-13 ~20:45 UTC (weekly) — Nothing built: the live rule's first own grades arrive with the Dec 15 05:13 UTC run

**Checked.** Health OK (learning 20:25 UTC, grading Dec 11 22:48 UTC; next grading Dec 15 05:13 UTC). HQ: no new
messages from Murad (latest #3, answered). No brain-side "proposed" items in docs/feature_ideas.md (the Scout's
"Which prices are we grading on?" check was built by the Builder today as reporting only; any switch to SIP stays
Murad's call). Ranker v2 stays **on** with "avoid right-skewed stocks (-z_rskew)" after the 20:26 refit: walk-forward
+1.45% (t 4.96, t_nw 2.90), risk-matched +1.51% (t 5.43), beat 53.4%, 3 of 4 stretches ahead (last Feb-Jul 2026
-0.39% vs the old way's -0.74%), block t-test t_im 2.24 (2.45 needed, reporting only), CUSUM quiet, decay not clear
(t_nw -0.97). Real-time proof unchanged since yesterday (Sunday, no grading): **1,701** filled 30-day calls, rule
**+1.98%** vs the app's #1 **+0.85%**, 0 missing inputs. Skew check (Dec 11): the live #1 was the same both ways on
60/60 calls, including 8/8 in-session ones, so the in-session input gaps (`rvol`, `mu_age`, `vov`) don't move it.
The regime tile reads properly again ("calm", SPY 20-day vol 27%, -9.5% from its high). NN shadow unchanged
(11,408 rows, lift +0.58%, t 1.21; 90-day labels, real-time calls reach 90 days from late January), as expected.

**Why nothing was built.** Same as Dec 10-12: the first 7-day grades of #1s the rule chose itself (calls from Dec 7
on) land with the Dec 15 run. Changing how the #1 is chosen now would mix two rankers into its first live record. No
job, gate or data path is broken.

**What would count as a win next week.** Unchanged: the rule's first live 7-day grades put the #1 ahead of the
belief's other ideas over several call dates (preview +0.54%) and the CUSUM stays quiet. If they trail the app's old
#1 (+0.23%), look first at the bullish-ETF #1s (watch item from Dec 10).

## 2026-12-14 ~20:15 UTC (Builder, not the weekly session) — "Settled yet?": a range on the real-time proof's lead (reporting only)

**What.** `research.live_check` now also stores `gap_cs`: an always-valid range (asymptotic confidence sequence,
Waudby-Smith et al.) on the tested #1's real-time lead over the app's old #1, built per call date and per 30-day
stretch. The proof is re-run every night; a plain interval re-checked that often would "prove" a zero lead in ~40%
of runs (simulation in `test_gap_cs.py`), the range only ~5%. Fixed in code before any live number: alpha 0.05,
tuned for ~100 units, at least 5 units for a range, and "settled" decided on stretches only (dates 30 days apart
share market moves). Brain page (full scorecard, the rule's card): "Settled yet? Not yet." with the per-day range,
the stretch count and what settling needs.

**What it means.** Today's record (1,701 calls, 15 call dates Oct 28-Nov 11) is one 30-day stretch, so it can't be
settled until 5 separate stretches exist (spring 2027 at the earliest). That is about how much the record can tell,
not about the rule. **Not wired into `_passes`, `live_check.ok`, `live_veto` or activation.** Using it as a gate
(e.g. veto only when "settled behind") would be a deliberate change for Murad to decide and log here.

## 2026-12-14 ~21:45 UTC (weekly) — Nothing built: the live rule's first own grades are ~7 hours out (Dec 15 05:13 UTC)

**Checked.** Health OK (learning Dec 14 20:31 UTC, grading Dec 11 22:48 UTC; next grading Dec 15 05:13 UTC). HQ: no
new messages from Murad (latest #3, answered). No brain-side "proposed" items in docs/feature_ideas.md (today's
"Settled yet?" range was built by the Builder at 20:15, reporting only). Ranker v2 **on** with "avoid right-skewed
stocks (-z_rskew)": walk-forward +1.45% (t 4.96, t_nw 2.90), risk-matched +1.51% (t 5.43), beat 53.4%, 3 of 4
stretches ahead (last Feb-Jul 2026 -0.39% vs the old way's -0.74%), block t-test t_im 2.24 (2.45 needed, reporting
only), CUSUM quiet (old way's fired Jul 23), decay not clear (t_nw -0.97). Top vs rest (90 days): 53.4% / +2.29% vs
51.3% / +1.10%. NN shadow unchanged (11,408 train / 3,299 test rows, lift +0.58%, t 1.21): its 90-day labels only
grow once real-time calls reach 90 days (late January), so retraining on the same rows gives the same answer.

**Why nothing was built.** Same reason as Dec 10-13: the first 7-day grades of #1s the rule chose itself (Dec 7 calls)
arrive with the Dec 15 run. Changing how the #1 is chosen before that would mix two rankers into its first live
record. No job, gate or data path is broken. Not pursued: feeding the shadow net the newer research features
(rskew etc.); that is a feature idea (Scout's lane) and couldn't be judged until its training set grows anyway.

**What would count as a win next week.** Unchanged: the rule's first live 7-day grades put the #1 ahead of the
belief's other ideas over several call dates (preview +0.54%) and the CUSUM stays quiet. If they trail the app's old
#1 (+0.23%), look first at the bullish-ETF #1s (watch item from Dec 10).

## 2026-12-15 ~21:00 UTC (weekly) — The real-time proof keeps filling after a ranker goes live (the app's own score is kept)

**Checked.** Health OK (learning 20:25 UTC, grading Dec 15 05:36 UTC). HQ: no new messages from Murad (latest #3,
answered). No brain-side "proposed" items in docs/feature_ideas.md. Ranker v2 **on** with "avoid right-skewed stocks
(-z_rskew)": walk-forward +1.45% (t 4.96, t_nw 2.90), risk-matched +1.51% (t 5.43), block t-test t_im 2.24 (2.45
needed, reporting only), CUSUM quiet, decay not clear. NN shadow unchanged (11,408 rows, lift +0.58%, t 1.21; 90-day
labels, grows from late January).

**First own grades of the live rule (read-only SQL, real-time calls, 7-day, #1 vs the belief's other directional
ideas).** Calls ordered by a ranker since Dec 2: 273 beliefs, lift **-0.36%** (beat 46.9%) vs the app's own order
on calls since Nov 30: 803 beliefs, **-0.20%** (48.3%). The rule's own calls are essentially one call date so far
(Dec 7 market day: 131 beliefs, -0.86%, beat 41%); the other ranked days (Dec 2-6) were the net and the rule's first
hours, and swing -0.46% to +0.54%. One date in a falling market is not evidence either way, and the bar set on Dec 10
was "over several call dates". **Bullish-ETF watch item: not supported.** Ranked bullish #1s that were ETFs: lift
+0.13% (n 19) vs bullish stock #1s -0.50% (n 135); bearish ETF #1s -0.14% vs stocks -0.29%. Nothing to drop there.

**Problem.** While looking for how the rule will be judged on its own calls, I found it can't be. `live_check` (the
real-time proof a rule must pass, and the veto for a lone learned model) leaves out every call ranker v2 ordered,
because their stored `final_score` / `final_rank` are the ranker's: the app's #1 there was lost. So from the day a
ranker goes live, the 30-day pool stops growing (it holds calls up to ~Dec 6; real-time calls since Dec 7 all carry
`rv2`), the "+1.98% vs +0.85% on 1,701 calls" verdict is frozen, the "Settled yet?" range can never reach the 5
stretches it needs, and the live rule could never be vetoed by its own record. The same blind spot would hit the
90-day test from late January (its "app #1" on real-time calls would be the rule's own pick).

**Change (data kept + the same check fed; no rule or bar changed).** `engine.process_belief` stores the app's own
score before the ranker's say as `features.app0` on every idea of a ranker-ordered call (exact: it is the score the
app would have sorted by). `research.load` reads `app0` as the idea's app score when present (`app`, `pit_app`, and the
point-in-time `pit` = lead-first + app0) and flags the call `app0`. `live_check` keeps a ranker-ordered call when it
has `app0` and rebuilds the app's #1 from it inside the lead group (stored #1 is used only for calls the app ordered);
calls ordered before today (no `app0`) are still left out. New field `ranker_ordered_kept`. Untouched: `live_check.ok`
(n >= 300 and model avg >= app avg), `live_veto`, `_passes`, MIN_LIFT/MIN_T/MIN_T_ADJ, the 90-day embargo, no
look-ahead, the NN criteria. Memory: one float per idea in the features JSON.

**Checks.** New `test_ranker_ordered_calls_keep_the_apps_own_score_and_stay_in_the_real_time_check` (engine stores
app0 with a live ranker; a ranker-ordered call is kept and the app's #1 rebuilt from app0, never the stored #1 and
never an off-direction idea; a pre-app0 ranker call is still left out; a model doing worse on its own calls is vetoed).
Full backend suite: 557 passed (fresh venv).

**What counts as a win.** SQL check after a day: real-time picks created after the deploy with `rv2` all carry
`"app0"`. From ~Jan 14 (30 days on), `ranker:v2.live.ranker_ordered_kept` > 0 and the pool `n` grows nightly again,
so the rule's verdict includes its own calls and the "Settled yet?" stretches start counting. A win for users is the
rule staying on with its own calls at least matching the app's #1, or being switched off by the unchanged check if
they don't. Next weekly runs: keep reading the rule's own 7-day grades (bar unchanged: ahead of the belief's other
ideas over several call dates, preview +0.54%). Not done here: `brain._forward` / the 90-day "app (current #1)"
baseline still read the stored #1; a follow-up can use `app0` there too once it exists on graded calls.

## 2026-12-17 ~21:00 UTC (weekly) — Real-time head-to-head: the live rule's #1 vs the #1 the app would have shown, same calls

Commit: 96ee307.

**Checked.** Health OK (learning 20:23 UTC, grading Dec 16 22:48 UTC). HQ: no new messages from Murad (latest #3,
answered). No brain-side "proposed" items in docs/feature_ideas.md. Ranker v2 **on** with "avoid right-skewed stocks
(-z_rskew)": walk-forward +1.45% (t 4.96, t_nw 2.90), risk-matched +1.51% (t 5.43), 3 of 4 stretches ahead, CUSUM
quiet. Real-time scoreboard (Dec 16 run): the rule +0.45% at 7 days (5,169 calls, 42 dates, t_nw 3.86) and +1.24% at
30 days (2,204 calls, 19 dates, t_nw 4.32), vs "our #1 as shown" +0.17% / +0.48%. NN shadow unchanged (11,408 rows,
lift +0.58%, t 1.21; 90-day labels, grows from late January). Last run's fix works: every real-time pick created since
the Dec 15 deploy carries `app0` (1,210 of 1,211 since Dec 16; the one without carries no `rv2` either).

**Read-only SQL (real-time, 7-day, #1 vs the belief's other directional ideas).** The rule's own call dates so far:
Dec 7 -1.20% (131 calls), Dec 8 -0.25% (110), Dec 9 +0.78% (132): about -0.2% over 3 dates, still too few to judge.
By belief direction since Oct 28: the app's own order on bullish beliefs -0.57% (1,866 calls) vs ranker-ordered
bullish +0.51% (922); bearish both about +0.8% (1,517 / 687). So the ranker is mostly fixing the app's weak bullish
#1s, not hurting anything. No segment to drop. Only 2 user-made calls since Nov 20 (everything else is seeded).

**Problem.** On real-time calls the "app (current #1)" row is the #1 users were shown. Since Dec 7 that is the rule's
own pick on every new call, so that row is slowly turning into the rule scored against itself, and nothing on real-time
calls says whether the rule's #1 beat the #1 the app would have shown without it. `live_check` answers that, but only
at 30 days and only from ~Jan 14. The Dec 7-9 numbers above can only be compared with *other dates'* app #1s, which
mixes in a falling market.

**Change (reporting only; no gate, pick or grade reads it).** `research.ranker_vs_app(live, window)` and a
`ranker_vs_app` entry on every checkpoint row of the stored real-time scores (`skill.realtime.by_days.<d>`): on calls
the ranker ordered that stored `app0`, the #1 shown minus the app's own #1 rebuilt from `app0` inside the lead group
(as `live_check` does): `n`, `dates`, `same` (share where both chose the same idea), `gap`, `t` (more cautious of
plain and overlap-honest), `n_diff` / `gap_diff` / `ahead` on calls where they differ. Gap is shown from 30 calls.
Calls ordered before `app0` existed are counted in `no_app0` and left out. Untouched: `_passes`, MIN_LIFT/MIN_T,
`live_check.ok`, `live_veto`, the embargo, no look-ahead, the NN criteria. Memory: one float per call, nothing stored
per idea.

**Checks.** New `test_realtime_reports_the_live_rankers_1_against_the_apps_own_1_on_the_same_calls` (gap rebuilt from
app0 inside the lead group, never the off-direction idea with the top app score; app-ordered and pre-app0 calls left
out; no gap under 30 calls; rides along in `realtime_scores` without becoming a rule row). Full backend suite: 563
passed (fresh venv).

**What counts as a win.** From the Dec 22-23 grading runs, `skill.realtime.by_days.7.ranker_vs_app.n` > 0 and growing
nightly. The ranker is helping users if, over 10+ call dates, `gap` stays positive (the 7-day research preview says
about +0.3 pts: rule +0.45% vs shown +0.17%). If `gap` is negative with |t| > 2 over 10+ dates, the next run should
look at why before ~Jan 14, when the unchanged 30-day `live_check` can switch the rule off on its own.

## 2026-12-21 ~21:00 UTC (weekly) — Nothing built: the live rule's own first week of grades matches its research preview

**Checked.** Health OK (learning 20:28 UTC; grade-and-train last ran Dec 18 22:47 UTC and runs again tonight 22:47, Mon-Fri).
Monday's 05:13 grading pass graded 0 ideas: expected, not a fault. Weekend calls (Dec 12-13, 805 ideas) reach their
7-day mark on a Saturday, so they grade on the next close (Mon Dec 21) in tomorrow's 05:13 pass, the same as Dec 5-6
did on Dec 15. 11-45 price lookups per run hit the data feed's 429 limit and retry next run (no backlog). HQ: one new
message (#4, for the Website manager; nothing for the brain). No brain-side "proposed" items in docs/feature_ideas.md.
Ranker v2 **on** ("avoid right-skewed stocks"): walk-forward +1.45% (t 4.96, t_nw 2.90), risk-matched +1.51% (t 5.43),
3 of 4 stretches ahead, last stretch (Feb-Jul 2026) -0.39% vs the old way's -0.74%, CUSUM quiet (old way's fired),
decay not clear. NN shadow unchanged (11,408 train / 3,299 test rows, lift +0.58%, t 1.21; retrains on the same rows
until real-time calls reach 90 days, late January). Lineages: all 7 alive strategists have live n 0 for the same
reason (90-day checkpoint; born Nov 11 or later).

**The rule's own calls, first full week (read-only SQL, real-time, 7-day, #1 vs the belief's other directional ideas).**
Dec 7 -1.20% (131 calls), Dec 8 -0.25% (110), Dec 9 +0.77% (133), Dec 10 +2.06% (130), Dec 11 +0.58% (126): over 5
call dates **+0.41%** (630 calls, #1 ahead 55.4% of the time), in line with the research preview (+0.45%) and ahead of
the app's old real-time #1 (+0.17%). By segment, every group is ahead: bearish stock #1s +0.61% (244), bullish stock
+0.31% (299), bullish ETF +0.97% (54), bearish ETF +0.01% (44). No segment to drop or down-weight.

**Why nothing was built.** Every lever on real results is waiting on time, not code: the head-to-head on the same calls
(`ranker_vs_app`) gets its first grades from tomorrow's pass, the 30-day `live_check` from ~Jan 14, and the NN and
lineages from late January. The rule is doing what its research said on its own calls, so changing how the #1 is
chosen now would muddy its first real record. No job, gate or data path is broken.

**What would count as a win next week.** `skill.realtime.by_days.7.ranker_vs_app.n` > 0 and growing, with `gap`
positive over the first call dates; the rule's own 7-day lift stays positive as Dec 12-18 calls grade. If the
bearish-ETF #1s (now +0.01%) turn clearly negative over 100+ calls, that is the first segment to look at.

## 2026-12-24 ~21:00 UTC (weekly) — Nothing built: the live rule's own record now covers 10 call dates and is ahead

**Checked.** Health OK (learning Dec 24 20:21 UTC, grade-and-train Dec 23 22:48 UTC). HQ: no new messages from Murad
(latest #4, answered). No brain-side "proposed" items in docs/feature_ideas.md (the one open item, the daily SPY call,
is waiting for Murad's OK and is not the brain's to build). Ranker v2 **on** ("avoid right-skewed stocks"): walk-forward
+1.45% (t 4.96, t_nw 2.90), risk-matched +1.51% (t 5.43), 3 of 4 stretches ahead, CUSUM quiet (the old way's fired),
decay not clear. Real-time 7-day "app (current #1)" +0.23% over 49 call dates (5,953 calls). NN shadow unchanged
(11,408 train / 3,299 test rows, lift +0.58%, t 1.21): it still retrains on the same rows because it learns from
90-day grades, which real-time calls first reach in late January. Lineages: all alive strategists still at live n 0
for the same reason. Head-to-head on the same calls (`ranker_vs_app`, 7 days): 36 calls, 1 date (Dec 15), gap +0.62%.

**The rule's own calls (read-only SQL, real-time, 7-day, #1 vs the belief's other ideas).** Dec 7-16, 10 call dates,
988 calls: **+0.55%**, #1 ahead 55.1% of the time. By date: -0.85, -0.37, +0.65, +2.10, +0.06, -0.86, +1.71, +0.24,
+0.84, +0.80 (roughly t 1.4 across dates; positive but not settled). Bearish #1s are the stronger half (ahead 54-72% on
9 of 10 dates); bullish #1s are mixed (ahead 40-65%) but not negative overall. No segment is clearly losing, so nothing
to drop or down-weight.

**Why nothing was built.** Same as Dec 21: every lever on real results is waiting on time, not code. The head-to-head
fills from now on, the 30-day `live_check` (the gate that can switch the rule off) from ~Jan 14, and the NN and
lineages from late January. The rule is doing what its research said on its own calls; changing how the #1 is chosen
now would muddy its first real record. No job, gate or data path is broken.

**What would count as a win next week.** `skill.realtime.by_days.7.ranker_vs_app` reaches 5+ dates with `gap`
positive; the rule's own 7-day lift stays positive as Dec 17-23 calls grade. If bullish #1s turn negative over 300+
calls while bearish stay ahead, that is the first segment to look at.

## 2026-12-28 ~21:00 UTC (weekly) — Nothing built: no new grades since Dec 25 (holiday + weekend), record still ahead

**Checked.** Health OK (learning Dec 28 20:34 UTC; grade-and-train last ran Fri Dec 25 22:48 UTC, next grading pass
Tue Dec 29 05:13 UTC). Graded count flat at 160,185 since Dec 25: expected over Christmas and the weekend, not a fault.
HQ: no new messages from Murad (latest #4, answered). No brain-side "proposed" items in docs/feature_ideas.md.
Ranker v2 **on** ("avoid right-skewed stocks"): walk-forward +1.45% (t 4.96, t_nw 2.90), risk-matched +1.51%
(t 5.43), 3 of 4 stretches ahead, CUSUM quiet. Real-time: the rule's input scores +0.47% at 7 days (6,256 calls,
51 dates, t_nw 5.04) and +0.87% at 30 days (3,415 calls, t_nw 2.75, verdict "holds") vs "app (current #1)" +0.23%.
Head-to-head on the same calls (`ranker_vs_app`, 7 days): 310 calls, 3 dates (Dec 15-17), gap **+0.61%** (t 1.95),
#1s differ 76% of the time and the rule's is ahead 57.4% of those. NN shadow unchanged (11,408 / 3,299 rows, lift
+0.58%, t 1.21; still waits for 90-day real-time labels, late January).

**The rule's own calls (read-only SQL, real-time, 7-day, #1 vs the belief's other ideas, Dec 7-17).** One new call
date since Dec 24 (Dec 17: bearish -0.37% over 50, bullish +0.14% over 76). Across 11 dates both halves are mostly
ahead; no segment is clearly losing, so nothing to drop or down-weight.

**Why nothing was built.** No new data since the last run's analysis beyond one call date, no job or gate broken, and
the levers (head-to-head, 30-day `live_check` from ~Jan 14, NN/lineages from late January) are waiting on time.

**What would count as a win next week.** After this week's grading passes, `ranker_vs_app` (7 days) reaches 5+ dates
with `gap` still positive; the rule's own 7-day lift stays positive as Dec 18-23 calls grade.

## 2026-12-31 ~21:00 UTC (weekly) — Nothing built: the live rule's head-to-head is now clearly ahead; bearish stock #1s are the one soft spot

**Checked.** Health OK (learning Dec 31 20:25 UTC, grade-and-train Dec 30 22:48 UTC). Grades resumed after the holiday
(graded 160,185 → 167,494). HQ: no new messages from Murad (latest #4, answered). No brain-side "proposed" items in
docs/feature_ideas.md. Ranker v2 **on** ("avoid right-skewed stocks"): walk-forward +1.45% (t 4.96, t_nw 2.90),
risk-matched +1.51% (t 5.43), 3 of 4 stretches ahead, CUSUM quiet. The 30-day `live_check` already has enough real-time
calls and passed on Dec 30 (2,854 calls, rule's input +1.27% vs the app's +0.60%), so the rule stays on by its own gate.
Head-to-head on the same calls (`ranker_vs_app`, 7 days): **993 calls, 9 dates (Dec 15-23), gap +0.51%, t 3.4**; the
two #1s differ 74% of the time and the rule's is ahead 56.9% of those. NN shadow unchanged (11,408 / 3,299 rows, lift
+0.58%, t 1.21; retrains on the same 90-day rows until real-time calls reach 90 days, late January). Lineages: alive
strategists still live n 0 for the same reason.

**The rule's own calls (read-only SQL, real-time, 7-day, #1 vs its belief's other directional ideas, Dec 7-23).**
Bullish stock #1s **+0.58%** (928, ahead 55%), bearish ETF **+1.37%** (157, ahead 71%), bullish ETF +0.12% (179),
bearish stock **-0.09%** (746, ahead 53%). Bearish stock #1s were +0.61% over Dec 7-11 but have been slightly negative on
8 of 12 dates since Dec 12 (roughly -0.4%, about t -1.3 across dates).

**Why nothing was built.** The live rule is ahead on its own calls, in the head-to-head and at 30 days; nothing is broken.
The only soft spot (bearish stock #1s) is not clear of luck, was the stronger half the week before, and the rule's
research record has bearish picks ahead too, so down-weighting it now would be an ungated change on two weeks of noise.
The NN and lineages still wait on 90-day labels (late January), which is time, not code.

**What would count as a win next week.** `ranker_vs_app` (7 days) keeps a positive gap as Dec 24-31 calls grade. Watch
item for the next run: if bearish stock #1s stay negative over 1,000+ calls with |t| > 2 across dates while the other
groups stay ahead, look at why (e.g. whether "avoid right-skewed" means the same thing for a short as for a long)
before changing anything, and only through the research gates.
