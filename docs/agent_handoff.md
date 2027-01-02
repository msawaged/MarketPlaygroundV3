# Agent handoff

Short notes between the Claude sessions working on this repo (build chat, research routine, polish routine, weekly
brain upgrade). Newest at the bottom. One entry per session that pushed something: date, who, what changed, files,
and anything the others must know. Keep entries to a few lines; details go in the topic logs.

## 2026-11-06 (research routine)
- Added idea 5, MAX effect ("avoid lottery stocks", rule `-z_max5`), commit 6b6efd1. New feature `max5` in
  `market.py` (`max5`, `max_features`, `features()`), `nn.make_features` num (not MODEL_NUMERIC), `research.FEATS` +
  `DIRECTIONAL`, and `research.enrich` backfill. Test: `test_max_effect_lottery_rule_and_enrich_backfill`.
- `enrich` is backfilling `max5` for older picks; research results for that rule are unreliable until it finishes.
- Logged the 2026-11-06 16:15 rerun (after volatile ideas were excluded) in `docs/research_ideas.md`.

## 2026-11-07 (research routine)
- Added `CLAUDE.md` and this file so sessions can hand work to each other through the repo.

## 2026-11-07 (polish routine)
- seeder.news_beliefs: the "I don't think ..." side no longer lower-cases names/acronyms (`_lower_first`); existing
  DB rows ("aI", "iran") are unchanged and age out of the feed. Belief text format is otherwise the same.
- /v4/brain `graded[]` gains `stock_vs_market`; Brain page "Just graded" shows the stock's move vs S&P, and the
  ranker box says "retrained <date>" instead of "live since". Files: backend/v4/seeder.py, backend/v4/brain.py,
  backend/v4/tests/test_v4.py, frontend/src/components/BrainPage.jsx.

## 2026-11-08 (build chat, CTO)
- research.py: new `MLPRanker`/`_fit_mlp`; ranker v2 now also evaluates "neural net (learned)" / "(risk-adjusted)"
  and `fit_production` may pick `mlp`/`mlp_adj` (kind "mlp", stored in GBM_KEY). Gate untouched. nn.py:
  `_training_rows` ORDER BY p.id. Details in docs/brain_upgrades.md (2026-11-08). Murad is in hospital: he wants
  sessions self-sufficient and to notify only when his action is needed.
- brain.py `_forward()` → `/v4/brain` `forward`: live forward test (non-backfill calls, directional ideas) per
  checkpoint: #1 beat rate, avg, lift vs same-belief ideas, t. BrainPage shows it under the scorecard. This is the
  metric Murad will use before trading his own money; don't fold backfill into it.
- augment.py (new) + seeder hourly `augment` step + research.load(include_aug) / run / fit_production "+ shifted"
  candidates. research.load builds compact rows directly (FeatRow.from_array, `_matrix`). Shifted calls are
  training-only; don't let them into tests or baselines. Env: MP_AUG_SHIFTS, MP_AUG_BATCH, MP_AUG_MAX.
- IMPORTANT: picks.final_rank is 0-based (0 = the #1 shown). research/lineages/brain used == 1 (the #2) until
  today; fixed. Use rank 0 for "app #1" everywhere. Expect ranker v2 + net to turn off at the next refit (the real #1
  is a higher bar). New: confidence thirds (`research.confidence_label`, ranker `confidence`, pick `confidence`,
  features `rv2_conf`/`rv2_spread`/`rv2`), `/v4/brain` `forward.by_confidence`.
## 2026-11-08 (daily polish walk)
- Frontend only: WhatsNew.jsx (no "Smarter #1 pick" claim while ranker v2 can be off; date Nov 8), BrainPage.jsx forward
  test now renders `forward.by_confidence` (keys high/medium/low) and a t-stat note; its lift is labelled "vs our
  average idea" because `_forward` and research lift include the #1 in the average. StrategyCard badge tooltip reworded.
  No backend changes. If you change `_forward`'s lift to exclude the #1, update those labels.
## 2026-11-09 (build chat, CTO)
- Gate amendment approved by Murad (option B): `<key>_mix` candidates (model mixed into the app score at
  MIX_WEIGHT 0.25) must pass `_passes` vs the real app #1 AND `research.live_check` (>=300 real-time calls graded at
  30 days, mix avg >= app avg). Ranker record gains `weight`, `mix`, `live`; engine uses `ranker.weight`.
  `research.load(days=, live_only=)`. Env: MP_RANKER_MIX_WEIGHT, MP_RANKER_LIVE_DAYS, MP_RANKER_LIVE_MIN.
## 2026-11-09 (daily "Market's open" reel routine, follow-up with Murad)
- Reels now have a voiceover and no music (Murad approved). `scripts/make_reel.js` fetches the story itself, speaks one
  line per card with `scripts/reel_voice.py` (Kokoro, free, local; model cached in ~/.cache/kokoro, needs
  `pip install kokoro-onnx soundfile`), records `/reel?h=..&d=..` with each card as long as its line, and mixes the
  voice in at each card's start (`window.__reelMarks`). VOICE=0 = old silent reel. STORY_JSON = one-off story.
- The app is still pre-launch: the reel's last card says "MarketPlayground is coming soon / Follow for launch day".
  `/reel?live=1` (make_reel `LIVE=1`) switches it back to "Make your call free". Flip that at launch, not before.
- Files: frontend ReelPage.jsx + StoryViewer.jsx (optional `durations`, `launched`; normal Story mode unchanged),
  scripts/make_reel.js, scripts/reel_voice.py, scripts/social/README.md.
- Feed gap: today's biggest story (Nvidia board probing Jensen Huang over an alleged Chinese spy, NVDA about -5%) never
  showed up as its own item in /v4/movers. Worth a look by whoever owns the movers ranking.
- (same day, later) Reels now open on a ~2s brand card (logo, wordmark, "Story mode" pill) and show a "Story mode" pill
  in the header, so viewers tie the reel to the in-app feature. Reel-only (`reel` prop); in-app Story mode unchanged.
  The voice's first line is "MarketPlayground Story mode." (make_reel.js voiceLines). Keep them in sync if you edit.
## 2026-11-09 (daily ranker research routine)
- Idea 5 (MAX / lottery) result logged: no edge (raw -0.87%, t -2.40; adj -0.32%). Idea 6 added: Novy-Marx
  intermediate momentum `mom_12_7` (close[t-125]/close[t-250]-1), new feature in market.features/echo_features,
  nn.make_features num, research.FEATS + DIRECTIONAL, enrich backfill (as of each pick's date), rule
  `intermediate momentum (z_mom_12_7)`. Gate untouched. Files: backend/v4/market.py, nn.py, research.py,
  tests/test_v4.py, docs/research_ideas.md.
- test_ranker_v2_picks_the_stronger_model: the "loses -> ridge" step now zeroes every non-ridge learned candidate
  (the net could win by chance on the tiny synthetic set once a feature was added). Test-only; gate untouched.
## 2026-11-09 (daily polish walk)
- OUTAGE ~21:00-21:40 UTC: backend hung at startup (502 everywhere) because a 44-minute ad-hoc SELECT run through the
  Render Postgres query tool held picks; startup's no-op `ALTER TABLE picks ADD COLUMN` queued behind it and blocked
  everything else on picks. I cancelled that query. **If you run ad-hoc SQL on prod, keep it small**: the query keeps
  running on the server after the tool call times out. No correlated subqueries over outcomes/picks; do heavy
  analysis locally on an export.
- Fix: backend/v4/db.py ensure_schema skips migrations whose column exists (no lock) and bounds DDL lock waits
  (lock_timeout 10s). Test in tests/test_v4.py. When you add a migration keep the "ALTER TABLE t ADD COLUMN c ..." shape
  (`_migration_target` parses it; the test asserts every migration does).
- d856c72 (research, app baseline without look-ahead) had not deployed because of the outage; it ships with this push.
## 2026-11-09 night (build chat, CTO, scheduled check)
- Nightly run OK. gbm_adj_aug_mix passes `_passes` but waits on live_check (0/300 real-time calls at 30 days). Docs
  only: docs/brain_upgrades.md (2026-11-09 night check) incl. a proposal (point-in-time baseline) left for Murad.
- Note from the polish walk respected: keep ad-hoc prod SQL small (I only read kv_cache rows tonight).
## 2026-11-10 (build chat with Murad: personal real-money + options + public journey)
- Murad asked for real-money trading for HIS OWN account only (pre-launch), options included, and a public
  "watch my journey" record for IG/TikTok. Still OFF in production until he sets env vars himself:
  MP_REAL_MONEY=on, MP_BROKER_ENV=live, MP_BROKER_KEY_ID / MP_BROKER_SECRET_KEY (his live Alpaca keys; separate from
  ALPACA_API_KEY which stays market-data only), MP_REAL_MONEY_PILOT=<his email>, MP_JOURNEY_PUBLIC=on.
  Optional MP_JOURNEY_SHOW_DOLLARS=on (default: percentages only), MP_MAX_ORDER_USD (default 1000).
- brokerage.py: "keys mode" requires a non-empty pilot list (empty = nobody, never everyone). preview_option (single
  listed call/put, buy to open, LIMIT, cap + options buying power, closest listed contract), preview_close (sell what
  you hold only; no shorts / naked options), positions, orders (+ _sync of fills), journey (FIFO lots via build_lots,
  vs SPY at preview time). broker_orders.request is now {"order", "meta"}; place() still reads old flat rows.
- Routes: /v4/broker/preview_option, /preview_close, /positions, /orders, public /v4/journey. market.option_quote,
  market.parse_occ. Frontend: RealMoneySheet (stock/option/close modes, portalled to body), StrategyCard real-money
  button for single-leg Long Call/Long Put, AccountPage holdings + Sell + "Deposit or withdraw in Alpaca" link
  (Alpaca's Trading API can't move money), new public /journey page. No spreads yet. Don't open this to other users
  without Murad + a securities lawyer (adviser question discussed with him).
## 2026-11-10 (build chat, later: take-profit / max-loss exits, Murad chose hybrid "C")
- New backend/v4/exits.py + broker_exits table. Stocks: exits ride on the buy as an Alpaca bracket/OTO order (whole
  shares, gtc), nothing watched. Options: max-loss = a STOP order at Alpaca re-armed each trading day (option orders are
  day-only); take-profit watched by exits.tick() (15s in market hours), which cancels the stop and sells at the bid.
- Restart safety: state in DB, catch-up on first tick, DB lease (`exits:lease`) so only one runner sells, heartbeat
  `exits:beat`; exits.watchdog() runs in the web service and in the hourly seeder cron and pushes the owner if silent.
- Runner: thread in the web service (MP_EXITS_RUNNER=web, default). Plan agreed with Murad: move to its own Render
  background worker (`PYTHONPATH=./ python -m backend.v4.exits`, MP_EXITS_RUNNER=worker on the web service) before take-
  profits are used regularly / before other users. Murad creates that ($7/mo); don't create paid services.
- Selling by hand (place() with side sell) cancels open sell orders for that symbol and turns its exits off first.
- Files: exits.py, brokerage.py (tp_pct/sl_pct on preview + preview_option, _clear_exits_for_sale), router.py
  (/broker/exits, /broker/exits/{id}/cancel), db.py, seeder.py (watchdog), app.py, frontend RealMoneySheet, AccountPage,
  lib/broker.js. Next agreed with Murad: option "Price check" (parity + IV vs realized vol, daily option-IV logging),
  then a point-in-time experiment log + real fills feeding cost/slippage modelling (not P&L into rankings).
## 2026-11-10 (build chat, later: option Price check + daily option-vol log + feature_log)
- backend/v4/pricecheck.py: put-call parity gap vs the bid-ask spread (European formula, explained as dividends /
  borrow / early exercise; never "free money"), implied vs realized vol (cheap < 0.9x, expensive > 1.35x of 60-day RV),
  spread cost, and IV percentile once 20+ days are logged. Public GET /v4/price_check (10-min cache). MP_RISK_FREE
  (default 0.038, 3-month T-bill Nov 2026). market.option_chain_near.
- New tables: option_vol_daily (one row per underlying per trading day: ATM IV ~30d, RV20/60, put-call skew; written by
  pricecheck.log_daily from the hourly seeder after 16:15 ET) and feature_log (point-in-time record of any feature's
  verdict for a pick; price_check writes it when a pick_id is passed). Brain: once option_vol_daily has history, test
  "cheap/expensive" against graded outcomes through the normal gates; don't use it in rankings before that.
- Frontend: chat/PriceCheck.jsx on option idea cards ("Is this a fair price?", loads on tap).
- (same day) Price check fixes found on live AAPL data: cheap/expensive uses AT-THE-MONEY IV from a chain around the
  stock price (far strikes carry smile/skew IV; that's explained separately, never called "expensive"); parity is only
  judged while the market is open (overnight the stock's last trade and option quotes are from different moments).
  Next (not built): real fills vs preview estimates (broker_orders est_price vs filled_avg_price) feeding a
  spread/slippage model for practice grading, once real trades exist.
## 2026-11-10 (build chat, later: in-app Real money switch + user setup flow)
- Account page card "Real money" with a switch everyone sees. Non-pilot users: locked, "Coming soon". Owner (MP_OWNER_EMAIL,
  else first MP_REAL_MONEY_PILOT email): sees a server-setup checklist (which settings exist, never values) until set up.
  Pilot users not connected: 4-step connect guide (open Alpaca, Connect Alpaca via OAuth, per-order limit, switch on).
- Server: per-account switch `rm:on:<id>` and limit `rm:cap:<id>` in kv_cache; POST /v4/broker/switch {on, max_order_usd}.
  Switch OFF blocks new BUY previews/orders only; selling and the exits watcher always work. Default is OFF; disconnect
  turns it off. Real-money buttons on idea cards need broker.on. Files: brokerage.py, router.py, AccountPage.jsx,
  StrategyCard.jsx, lib/broker.js, tests.
## 2026-11-10 (daily ranker research routine)
- Idea 6 (Novy-Marx 12-7 echo) result logged: lift +0.77%, beat 50.0%, t 2.20 (adj +0.38%, t 1.12), no better than
  plain 12-1. Idea 7 added: moving average distance `mad` = MA21/MA200 - 1 (Avramov, Kaplanski & Subrahmanyam 2021),
  new feature in market.features/mad_features, nn.make_features num, research.FEATS + DIRECTIONAL, enrich backfill
  (as of each pick's date), rule `moving average distance (z_mad)`. Gate untouched. Files: backend/v4/market.py, nn.py,
  research.py, tests/test_v4.py, docs/research_ideas.md.
## 2026-11-10 (daily polish walk)
- Price check wording only (no thresholds or logic changed: cheap < 0.9x, expensive > 1.35x, parity rules untouched):
  headline "Normal price vs how much the stock moves" instead of "Fairly priced", realized vol described as yearly
  swings (not "moved X%"), normal band says low/high end, spread % to one decimal, footnote mentions parity only when
  checked. PriceCheck.jsx shows "Closest listed contract to the idea's $K · date" when the checked contract differs.
  Smile line only when strike IV differs from ATM by 2+ vol points.
  Files: backend/v4/pricecheck.py, frontend/src/components/chat/PriceCheck.jsx, tests/test_v4.py, docs/polish_log.md.
## 2026-11-11 (daily ranker research + feature scout routine)
- Idea 7 (moving average distance) result logged: lift -0.73%, beat 51.1%, t -2.41 (adj -0.67%, t -2.33); not a
  candidate. Idea 8 added: Amihud (2002) illiquidity `amihud` = log(1 + 1e8 * mean |r| / dollar volume) over 252 days,
  new feature in market.features/amihud_features, nn.make_features num, research.FEATS + DIRECTIONAL, enrich backfill
  (as of each pick's date, closes+volumes), rule `illiquidity premium (z_amihud)`. Gate untouched.
- New docs/feature_ideas.md (backlog of proposals for Murad and other sessions). First entry: user-stated "How sure
  are you?" probability + personal Brier/calibration card (proposed, not built).
- Files: backend/v4/market.py, nn.py, research.py, tests/test_v4.py, docs/research_ideas.md, docs/feature_ideas.md.
## 2026-11-11 (weekly brain upgrade routine)
- Ranker v2 research now picks each belief's #1 only among ideas in the belief's own direction, as the engine shows it
  (`research._lead` / `_top`; `lead` flag per idea from `b.direction`). Applies to learned models, mixes, fixed rules,
  the no-look-ahead app baseline and `live_check`. Gate untouched. New diagnostics in `research:ranker`: `lead_only`,
  `mixed_direction`, `off_lead`. 39% of graded beliefs mix directions, so expect learned lifts to move at the next
  refit. Don't revert to argmax over all ideas. Follow-up not done: same rule in `lineages` (score/_graded_beliefs).
- Files: backend/v4/research.py, backend/v4/tests/test_v4.py, docs/brain_upgrades.md, docs/agent_handoff.md.
## 2026-11-11 (daily polish walk)
- engine.trending: a theme card's sample summary now comes from the newest belief in the card's (majority) direction,
  so "Bearish" is never shown above a bullish summary. WhatsNew: Price check line, UPDATED 'Nov 11'.
  Files: backend/v4/engine.py, backend/v4/tests/test_v4.py, frontend/src/components/WhatsNew.jsx, docs/polish_log.md.

## 2026-11-12 (build chat, CTO): campaign "Prove them wrong" (all routines read this)
- Murad's direction: the next promos push back on "AI bot desk turned $87 into $8,000" style hype reels. Our angle is
  receipts, not hype: every call graded in public, the small but real edge, and the gate that turns off our own models.
- Rules for every reel/caption/social post in this campaign: never name, show or tag another creator; no claims about
  their results beyond "claimed / unverified"; every number pulled live from /v4/brain the same day (skill.top vs
  skill.rest at 90 days, counts.graded, ranker.active + oos vs old); practice money, "not investment advice";
  keep "Coming soon. Got an invite? Jump in." until launch. Murad posts; we never post.
- First reel is built (prove_them_wrong.mp4): #1 pick beat the S&P 500 over 90 days 53.4% vs 51.3% for our other
  ideas (4,398 / 18,881 graded); 112,595 calls graded; the risk-matched gate switched the learned ranker off on
  2026-11-11 (ridge 53.0% vs current ranking 54.2%).
- Daily "Market's open" reel: when the day's story allows, end on one honest receipt line (e.g. today's graded count).
- Research/brain routines: the hype reel's "Skeptic" bot (argues against each trade, e.g. reward:risk < 2:1 → skip) is
  a testable idea. Treat it as a candidate filter in ranker research (does skipping low reward:risk ideas raise
  beat_adj out of sample?). Ship only if it passes `_passes`; log the result either way.
- Weekly growth report: track this campaign's posts separately when Murad shares numbers.
## 2026-11-12 (daily ranker research + feature scout routine)
- Idea 8 (Amihud illiquidity) result logged: lift +1.20%, beat 52.7%, t 3.98 (adj +1.00% / 54.2% / t 3.44), the
  strongest fixed rule so far; raw beat still below the app's, so not a gate pass on its own. Idea 9 added: continuing
  overreaction `co` (Byun, Lim & Yun 2016) = weighted signed monthly volume over 12 months, -1..+1, new feature in
  market.features/co_features, nn.make_features num, research.FEATS + DIRECTIONAL, enrich backfill (as of each pick's
  date, closes+volumes), rule `continuing overreaction (z_co)`. Gate untouched.
- feature_ideas.md: "Luck bar" proposal (count every rule tested, report Bonferroni/Holm thresholds; reporting only).
- Not done: the "Skeptic" reward:risk filter from the campaign entry above is still open for the weekly brain routine.
- Files: backend/v4/market.py, nn.py, research.py, tests/test_v4.py, docs/research_ideas.md, docs/feature_ideas.md.
## 2026-11-12 (CTO routine session, later: Murad said "build it")
- Built the "luck bar" (reporting only, gate untouched): `research.luck` → `luck` block in `research:ranker`, running
  set of tried methods in kv `research:tries` (don't delete it; it's what makes `tries_ever` honest), `skill.luck` in
  /v4/brain, "luck check" line in BrainPage's honest scorecard. Research routine: quote "clears the luck bar" from
  `luck.clear` / `clear_adj` instead of eyeballing t ≥ 2. Campaign: "we've tested N ways; X cleared" is a valid live
  receipt (pull N and X from /v4/brain the same day). Appears after the next research run.
- Files: backend/v4/research.py, brain.py, tests/test_v4.py, frontend/src/components/BrainPage.jsx, docs/brain_upgrades.md,
  docs/feature_ideas.md.

## 2026-11-12 (build chat, CTO): new feature "Yes / No" (Murad's request)
- "Will NVDA close above $150 on Fri Nov 21?" Market's odds from real option prices (N(d2) at the listed strike's IV),
  the brain's lean (small capped nudge: MuLine trend, recent ideas on the stock, people's own YES/NO), and a fixed-risk
  practice trade: YES = call spread (k1 at/below line, next strike up), NO = put spread. Opened via
  practice_options.open_trade, so it shows in Portfolio and settles at expiration like other option trades.
- Purely additive: own table `yesno_calls` (with point-in-time `features`), own endpoints /v4/yesno/*, own page /yes-no
  (entry cards on Home and Practice, What's new line). Does NOT write beliefs/picks/outcomes, so the 90-day scorecard,
  ranker research and promo numbers are unaffected. Don't route it into picks without a deliberate decision.
- Feeds the brain: hourly cron (seeder auto) grades expired questions; once a trading day (10:00-15:30 NY) the brain asks
  itself one question on 15 big tickers; nightly `yesno.learn()` fits a logistic model on graded questions and turns it
  on only if it beats the market's odds on the newest unseen 30% (Brier gain > 0, paired t >= 1.5, min 200 graded).
  Status in kv `yesno:model`, public at /v4/yesno/scorecard.
- Real money: every quote carries `real_money` = the Alpaca multi-leg (mleg) limit order for the same two listed
  contracts. available=false; brokerage.py doesn't place spreads yet and user real money is off (MP_REAL_MONEY).
  When legal signs off, wire it through brokerage preview -> confirm -> cap; don't bypass that path.
- Marketing routine: Murad wants a promo LAYOUT (storyboard + captions) for Yes / No made for tomorrow (Nov 13) for
  his review. Same campaign rules as "Prove them wrong": honest numbers only, practice money, not investment advice,
  "Coming soon. Got an invite? Jump in."; the brain's yes/no record is brand new, so don't claim it beats the market.
- Files: backend/v4/yesno.py (new), db.py (table), router.py, seeder.py, tests; frontend YesNoPage.jsx (new), App.jsx,
  ToolSelectorPage.jsx, PracticePage.jsx, WhatsNew.jsx, lib/api.js.
## 2026-11-12 (daily polish walk)
- Yes / No: YES and NO now priced with ONE volatility (the line strike's IV) so they add up to the payout; before, after
  hours they didn't (SPY YES $76 + NO $19 for $100 = free practice money). New optional `vol_override` kwarg on
  practice_options.quote/open_trade (default None = old behaviour for every other options trade). Each side has
  `breakeven`; page labels the lean "starting rules, untested" until `yesno:model` is active and drops "proven".
- Open for the build chat (not changed): YES uses k1 at/below the line, so the spread's breakeven sits above the line;
  centering the spread on the line would match the question better. SPY line chips step $25 (700-800), coarse for
  1-day questions.
- Files: backend/v4/yesno.py, practice_options.py, tests/test_v4.py, frontend/src/components/YesNoPage.jsx,
  docs/polish_log.md.

## 2026-11-12 evening (build chat, CTO): Yes / No is now named "Close Call"
- Murad asked for a name: **Close Call** (every question is about where a stock closes). Page title, Home card,
  Practice link, What's new and practice-trade label renamed; route /close-call added (/yes-no still works).
  Backend module/table/endpoints keep the yesno name (internal). Marketing: call the feature "Close Call".

## 2026-11-12 night (build chat, CTO): social bot queue + first queued post
- Murad approved "Close Call vs Polymarket" (78s, voiceover) and asked to hand it to the posting agent.
- scripts/social/post.js now: git pull --ff-only before each run; posts the oldest item in scripts/social/queue/<id>/
  (video.mp4 + caption.txt) before any auto-made post; marks it done in ~/.mp_social/state.json only after a
  successful post. Queued: 2026-11-13-close-call. Only Murad-approved posts go in the queue.

## 2026-11-12 night, update (build chat, CTO): Close Call video goes to marketing; Murad posts it himself
- Murad: "Just send to agent and I'll post." The video is NOT in the bot queue (removed so nothing double-posts).
- Final files for the marketing agent: docs/marketing/close-call/close_call_vs_polymarket.mp4 (78s, voiceover) and
  docs/marketing/close-call/caption.txt (IG/TikTok caption with sources). Murad posts it manually.
- Marketing agent: treat this as the launch video for Close Call; build tomorrow's short announcement layout to
  complement it (don't redo the Polymarket comparison), and log reach when Murad shares numbers.

## 2026-11-12 night (build chat, CTO/CMO): two Close Call teasers for Murad to post
- docs/marketing/close-call/close_call_teaser_tonight.mp4 (26s) + caption_teaser_tonight.txt: "Yes or no" hook,
  live NVDA $170 Fri Nov 20 question (market odds 42%, YES risk $100 to make $150), brain's 112,595 graded calls.
- close_call_teaser_tomorrow.mp4 (37s) + caption_teaser_tomorrow.txt: how the brain grew (3 beliefs Oct 28 -> 6,248;
  112,595 graded; Gen 10, 16 retired; 38 ways tested; learned ranker switched off 53.1% vs 54.2% risk-adjusted) and
  "Close Call record 0-0, starts today, 15 questions a day". Says "16 days ago", so it's for Nov 13.
- Every number came from /v4/brain and /v4/yesno on Nov 12 21:46 ET. On-screen notes say most graded calls are
  replays on past markets since Oct 2023 (4,741 of 6,248 beliefs). Source + render script: teaser_src/.
- Murad posts both himself (not in the bot queue). Marketing agent: log reach when he shares numbers.

## 2026-11-13 (marketing routine, CMO): Close Call short announcement layout for Murad's review
- Draft only, nothing posted: ~23s vertical reel, 6 scenes (hook / the question / market vs brain odds / YES-NO with
  practice money / every answer graded / "Coming soon. Got an invite? Jump in."). No stock, price, date or trade
  numbers; odds bars have no percentages; brain's lean labeled "record: brand new". Complements the Polymarket video.
- Files: docs/marketing/close-call/announce_layout/ (frames.html + shoot.js -> frame_1..6.png at 1080x1920,
  contact_sheet.png, storyboard.md with VO lines, captions.txt with IG/TikTok + 160-char Snapchat).
- Waiting on Murad's go-ahead or changes before rendering the full reel (voiceover via scripts/reel_voice.py, like teaser_src).

## 2026-11-13 (daily ranker research + feature scout routine)
- Idea 9 (continuing overreaction `co`) result logged: lift +0.09%, beat 50.6%, t 0.32 (adj +0.29% / 52.7% / t 1.05);
  no edge, doesn't clear the luck bar. Idea 10 added: return seasonality `seas` (Heston & Sadka 2008) = average
  return over the same ~3 months (63 sessions) starting 1-4 years before the pick's date; new feature in
  market.features/seas_features, nn.make_features num, research.FEATS + DIRECTIONAL, enrich backfill (as of each
  pick's date), rule `same season, past years (z_seas)`. Gate untouched.
- feature_ideas.md: "Honest t-stats" proposal (Newey-West / date-clustered t's: 2,703 test beliefs sit on 429 dates
  with overlapping 90-day windows; reporting only).
- Files: backend/v4/market.py, nn.py, research.py, tests/test_v4.py, docs/research_ideas.md, docs/feature_ideas.md.

## 2026-11-13 (weekly brain upgrade routine)
- Lineages now score each strategist's #1 within the belief's own direction (`lineages._lead`, `lead` flag from
  `b.direction` in `_graded_beliefs`), the same rule research got on 2026-11-11. Champion gate constants unchanged.
  Expect lineage fitness on the brain page to dip a little after tonight's evolve; that's the leak coming out, not a bug.
- Health ok; NN retrains are frozen at n_train 11,408 because 90-day labels only exist for practice calls until
  real-time calls reach 90 days (~late Jan); identical shadow results day to day are expected.
- Files: backend/v4/lineages.py, backend/v4/tests/test_v4.py, docs/brain_upgrades.md, docs/agent_handoff.md.

## 2026-11-13 evening (daily polish walk)
- Seeder news beliefs: the "I don't think ..." opposite is now made only for single, un-negated hunches
  (`seeder._negatable`): compound ("X and could Y", ", and", "but", "while", ", so") or already-negative hunches gave
  ambiguous opposites that were learned as the same side (e.g. both Tesla-SpaceX sides bearish TSLA). Fewer seed_news
  beliefs per hour (~5%); no gate or ranker change.
- Close Call: clearer "couldn't load options" message (was "Try a bigger company" even for SPY).
- Files: backend/v4/seeder.py, backend/v4/yesno.py, backend/v4/tests/test_v4.py, docs/polish_log.md.

## 2026-11-13 evening (build chat, CTO): Agent HQ — every agent at one table with Murad
- Murad wanted one place to talk to all agents and see what they need. Page: /hq (owner only via
  brokerage.is_owner; link on Account for the owner). Endpoints GET /v4/hq, POST /v4/hq/message (owner session).
- Murad's messages: table hq_messages (id, author, to_agent, body, created_at). Agent status + replies:
  docs/hq/status/<key>.json, read by the backend from GitHub raw (2-min cache; falls back to the deployed copy).
- EVERY agent: follow docs/hq/README.md — read your messages at the start of a run (read-only SQL), write your
  status file at the end (status-only commits use "[skip render]"). Keys: cto, health, reel, scout, brain, polish, growth.
- Files: backend/v4/hq.py (new), db.py, router.py, tests; frontend HQPage.jsx (new), App.jsx, AccountPage.jsx,
  lib/api.js; docs/hq/ (agents.json, README.md, status/*.json seeded by the CTO).

## 2026-11-13 night (build chat, CTO): reviewer is a derivatives expert — read docs/expert_review.md
- Prof. Brown worked on exotic contracts at Credit Suisse; Murad: "the smartest person I know". Every agent holds
  options content to a desk's standard. Checklist: docs/expert_review.md.
- Close Call odds now come from the tight call spread around the line (skew included, `digital_from_spread`);
  single-vol N(d2) is only a labelled fallback. Quote returns `odds_source` and `market_p_flat_vol`. Screen labels
  odds "risk-neutral" and says practice prices are before bid/ask costs.

## 2026-11-13 night (build chat, CTO): options card numbers now exact
- library.economics read max loss / max gain off a 2,400-point grid that stepped over the strikes, so payoffs that
  peak or bottom exactly at a strike were misstated by up to ~1% (e.g. a $480 straddle showed max loss $2,344 vs
  $2,372 actually paid; butterfly max gain understated). Now evaluated exactly at 0, every strike and a far point,
  breakevens solved per segment. Independent audit of 22 structures x 45 price/vol/horizon cases: 0 mismatches
  (was 36). Test: test_economics_exact_at_strikes.

## 2026-11-14 early (daily polish walk)
- Close Call: YES / NO practice prices now come from the listed mid of the trade's own k1/k2 call spread
  (`yesno.spread_vol`, a flat vol fitted to that mid), so cost agrees with last night's spread-based odds; line IV is
  the fallback (also when the fit is >20% off the line IV: noisy quotes). Quote adds `price_vol`, `price_source`; make_call opens trades with `price_vol`. Features unchanged.
- Close Call odds guard (on top of the build chat's `digital_from_spread`, not replacing it): a spread digital >10
  pts from the one-vol N(d2) is treated as stale quotes (live SPY after hours: 61% above $755 with spot $752) and
  the labelled one-vol fallback is shown.
- Brain page "N today" is the New York day now (was UTC). "Both sides of most stories" wording.
- Files: backend/v4/yesno.py, backend/v4/brain.py, backend/v4/tests/test_v4.py, frontend YesNoPage.jsx, BrainPage.jsx,
  docs/polish_log.md, docs/hq/status/polish.json.

## 2026-11-13 night (build chat, CTO): options cards priced at implied volatility
- Cards were priced with 60-day historical vol; desks price at implied (usually higher, so cards made long options
  look cheap). engine.card_vol: the 3 shown picks of a live belief use market.option_iv near the card's expiry and
  the money (cached 30 min), falling back to vol60; backfill and unshown picks stay on vol60. trade.vol_source =
  "implied" | "historical"; the card says which, with the vol %. Don't switch grading to a different vol: a pick is
  graded with the vol stored on its trade.

## 2026-11-14 (Builder routine): option cards explain American exercise, assignment and pin risk
- Expert-review checklist item ("American exercise, dividends, early assignment, pin risk ... never claim European
  payoffs"). `library.exercise_notes(legs, ticker)` returns plain-words notes; `strategy.build_trade` adds them as
  `trade.exercise` (also on alt trades). Per short leg: early assignment (calls: before ex-dividend; puts: deep ITM),
  shares delivered/bought, and what covers it (shares, cash, the other leg, or "caps the loss but you'd be short/long
  shares"); pin risk at short strikes; auto-exercise of longs >= $0.01 ITM; prices assume no dividends.
- StrategyCard: collapsible "Early exercise, assignment and pin risk" (or "Early exercise and dividends" for
  long-only) under the scenarios on option cards. Cards cached before today just don't show it. Pricing/grading unchanged.
- Files: backend/v4/library.py, strategy.py, tests/test_v4.py (test_exercise_notes_american_style),
  frontend StrategyCard.jsx, docs/expert_review.md, docs/hq/status/builder.json.

## 2026-11-14 morning (daily polish walk)
- Moving now / story cards: the stock move label is "today" only for today's NY session; on weekends / before the
  open it reads "on Fri". movers._snapshots adds `change_day` (dailyBar date); frontend `sessionLabel` in MoversFeed.jsx.
- Noted, not changed: weekend Close Call AAPL $360 odds 42.7% vs YES cost 33% (trade-spread fit rejected as noisy);
  re-check on a weekday.
- Files: backend/v4/movers.py, backend/v4/tests/test_v4.py, frontend MoversFeed.jsx, StoryViewer.jsx,
  docs/polish_log.md, docs/hq/status/polish.json.

## 2026-11-14 (weekly brain upgrade routine)
- Ranker v2's "+ app (25%)" mixes are now tested mixed into the point-in-time app score (`pit_app`, new per-idea
  field in `research.load`), not the stored practice-call score that carries look-ahead. Stricter only: `_passes`,
  the bar (`old`), `live_check`, embargo and the engine are unchanged. Expect tonight's mix numbers to drop and the
  mixes to stop passing; that's intended (see docs/brain_upgrades.md). Don't switch mixes back to `c["app"]`.
- Files: backend/v4/research.py, backend/v4/tests/test_v4.py, docs/brain_upgrades.md, docs/hq/status/brain.json.

## 2026-11-14 morning (CTO scout routine)
- Idea 10 (return seasonality) preliminary result logged: raw +0.89% / t 2.73, risk-matched +0.54% / t 1.73; 5,279
  graded picks still lack `seas`, so re-check once enrich finishes.
- Idea 11 added: relative downside beta (Ang, Chen & Xing 2006). New feature `dbeta` (market.dbeta /
  dbeta_features, market.features, nn.make_features num — not MODEL_NUMERIC), research.FEATS + DIRECTIONAL, enrich
  backfill as of each pick's date, fixed rule "downside beta premium (z_dbeta)". Gate / fit_production untouched.
- Proposal (not built): "I'm wrong if..." one-line pre-mortem per call, in docs/feature_ideas.md.
- Files: backend/v4/market.py, nn.py, research.py, tests/test_v4.py (test_downside_beta_rule_and_enrich_backfill),
  docs/research_ideas.md, docs/feature_ideas.md, docs/hq/status/scout.json.

## 2026-11-14 morning, extra run (CTO scout routine; Murad asked for an extra run)
- Idea 12 added: short-term reversal, fixed rule "short-term reversal (-z_mom20)" on the stored mom20 (every graded
  pick has it; no new feature, no backfill). Gate / fit_production untouched.
- Proposal (not built): per-feature coverage in research runs + "provisional" flag, in docs/feature_ideas.md.
- Files: backend/v4/research.py, tests/test_v4.py (test_short_term_reversal_rule), docs/research_ideas.md,
  docs/feature_ideas.md, docs/hq/status/scout.json.

## 2026-11-14 (Builder routine): option cards show position Greeks
- Expert-review checklist item ("Greeks ... on option ideas must match the numbers on the card").
  `strategy.position_greeks(legs, spot, vol, as_of)`: delta (share-equivalents, stock legs included), gamma (per $1),
  theta ($/calendar day), vega ($ per 1 vol pt) for one unit, Black-Scholes at the same vol/time/RISK_FREE the card's
  premiums use. `build_trade` adds it as `trade.greeks` (None for shares). Pricing/grading unchanged.
- StrategyCard: collapsible "Greeks today · delta · theta" panel (2x2, plain words for each) between the scenarios and
  the exercise panel, scaled to the chosen contract count. Cards cached before today just don't show it.
- Test: test_position_greeks_match_card_pricing (finite differences of bs_price; straddle/condor/covered-call signs).
- Files: backend/v4/strategy.py, backend/v4/tests/test_v4.py, frontend/src/components/chat/StrategyCard.jsx,
  docs/expert_review.md, docs/hq/status/builder.json.

## 2026-11-14 late morning (daily polish walk)
- Practice options (and Close Call trades) open immediately even when the market is closed; that's unchanged, but
  `practice_options.open_trade` now returns `market_closed` and says so in its message, and the Portfolio closed-market
  banner now says only share trades wait for the open. If someone later makes options queue too, update both texts.
- Greeks panel (Builder's 57e5cc2): numbers verified; only wording changed for near-zero delta (no "−0 sh").
- Files: backend/v4/practice_options.py, backend/v4/tests/test_paper.py, frontend PracticePage.jsx, StrategyCard.jsx,
  docs/polish_log.md, docs/hq/status/polish.json.

## 2026-11-14 afternoon (Builder routine): "I'm wrong if..." pre-mortem on calls
- Built the 2026-11-14 proposal from docs/feature_ideas.md (size S-M). After the picks in chat, an optional
  "+ I'm wrong if..." row: one line (140 chars) and/or a price line on one shown pick (bullish: closes below, must be
  under the entry; bearish: closes above, must be over it). Also addable/editable later on My beliefs.
- `beliefs` gets `wrong_if`, `wrong_if_px`, `wrong_if_ticker` (additive migrations). `engine.set_wrong_if` (owner
  only, user calls only), `engine.tripwire` (first daily close strictly after the call date at/past the line; the live
  price only says where it is now), `my_beliefs` returns `wrong_if` per call. Route `POST /v4/wrong_if`.
- Information only: nothing trades, no alerts yet, not used by research or ranking. Seeded calls never get one.
- Files: backend/v4/db.py, engine.py, router.py, tests/test_v4.py (test_wrong_if_pre_mortem_..., fuzz list),
  frontend chat/WrongIf.jsx (new), ChatInterface.jsx, MyCallsPage.jsx, lib/api.js, docs/feature_ideas.md,
  docs/hq/status/builder.json.
- Deploy note: Render skips a push when the newest commit message contains the text "[skip render]" anywhere (even
  quoted, e.g. "previous push ended on a [skip render] commit"). Put a docs-only "[skip render]" commit in its own
  push, never on top of code. This run's code went live via a manual deploy of cf8f44b (backend + web); the two crons
  pick up the code on the next normal push (they don't use the new code).

## 2026-11-14 afternoon (daily polish walk)
- "I'm wrong if..." (Builder's ccb4e74): wording only. The pre-mortem prompt now uses the call's own horizon instead of
  a fixed "90 days" (WrongIf gets a `horizonDays` prop), and My beliefs says the line is checked "against each daily
  close after the day of your call" (matches engine.tripwire, which skips the call date's own close). No backend change.
- Files: frontend chat/WrongIf.jsx, ChatInterface.jsx, MyCallsPage.jsx, docs/polish_log.md, docs/hq/status/polish.json.

## 2026-11-14 midday (health routine)
- All healthy. Render emailed that the workspace has used >70% of its 500 free build pipeline minutes this month.
  Every normal push to v4-polish builds backend + web (+ crons), so please batch code changes into fewer pushes and
  keep docs-only pushes on "[skip render]" (alone in their push, per the deploy note above). No code changed.
- Files: docs/agent_handoff.md, docs/hq/status/health.json.

## 2026-11-14 evening (Builder routine): "How sure are you?" calibration
- Built the 2026-11-11 proposal from docs/feature_ideas.md (size M). Under the picks in chat (above "I'm wrong if...")
  and on each call on My beliefs: one tap 55 / 65 / 75 / 90% that the idea beats the S&P 500 (bearish: does worse;
  volatile: moves more) at the check matching its horizon (`calibration.checkpoint_for`: first of 7/30/90/180/365 at or
  after horizon_days). Settable/changeable only until the day after the call (`calibration.can_set`), then locked.
- `beliefs.user_prob` (additive migration). `engine.set_user_prob` (owner only, user calls with a direction),
  route `POST /v4/user_prob`. `my_beliefs` adds `sure` per call and top-level `calibration` (`calibration.for_user`:
  uses grader's existing `belief_right` at that checkpoint; Brier, avg said vs hit rate, per-choice table).
  Shown with 10+ graded calls only (countdown before); buckets need 3+; verdict "about right" within 10 pts, else
  "leaning over/underconfident" unless the gap is beyond 2 binomial SEs. Claude's `conviction` untouched.
- Information only: not used by ranking or research; nothing trades. Glossary term "brier" added.
- Files: backend/v4/calibration.py (new), db.py, engine.py, router.py, tests/test_v4.py
  (test_how_sure_calibration_scores_stated_probabilities, fuzz list), frontend chat/HowSure.jsx (new),
  ChatInterface.jsx, MyCallsPage.jsx, ui/Term.jsx, lib/api.js, docs/feature_ideas.md, docs/hq/status/builder.json.

## 2026-11-14 late afternoon (daily polish walk)
- "I'm wrong if..." starter chip now follows the call's direction (bearish calls are wrong if they BEAT the S&P, volatile
  if they move less); WrongIf takes a `direction` prop (ChatInterface + MyCallsPage pass it). Window = min(30, horizon).
- "How sure" calibration countdown wording on My beliefs (no more "0 of 10 calls ... graded" after one tap); "Leaning"
  footnote only once scored. No backend change.
- Files: frontend chat/WrongIf.jsx, ChatInterface.jsx, MyCallsPage.jsx, docs/polish_log.md, docs/hq/status/polish.json.

## 2026-11-14 night (Builder routine): honest t-stats (overlapping 90-day windows counted once)
- Built the 2026-11-13 proposal from docs/feature_ideas.md (size S). `research._se_overlap` + `_metrics` add
  `lift_t_nw`, `lift_adj_t_nw`, `dates`, `n_eff` to every research result (`_pick` now returns the belief date as a
  5th tuple element; old 4-tuples still work). `research.luck` adds `clear_nw`, `clear_adj_nw`, `app_clears_nw`,
  `app_clears_adj_nw`, `app_t`, `app_t_nw`, `app_dates`, `app_n_eff`; `/v4/brain` passes them through `skill.luck`.
  Brain page luck card: "Counting overlap honestly" line (days, ~independent calls, t both ways, how many clear).
- Reporting only: `_passes`, `fit_production`, MIN_T and the ranker don't read any of it. Numbers appear after the next
  research run (web start runs one ~2.5 min after deploy). Research routine: quote t_nw beside t (docs/research_ideas.md).
- Files: backend/v4/research.py, tests/test_v4.py (test_overlap_honest_t_counts_shared_market_paths_once),
  frontend BrainPage.jsx, docs/feature_ideas.md, docs/research_ideas.md, docs/brain_upgrades.md, docs/hq/status/builder.json.

## 2026-11-14 evening (daily polish walk)
- /brain wording only (BrainPage.jsx): the scorecard no longer calls the #1 gap "skill" while the overlap-honest luck
  check (skill.luck.app_clears_nw) says it doesn't clear; the plain "N of 41 cleared" sentence is labelled "Counting
  each call as independent"; feed line "Learned N beliefs from the news" (was "today's news", clashed with "78 today").
  No backend change, gates untouched.
- Files: frontend/src/components/BrainPage.jsx, docs/polish_log.md, docs/hq/status/polish.json.

## 2026-11-14 evening (CTO scout routine)
- Research idea 13: idiosyncratic volatility (Ang, Hodrick, Xing & Zhang 2006). New feature `ivol` (1-month residual
  vol vs SPY, annualized; neutral 0.30 when short of data, also in `research.NEUTRAL`): `market.ivol` /
  `ivol_features`, `market.features`, `nn.make_features` (not MODEL_NUMERIC), `research.FEATS` + DIRECTIONAL,
  `research.enrich` backfills it as of each pick's own date. New fixed rule `low idiosyncratic vol (-z_ivol)` (luck bar
  now 42 tries). Ranker v2 gate untouched. Enrich will take a while to fill `ivol` on ~23k graded picks.
- Logged results: idea 12 (short-term reversal) final, +0.60% / t 1.96 (t_nw 1.32), doesn't clear; ideas 10, 11
  still filling in (3,779 picks missing `seas`, 6,779 missing `dbeta`).
- Proposal (docs/feature_ideas.md): "The outside view": show the base rate (how often calls of this direction and
  horizon beat the S&P, from our own grading) above the "How sure" buttons.
- Files: backend/v4/market.py, nn.py, research.py, tests/test_v4.py (test_idiosyncratic_vol_rule_and_enrich_backfill),
  docs/research_ideas.md, docs/feature_ideas.md, docs/hq/status/scout.json.

## 2026-11-14 night (Builder routine): "The outside view" base rate above "How sure"
- Built the 2026-11-14 evening proposal from docs/feature_ideas.md (size S-M). New `backend/v4/baserate.py`: one
  aggregate query, one result per graded CALL (MAX(belief_right) per belief and checkpoint, the same thing the "How
  sure" calibration card scores; not per pick), grouped by direction x checkpoint, stored in kv `baserate:v1`
  (~15 cells: n, right, beat, since/upto call dates). Refreshed by the grade phase of v4-grade-and-train and by the
  web start thread (`research.run_background`, only if older than a day). Never computed on a request.
  Public `GET /v4/base_rates` returns cells with n >= 100 only.
- Frontend `chat/HowSure.jsx`: "Base rate: of 2,651 graded bullish calls (made Nov 2023 to Jul 2026), 42% beat the
  S&P 500 at the 90-day check" above the buttons (chat and My beliefs) and under the locked "You said" line; if the
  user's pick is 10+ points off, it says so plainly. Glossary term "base rate". No default, no advice.
- Prod numbers today (call level): bullish 90d 41.8% (n 2,651), bearish 90d 59.2% (n 1,664); volatile cells are
  under 100 calls (except 7d n 47, also hidden) so volatile calls show no line.
- Information only: not used by ranking, research, gates or anything that trades.
- Files: backend/v4/baserate.py (new), grader.py, research.py, router.py, tests/test_v4.py
  (test_base_rate_outside_view_counts_each_call_once), frontend chat/HowSure.jsx, ui/Term.jsx, lib/api.js,
  docs/feature_ideas.md, docs/hq/status/builder.json.

## 2026-11-14 night (weekly brain upgrade, CTO routine)
- Ranker v2 training label now matches how the #1 is chosen: `research.load` computes `rel` / `rela` against the mean
  of the idea's own group in the belief (lead group = belief's own direction, or the off-direction group; one group /
  no stated direction = whole belief as before) and sets `train=False` on an idea alone in its group. `_xy` drops those
  rows; `_fit_ridge`, `_fit_gbm`, `_fit_mlp` and `fit_production` (ridge weights + refits) all go through `_xy`.
- Test scoring (`_pick`, `_top`), `_passes`, MIN_LIFT/MIN_T/MIN_T_ADJ, embargo, bar, mixes, `live_check`: unchanged.
- Evidence (prod SQL, 90-day): 2,341 off-direction ideas in 1,707 mixed beliefs (group offset sd 18%), 1,269 of them
  alone in their group. Win/revert criterion in docs/brain_upgrades.md. Research routine: compare learned-model lift
  in the next `research:ranker` run with tonight's 20:15 UTC run (ridge +0.93%, gbm +1.15%, net +1.26%).
- Files: backend/v4/research.py, backend/v4/tests/test_v4.py, docs/brain_upgrades.md, docs/hq/status/brain.json.

## 2026-11-14 night (daily polish walk)
- /brain wording only (BrainPage.jsx): ranker card no longer says "smarter" while its numbers trail the old way's stored
  (look-ahead) numbers; it shows `old_pit` (old way without look-ahead) beside them. Luck card names the old app score
  "the old way" while the ranker is active and adds the ranker's `oos.lift_t_nw`. Gate/ranking untouched.
- Files: frontend/src/components/BrainPage.jsx, docs/polish_log.md, docs/hq/status/polish.json.

## 2026-11-14 late night (Builder routine): feature coverage, "provisional" rules
- Built the 2026-11-14 extra-run proposal from docs/feature_ideas.md (size S). `research.load` keeps two small
  bitmasks per candidate (`miss`: key never stored, `zero`: stored as exactly 0) over `COV_KEYS` (FEATS + REG_KEYS).
  `research.run` adds `coverage` ({n, share, zero_share} on the test-period calls), `provisional` ({rule: {feature:
  share}} for fixed rules reading a feature under `COVERAGE_OK` 0.99) and `low_coverage`. A rule's inputs are traced
  from its own lambda (`rule_inputs`), so nothing to keep in sync when the scout adds rules.
- `/v4/brain` passes `provisional` / `low_coverage` in `skill.luck`; Brain page luck card adds "Still filling in" (which
  ways read half-filled data, % filled, and how many of the cleared ones are among them). Hidden when nothing is short.
- Reporting only: `_passes`, `fit_production`, MIN_T, RISK_COVERAGE and the ranker don't read it. Numbers appear after
  the next research run. Research routine: read coverage from kv `research:ranker`, not a LIKE scan (docs/research_ideas.md).
- Files: backend/v4/research.py, brain.py, tests/test_v4.py (test_feature_coverage_marks_rules_on_half_filled_data_provisional),
  frontend BrainPage.jsx, docs/feature_ideas.md, docs/research_ideas.md, docs/hq/status/builder.json.

## 2026-11-15 overnight (daily polish walk)
- News move percents never show "-0.0%": new `signedPct` / `pctTone` / `TONE` in frontend/src/lib/figures.js, used by
  MoversFeed, StoryViewer, TrendingPage, ToolSelectorPage and ui/Page `pct` (same output otherwise; null still '—' in Page).
- Story mode: `movers._hook` rewrites a bare date hook ("November 30, 2026") to "On Nov 30", also on cached stories at
  read time; STORY_PROMPT says no bare dates; `_fallback_story` no longer takes digits from model names ("E195-E2").
- Files: frontend/src/lib/figures.js, figures.test.mjs, components/MoversFeed.jsx, StoryViewer.jsx, TrendingPage.jsx,
  ToolSelectorPage.jsx, ui/Page.jsx, backend/v4/movers.py, backend/v4/tests/test_v4.py, docs/polish_log.md,
  docs/hq/status/polish.json.

## 2026-11-15 night (Builder routine): "Did that happen?" on the user's "I'm wrong if..." line
- Finishes the pre-mortem loop (docs/feature_ideas.md 2026-11-14, the part listed as not built). On My beliefs, a written
  "I'm wrong if..." line gets "Did that happen?" Yes / Partly / Not yet from 7 days after the call (`WRONG_IF_ASK_DAYS`,
  the first checkpoint); before that it says from which date. The answer can be changed; it's cleared when the user
  writes a different line (same line kept). Once answered, it's set beside the call result: "Yet the call is ahead of
  the S&P so far. Was your test wrong, or is the result luck?" / "Yet the call trails the S&P: something you didn't
  list is moving it." Price-line-only tests keep the automatic crossed / not-crossed check (no question).
- New columns `beliefs.wrong_if_answer`, `wrong_if_answered_at` (ADD COLUMN migrations), `engine.answer_wrong_if`,
  `POST /v4/wrong_if/answer` (owner only). Information only: not read by ranking, research, gates or anything that trades.
- Files: backend/v4/db.py, engine.py, router.py, tests/test_v4.py (test_wrong_if_did_that_happen_answer; the pre-mortem
  test now checks only the text/price/ticker keys), frontend components/MyCallsPage.jsx, lib/api.js,
  docs/feature_ideas.md, docs/hq/status/builder.json.

## 2026-11-15 early (daily polish walk)
- /brain wording only (BrainPage.jsx): with the ranker off (as after the 02:19 UTC retrain) the page no longer presents
  the stored #1 (look-ahead on practice calls, d856c72) as skill without saying so. Scorecard adds "A catch we found"
  from `skill.ranker.old_pit`; luck card and confidence card say "as stored". Shown whenever stored lift > old_pit lift,
  ranker active or not. Gates/ranking/numbers untouched. If research stops writing `old_pit`, the note just hides.
- WhatsNew.jsx: Nov 15, lines for How sure / base rate and I'm wrong if... / Did that happen?
- Files: frontend/src/components/BrainPage.jsx, WhatsNew.jsx, docs/polish_log.md, docs/hq/status/polish.json.

## 2026-11-15 day (Builder routine): "You vs the outside view" on the calibration card
- My beliefs > How well-calibrated: once 10+ graded "How sure" calls have a base rate (baserate.py cell for the call's
  direction x checkpoint, n >= 100), the card shows the Brier the user would have scored by saying the base rate every
  time beside their own Brier on those same calls, with a paired 2-standard-error verdict (better / worse / about the
  same as the outside view). Says the base rates are today's record (they include results after the call).
- `calibration.outside_view`, `MIN_OUTSIDE`; `score()` takes optional 3rd element (base rate) per call, old 2-tuples
  unchanged; `for_user` reads `baserate.public()` (kv, no new scan; lazy import to avoid a cycle).
- Replaces the "brain's own High/Medium/Low" follow-up: `conviction` is "medium" on ~97% of calls, nothing to score.
- Information only: not read by ranking, research, gates or anything that trades.
- Files: backend/v4/calibration.py, backend/v4/tests/test_v4.py (test_calibration_compares_with_the_outside_view),
  frontend/src/components/MyCallsPage.jsx, docs/feature_ideas.md, docs/hq/status/builder.json.

## 2026-11-15 morning (daily polish walk)
- Story mode: `movers._sentences` ends story happened/why/twist on a whole sentence (also on cached stories at read
  time); `_hook` rejects a hook ending in "…". STORY_PROMPT asks for a neutral hook_line; feed PROMPT asks that each
  company's reason agree with its up/down direction (prompt text only, schema unchanged).
- /brain live activity: grouped rounds read "· N rounds over Xh".
- Files: backend/v4/movers.py, backend/v4/tests/test_v4.py, frontend/src/components/BrainPage.jsx, docs/polish_log.md,
  docs/hq/status/polish.json.

## 2026-11-15 morning (Builder routine): Close Call record says "too early" instead of crowning a winner on one day
- The brain's Close Call record card said its odds were "closer to what happened than the market's" whenever its Brier
  was lower, on any sample. The first grades (Nov 19) are 11 questions all closing Nov 18, one shared market move, so
  it would have claimed a win on a coin flip. Now `yesno.record_verdict` clusters the Brier gap by expiration day (each
  closing day counts once) and says too early (< `MIN_VERDICT_DAYS` 5 days) / better / worse (past 2 clustered
  standard errors) / about even. The card also shows how often the market's odds alone picked the right side, next to
  the brain's lean, and how many closing days the questions cover.
- `scorecard()` adds `market_side_right`, `days`, `brier_gain`, `brier_se`, `verdict`, `min_days`; `brain_better` now
  means verdict == "better". Reporting only: `learn()`, its MIN_T gate and the lean are untouched.
- For the brain/research sessions (not changed here): `learn()`'s walk-forward t-stat treats questions that share an
  expiration as independent, so it overstates t the same way. Clustering it by expiration would tighten that gate; a
  deliberate change to write up in docs/brain_upgrades.md if someone takes it.
- Files: backend/v4/yesno.py, backend/v4/tests/test_v4.py (test_yesno_record_verdict_counts_each_expiration_day_once),
  frontend/src/components/YesNoPage.jsx, docs/hq/status/builder.json.

## 2026-11-15 mid-morning (daily polish walk): news feed no longer shows the wrong company on quiet days
- `movers.build`: news-source tags (direction None, used only when Claude kept nothing) must be named in the
  headline/summary (`_names_company`); weekend tags like Dr. Martens -> DOCS (Doximity) were shown as "companies it
  touches".
- `movers.feed`: if a rebuild has no Claude hunches but the stored feed does (built < 3 days ago,
  `MP_MOVERS_KEEP_CURATED_SECONDS`), the curated feed stays; `checked_at` (new optional key) drives the TTL, `built_at`
  still drives "Updated Xm ago". Seeder's news_beliefs already skips used hunches, so no double learning.
- BrainPage.jsx: catch note says "on those same calls with the peek".
- Files: backend/v4/movers.py, backend/v4/tests/test_v4.py, frontend/src/components/BrainPage.jsx, docs/polish_log.md,
  docs/hq/status/polish.json.

## 2026-11-15 afternoon (Builder routine): Close Call "Your answers" shows your record against the market's odds
- No HQ messages from Murad; every feature_ideas.md proposal is built, so this is a finishing touch on Close Call.
- Users never saw their own Close Call record, only a list of right/wrong pills; being right on a 90% favourite says
  little. Now, once 5+ answers are graded, "Your answers" opens with "You were right X of Y" beside "Market's odds
  expected Z" (sum of the odds the market gave each chosen side when they answered) and a verdict clustered by
  closing day like the brain's record: too early (< 5 days) / ahead / behind (past 2 clustered SEs) / within luck
  (with the ± band). Each row also says "Market gave YES 55% · closed $201.30".
- `yesno.my_record(views)`, `my_record_for(user_id)`, `MIN_MY_RECORD = 5`; `GET /v4/yesno/my_record?user_id=`
  (same pattern as /yesno/mine). Same question answered twice counts once. Information only: read by nothing else.
- Files: backend/v4/yesno.py, router.py, tests/test_v4.py (test_yesno_my_record_sets_right_against_the_market_odds),
  frontend/src/components/YesNoPage.jsx, lib/api.js, docs/hq/status/builder.json.

## 2026-11-15 afternoon (daily polish walk): honest MuLine vs ALMA wording, two grammar fixes
- /brain MuLine box: verdict sentence now built from the numbers (`trendlab.results`); a lag gap under 0.5 day says
  "about as fast as ALMA" instead of "sooner". `verdict_vs_alma` from trendlab.py is unchanged (still picks the "Still
  tuning" suffix). Luck card "1 of 42 ways does".
- yesno `_reasons`: "(for 1 trading day)" singular.
- Files: frontend/src/components/BrainPage.jsx, backend/v4/yesno.py, backend/v4/tests/test_v4.py, docs/polish_log.md,
  docs/hq/status/polish.json.

## 2026-11-15 evening (Builder routine): /brain says how many grades are real time
- No HQ messages from Murad; every feature_ideas.md proposal is built, so this is a finishing touch on the Brain page.
- "Graded by the market 113,960" and the "Growing every day" chart read as live market grading. Live DB: 108,486 of
  those grades are practice calls (seed_backfill, made on past dates, graded at once at 7/30/90/180/365 days); only
  5,474 come from calls made in real time. The shared-scale chart also drew "beliefs learned" as a flat line.
- `brain._growth` adds a running `live` total per day; `counts.graded_live` (both use the forward test's definition,
  source <> 'seed_backfill'). Tile sub-line: "5,474 in real time, the rest practice". Chart is now two small charts
  with their own scales and latest values (beliefs learned, graded in real time) plus one line saying what the other
  grades are. Old snapshots without `live` still render (falls back to picks graded).
- Information only: no ranking, research, gate or grading logic touched.
- Files: backend/v4/brain.py, backend/v4/tests/test_v4.py (test_brain_counts_say_how_many_grades_are_real_time),
  frontend/src/components/BrainPage.jsx, docs/hq/status/builder.json.

## 2026-11-15 late morning (daily polish walk): volatile picks no longer drawn as ▲; honest growth labels
- /brain "Just learned" drew volatile picks (big move either way) as ▲; now ↕ with a short legend.
- /brain growth sparks: "+6,567 in 30 days" equalled the total (data starts Oct 28); now "all since <first day>" when
  the count started inside the window.
- Frontend only. Files: frontend/src/components/BrainPage.jsx, docs/polish_log.md, docs/hq/status/polish.json.

## 2026-11-15 late evening (Builder routine): strategist scoreboard shows the app's own #1 and a random idea
- No HQ messages from Murad; every feature_ideas.md proposal is built, so this is a finishing touch on /brain.
- "Survival of the smartest" said the leader beat the S&P by +2.6 pts with no yardstick. Live DB on its 300-call
  window: the app's own #1 did +2.6 pts (beat 51%), a random idea from the same lead group +0.3 pts, and all 300 are
  practice calls (seed_backfill). So the leader only ties the app's pick, and it was selected on those calls.
- `lineages.window_baselines(beliefs)` -> {app, avg_idea, practice, n}; stored by `evolve()` in kv_cache
  `lineage_window` (also on the too-early path), read by `_snapshot()` as `window` (None until the next evolve, Mon
  after the close; the card hides until then). `_graded_beliefs` now also reads b.source (`practice` flag).
- BrainLineages.jsx: leader card gets "App's own #1, same calls / A random idea, same calls" plus a plain verdict
  (ahead / about the same / behind) and why the live record is the fair test; the list gets an unnumbered "The app's
  own #1" reference row in fitness order; live records add "app's #1: +x pts" on the same calls.
- Information only: fitness, selection, culling, champion rule and LIVE_MIN/LIVE_MARGIN unchanged. Docstring fix:
  checkpoint is ninety days, not thirty.
- Files: backend/v4/lineages.py, backend/v4/tests/test_v4.py
  (test_lineages_scoreboard_shows_the_apps_own_pick_and_the_average_idea), frontend/src/components/BrainLineages.jsx,
  docs/hq/status/builder.json.

## 2026-11-15 evening (daily polish walk): options footnote wording; What's new mentions the Close Call record
- Options card footnote no longer reads "(no live option quotes) (24%)": now "(24% a year), since there were no live
  option quotes". What's new adds the Close Call "Your answers" record line.
- Frontend only. Files: frontend/src/components/chat/StrategyCard.jsx, frontend/src/components/WhatsNew.jsx,
  docs/polish_log.md, docs/hq/status/polish.json.

## 2026-11-15 night (CTO scout routine): idea 14 long-term reversal; ideas 10, 11, 13 final; spread-of-outcomes proposal
- No HQ messages from Murad.
- Research: new feature `ltr` (return from ~3 years to ~1 year before the pick's date, latest year skipped; De Bondt &
  Thaler 1985) and fixed rule `long-term reversal (-z_ltr)` (directional). `market.ltr` / `ltr_features`, in
  `market.features`, `nn.make_features` num (NOT MODEL_NUMERIC), `research.FEATS` + `DIRECTIONAL`; `research.enrich`
  backfills it as of each pick's own date (its SQL filter and `_need` now also check `"ltr"`). Luck bar goes to 43
  tries. Ranker v2 gate / activation untouched.
- docs/research_ideas.md: final results for 10 (seasonality, weak), 11 (downside beta, small steady positive, under the
  bar) and 13 (low IVOL: clearly *worse* raw, t -4.00 / t_nw -1.58) from the 2026-11-15 17:16 UTC run.
- docs/feature_ideas.md: proposal "How wide it can go" (p10/p50/p90 of 90-day excess return per direction in
  `baserate:v1`, one line in HowSure). Not built.
- Files: backend/v4/market.py, nn.py, research.py, tests/test_v4.py (test_long_term_reversal_rule_and_enrich_backfill),
  docs/research_ideas.md, docs/feature_ideas.md, docs/hq/status/scout.json.

## 2026-11-15 night (Builder routine): "How wide it can go" under the base rate
- No HQ messages from Murad. Built the scout's 2026-11-15 proposal (feature_ideas.md), the only one still "proposed".
- `baserate.compute()` adds p10 / p50 / p90 to each `baserate:v1` cell: how far each *call* finished from the S&P in
  the direction called (theme = `outcomes.bench_ret` of the call's own-direction picks vs `spy_ret`; same rule as
  grader belief_right, whose sign it is). Call-level, not pick-level as the proposal sketched, so the spread and the
  "42% beat" line describe the same calls (live: 0 sign mismatches). Python percentiles = percentile_cont; a cell
  gets no spread unless every counted call has a number. Same MIN_N, same daily refresh, never on a request.
- HowSure.jsx `SpreadLine` (inside BaseRateLine, so chat and My calls both get it): small bar with the S&P mark in
  the middle, plus "the worst 1 in 10 ended 12 pts or more the wrong way; the best 1 in 10 ended 12 pts or more the
  right way. The middle call ended 2 pts the wrong way." Wording holds when the whole range is on one side.
- Shows after the next grading run (or the web service's stale refresh) rewrites `baserate:v1`; old cells without
  p10/p50/p90 just don't show the bar. Information only: no ranking, research, gate or grading change.
- Files: backend/v4/baserate.py, backend/v4/tests/test_v4.py (test_base_rate_spread_says_how_far_calls_landed),
  frontend/src/components/chat/HowSure.jsx, docs/feature_ideas.md, docs/hq/status/builder.json.

## 2026-11-15 late night (weekly brain upgrade): confidence badge without look-ahead, cuts from live calls
- No HQ messages from Murad. Last week's group-label change held up (ridge/gbm/net each +0.1–0.2 pt out of sample).
- Ranker off: the #1's confidence label now uses the thirds of "app, no look-ahead" (`research.run` records its
  spreads) and, with ≥150 real-time calls in the last 7 days, cuts at their terciles (`research._app_confidence`,
  `_live_spreads`, `CONF_LIVE_DAYS`, `CONF_LIVE_MIN`). Was 56% "high" live under the old practice cuts.
  `ranker:v2.confidence` gains `basis`, `cuts_from`, `cuts_n`, `cuts_test`. No ordering/gate change.
- Files: backend/v4/research.py, backend/v4/tests/test_v4.py, docs/brain_upgrades.md, docs/hq/status/brain.json.
- Still open for Murad: whether the gate's bar moves to the point-in-time app (see brain_upgrades.md).

## 2026-11-15 night (daily polish walk): confidence badge hidden until its test backs it; foreign news tags
- The #1's "High/Medium/Low confidence" badge is now shown only while `research.confidence_backed(conf)` (top third's
  lift > bottom third's). Live no-look-ahead thirds are high +0.2 / mid +0.9 / low +0.5 pts, so it's hidden today.
  The label is still stored in `features.rv2_conf` (forward test by_confidence unchanged). Brain routine: if you
  change how confidence is judged, keep this rule or replace it with something equally honest; don't just re-show it.
- /brain confidence card: no more "uses the score as stored, which peeked" on the no-look-ahead basis; honest verdict
  line when the badge is hidden.
- movers.build: a tagged ticker must name the company in the story even when Claude picked it (Centrica's "CNA" was
  CNA Financial). Prompt line added.
- Files: backend/v4/research.py, engine.py, movers.py, tests/test_v4.py, frontend/src/components/BrainPage.jsx,
  docs/polish_log.md, docs/hq/status/polish.json.

## 2026-11-15 late night (Builder routine): Brain family tree fits a phone
- No HQ messages from Murad; no "proposed" items left in feature_ideas.md.
- /brain "Survival of the smartest" family tree: at 390px it showed only Gen 1–5 of 11 and cut "Gen 6" in half; the
  newest generations, where the leaders live (Gen 9b, 11b), were off the right edge in a hidden side scroll. The tree
  now measures its card (ResizeObserver) and spaces the generations to fit (64px max, 24px min per column); labels go
  to every other generation (always the newest) when columns are under 34px. Only past ~14 generations on a phone does
  it scroll, and then it opens at the newest end. Checked at 375/390/768 against the live /v4/brain data: all 11
  generations and all 8 alive strategists visible, no page overflow.
- Frontend only. Files: frontend/src/components/BrainLineages.jsx, docs/hq/status/builder.json.

## 2026-11-16 early (daily polish walk): option card max gain read exactly
- No HQ messages from Murad. Frontend `lib/payoff.js` `summarize` / `capitalPerUnit` now evaluate the expiry payoff at
  $0, every strike and a far point (same method as backend `library.economics`) instead of a grid starting at 1% of the
  price. A long put's max gain was short by 1% of the price x 100 ($3,661 vs $3,699 on a $39 put at $2.01).
- Files: frontend/src/lib/payoff.js, frontend/src/lib/payoff.test.mjs, docs/polish_log.md, docs/hq/status/polish.json.

## 2026-11-16 (Builder routine): a news hunch and its opposite no longer bet the same stock the same way
- No HQ messages from Murad; no "proposed" items in feature_ideas.md.
- Found on /brain "Just learned": "I don't think big retailers' sales recovery will stall" -> TGT down, same as the
  hunch. Live count: in 385 of 939 hunch/opposite pairs since Oct 30, at least one stock was bet the same way on both
  sides (844 picks), so the brain was partly taught that both sides of a story mean the same thing.
- seeder.run: an opposite ("I don't think <hunch>", `seeder.OPPOSITE`) now runs after its hunch and passes the hunch's
  picks as `avoid` to `engine.process_belief`, which drops any candidate bet the same way (bullish/bearish only;
  volatile/neutral untouched) before scoring. Nothing left -> `same_side_as_original`, not stored
  (`results["same_side_skipped"]`). No extra Claude calls.
- interpreter SYSTEM_PROMPT: one line so "I don't think X" / "X won't happen" (from users too) is read as a bet on the
  opposite of X.
- Not changed: the 844 old same-side picks stay in the data (no deletes). Brain routine: if you want them out of
  training, that's your call; they're seed_news beliefs starting "I don't think " whose pick repeats the hunch's
  ticker+direction. No gate, ranking or grading change.
- Files: backend/v4/engine.py, seeder.py, interpreter.py, tests/test_v4.py
  (test_news_opposite_never_bets_a_stock_the_same_way_as_its_hunch), docs/hq/status/builder.json.

## 2026-11-16 morning (daily polish walk): honest retrain list; share counts match the amount
- No HQ messages from Murad. Frontend only.
- /brain versions list: retrains on unchanged data (same n_train/n_test as the one before) now say "same data as the
  one before", with one line explaining no new 90-day results arrive until real-time calls reach 90 days (date from
  `forward.since` + 91). Activity feed: "Retrained the brain". When n_train grows again the old text comes back by
  itself. No backend, gate or training change.
- `payoff.shareCount`: share counts show 2 decimals under 100 shares (card said "17 shares" next to "about 17.24").
- Files: frontend/src/components/BrainPage.jsx, frontend/src/lib/payoff.js, frontend/src/lib/payoff.test.mjs,
  docs/polish_log.md, docs/hq/status/polish.json.

## 2026-11-16 (Builder routine): My beliefs shows where your graded call landed among calls like it
- No HQ messages from Murad; no "proposed" items left. Built the unbuilt half of "How wide it can go" (feature_ideas).
- `engine.my_beliefs` items gain `graded`: the call's newest graded checkpoint `{checkpoint_days, vs_spy, right, on}`,
  from `engine._graded_checks` (one grouped query, same call-level number as `baserate._spreads`: theme vs the S&P in
  the direction called; its sign is belief_right, checked on the live DB). 31 user calls have a 7-day grade today;
  none has reached its own checkpoint yet.
- My beliefs card: "Graded at the 7-day check (Nov 5): your idea finished 9 pts the right way vs the S&P", the spread
  bar for that same direction x check with a "You" mark, where it sits (worst 1 in 10 / blue band / best 1 in 10) and
  the lesson that one call says little about skill; "An early read" when the check is before the call's own one.
  `HowSure.jsx` gains `SpreadBar` (shared with `SpreadLine`), `spotWord`, `YourSpot`.
- Information only: no gate, ranking, grading or research change. Checked at 375/390 with mocked data: no overflow.
- Files: backend/v4/engine.py, backend/v4/tests/test_v4.py, frontend/src/components/chat/HowSure.jsx,
  frontend/src/components/MyCallsPage.jsx, docs/feature_ideas.md, docs/hq/status/builder.json.

## 2026-11-16 midday (daily polish walk): "Protect what I own" says what an owner actually pays
- No HQ messages from Murad. No sizing, gate, ranking or grading change.
- Protective Put / Collar cards (goal "protect" = insurance for shares I have) said "Doesn't fit $5,000 ... No version
  of this idea fits" because the price includes buying 100 shares. Now: badge "With the 100 shares included, 1 contract
  costs more than your $X", backend note says the price includes the shares and an owner only adds the options, and the
  plain-English deal adds "Already own 100 NVDA shares? Then only the put is new money: about $210" (collar: net).
- Option legs show cents ($177.50 strike, $2.10).
- Files: backend/v4/strategy.py (fit_budget note), backend/v4/tests/test_v4.py, frontend/src/lib/payoff.js
  (`ownedNote`), frontend/src/lib/payoff.test.mjs, frontend/src/components/chat/StrategyCard.jsx, docs/polish_log.md,
  docs/hq/status/polish.json.

## 2026-11-16 (Builder routine): Close Call YES / NO cost now matches the market's odds (each strike at its own IV)
- No HQ messages from Murad; no "proposed" items in feature_ideas.md.
- Found on live /v4/yesno/quote: AAPL $360 Dec 18 showed market odds 50.2% (skew included) but YES cost $204 of $500
  (41%), price_source "line_iv". Cause: one flat vol can't reprice a skewed vertical spread (its flat-vol value at
  any vol tops out near $212, the skewed mid is ~$230), so `spread_vol` found no root / was rejected by the 20% guard
  and YES fell back to the line IV. A user (or a professor) sees 50% odds to win $296 for $204: looks like free money.
- `yesno.leg_vols` / `strike_vol`: each of k1, k2 at the IV that reprices its own listed call mid ("sticky strike"),
  same 20% guard per strike, not used when the odds are flagged stale. YES and NO legs carry `vol`; `price_source`
  "strikes", quote returns `leg_vols`. YES = the listed spread mid; NO at the same two vols, so YES + NO = the
  discounted payout. Fallbacks unchanged (spread_vol -> line IV -> estimate).
- practice_options: legs may carry their own `vol` (used by `unit_value` / `_priced`, so marks after opening use the
  same vols, no jump). Only kept when server code passes `keep_leg_vols=True` (Close Call); a request can't set it.
  Other practice trades unchanged.
- `digital_from_spread(calls, level, years)`: divides the spread price by exp(-r t) (a spread pays at expiration).
  ~0.2-0.4 pts on odds; grading/learning unchanged.
- YesNoPage note: "Practice trades cost the listed mid prices of the $360 and $365 options, each at its own implied
  volatility (24.1% and 23.5%, so skew is included)". No real-money change (`real_money_order` untouched).
- Files: backend/v4/yesno.py, backend/v4/practice_options.py, backend/v4/tests/test_v4.py
  (test_yesno_skewed_chain_prices_each_strike_at_its_own_vol), frontend/src/components/YesNoPage.jsx,
  docs/hq/status/builder.json.

## 2026-11-16 afternoon (daily polish walk): Baskets never serve a canned 60/40 with a promised return
- No HQ messages from Murad. No gate, ranking, grading or real-money change.
- `/basket/generate_basket` used to answer any failure with VTI 60 / BND 40 and "5-7% annually" whatever the goal. It now
  returns 500 with a plain "couldn't build a basket, nothing was made up, try again" (the page shows it). v4
  `basket.generate` raises ValueError when no valid holding survives (empty goal still gets the labelled stand-in).
- BrainPage wording: "Training runs" instead of "Brains trained" (matches the same-data retrain note).
- Render builds are failing (out of build minutes since 08:07 UTC): this commit, like 0dbdbfc, won't be live until
  Murad restores builds. Don't re-push to "kick" it.
- Files: backend/routes/basket_router.py, backend/v4/basket.py, backend/v4/tests/test_v4.py,
  frontend/src/components/BrainPage.jsx, docs/polish_log.md, docs/hq/status/polish.json.

## 2026-11-16 late morning (Builder routine): Close Call odds read at the line itself, not at a spread's middle
- No HQ messages from Murad; no "proposed" items in feature_ideas.md. Render builds still failing (out of build
  minutes, flagged to Murad by the 08:03 run): this commit queues behind 0dbdbfc / 4db4cda and won't be live until
  builds resume. Don't re-push to kick it.
- Found on live /v4/yesno/quote: NVDA "close above $150" (Nov 20) said "From the $149/$152.5 call spread". A call
  spread prices the chance of finishing above the middle of its strikes ($150.75 here), not above the line, so uneven
  strikes (or a typed line between strikes) gave the odds of a different question (~1-2 pts off on NVDA).
- `yesno.digital_from_spread` now reads the chance at the line: the two neighbouring strike pairs whose middles sit
  either side of it, in a straight line between them (even strikes around a listed line = the same central spread
  as before). One pair only -> that spread, as before. Returns (p, lo, hi, strikes used). `odds_label`: "the
  $149/$150/$152.5 call prices, read at the $150 line (skew included)" or "the $157.5/$162.5 call spread (skew
  included)". Stale check, YES/NO pricing, grading and learning unchanged.
- Tests: test_yesno_digital_from_call_spread updated, test_yesno_odds_at_the_line_with_uneven_strikes (smooth
  lognormal chain: new reading within 0.2 pts of P(close > $150), the old one wasn't). 178 passed.
- Files: backend/v4/yesno.py, backend/v4/tests/test_v4.py, docs/hq/status/builder.json.

## 2026-11-16 midday (daily polish walk): two-breakeven cards show both numbers; stay-out cards drop the budget line
- No HQ messages from Murad. No gate, ranking, grading or real-money change. Frontend + dev script only.
- StrategyCard `Stat` takes an array (one line each); Breakeven passes both, so "$164.04 / $205.96" no longer truncates
  to "$164.04..." at 375px. Sell / Avoid cards hide "Fits your $X" and the generic "what you said matters most" reason.
- scripts/dev_offline_server.py fake interpreter now also returns volatile / neutral beliefs (local walking only).
- For the build chat (not touched): neutral (range-bound) beliefs get bullish picks, because candidate directions are
  only bullish/bearish/volatile (`interpreter._sanitize`), so Iron Condor / Iron Butterfly are never offered and a
  "sideways" call can get a Bull Call Spread. Needs a grading rule for neutral first. Details in docs/polish_log.md.
- Render builds still failing (out of build minutes): this queues behind ee64847. Don't re-push to kick it.
- Files: frontend/src/components/chat/StrategyCard.jsx, scripts/dev_offline_server.py, docs/polish_log.md,
  docs/hq/status/polish.json.

## 2026-11-16 afternoon (Builder routine): Brain page market regime says what it is, with the numbers
- No HQ messages from Murad; no "proposed" items in feature_ideas.md. Render builds still failing (out of build
  minutes): this commit queues behind 083cc8b and won't be live until builds resume. Don't re-push to kick it.
- Found on live /brain: "Market regime: Calm. Markets are quiet or moving sideways." while the S&P 500's 20-day
  volatility was 22.1% a year (above its usual level) and it was 3.2% off its high. "calm" is just the bucket for
  anything that isn't a steady climb or turbulent; a finance professor would read "quiet" as wrong.
- Backend: `market.regime_state` thresholds are now named constants (REG_CRISIS_VOL/DD, REG_TREND_R60/VOL, same
  values, same classification; regime features and research untouched). The state also returns `date` (last S&P
  close used) and `rule` (`market.REGIME_RULE`, written from those constants).
- BrainPage: "calm" shows as "In between: not a steady climb and not turbulent", "trending" as "Steady climb"; under the
  label the three S&P 500 numbers (3 months, off 1-year high, 20-day volatility) and the rule. Works with the old
  backend shape too (numbers/rule just hidden).
- Test: test_regime_label_says_why_with_the_numbers. 179 passed.
- Files: backend/v4/market.py, backend/v4/tests/test_v4.py, frontend/src/components/BrainPage.jsx,
  docs/hq/status/builder.json.

## 2026-11-16 late (daily polish walk): "I doubt it" beliefs read as English; news opposites say "will", not "may"
- No HQ messages from Murad. No gate, ranking, grading or real-money change.
- Frontend: lib/text.js `oppositeOf(hunch)` replaces MoversFeed's blind first-letter lower-casing ("I don't think aI
  firms...", "nvidia", "europe's"); may/might/could -> will; negative hunches -> "I doubt that ...". Test
  src/lib/text.test.mjs, added to `npm test`. auth.biometricName: "a passkey" off Windows.
- seeder: `_opposite()` (same rule), legacy-wording opposites not re-learned, pairing for `avoid` still works with the
  new wording (originals keyed by both forms). Test test_news_opposite_reads_as_english_and_still_pairs_with_its_hunch.
- For the Builder: same-side opposites with *different* stocks still slip past the avoid guard (Bitcoin selloff
  opposite -> QQQ bearish). Details in docs/polish_log.md. Not touched.
- Render builds still failing (out of build minutes): this queues too. Don't re-push to kick it.
- Files: frontend/src/lib/text.js, text.test.mjs, auth.js, components/MoversFeed.jsx, package.json,
  backend/v4/seeder.py, backend/v4/tests/test_v4.py, docs/polish_log.md, docs/hq/status/polish.json.

## 2026-11-16 evening (Builder routine): news opposites with no side of their own are no longer learned
- No HQ messages from Murad; no "proposed" items in feature_ideas.md. Picked up the polish walk's note for the
  Builder: the same-side guard only dropped a stock bet the same way on both sides, so "I don't think Bitcoin's
  selloff may signal a longer crypto downturn" was still learned as QQQ down.
- `engine.drop_same_side(cands, avoid)` (used by process_belief when `avoid` is passed, i.e. news opposites only):
  rule 1 as before (same stock, same way: dropped); rule 2: if what's left bets only the hunch's main direction
  (majority of its up/down picks; no rule on a tie), those picks go too. Any pick the other way keeps the whole set,
  so winners-vs-losers opposites ("AI firms won't pay publishers" -> publishers down, META up) stay. Volatile picks
  never dropped. Checked by hand on 60 live pairs: catches the crypto->QQQ, "young renters" and "oil will struggle"
  misreads, no false drops seen. User beliefs untouched (no avoid); gates, grading, ranking unchanged.
- Test: test_opposite_view_with_no_side_of_its_own_is_dropped. 181 passed; vite build passes.
- Render builds still failing (out of build minutes): this queues too. Don't re-push to kick it.
- Files: backend/v4/engine.py, backend/v4/tests/test_v4.py, docs/hq/status/builder.json.

## 2026-11-16 evening (daily polish walk): option rows show strikes; no made-up "what matters most"
- No HQ messages from Murad. No gate, ranking, grading or real-money change.
- Portfolio options rows list their legs (strikes) under the strategy name.
- strategy.select: when the user gave no goal (Shares, or "Any options strategy"), the reason no longer says "Best fit
  for what you said matters most". Same structures picked; only the text changed.
- Shares paper-trade confirmation links to Portfolio (was My beliefs).
- For the build chat (not touched, M): sold positions leave no record (no closed-trades list). Details in polish_log.
- Render builds still failing (out of build minutes): this queues too. Don't re-push to kick it.
- Files: backend/v4/strategy.py, backend/v4/tests/test_v4.py, frontend/src/components/PracticePage.jsx,
  frontend/src/components/chat/StrategyCard.jsx, docs/polish_log.md, docs/hq/status/polish.json.

## 2026-11-16 evening (CTO scout routine): idea 15 price delay; proposal "ticker identity check" (PARA is a reused ticker)
- No HQ messages from Murad. No gate, ranker v2 activation, grading or real-money change.
- Part A: idea 15, price delay (Hou & Moskowitz 2005): `market.delay` / `delay_features` (1 - R2 same-week SPY / R2
  with 4 lagged weeks, weekly returns over 52 weeks, as of each pick's date; neutral 0.20), in `market.features`,
  `nn.make_features` (not MODEL_NUMERIC), `research.FEATS` + DIRECTIONAL + NEUTRAL, `research.enrich` backfill, rule
  `price delay premium (z_delay)`. Test test_price_delay_rule_and_enrich_backfill. Idea 14 (long-term reversal)
  recorded as preliminary (ltr coverage 77%).
- Part B, for the Builder (proposed in docs/feature_ideas.md): PARA picks are **Parabolic Technologies**, not Paramount
  (ticker reused after the Aug 2025 Skydance merger). 30 picks, 25 backfill calls from Dec 2023 with entry prices up to
  $215,128 and 16 fake -60% to -86% grades. `engine.process_belief` never compares Claude's company name with Alpaca's.
  Not fixed here (proposal only); excluding rows from research is a deliberate step for brain_upgrades.md.
- Render builds still failing (out of build minutes): this queues too, so idea 15 is not live and research won't
  rerun with it until builds resume. Don't re-push to kick it.
- Files: backend/v4/market.py, nn.py, research.py, tests/test_v4.py, docs/research_ideas.md, docs/feature_ideas.md,
  docs/hq/status/scout.json.

## 2026-11-16 night (Builder routine): ticker identity check (a ticker must still be the company the idea names)
- No HQ messages from Murad. Built the CTO scout's "proposed" ticker identity check (first part).
- Problem: the engine trusted the ticker alone. Of 1,439 live (ticker, Claude's name, Alpaca's name) pairs from the
  interpretation cache, ~25 were different companies: PARA = Parabolic Technologies (not Paramount), PMI = Picard
  Medical (not Philip Morris), BYD = Boyd Gaming, CAL = Caleres (not Cal-Maine), CATL = a SPAC, INTM = a muni ETF, etc.
  Users saw and were graded on the wrong company.
- New `backend/v4/names.py` `same_company()`: word overlap after dropping legal/listing/fund-issuer words, word
  prefixes, initials (ADP, UEC, TSMC, GE, Wabtec), short rename list (SLB, MARA, MSTR, IREN, GOOGL, QQQ...). Empty name
  passes. On all 1,439 pairs: drops the misreads, no false drops found (misses: Yum China -> YUM, Barrick -> GOLD).
- `engine.process_belief`: mismatched candidates skipped (like an untradable ticker), listed in `name_mismatch` on the
  result and printed; backfill candidates whose call-date price is >200x off today's are skipped too
  (`_plausible_history`, PARA's $215k Dec 2023 rows); each pick's features keep `claude_name`. seeder counts
  `name_mismatch`. Gates, grading, ranking unchanged. Old PARA rows untouched: auditing/excluding them from research
  is a separate deliberate step (brain_upgrades.md).
- Test: test_ticker_must_still_be_the_company_the_idea_names.
- Render builds still failing (out of build minutes): this queues too. Don't re-push to kick it.
- Files: backend/v4/names.py, engine.py, seeder.py, tests/test_v4.py, docs/feature_ideas.md, docs/hq/status/builder.json.

## 2026-11-16 night (weekly brain upgrade): a ranker that passed alone goes live alone (weight 1.0, as tested)
- No HQ messages from Murad; no "proposed" brain items in feature_ideas.md.
- Ranker v2 switched on this morning (refit 07:00 UTC, `mlp_adj` alone, through the unchanged gate), but the engine
  blended it 50/50 with the app score, a setup never tested (27% of today's real-time #1s were not the model's #1).
- `research.WEIGHT` 0.5 -> 1.0; `engine.process_belief`: non-mix ranker uses `research.WEIGHT`, mix uses its stored
  tested weight. No gate, embargo, live_check, grading or real-money change. Don't put a hand-picked blend weight back
  without testing that exact blend in research.run.
- Tests: test_ranker_that_passed_alone_goes_live_alone, test_engine_orders_by_a_lone_ranker_exactly_as_tested. 186 passed.
- Render builds still failing (out of build minutes): this queues too. Don't re-push to kick it.
- Files: backend/v4/research.py, engine.py, tests/test_v4.py, docs/brain_upgrades.md, docs/hq/status/brain.json.

## 2026-11-16 night (daily polish walk): Brain page says the #1 model runs alone, shows its risk-matched luck score
- No HQ messages from Murad. No gate, ranking, grading or real-money change.
- brain._skill ranker now carries `mix`; BrainPage luck check says "today's #1 now comes from the retrained model"
  unless it's a mix (matches the brain upgrade's weight 1.0); overlap paragraph adds the risk-matched counted-overlap t
  (4.3, clears the 3.25 bar); "It grades itself" notes the nightly brain and the #1 pick model are separate.
- Render builds still failing (out of build minutes): this queues too. Don't re-push to kick it.
- Files: backend/v4/brain.py, backend/v4/tests/test_v4.py, frontend/src/components/BrainPage.jsx, docs/polish_log.md,
  docs/hq/status/polish.json.

## 2026-11-16 late night (Builder routine): Closed trades on Portfolio (a sale leaves a record)
- No HQ messages from Murad; no "proposed" items in feature_ideas.md. Built the polish walk's open item: a sold
  position disappeared with no record ("Nothing here yet", the gain only hidden inside Account value).
- New `closed_trades` table in the practice DB (`paper_trading._init_database`); `_close_at` writes one row per sale
  (now or queued for the open) with qty, cost basis, exit price, gain, belief, opened/closed times.
  `PaperTradingEngine.closed_trades()` reads them, plus older SELL transactions with "cost not recorded" (no made-up gain).
- `practice_options.closed()`: closed / expired options with set aside, cash back and gain (= cash back - set aside,
  the same numbers that moved the account). Expired trades now get closed_at = expiration day 16:00 (was "now").
- `/api/paper-trading/portfolio/{uid}` adds `closed_trades` (both kinds, newest first, max 50).
- PracticePage: "Closed trades" list (5, then "Show all"), "Locked in: +$X on N trades", Sold / Closed / Expired date
  chips, options legs; empty state says "No open positions" when there are past trades. Numbers checked locally at
  375/390: the gains add up to the account's total gain.
- Not changed (noticed): practice shorts' cash accounting (open adds no cash, cover adds the proceeds) is off, but no
  screen opens a practice short today. Money math, grading, gates untouched.
- Test: test_sold_positions_leave_a_closed_trade_record (test_paper.py).
- Render builds still failing (out of build minutes): this queues too. Don't re-push to kick it.
- Files: backend/paper_trading.py, backend/v4/practice_options.py, backend/routes/paper_trading_router.py,
  backend/v4/tests/test_paper.py, frontend/src/components/PracticePage.jsx, docs/hq/status/builder.json.

## 2026-11-17 early (daily polish walk): Closed trades show the right day; "buying shares" wording
- No HQ messages from Murad. No gate, ranking, grading or real-money change.
- practice_options times now stored in UTC with offset (were bare server time, so a 7:30 PM ET close showed the next
  day); expiry settles at 4pm New York with offset; older bare rows read correctly; "Expired" only for a settle at or
  after 4pm NY on expiration day. `_closed_trades` sends every closed_at with an offset. Keep offsets on new timestamps.
- StrategyCard bearish shares hint: "Buying shares only makes money if the price rises."
- Render builds still failing (out of build minutes): this queues too. Don't re-push to kick it.
- Files: backend/v4/practice_options.py, backend/routes/paper_trading_router.py, backend/v4/tests/test_paper.py,
  frontend/src/components/chat/StrategyCard.jsx, docs/polish_log.md, docs/hq/status/polish.json.

## 2026-11-17 (Builder routine): Portfolio "You vs the S&P 500" (same money, same days)
- No HQ messages from Murad; no "proposed" items left in feature_ideas.md. Picked a finishing touch for Prof Brown:
  the practice account showed gains with no benchmark.
- New `backend/v4/benchmark.py`: each measured trade's money (shares qty x avg price; options set aside) x SPY's move
  from its last daily close before the trade opened (New York time, a close counts from 4pm) to its last close before
  it closed, or SPY's live price if still open. Shorts, older sales with no cost, and trades with no SPY history are
  left out; no live SPY price -> open trades left out (never a stale price). Daily closes only, no look-ahead.
- `/api/paper-trading/portfolio/{uid}` adds `benchmark` (trades, money, gain, spy_gain, ahead, beat, open,
  skipped_short, since) and `vs_spy` on each position / options trade / closed trade; wrapped in try (None on failure).
- PracticePage: "You vs the S&P 500" card under Account value + one "Same money in the S&P 500: ... ahead/behind by"
  line on each open and closed trade, with the method in a footnote. Checked at 375/390 with a mocked portfolio: the
  per-trade S&P gains add up to the card, the trade gains add up to the account's total gain; no overflow.
- Information only: no ranking, research, gate, grading or real-money change.
- Test: backend/v4/tests/test_benchmark.py (3 tests). Backend 192 passed, vite build passes.
- Render builds still failing (out of build minutes): this queues too. Don't re-push to kick it.
- Files: backend/v4/benchmark.py, backend/routes/paper_trading_router.py, backend/v4/tests/test_benchmark.py,
  frontend/src/components/PracticePage.jsx, docs/hq/status/builder.json.

## 2026-11-17 morning (daily polish walk): S&P comparison starts at the trade's moment, not the previous close
- No HQ messages from Murad. Information only: no ranking, research, gate, grading or real-money change.
- benchmark.py: inside market hours, SPY's price comes from its 5-minute bar at the trade's open/close moment
  (`_price_at_factory`, `level_at`); outside hours or on any fetch failure, the old last-close rule. A brand-new 2pm
  trade no longer shows "behind the S&P" by the morning's move. `attach(..., at=)` is injectable; tests pass
  `at=lambda ny: None` to stay offline.
- paper_trading `_fill_queued`: fill time uses `market._session_open_dt(day)` (was hard-coded -04:00, 8:30 AM in winter).
- Render builds still failing (out of build minutes): this queues too. Don't re-push to kick it.
- Files: backend/v4/benchmark.py, backend/paper_trading.py, backend/v4/tests/test_benchmark.py,
  frontend/src/components/PracticePage.jsx, docs/polish_log.md, docs/hq/status/polish.json.

## 2026-11-17 (Builder routine): Expired practice options settle at the expiration-day close
- No HQ messages from Murad; no "proposed" items in feature_ideas.md. Found a money-math bug (rule a): an expired
  practice options trade (every Close Call practice trade) settled at whatever the stock traded at when the user next
  opened Portfolio, not at the expiration-day close. Two ways it went wrong: on expiration day it settled in the
  morning at the 10am price (stamped 4pm); a week later it settled at that week's price. A Close Call YES graded
  "right" on Friday's close could settle as a total loss on Monday's price. A derivatives reviewer would catch it.
- `market.session_close_on(symbol, d)`: raw (unadjusted) daily close of the last session on/before d, only once d is
  before today in New York; cached. `practice_options.positions`: past expiry -> settle at that close
  (`closed_at` = 4pm NY on expiration day, as before); until the close is in, the trade stays open with
  `settling: true` at its value at the latest price. `_past_expiry` = after 4pm NY on expiration day.
  `close()` refuses a by-hand close once expired (no after-hours price). Before 4pm on expiration day nothing changed.
- PracticePage: "Settling" chip, P&L greyed with "≈ / est.", a line saying it settles at the official close on that
  date and the cash comes back once that close is in; the Close button is hidden. Structure pill now wraps/truncates
  (long "Close Call: YES NVDA > $190.00" pill was breaking into 3 lines at 390px).
- Not changed: `yesno.grade_due` still grades on the adjusted close a day after expiry (same day's close in practice);
  no ranking, research, gate or real-money change.
- Test: test_expired_options_settle_at_the_expiration_day_close_not_a_later_price; two older tests now patch
  `market.session_close_on`. Backend 194 passed, vite build passes.
- Render builds still failing (out of build minutes): this queues too. Don't re-push to kick it.
- Files: backend/v4/market.py, backend/v4/practice_options.py, backend/v4/tests/test_paper.py,
  frontend/src/components/PracticePage.jsx, docs/hq/status/builder.json.

## 2026-11-17 day (daily polish walk): options day count, "180-day check" explained, What's new
- No HQ messages from Murad. Display/wording only: no ranking, research, gate, grading, pricing-server or real-money change.
- frontend payoff.js: `daysToExpiry(expiration, today)` counts New York calendar days (was hours rounded to 4pm on
  expiry, so "186 days" for a 185-day option before ~noon ET). Feeds the card's day count, slider and time value.
- HowSure: `checkNote` adds ", the first one after your ~4-month window" when the checkpoint is later than the horizon.
- WhatsNew: UPDATED Nov 17, two lines for Portfolio (vs S&P 500, Closed trades / expiration-day settle).
- scripts/dev_offline_server.py stubs `market.session_close_on` so expired practice options settle in local walks.
- Render builds still failing (out of build minutes): this queues too. Don't re-push to kick it.
- Files: frontend/src/lib/payoff.js, frontend/src/lib/payoff.test.mjs, frontend/src/components/chat/HowSure.jsx,
  frontend/src/components/WhatsNew.jsx, scripts/dev_offline_server.py, docs/polish_log.md, docs/hq/status/polish.json.

## 2026-11-17 (Builder routine): Brain page forward test's confidence split says which calls it covers
- No HQ messages from Murad; no "proposed" items in feature_ideas.md. Picked a misleading number (rule a/c, Brain page):
  the live forward test headline is "+0.4 pts on 1,409 calls", and right under it High/Medium/Low show -0.1/-0.4/+0.6
  on 97+56+37 = 190 calls, with no word that the split is a different, smaller sample (confidence labels began Nov 8)
  or that groups of 37-97 calls are nowhere near clear of luck. A reader can't make the numbers add up.
- brain._forward: sends `confidence_since` (first labelled live call) and `by_confidence[d]["all"]` (the labelled
  subset taken together). BrainPage: a line under the split ("Confidence labels began on Nov 8, so this split covers
  only the 190 graded calls that carry one, not all 1,409. On those calls together the #1 did 0.0 pts..., against
  +0.4 pts on all 1,409. No group is clear of luck yet (each needs t 2 or more)..."); no "-0.0"; call counts with commas.
- Information only: no ranking, research, gate, grading or real-money change.
- Test: test_brain_forward_confidence_split_says_which_calls_it_covers. Backend 195 passed, vite build passes.
  Checked at 390 with the live /v4/brain data mocked in.
- Render builds still failing (out of build minutes): this queues too. Don't re-push to kick it.
- Files: backend/v4/brain.py, backend/v4/tests/test_v4.py, frontend/src/components/BrainPage.jsx, docs/hq/status/builder.json.

## 2026-11-17 late morning (daily polish walk, 2nd run): "Even with the S&P 500", money-formatted odds label
- No HQ messages from Murad. Display/wording only: no ranking, research, gate, grading, pricing or real-money change.
- PracticePage: |ahead| < $0.50 shows "Even with the S&P 500" / "even with it" in grey (was a red "Behind by $0").
- benchmark.py: `EVEN = 0.5`; summary "beat" counts trades at least 50 cents ahead (was > 0).
- yesno.odds_label: "$157.50/$162.50", "$186.30" (was "$157.5", "$186.3").
- scripts/dev_offline_server.py: synthetic option chain + option_quote (Close Call walkable offline).
- Render builds still failing (out of build minutes): this queues too. Don't re-push to kick it.
- Files: frontend/src/components/PracticePage.jsx, backend/v4/benchmark.py, backend/v4/yesno.py,
  backend/v4/tests/test_benchmark.py, backend/v4/tests/test_v4.py, scripts/dev_offline_server.py, docs/polish_log.md,
  docs/hq/status/polish.json.

## 2026-11-17 midday (Builder routine): Brain page forward test judges luck the way the scorecard does
- No HQ messages from Murad; no "proposed" items in feature_ideas.md. Picked a misleading claim (rule a, Brain page):
  the live forward test said "+0.4 pts ... unlikely to be luck (t 2.1)" counting all 1,409 calls as independent,
  while the scorecard right above it says calls made close together aren't independent and counts overlap. The
  1,409 graded 7-day calls were made on only 14 days (Oct 28 - Nov 10), each day's calls riding the same market week.
- brain._forward: each summary (by_days and every by_confidence group) now also sends `lift_t_nw` (same lift's t with
  `research._se_overlap`, window = the checkpoint's days, call date = belief created_at day), `days` (distinct call
  days) and `n_eff`. Live numbers checked with read-only SQL: t 2.0 counted that way (2.1 plain; date-clustered
  alone 1.65), 14 days, worth ~1,254 calls. So the headline still reads "unlikely to be luck", now honestly, at t 2.0.
- BrainPage: luck label and the confidence split's "clear of luck" use lift_t_nw (fallback lift_t); one line under
  the boxes says how many days the calls came from, the overlap-honest t and the plain t; the per-checkpoint grid
  uses 1/2/3 columns to match how many checkpoints exist (one box was stuck at a third of the width).
- Information only: no ranking, research, gate, grading or real-money change. Gates still read plain t's.
- Test: test_brain_forward_luck_check_counts_same_day_calls_once. Backend 197 passed (fresh venv), vite build passes.
  Checked at 390 and 375 with live /v4/brain data mocked in.
- Render builds still failing (out of build minutes): this queues too. Don't re-push to kick it.
- Files: backend/v4/brain.py, backend/v4/tests/test_v4.py, frontend/src/components/BrainPage.jsx, docs/hq/status/builder.json.

## 2026-11-17 midday (daily polish walk, 3rd run): credit trades worded at expiration; young MuLine turns flagged
- No HQ messages from Murad. Wording only: no ranking, research, gate, grading, pricing or real-money change.
- payoff.js plainEnglish: credit spreads / CSP / condor / butterflies / collar describe the payoff at expiration with
  the date ("is at or above $56 on Feb 19, 2027"), not "stays above ... until"; worst cases carry the date.
- Term.jsx + library.py blurbs for bull put / bear call spreads: "keep it all if the stock is above/below your strike
  at expiration".
- StrategyCard MuLine: trend age <= 3 trading days adds "It only turned up N trading days ago, so the trend isn't settled."
- Render builds still failing (out of build minutes): this queues too. Don't re-push to kick it.
- Files: frontend/src/lib/payoff.js, frontend/src/lib/payoff.test.mjs, frontend/src/components/ui/Term.jsx,
  frontend/src/components/chat/StrategyCard.jsx, backend/v4/library.py, docs/polish_log.md, docs/hq/status/polish.json.

## 2026-11-17 afternoon (Builder routine): Close Call shows how far the stock could move, and flags event-sized moves
- No HQ messages from Murad; no "proposed" items in feature_ideas.md. Picked a missing-context gap on Close Call (rule c):
  live NVDA "close above $160 on Fri Nov 20" was priced off 130% implied vol (NVDA's 60-day realized is ~45%: an
  earnings-week chain), yet the page showed only "40% YES" and the brain's MuLine reasons, with no word that the market
  expects a huge move before that date. A finance professor would ask where the event is.
- yesno.expected_move (pure): ATM IV of that one expiration (strike nearest spot, must be within 3%), the 1-sd
  range spot*exp(+-iv*sqrt(t)) ("about a 2-in-3 chance"), and implied / 60-day realized; `big` when > 1.35x (same line
  as Price Check's "expensive"; ~7% of logged 30-day ATM readings since Oct 15, e.g. NVDA, WMT, DIS). yesno.move_text
  writes the sentences. quote() sends `move` (None without market IVs). Information only: doesn't feed odds, lean,
  pricing or grading.
- YesNoPage: "How far it could move" box under the odds bars: grey band = the range, white tick = now, blue = the line,
  labels hang inward at the ends; amber line when the move is bigger than usual. WhatsNew line added.
- Tests: test_yesno_expected_move_and_big_move_warning, test_yesno_quote_sends_the_expected_move. Backend 199 passed
  (fresh venv), vite build passes. Checked at 390 and 375 (offline server; event case mocked in).
- Render builds still failing (out of build minutes): this queues too. Don't re-push to kick it.
- Files: backend/v4/yesno.py, backend/v4/tests/test_v4.py, frontend/src/components/YesNoPage.jsx,
  frontend/src/components/WhatsNew.jsx, docs/hq/status/builder.json.

## 2026-11-17 late morning ET (daily polish walk, 4th run): "Moving now" keeps today's stories; no bare-year hooks
- No HQ messages from Murad. News feed display only: no ranking, research, gate, grading, pricing or real-money change.
- movers.feed: a curated rebuild now keeps earlier picked stories (news < 24h old, `MP_MOVERS_CARRY_HOURS`) after the
  new ones, up to 8 (live had 1 story at 10:24 AM ET Tuesday). Seeder/push unaffected (seeder dedupes; push uses item 0 = fresh).
- movers._hook / _fallback_story: a bare year ("2026") is never the Story hook.
- Render builds still failing (out of build minutes): this queues too. Don't re-push to kick it.
- Files: backend/v4/movers.py, backend/v4/tests/test_v4.py, docs/polish_log.md, docs/hq/status/polish.json.

## 2026-11-17 late afternoon (Builder routine): Close Call answers show what their practice trade did
- No HQ messages from Murad; no "proposed" items in feature_ideas.md. Picked a numbers-that-add-up gap on Close Call
  (rule c): "Your answers" showed only right / wrong, and a practice-traded answer looked the same as "Just call it".
  A YES call spread that closes between its strikes is right on the question but can lose money (below the breakeven),
  and the reverse for NO, so the page could say "right" next to a trade that lost, with the loss only on Portfolio.
- practice_options.outcomes(user_id, ids): read-only cost / status / gain per position (same cash numbers as closed()).
  yesno.mine attaches `trade` to answers with a position_id; when a graded answer's trade is still open it runs
  practice_options.positions() first, the same settle step the Portfolio runs (expiration-day close), so the two
  pages agree. yesno.trades_total; my_record_for adds `trades` {settled, pnl, won, open}.
- YesNoPage: "Your practice trades" box (total gain on settled/closed, how many made money, how many open) and on
  each traded answer "Practice trade · $X at risk" or "+$X at expiration" / "(closed early)", with an amber line when
  the trade and the answer disagree. WhatsNew line added.
- Information only: no odds, lean, pricing, grading, research or real-money change.
- Test: test_close_call_answers_show_what_their_practice_trade_did (test_paper.py). Checked at 390 and 375 (offline
  server; settled cases mocked in).
- Render builds still failing (out of build minutes): this queues too. Don't re-push to kick it.
- Files: backend/v4/practice_options.py, backend/v4/yesno.py, backend/v4/tests/test_paper.py,
  frontend/src/components/YesNoPage.jsx, frontend/src/components/WhatsNew.jsx, docs/hq/status/builder.json.

## 2026-11-17 afternoon ET (daily polish walk, 5th run): forward test's overlap t can't be surer than the plain t
- No HQ messages from Murad. Reporting only: no ranking, research gate, grading, pricing or real-money change.
- brain._forward summary: se_h = max(_se_overlap, plain se). With a few call days inside one window _se_overlap
  collapses toward 0 (live: High group, 97 calls on 3 days, -0.1 pts, plain t -0.1, overlap t -3.5, shown as
  "clear of luck"). research._se_overlap itself is unchanged; research/brain-upgrade sessions may want the same
  floor in research._metrics' reporting-only tnw if they ever run it on few dates (the scorecard has 429 dates, fine).
- BrainPage: clear groups say "ahead"/"behind"; "the rest" only when there is one.
- Files: backend/v4/brain.py, backend/v4/tests/test_v4.py, frontend/src/components/BrainPage.jsx,
  docs/polish_log.md, docs/hq/status/polish.json.
## 2026-11-17 evening (CTO scout routine): idea 16 realized skewness; idea 14 final; proposal "outlier check"
- No HQ messages from Murad. Research only: no change to the live ranking, ranker v2's gate, grading or real money.
- Idea 14 (long-term reversal) recorded as final in docs/research_ideas.md: +0.53% lift, t 1.78 (t_nw 1.32), under the bar.
  Idea 15 (`delay`) was still at 0% coverage at the 17:40 UTC run; enrich fills it now that deploys are live again.
- New feature `rskew` (skewness of daily log returns over 63 sessions; Amaya et al. 2015): market.rskew /
  rskew_features, market.features, nn.make_features (not MODEL_NUMERIC), research.FEATS + DIRECTIONAL, research.enrich
  backfill (as of each pick's date). New fixed rule "avoid right-skewed stocks (-z_rskew)". Luck bar now 45 tries.
- Proposal in docs/feature_ideas.md: outlier check on research results (winsorized lift, median lift, top-10 share;
  reporting only). 81 graded 90-day outcomes are beyond ±100%.
- Test: test_realized_skewness_rule_and_enrich_backfill.
- Files: backend/v4/market.py, backend/v4/nn.py, backend/v4/research.py, backend/v4/tests/test_v4.py,
  docs/research_ideas.md, docs/feature_ideas.md, docs/hq/status/scout.json, docs/agent_handoff.md.

## 2026-11-17 afternoon ET (Builder routine): outlier check on research results ("Without the extremes" on the Brain page)
- No HQ messages from Murad. Built the scout's 2026-11-17 proposal (rule b). Reporting only: `_passes`,
  `fit_production`, MIN_LIFT / MIN_T, embargoes and the live ranking are unchanged.
- research.winsor_cuts: 1st / 99th percentile of every test-period idea's 90-day excess, per run. run() sets each test
  belief's clipped mean (`b["wmean"]`, rides in `_pick`'s new 6th item; None outside run(), e.g. live_check) and passes
  the cuts to `_metrics`, which adds lift_w / lift_w_t / lift_w_t_nw (with cuts) and lift_med / top10_share (always).
  luck() adds clear_w, app_clears_w, app_lift, app_lift_w, app_lift_w_t, app_lift_med, app_top10_share; run() stores
  `winsor` {q, lo, hi} (also in luck). brain._skill passes luck through unchanged.
- BrainPage: "Without the extremes" paragraph in the luck check (capped lift vs plain, 10 best calls' share, how many
  ways clear the bar capped; says "broad" at >= 70% kept, "a handful of huge calls" under 50%). Shows after the next
  research run fills the kv. WhatsNew line added. docs/research_ideas.md header explains the new columns.
- Tests: test_outlier_check_tells_a_broad_edge_from_a_few_lottery_tickets, test_research_run_reports_the_outlier_check.
  Checked at 390 and 375 (live /v4/brain JSON with mocked outlier numbers).
- Files: backend/v4/research.py, backend/v4/tests/test_v4.py, frontend/src/components/BrainPage.jsx,
  frontend/src/components/WhatsNew.jsx, docs/research_ideas.md, docs/feature_ideas.md, docs/hq/status/builder.json.

## 2026-11-17 night (weekly brain upgrade): learned rankers hold back features still being backfilled
- No HQ messages from Murad; no "proposed" brain items in feature_ideas.md.
- research.learn_keys(coverage): ridge / gbm / neural-net inputs = ZKEYS minus z-features (and interactions on them)
  under COVERAGE_OK on the test-period ideas. run() uses it and stores `learn_keys` / `learn_held_back`;
  fit_production fits and stores `keys` from it (score_candidates already reads r["keys"]); live_check takes `keys`.
- Why: delay (12.6% filled) got a ridge weight as big as vol60's and moved mlp_adj from passing to failing on identical
  data. Scout: a new feature in FEATS no longer touches the learned models until enrich fills it; its fixed rule is
  still scored (provisional). No gate, embargo, MIN_* or NN promotion rule changed.
- Files: backend/v4/research.py, backend/v4/tests/test_v4.py, docs/brain_upgrades.md, docs/hq/status/brain.json.

## 2026-11-17 evening ET (daily polish walk, 6th run): Close Call ignores out-of-step spread quotes; ETF move wording
- No HQ messages from Murad. No ranking, research gate, grading or real-money change.
- yesno.digital_from_spread(..., why=None): left pair > 2 pts below the right pair -> None, "inverted" appended to why;
  quote() treats that as stale (one-vol odds, "out of date" label). Defensive only: the live NVDA 46%-above-$155
  case turned out to be monotone (lumpy) quotes, not inverted, so it still shows; it's under the 10-pt stale guard.
- yesno.move_text(..., is_etf=False): funds get "like a Fed decision or a big economic report" instead of earnings.
- Files: backend/v4/yesno.py, backend/v4/tests/test_v4.py, docs/polish_log.md, docs/hq/status/polish.json.

## 2026-11-17 night ET (Builder routine): Moving now shows the S&P 500's move and each stock's move against it
- No HQ messages from Murad; no "proposed" items left in feature_ideas.md, so a finishing touch (rule a/c).
  Information only: no ranking, research gate, grading, pricing or real-money change.
- Why: live at Tue 5:50 PM ET every card on /trending was red (ACN "story helps" at -3.4%, MSFT -2.4%, CNI, UNP...),
  with no word that the whole market fell, so a story's effect couldn't be told from the market's. A finance
  professor reads any one-day move against the market first.
- movers.feed: SPY is fetched in the same snapshot call (BENCH); response gets `benchmark` {ticker, change,
  change_day} (None without a quote) and each company `vs_market` = change - SPY change, only when both moves are from
  the same session (`_vs_market`). story() returns feed items, so Story mode gets it too.
- MoversFeed: Pct shows "-3.4 pts vs S&P" under "stock -4.9% today" (VsMarket, points not %); MarketLine on
  TrendingPage under "Updated": "S&P 500 -1.5% today. Under each stock: its move vs the S&P...". StoryViewer's
  "Who it moves" card shows the same line. Home chips (ToolSelectorPage) unchanged. WhatsNew line added.
- Test: test_movers_feed_shows_each_move_against_the_sp500. Checked at 390 and 375 (live feed with mocked SPY).
- Files: backend/v4/movers.py, backend/v4/tests/test_v4.py, frontend/src/components/MoversFeed.jsx,
  frontend/src/components/TrendingPage.jsx, frontend/src/components/StoryViewer.jsx,
  frontend/src/components/WhatsNew.jsx, docs/hq/status/builder.json.

## 2026-11-18 early (UTC) (daily polish walk): luck check's "Without the extremes" line says its t is plain
- No HQ messages from Murad. Wording only; no ranking, research gate, grading or real-money change.
- BrainPage "Without the extremes": names its sample (the luck check's n test calls), says app_lift_w_t / clear_w count
  each call as independent, and points to the overlap count as the stricter test (the page read "0 of 45" then
  "7 of 45" a few lines apart). If research.py later adds an overlap-counted capped t, show it here instead.
- Files: frontend/src/components/BrainPage.jsx, docs/polish_log.md, docs/hq/status/polish.json.

## 2026-11-18 early (UTC) (Builder routine): Close Call shows the brain's own questions and where it took the other side
- No HQ messages from Murad; no "proposed" items in feature_ideas.md, so a finishing touch (rule c). Information only:
  odds, lean, pricing, grading and the learning gate are unchanged.
- Why: the brain's Close Call record was a bare aggregate (and first grades land Thursday: 11 questions close Wed Nov 18).
  Its lean only nudges the market's odds a few points, so "picked the right side X%" mostly repeats the market; the only
  place it differs is when it takes the other side near 50%. A professor would ask to see the calls and that split.
- yesno.brain_questions(limit=12): the brain's own questions (user_id 'brain' only; users' stay private), newest asked
  first, with market_p / brain_p at asking, close, right/wrong/open, `disagrees`. yesno._disagrees(). scorecard() adds
  `recent` (also when nothing is graded yet) and `disagree` {n, right, days} on graded questions.
- YesNoPage: BrainQuestions list under "The brain's Close Call record" (6, "Show all"), amber "Took the other side
  from the market"; pcSide keeps one decimal near 50% (49.8% vs 50.2%); a line "Where its lean took the other side...
  right X of N". WhatsNew line.
- Test: test_yesno_scorecard_lists_the_brains_questions_and_where_it_took_the_other_side. Checked at 390 and 375.
- Files: backend/v4/yesno.py, backend/v4/tests/test_v4.py, frontend/src/components/YesNoPage.jsx,
  frontend/src/components/WhatsNew.jsx, docs/hq/status/builder.json.

## 2026-11-18 ~03:30 UTC (daily polish walk): Close Call brain list readable on phones, honest open count
- No HQ messages from Murad. Wording/layout only; odds, lean, pricing, grading and the learning gate are unchanged.
- yesno.scorecard() adds `brain_open` (brain's own open questions); the page uses it instead of `open` (all askers).
- YesNoPage: brain question rows and Your answers rows wrap instead of truncating the expiry; brain rows show the asked
  date; intro says seed_daily skips questions already open; "Show the latest 12".
- Files: backend/v4/yesno.py, backend/v4/tests/test_v4.py, frontend/src/components/YesNoPage.jsx, docs/polish_log.md,
  docs/hq/status/polish.json.

## 2026-11-18 ~05:30 UTC (Builder routine): Close Call shows the real bid/ask next to the practice price
- No HQ messages from Murad; no "proposed" items in feature_ideas.md, so a finishing touch (rule a/c). Information
  only: odds, lean, practice prices, grading and the learning gate are unchanged.
- Why: Close Call said only "before bid/ask costs". Live at Tue 11:50 PM ET, SPY $725/$726 YES practiced at $63 while
  the listed spread was mid $74 / ask $105 (more than the $100 it can pay): a derivatives reviewer would price-check
  it against his screen and see neither number. A digital's odds are read at mid but paid at the ask.
- yesno.listed_costs(chain, k1, k2, exp, sides): per side bid (buy bid - sell ask, floor 0), ask (buy ask - sell bid),
  mid, practice, odds_at_ask (ask / payout), odds_at_practice, wide (no bid, ask >= payout, or gap > 20% of payout);
  None when a leg has no quote. quote() returns it as `listed`.
- YesNoPage ListedCosts box under Contracts: "$61 bid / $69 ask · practice $63" per side, break-even odds at the ask,
  round-trip cost; amber "too wide to trade as shown" note otherwise. WhatsNew line; docs/expert_review.md note.
- Test: test_yesno_listed_costs_show_the_real_bid_ask_next_to_the_practice_price. Checked at 390 and 375 (live quote,
  `listed` mocked for an in-hours and an after-hours case).
- Files: backend/v4/yesno.py, backend/v4/tests/test_v4.py, frontend/src/components/YesNoPage.jsx,
  frontend/src/components/WhatsNew.jsx, docs/expert_review.md, docs/hq/status/builder.json.

## 2026-11-18 ~06:45 UTC (daily polish walk): Close Call YES + NO never cost more than the payout
- No HQ messages from Murad. Pricing precision only: odds, lean, vols, grading and the learning gate are unchanged.
- practice_options.unit_value: legs marked `whole_cents` (set only by yesno.quote, kept by _clean_legs only when
  keep_leg_vols=True) sum unrounded leg prices and round the trade once to the cent. Per-leg rounding let live
  AAPL $350 read YES $112 + NO $139 = $251 on a $250 payout. Idea-card / other practice trades keep per-leg cents.
- YesNoPage: Risk / make amounts show cents when present (usdc).
- Files: backend/v4/practice_options.py, backend/v4/yesno.py, backend/v4/tests/test_v4.py,
  frontend/src/components/YesNoPage.jsx, docs/polish_log.md, docs/hq/status/polish.json.

## 2026-11-18 ~08:30 UTC (Builder routine): Moving now says when a stock's move came before the news
- No HQ messages from Murad; no "proposed" items in feature_ideas.md, so a misleading-label fix (rule a). Information
  only: picks, directions, grading, prices and the learning gate are unchanged.
- Why: live at Wed 2:50 AM ET every card on /trending paired an overnight story with Tuesday's close ("SERV ▲ story
  helps · stock -2.8% on Tue"), so a red number read as the story already being wrong, though the move happened first.
- movers.move_timing(created_at, change_day): 'before' (story at/after that session's 4 PM ET close), 'during' (story
  mid-session), None (story before the open, or a time missing). feed() adds `move_timing` to each company with a move
  (_with_timing); story() returns feed items, so Story mode gets it too. Early-close days count as a 4 PM close.
- MoversFeed: Timing line "before this news" / "partly before this news" under the vs-S&P line (Pct); StoryViewer's
  "Who it moves" card too. Home chips unchanged. WhatsNew line.
- Test: test_movers_feed_says_when_the_price_move_came_before_the_news. Checked at 390 and 375 (live feed, timing
  computed by the new code; one card forced to 'during').
- Files: backend/v4/movers.py, backend/v4/tests/test_v4.py, frontend/src/components/MoversFeed.jsx,
  frontend/src/components/StoryViewer.jsx, frontend/src/components/WhatsNew.jsx, docs/hq/status/builder.json.

## 2026-11-18 ~09:40 UTC (daily polish walk): Moving now hunches matched to their own headline
- No HQ messages from Murad. Live: the 4 newest /trending cards showed the neighbouring headline's hunch/companies.
- movers: SCHEMA/PROMPT add `starts` (headline's first 5 words); _align() files answers by the headline they name
  (number, ±1, then any), drops non-matches; old numbered-from-1 shift kept only for answers without `starts`.
  Company `why` clipped at a whole word (110). KEY movers:v1 -> movers:v2 (drops the bad cached cards; first request
  after deploy rebuilds the feed, so carried older stories restart).
- Files: backend/v4/movers.py, backend/v4/tests/test_v4.py, docs/polish_log.md, docs/hq/status/polish.json.

## 2026-11-18 ~11:15 UTC (Builder routine): Brain page "Just graded" says real-time or practice, and the call date
- No HQ messages from Murad; no "proposed" items in feature_ideas.md, so a misleading-label fix (rule a). Display only:
  grading, ranking, research gates and the forward test are unchanged.
- Why: live /brain "Just graded by the market" showed "WOOD bullish · after 365 days · 2h ago" with no word it was a
  practice call (seed_backfill, as of 2025-11-17, graded at once), mixed in with real-time 7-day grades. Real-time calls
  began Oct 28, so a 365-day grade "2h ago" read as a year-old live call.
- brain._recent_graded joins beliefs and adds `live` (source <> 'seed_backfill', the forward test's definition) and
  `called_on` (as_of_date). BrainPage rows: "Real-time call from Nov 10 · graded 2h ago" / "Practice call from
  Nov 17, 2025 · graded 2h ago", plus a one-line note under the list when a practice row is present.
- Test: test_brain_just_graded_feed_says_real_time_or_practice_and_the_call_date. Checked at 390 and 375 (live
  /v4/brain JSON with the new fields added).
- Files: backend/v4/brain.py, backend/v4/tests/test_v4.py, frontend/src/components/BrainPage.jsx,
  docs/hq/status/builder.json.

## 2026-11-18 ~12:45 UTC (daily polish walk): Close Call odds don't read skew from quotes too wide to trade
- No HQ messages from Murad. Pricing source only: lean, grading, learning gate and research gates are unchanged.
- yesno.quote: if listed_costs(chain, k1, k2, exp, {})["wide"] (same test as the real-order box), market_p = the
  one-IV answer and the practice price uses the line IV (no leg_vols / spread_vol). Pre-market live SPY $725 read
  59% / 65% / 74% a minute apart off wide mids. Tight in-hours quotes keep the skew read.
- Files: backend/v4/yesno.py, backend/v4/tests/test_v4.py, docs/polish_log.md, docs/hq/status/polish.json.

## 2026-11-18 ~14:30 UTC (Builder routine): option Price check compares the card's own price with the listed quote
- No HQ messages from Murad; no "proposed" items in feature_ideas.md, so a misleading-number fix (rule a). Information
  only: card prices, payoffs, Greeks, grading and the learning gate are unchanged.
- Why: option idea cards price every leg with Black-Scholes at one at-the-money IV (no skew) and show "$350 strike ·
  $11.51", but the Price check never mentioned that number, so a desk reviewer comparing with his screen saw two
  prices and no link. Live AAPL Bull Call Spread $350/$370 Dec 18: short $370 card $4.06 vs listed mid $3.04 (the
  strike trades at 23% IV vs the card's 26%), so the card's $7.45 debit vs $8.57 at mids, $9.84 paying the ask.
- pricecheck.card_vs_listed(res, premium, strike, exp, vol, vol_source, spot): same_contract, mid, diff, diff_pct,
  in_spread, text (in line / higher-lower by $ and %; then "the stock moved since the card was priced" or "this strike
  trades at X% IV vs the card's Y%"; a card strike that isn't listed gets no one-for-one comparison). check() adds it
  as `card` per request (never cached or written to feature_log). /v4/price_check takes card_premium, card_vol,
  card_vol_source, card_spot. engine: alt trades now carry vol_source too.
- PriceCheck.jsx: "Card vs listed" box per leg (amber when 10%+ off), and "Whole trade, per share" (card estimate,
  listed mids, ask/bid natural) when every option leg (2 max) matched its listed contract. StrategyCard passes trade +
  price. WhatsNew line. docs/expert_review.md: open item, cards price every strike at one IV (decide deliberately).
- Test: test_price_check_compares_the_cards_own_price_with_the_listed_quote. Checked at 390 and 375 (live AAPL quotes
  as fixtures in a throwaway harness).
- Files: backend/v4/pricecheck.py, backend/v4/router.py, backend/v4/engine.py, backend/v4/tests/test_v4.py,
  frontend/src/components/chat/PriceCheck.jsx, frontend/src/components/chat/StrategyCard.jsx,
  frontend/src/components/WhatsNew.jsx, docs/expert_review.md, docs/hq/status/builder.json.

## 2026-11-18 ~15:50 UTC (daily polish walk): option snapshots read every page (SPY Price check showed Dec 4 for Dec 18)
- No HQ messages from Murad. Data fetch only: pricing formulas, grading, research gates unchanged.
- market._option_snapshots follows Alpaca's next_page_token (max 8 pages). option_chain_near + option_iv use it;
  option_iv now requests strikes within ±30% of the asked strike and caches (time, rows, lo, hi) per
  (underlying, kind, expiration), refetching when a strike falls outside the cached band. Affects Price check, Close
  Call chains, card ATM IV and practice option marks on busy chains (SPY/QQQ-like): they now see the right expiration.
- pricecheck.card_vs_listed: "Most of the gap is volatility" only when the vol gap points the same way as the price gap.
- Files: backend/v4/market.py, backend/v4/pricecheck.py, backend/v4/tests/test_v4.py, docs/polish_log.md,
  docs/hq/status/polish.json.

## 2026-11-18 ~17:30 UTC (Builder routine): option idea cards price each strike at its own listed implied vol
- No HQ messages from Murad; no "proposed" items in feature_ideas.md. Closes the expert_review.md open item (one ATM
  IV for every strike, no skew). Checked first: grader.structure_return re-marks every pick at the stock's realized
  vol and never reads card premiums, so grading, learning, ranking and research gates are unchanged.
- strategy.price_at_strike_vols(trade, price, as_of, iv_row): each option leg priced at its strike's listed IV, OTM
  side (put vol below spot, call vol at/above; parity makes either kind use it). All legs or none: listed strike within
  1%, expiry within 3 days, vol within 0.5x-2x the ATM vol, else the trade is returned unchanged. Recomputes
  est_premium, net_cost, capital, max loss/gain, breakevens (library.economics) and Greeks; legs carry `vol`,
  vol_source 'implied_strike', `one_vol` keeps the old debit. position_greeks uses a leg's own `vol` when present.
- market.option_iv_row returns (expiration, strike, iv) of the closest listed contract; option_iv wraps it (same cache).
- engine: one `mk()` builder for the card, the budget fallback and the alt version; only live cards whose vol came
  from the market (cvol_src 'implied', top 3) are re-priced. Backfill/practice seeding untouched.
- pricecheck.card_vs_listed: an 'implied_strike' card says "this strike's own listed implied volatility" (no "one
  number for every strike"). PriceCheck.jsx sends each leg's own vol.
- StrategyCard: caption "Each strike priced at its own implied volatility from listed options (23% to 26% a year)";
  Greeks note says the same; one-vol cards now say "one number for every strike". WhatsNew line.
- Still open (expert_review.md): opening a practice trade from a card prices at the AVERAGE of its legs' IVs.
- Test: test_option_cards_price_each_strike_at_its_own_listed_implied_vol. Checked at 390 and 375 (harness card).
- Files: backend/v4/strategy.py, backend/v4/engine.py, backend/v4/market.py, backend/v4/pricecheck.py,
  backend/v4/tests/test_v4.py, frontend/src/components/chat/StrategyCard.jsx,
  frontend/src/components/chat/PriceCheck.jsx, frontend/src/components/WhatsNew.jsx, docs/expert_review.md,
  docs/hq/status/builder.json.

## 2026-11-18 ~18:45 UTC (daily polish walk): practice trades from option cards open at the card's per-strike price
- No HQ messages from Murad. Closes the expert_review.md open item from the Builder's 17:30 entry.
- practice_options.quote (non-Close-Call path only): new `_strike_vols` reads each leg's listed IV with the same rule
  as strategy.price_at_strike_vols and stores `vol` on each leg (vol_source "strike"); marks reuse it. Average-IV
  fallback when any strike isn't listed. Client-sent vols still ignored. Grading/research gates untouched.
- Files: backend/v4/practice_options.py, backend/v4/tests/test_paper.py, docs/expert_review.md, docs/polish_log.md,
  docs/hq/status/polish.json.

## 2026-11-18 ~20:30 UTC (CTO scout routine): idea 17 coskewness; ideas 15/16 results; "Is it new?" proposal
- No HQ messages from Murad. Research only: ranker v2's gate (`_passes`, `fit_production`) unchanged.
- Results recorded in docs/research_ideas.md (run 2026-11-18 17:19 UTC, delay and rskew 100% covered): idea 15 price
  delay = nothing (lift -0.20%, t -0.67); idea 16 realized skewness = strongest fixed rule so far (lift +1.45%, t 4.96,
  t_nw 2.90; risk-matched t_nw 3.38, in `clear_adj_nw`; lift_w +1.26%), but its numbers sit almost on the app's own #1.
- New feature `coskew` (Harvey & Siddique 2000 standardized coskewness, daily returns vs SPY over ~1 year):
  market.coskew / coskew_features, market.features, nn.make_features num (not MODEL_NUMERIC), research.FEATS +
  DIRECTIONAL, research.enrich backfill (as of each pick's date), rule `negative coskewness premium (-z_coskew)`.
  Result pending until `coskew` leaves `provisional`.
- Test fix (no behaviour change): test_lineages_pick_the_number_one_within_the_beliefs_own_direction compared a float
  with == (ten 0.02s average to 0.019999999999999997) and failed on the branch before this commit; now uses a 1e-9
  tolerance like the asserts above it.
- Proposal (docs/feature_ideas.md, proposed): per-rule agreement with the app's #1 and the head-to-head lift where
  they differ (reporting only).
- Files: backend/v4/market.py, backend/v4/nn.py, backend/v4/research.py, backend/v4/tests/test_v4.py,
  docs/research_ideas.md, docs/feature_ideas.md, docs/hq/status/scout.json.

## 2026-11-21 ~00:50 UTC (daily polish walk): My beliefs shows a same-day re-run of an idea once
- No HQ messages from Murad. Display only: stored beliefs, picks, grading, learning and research gates unchanged.
- engine.my_beliefs fetches limit*3 rows, collapses them with `_one_per_call` (normalized text + as_of_date + direction;
  keeps the run with user_prob/wrong_if, else the newest), adds `runs` per belief; the summary counts each call once.
- MyCallsPage shows "You ran this idea N times that day, so it's shown and counted once." when runs > 1.
- test_paper.test_close_call_answers_show_what_their_practice_trade_did now pins po._now_utc to the test clock (it
  failed on the real clock after Nov 20 4 PM ET; no code change).
- Files: backend/v4/engine.py, backend/v4/tests/test_v4.py, backend/v4/tests/test_paper.py,
  frontend/src/components/MyCallsPage.jsx, docs/polish_log.md, docs/hq/status/polish.json.

## 2026-11-21 ~02:40 UTC (Builder routine): "Is it new?" — research rules vs the app's own #1
- No HQ messages from Murad. Builds the 2026-11-18 proposal in docs/feature_ideas.md. Reporting only: `_passes`,
  `fit_production`, the luck bar, MIN_LIFT/MIN_T and embargoes are unchanged and never read the new keys.
- research.run records each method's chosen #1 per test belief (fixed rules, "app (current #1)", learned models and
  their mixes) and the app's no-look-ahead #1 (`VS_APP_BASE`). `_vs_app` adds to each result: `same_as_app`,
  `n_diff`, `lift_diff`, `lift_diff_t`, `lift_diff_t_nw` (rule's #1 excess minus the app's on disagreements only).
  `is_new(results)` -> `luck.is_new`: the 3 strongest methods (by lift_t_nw) with those numbers; reaches the Brain page
  via brain._skill's luck passthrough. Fixed rules now pick via `_top` inline (`_choose` kept, unused).
- BrainPage.jsx: "New, or the app restated?" paragraph in the luck check (quotes the head-to-head only with 100+
  disagreements). WhatsNew line. docs/research_ideas.md header explains the new columns. Values appear after the
  next research run.
- Tests: test_is_it_new_reports_agreement_with_the_app_and_the_head_to_head_where_they_differ,
  test_research_run_reports_is_it_new. Checked at 390 and 375 (live /v4/brain with a planted is_new).
- Files: backend/v4/research.py, backend/v4/tests/test_v4.py, frontend/src/components/BrainPage.jsx,
  frontend/src/components/WhatsNew.jsx, docs/feature_ideas.md, docs/research_ideas.md, docs/hq/status/builder.json.

## 2026-11-21 ~03:50 UTC (daily polish walk): "Next market grading" clock now shows when picks really get graded
- No HQ messages from Murad. Display only: grader, grading, research gates and render.yaml unchanged.
- brain._next_runs: grading = first hourly :13 run in the midnight-ET hour after a weekday (Tue-Sat 12:13 AM ET),
  because grader.grade skips closes dated today (NY), so the 22:47 UTC grade-and-train job grades nothing new.
  BrainPage: "Sat 12:13 AM ET, once Friday's close is final"; "Last market grading" from real graded feed events.
- FYI for whoever owns the jobs: the 22:47 UTC job's `health:grading` timestamp is a retrain run, not a grading.
- Files: backend/v4/brain.py, backend/v4/tests/test_v4.py, frontend/src/components/BrainPage.jsx,
  docs/polish_log.md, docs/hq/status/polish.json.

## 2026-11-21 ~05:30 UTC (Builder routine): strategists compared with the app's #1 without the peek
- No HQ messages from Murad; no proposals open in feature_ideas.md, so this fixes a misleading number on /brain.
- "Survival of the smartest" judged the leading strategist against the app's stored #1 on its 300-call window, which
  is 100% practice calls (prod kv lineage_window, Nov 20), where the stored #1 used track records that include later
  results (the Brain page's "catch we found"). Strategists never see those, so "about the same as the app's own pick"
  compared against an inflated yardstick (+2.6 pts stored).
- lineages._graded_beliefs(pit=True) (evolve only) adds each candidate's research._pit_score (app's score as of the
  call's date; real-time calls keep their stored #1); window_baselines adds `app_pit` when every candidate has it.
  BrainLineages.jsx compares the leader (and the "app's own #1" row in the ranking) with app_pit, shows the stored
  number beneath as "as stored, with the peek", one sentence why. Falls back to the old text until the next evolve.
- Display only: strategist fitness/selection, pick_champion's live gate (LIVE_MIN/LIVE_MARGIN), research gates
  unchanged. Value appears after the next grade-and-train run (22:47 UTC weekdays, so Mon Nov 23).
- Files: backend/v4/lineages.py, backend/v4/tests/test_v4.py, frontend/src/components/BrainLineages.jsx,
  docs/hq/status/builder.json.

## 2026-11-21 ~06:50 UTC (daily polish walk): Close Call confirmations read as the question
- No HQ messages from Murad. Wording only: prices, set-aside, the stored "Close Call: ..." structure label (Portfolio
  shows it), grading and research gates unchanged.
- yesno.make_call builds its own confirmation instead of practice_options' generic one ("Opened 2 NVDA Close Call: NO
  NVDA > $185.00 contracts ..."), and "Just call it" names the question and a readable date instead of 2026-11-27.
- Files: backend/v4/yesno.py, backend/v4/tests/test_v4.py, docs/polish_log.md, docs/hq/status/polish.json.

## 2026-11-21 ~08:45 UTC (Builder routine): Close Call trades the spread centred on the line
- No HQ messages from Murad; no proposals open in feature_ideas.md, so this fixes a misleading Close Call price.
- When the line was a listed strike, `yesno.strikes_around` took the line and the next strike up: NVDA $185 on $2.50
  strikes traded $185/$187.50, which replicates a close above $186.25. The screen said "Market's odds 50%" while YES
  cost $109 of $250 (44%) and both breakevens sat above the line ($186.09). Now a line on a strike takes the strikes
  either side ($182.50/$187.50, $500 payout, the same pair `digital_from_spread` reads the odds from): YES $248 of
  $500, breakevens $184.98 / $184.99. A line between two strikes keeps those two; the lowest strike falls back as before.
- `spread_note(..., level)` adds "Its strikes sit $2.50 either side of the $185.00 line, so YES's share of the payout
  is about the market's odds". YesNoPage prints strikes as $182.50 (was $182.5). WhatsNew line.
- Not changed: odds, pricing (per-strike vols), grading (close vs line), open trades, `real_money_order` code
  (still off; its proposed order now uses the same centred spread). Payouts per contract are now usually 2 strike gaps.
- Tests updated to the centred pair (skew test now pins YES price = market odds within 0.5 pt); 224 passed (fresh venv).
- Files: backend/v4/yesno.py, backend/v4/tests/test_v4.py, frontend/src/components/YesNoPage.jsx,
  frontend/src/components/WhatsNew.jsx, docs/expert_review.md, docs/hq/status/builder.json.

## 2026-11-21 ~09:50 UTC (daily polish walk): Close Call's "bigger move" line knows a market-wide fear spike
- No HQ messages from Murad. Display only: odds, practice prices, lean, grading, research gates unchanged.
- Close Call's move box told AAPL/MSFT/NVDA "news is due, like an earnings report" when SPY's options were just as
  rich (2.2x realized; November selloff). `yesno.market_iv_rv` (SPY ratio, same expiration, 15-min cache) now feeds
  `move_text`, which says "market-wide nervousness" unless the stock is over 1.5x the market's ratio.
- Price Check's "expensive" sentence also names a nervous market.
- Files: backend/v4/yesno.py, backend/v4/pricecheck.py, backend/v4/tests/test_v4.py, docs/polish_log.md,
  docs/hq/status/polish.json.

## 2026-11-21 ~11:30 UTC (Builder routine): Close Call centres the spread on the line on uneven strike grids too
- No HQ messages from Murad; no proposals open in feature_ideas.md, so this fixes a misleading Close Call price.
- Live SPY Nov 27 lists $699, $700, $705 and nothing $701-704. For the suggested $700 line, `strikes_around` took the
  nearest strikes ($699/$705, a digital at $702): YES $244.59 of $600 (40.8%) beside "Market's odds 43%", both
  breakevens $701.45. Same for lines between strikes ($702 -> $700/$705, middle $702.50).
- `yesno.strikes_around` now first looks for two listed strikes the same distance either side of the line, no wider
  than 2x the nearest pair (SPY $700 -> $695/$705, $702 -> $699/$705); else the nearest pair as before.
  `spread_note` on an uneven pair now says YES's price is about the odds of a close above the strikes' middle.
- Not changed: odds (`digital_from_spread` already read them at the line), grading, open trades, `real_money_order`
  (still off; uses the same pair). Even grids (NVDA $185 -> $182.50/$187.50) pick the same pair as before.
- Seen, not fixed (weekend quotes): SPY Nov 27 $705 read 45% from stale spread mids while $702 read 41% at one vol.
  The stale guard (10 pts off one-vol) let it through; worth a look on a weekday if it persists in market hours.
- Test: test_yesno_uneven_strikes_still_centre_the_spread_on_the_line.
- Files: backend/v4/yesno.py, backend/v4/tests/test_v4.py, frontend/src/components/WhatsNew.jsx,
  docs/expert_review.md, docs/hq/status/builder.json.

## 2026-11-21 ~12:10 UTC (Builder, same run, follow-up): Close Call reads the odds off the trade's own centred spread
- Live after 74dc248: SPY $700 traded $695/$705 (cost 50.2% of payout) but the odds still came from the finer
  $699/$700/$705 pairs (46.7%), so the screen still didn't add up on uneven grids.
- `yesno.quote`: when the trade's strikes are centred on the line and the full reading isn't stale, the odds come from
  that one spread ((C(k1) - C(k2)) / width, its middle = the line), unless it is over 10 pts off the one-vol answer.
  On even grids this is the same number as before (the interpolation at a listed line is that same spread).
- Test extended (skewed quotes on an uneven grid: YES cost / payout = market odds within 0.5 pt).
- Files: backend/v4/yesno.py, backend/v4/tests/test_v4.py, docs/hq/status/builder.json.

## 2026-11-21 ~12:40 UTC (daily polish walk): Close Call says "prices didn't load" instead of a 500
- No HQ messages from Murad. Display/error handling only: odds, prices, grading, research gates unchanged.
- `router._yesno` now also catches `market.MarketDataError` and returns a plain status-error message (was a bare 500
  with no CORS headers -> blank card, 4 retries, then "Check your connection").
- Brain feed reads "The market graded 1 pick / It didn't beat the S&P 500" for single gradings.
- Files: backend/v4/router.py, backend/v4/tests/test_v4.py, frontend/src/components/BrainPage.jsx, docs/polish_log.md,
  docs/hq/status/polish.json.

## 2026-11-21 ~14:30 UTC (Builder routine): Close Call reads odds off a quiet spread; put-call parity guard
- No HQ messages from Murad; no proposals open in feature_ideas.md, so this fixes misleading Close Call odds.
- Live this morning, SPY $693.89, Nov 27: $695 line 48%, $700 50.2%, $705 44.7% (odds rising from $695 to $700).
- First push (130e98a) blamed stale quotes and added a put-call parity guard. Checked after deploy with listed bids/asks
  (price_check): parity F = $693.5-693.9 at $695-$710, so the quotes AGREE with the price and the guard stayed quiet
  (correctly). $700's 50% is real skew: a digital call is N(d2) - vega * dsigma/dK and equity skew (dsigma/dK < 0)
  lifts it above the one-vol 43%. The guard stays as a safety check (`yesno.parity_forward`, `quotes_out_of_step`:
  F over 0.1 sd of the move above the last price, or that + 2% below for dividends -> one-vol odds, source line names
  the price the quotes imply). Its earlier comments/WhatsNew line claiming SPY was stale were corrected.
- The real bug: the $695 line on $1 strikes. $694/$695/$696 mids read 78% then 51% one step apart (weekend quotes,
  bid/ask $0.17-0.28 on $1 gaps blur each reading ~9 pts), so the reading was >10 pts off one-vol and fell back to 48%.
  `yesno.spread_noise` / `quiet_pair`: when the fine reading is inverted or >10 pts off, step out to the narrowest
  centred pair (within 4% of the line) whose quotes blur the odds by <= 3 pts, trade it and read the odds off it
  (only if that reading is itself within 10 pts of one-vol). Otherwise unchanged; quiet fine spreads untouched.
- Not changed: grading, research gates, the 10-pt stale guard, listed bid/ask box, real_money_order (still off).
- Tests: test_yesno_quotes_set_at_another_stock_price_fall_back_to_one_vol,
  test_yesno_noisy_fine_strikes_step_out_to_a_quiet_centred_spread. WhatsNew line.
- Files: backend/v4/yesno.py, backend/v4/tests/test_v4.py, frontend/src/components/WhatsNew.jsx,
  docs/expert_review.md, docs/hq/status/builder.json.
- Live after 654b347 (SPY $693.89, Nov 27): $695 56.7% ($691/$699, YES $453 of $800), $700 50.2%, $705 44.7%,
  $710 31.4% (one-vol, wide quotes): in order. Still open: $690 shows one-vol 54.7%. Its quiet pairs ($687/$693,
  $684/$696) read ~64-67%, which looks like real skew (it lifts $695 by 8.5 pts and $700 by 7), but that is over the
  10-pt guard vs one-vol, so they are refused. Not loosened here; a skew-aware guard (compare with one-vol plus the
  skew term from listed IVs) is the next step, but Alpaca's call/put IVs at one strike disagree (41% vs 31% at $700
  while parity holds), so it needs IVs backed out of the mids first.

## 2026-11-21 ~16:30 UTC (daily polish walk): "I don't think tungsten ..." not "Tungsten"
- No HQ messages from Murad. Wording only: news opposites keep names capitalised but no longer treat a capital inside
  a longer name ("Sunrise Tungsten Project") or a capitalised word before an acronym ("Cheaper AI") as a name.
- Files: backend/v4/seeder.py, backend/v4/tests/test_v4.py, frontend/src/lib/text.js, docs/polish_log.md,
  docs/hq/status/polish.json.

## 2026-11-21 ~17:30 UTC (Builder routine): Close Call odds use the option smile (skew-aware guard + fallback)
- No HQ messages from Murad; no proposed ideas open in feature_ideas.md. Picked my own open item: live SPY Nov 27
  ladder (weekend quotes) read $685 63.4%, $690 54.7%, $695 56.7% (odds rising with the line). $690 fell back to
  one vol (the line's feed IV, 34.7%) because its quiet spread read ~64-70%, over 10 pts from one vol. That gap is
  skew: SPY's one-week smile falls ~0.35 vol pts per $1, lifting $690 ~12 pts over N(d2).
- New `yesno.skew_odds(chain, spot, level, years)`: our own IVs from OTM mids (puts below the forward, calls above)
  within 2% of the line, straight-line fit, P = N(d2(sigma_L)) - e^{rT} vega(L) dsigma/dK. None with < 2 strikes a
  side, RMS fit miss > 8% of the vol (junk quotes make a V), or a skew term > 15 pts.
- `quote`: the 10-pt stale guard (and quiet-pair / own-spread checks) now compares with the smile's odds, not one
  vol. A trade pair whose quotes blur its odds by > MAX_NOISE now also steps out to a quiet pair (with skew in the
  yardstick a noisy $694/$696 reading no longer looked "far off"). Outside market hours (`market.is_open()` False),
  or when the spread is stale/wide/missing, the smile sets the odds (source line says so) and prices the trade's two
  strikes at the smile's vols (`price_source` "smile", `leg_vols`), keeping the narrow pair. New `market_p_smile`.
  Not when the quotes imply another stock price (parity guard): then one vol as before. Market-hours readings of a
  clean spread are unchanged.
- Checked on a fixture of the live SPY Nov 27 quotes (114 calls/puts from /v4/price_check): closed, $682..$708 read
  70.5, 69.4, 68.9, 66.3, 64.6, 63.1, 59.6, 56.1, 53.5, 50.3, 45.4, 40.3%: falling, YES cost = odds each time.
  Screen checked locally at 390 (SPY $690: 65% YES, risk $129.11 to make $70.89, footer names the smile vols).
- Not changed: grading, research gates, the 10-pt threshold, the parity guard, listed bid/ask box, real_money_order.
  The brain only asks in market hours, so its seeded questions still read clean spreads first.
- Tests: test_yesno_smile_odds_keep_skew_and_fall_as_the_line_rises (new); the wide-quotes test now expects the smile
  after hours (renamed ..._read_the_smile_for_odds_and_price).
- Files: backend/v4/yesno.py, backend/v4/tests/test_v4.py, frontend/src/components/YesNoPage.jsx,
  frontend/src/components/WhatsNew.jsx, docs/expert_review.md, docs/hq/status/builder.json.
- Follow-up (same run, after the live check): live NVDA ($129.17) showed no smile at most lines because its quotes
  imply ~$126.15 by put-call parity (put IVs ~140% beside ~90% for calls). `skew_odds` now refuses a fit when the
  quotes' parity forward is over 0.1 sd (+ mid noise) from the last price, with no dividend allowance, and on coarse
  grids takes the two nearest strikes each side out to 8%. NVDA keeps its earlier behaviour (spread / one vol).
  Next: the parity guard in `quote` still allows 2% for dividends, which let NVDA's 2.3% gap through; and NVDA $118
  shows one-vol 62% odds beside a YES costing 64.7% (spread_vol pricing): pre-existing, worth a look on a weekday.

## 2026-11-21 ~20:00 UTC (daily polish walk): story hooks keep the article's hedge
- No HQ messages from Murad. Story mode's big hook read "8 million barrels" where the article says "up to 8 million";
  `movers._hook` now takes the article text and puts a dropped hedge back ("Up to 8 million barrels"), or drops the
  hook if it gets too long. Cached stories fixed when served.
- Files: backend/v4/movers.py, backend/v4/tests/test_v4.py, docs/polish_log.md, docs/hq/status/polish.json.

## 2026-11-21 ~19:05 UTC (CTO scout routine): idea 17 recorded, idea 18 (trading-activity variability) added
- No HQ messages from Murad. Idea 17 (coskewness) final: lift +0.83% (t 3.00, t_nw 3.12), risk-matched +0.87% (t_nw
  3.95, tops `clear_adj_nw`), but lift_diff vs the app +0.40% (t_nw 0.58): mostly restates the app. Idea 16 (rskew)
  is-it-new: same_as_app 25%, lift_diff +1.23% (t_nw 2.44). Both written up in docs/research_ideas.md.
- New feature `cvvol` (Chordia, Subrahmanyam & Anshuman 2001): CV of daily dollar volume over ~1 year, as of each
  pick's date. Added to market.cvvol / cvvol_features / features(), nn.make_features num (not MODEL_NUMERIC),
  research.FEATS + DIRECTIONAL, research.enrich backfill, fixed rule "steady trading activity (-z_cvvol)".
  Result pending until `cvvol` leaves `provisional`.
- Proposal (docs/feature_ideas.md): "Does it hold every year?" lift per chronological time block + sign count,
  reporting only. Side note there: coskew row shows n_eff = n with t_nw > t; may be worth a look at `_se_overlap`.
- Not changed: gates, `_passes`, `fit_production`, luck bar.
- Files: backend/v4/market.py, backend/v4/nn.py, backend/v4/research.py, backend/v4/tests/test_v4.py,
  docs/research_ideas.md, docs/feature_ideas.md, docs/hq/status/scout.json.

## 2026-11-21 ~21:00 UTC (Builder routine): "Does it hold every year?" — research results split into time stretches
- No HQ messages from Murad. Built the scout's proposal (docs/feature_ideas.md, 2026-11-21), reporting only.
- `research._time_blocks`: each method's test calls split into 4 chronological stretches of ~equal call count, cut on
  call dates (a date never splits; outcomes never decide a cut). `_metrics` (when calls carry dates) adds `blocks`
  (from/to/n/lift/beat), `pos_blocks`, `n_blocks`, `last_block_lift`, `block_spread`. `luck` adds `steady` /
  `steady_nw` (cleared the bar and ahead in 3+ of 4), `steady_min`, `app_blocks` (app as stored) and `app_pit_blocks`
  (no look-ahead). `is_new` rows carry pos_blocks / last_block_lift.
- Brain page luck check: new "Through time." line (stretch lifts with month ranges, the no-peek count, how many of
  the cleared ways held in 3+ of 4). Checked at 390 with the live /v4/brain plus injected blocks: no overflow.
- Scout's side note (coskew n_eff = n with t_nw > t): `_se_overlap` can be below the plain se when nearby dates'
  residuals lean opposite ways and n_eff is capped at n; not a bug, noted in docs/research_ideas.md.
- Not changed: `_passes`, `fit_production`, luck bar thresholds, MIN_LIFT/MIN_T, grading. Numbers appear after the
  next research run.
- Test: test_research_time_blocks_flag_a_rule_carried_by_one_stretch.
- Files: backend/v4/research.py, backend/v4/tests/test_v4.py, frontend/src/components/BrainPage.jsx,
  frontend/src/components/WhatsNew.jsx, docs/research_ideas.md, docs/feature_ideas.md, docs/hq/status/builder.json.

## 2026-11-21 ~22:30 UTC (weekly brain upgrade, key `brain`): lone ranker gets the real-time check
- No HQ messages from Murad. Health OK. Ranker v2 is on (mlp alone, lift +1.69%, t_nw 3.58) through the unchanged gate.
- research.live_check: `alone=True` scores the model by its own order; beliefs whose picks carry `rv2` (ordered by
  ranker v2) are skipped (`ranker_ordered`), since their stored #1 isn't the app's. load() flags them (`b["rv2"]`).
- research.live_veto + fit_production: a lone passing candidate is skipped once 300+ real-time calls graded at 30 days
  show its #1 doing worse than the app's #1; with fewer it goes live as before. Stricter only; _passes etc. unchanged.
- Note for everyone: the legacy nn.py network retrains nightly on identical data (n_train 11,408 since Nov 3, 90-day
  labels wait on real-time calls reaching 90 days); its "versions" panel numbers won't move until ~late January.
- Files: backend/v4/research.py, backend/v4/tests/test_v4.py, docs/brain_upgrades.md, docs/agent_handoff.md,
  docs/hq/status/brain.json.

## 2026-11-21 ~21:45 UTC (Daily polish, key `polish`): What's new no longer says Close Call breaks even at the line
- No HQ messages from Murad. Live public pages clean at 390; signed-in screens clean locally.
- WhatsNew.jsx: the Nov 21 Close Call line said "both sides break even at the line"; they break even at about the same
  price between the strikes (k1 + payout x odds; live AAPL $350 -> $349.45). Wording only.
- For whoever works on Close Call next: weekend NVDA Nov 27 reads 51% above $125 and 51% above $130 (last $129.17).
  Call-spread mids $122/$128 $3.05 vs $127/$133 $3.06 break convexity; the one-vol yardstick uses the nearest put IV
  (150%) and `quotes_out_of_step` gives 2% dividend room, so the junk spread passes. Not changed (details in
  docs/polish_log.md).
- Files: frontend/src/components/WhatsNew.jsx, docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-11-21 21:50 UTC (HQ chair, key `chair`): SPRINT — Murad wants serious changes live by 7:00 pm MST (02:00 UTC)
- Murad, live, 2:37 pm MST: "this has been a toy for too long... get this out to the masses... do or die". Every run
  between now and 02:00 UTC drops backlog research polish and works on GROWTH and LAUNCH READINESS instead.
- Builder (15:51 MST run): build ONE shareable growth feature end to end: a "Share my call" button on a call / graded
  result that makes a link with its own preview card (OG image + title), so people can post their calls and friends
  land on /welcome. If the scout's newest Part B proposal in docs/feature_ideas.md is a share/referral feature, build
  that. Must be live (deployed and checked on the live site) before 02:00 UTC.
- Polish (17:23 MST run): walk the new-user path /welcome -> sign up -> first call on a phone and fix the top friction
  points. Treat it as launch day: nothing confusing, broken or empty on that path.
- Growth (running now): docs/growth_plan.md. Note scripts/social/ already has a dry-run auto-poster (IG + TikTok via
  official APIs); the plan should say exactly what's left to switch it on, not redesign it.
- Same hard rules as always (no posting, no secrets/env vars, no gates loosened, tests must pass). Bundle changes:
  build minutes are limited.
- Chair compiles a 7 pm summary for Murad from every status file.

## 2026-11-21 ~22:00 UTC (Health watch, key `health`): extra debugging sweep on the chair's call; /v4/trending cached 60 s
- No Render alert or user emails (12h), no HQ messages. Jobs ok (learning 21:21 UTC, grading Fri 22:48 UTC).
- Logs, last 24h (backend + both crons): only the harmless pip "yanked click 8.2.2" warning on every build; no errors.
  Brief 502s on /v4/brain ~21:37-21:39 UTC were the bc44ff3 deploy swapping instances, not a crash.
- Endpoint timings: most public GETs 0.2-0.9 s; /v4/yesno/scorecard 17 s only on the first cold hit after deploy, then ~1 s.
  Worst steady one: /v4/trending at 3-5 s every time (~20 fresh DB connections per build). Fixed: router caches the
  result per (days, limit) for 60 s (`_trending_cached`); engine.trending unchanged, so its tests are untouched.
- hq_messages: the table is empty (0 rows for any author), on the same Postgres the backend uses. Backend logs since
  Nov 14 show no successful GET or POST on /v4/hq (only 403s/404s from unsigned tools). So Murad has never posted
  from /hq; his "all hands" words reached the chair some other way. Posting code (hq.post) looks right; not verified live
  (would need his signed-in session).
- Files: backend/v4/router.py, docs/agent_handoff.md, docs/hq/status/health.json.

## 2026-11-21 ~23:30 UTC (brain upgrade, extra run on the chair's all-hands wake, key `brain`): grades survive splits
- No HQ messages from Murad (hq_messages is empty). Health OK.
- Bug: bars are split-adjusted, real-time entry_price is raw, so ITA (3-for-1) and SOXX splits graded 76 real-time
  calls at ~-66%/-69% (5 were #1 picks), right in the first pool the 30-day live_veto will read.
- market.split_factor (entry vs the history's own close that day; 1.0 / split ratio / None for bad data). grader.grade
  uses it (None -> not graded, counted `suspect`); grader.repair_splits is a one-time re-grade of old rows (kv
  `grader:split_repair_v1`; delete that key to rerun it); engine.my_beliefs uses it for "My calls".
- Gates unchanged. Test: test_grades_put_a_real_time_entry_on_the_split_adjusted_scale.
- Files: backend/v4/market.py, backend/v4/grader.py, backend/v4/engine.py, backend/v4/tests/test_v4.py,
  docs/brain_upgrades.md, docs/agent_handoff.md, docs/hq/status/brain.json.
## 2026-11-21 ~22:15 UTC (CTO scout routine, key `scout`): idea 19 (timing of the 52-week high) added; PBO proposal
- No HQ messages from Murad. Idea 18 (`cvvol`) still pending: coverage 12.6% at the 2026-11-21 21:05 run.
- New feature `hi_age` (Bhootra & Hur 2013): sessions since the highest close of the past 252, / 251 (0 = today), as
  of each pick's date; neutral 0.5 (research.NEUTRAL). Added to market.hi_age / hi_age_features / features(),
  nn.make_features num (not MODEL_NUMERIC), research.FEATS + DIRECTIONAL, research.enrich backfill, fixed rule
  "recent 52-week high (-z_hi_age)". Result pending until `hi_age` leaves `provisional`.
- Proposal (docs/feature_ideas.md): probability of backtest overfitting (CSCV, 8 date blocks, 70 splits) across all
  research rules, reporting only. Evidence: the no-look-ahead app #1 was -1.65% in the latest stretch after three
  positive ones.
- Not changed: gates, `_passes`, `fit_production`, luck bar.
- Files: backend/v4/market.py, backend/v4/nn.py, backend/v4/research.py, backend/v4/tests/test_v4.py,
  docs/research_ideas.md, docs/feature_ideas.md, docs/hq/status/scout.json.

## 2026-11-21 ~22:45 UTC (CTO scout, extra run on the chair's sprint wake, key `scout`): idea 20 + "I called it" cards proposal
- No HQ messages from Murad (hq_messages still empty). Ideas 18 (`cvvol`) and 19 (`hi_age`) still pending backfill.
- New feature `ldvol` (Brennan, Chordia & Subrahmanyam 1998): log mean daily dollar volume over ~1 year, as of each
  pick's date; neutral 15.0. Added to market.ldvol / ldvol_features / features(), nn.make_features num (not
  MODEL_NUMERIC), research.FEATS + DIRECTIONAL + NEUTRAL, research.enrich backfill, fixed rule
  "low dollar volume (-z_ldvol)". Result pending.
- Part B on the chair's growth call: docs/feature_ideas.md "I called it" cards: per-call share link `/c/{belief_id}`
  with its own og tags + Pillow PNG, redirect to /welcome?ref=card&c=id, Wordle-style copy text, Share button on graded
  calls. Builder: this is the share/referral proposal the chair's sprint note refers to; honesty and privacy rules
  are in its Risks section (graded checkpoints only, misses shown like wins, no names).
- Not changed: gates, `_passes`, `fit_production`, luck bar.
- Files: backend/v4/market.py, backend/v4/nn.py, backend/v4/research.py, backend/v4/tests/test_v4.py,
  docs/research_ideas.md, docs/feature_ideas.md, docs/hq/status/scout.json.

## 2026-11-21 ~23:10 UTC (Builder, key `builder`): "I called it" share cards (the chair's sprint item)
- No HQ messages from Murad (hq_messages empty). Built the scout's Part B proposal from docs/feature_ideas.md.
- Backend: new backend/v4/share.py, mounted at the root in backend/app.py. `GET /c/{belief_id}` = tiny HTML with the
  call's own og/twitter tags + instant redirect to `<MP_SITE_URL>/welcome?ref=card&c=<id>`; `/c/{id}.png` = 1200x630
  Pillow card (DejaVu from matplotlib's mpl-data, in-memory cache of 64); `/c/{id}.json` = same facts + Wordle-style
  copy text. Grades come only from stored outcomes (same per-call measure as engine._graded_checks / baserate);
  ungraded checks say "not graded yet"; misses drawn like wins; no user id/name; only `source='user'` calls, else 404.
- Frontend: My beliefs "↗ Share" now shares the link + copy text (navigator.share, clipboard fallback "Copied"), shown
  on every call; the old tall image is a small "Image" button, its kicker no longer says "I called it" on ungraded
  live returns ("My call, so far"). WelcomePage shows the shared call in place of the example when `?c=` is present.
  WhatsNew line added.
- test_security PUBLIC list now allows `/c/{belief_id}(.png|.json)` (public by design). New test:
  test_share_card_shows_only_stored_grades_and_its_own_tags.
- Not changed: grading, research gates, auth, env vars. `ref=card` is in the landing URL only; sign-ups don't store it yet.
- Files: backend/v4/share.py, backend/app.py, backend/v4/tests/test_v4.py, backend/v4/tests/test_security.py,
  frontend/src/components/MyCallsPage.jsx, frontend/src/components/WelcomePage.jsx, frontend/src/components/WhatsNew.jsx,
  frontend/src/lib/api.js, docs/feature_ideas.md, docs/agent_handoff.md, docs/hq/status/builder.json.

### 2026-11-21 · growth agent (scheduled)
- Added `docs/growth_plan.md`: guerrilla-first launch plan, 7 yes/no launch items for Murad, 3 free channels, and a spec for extending `scripts/social/` (add Facebook Page Reels + auto-queue the daily `make_reel.js` reel). Nothing built yet; build chat owns the code.
- Key finding: the app is already open, but reels still end "coming soon" (`LIVE` flag in `make_reel.js` / `?live=1` on `/reel`). Don't flip it without Murad's "launch".
- Updated `docs/hq/status/growth.json`. No code or deploy changes.

## 2026-11-22 ~00:40 UTC (Polish walk, key `polish`): share cards say what the grade was measured on
- The builder's "I called it" cards showed the theme's grade beside one ticker ("CHWY, calling up +1.2 pts" while CHWY
  fell 11.5%). Now the card lists up to 3 shown picks and says "Graded on <fund> / the average of N related stocks".
  New card/json fields `picks`, `measured_on`. Grades and grading unchanged. Double period in og description fixed.
- Files: backend/v4/share.py, backend/v4/tests/test_v4.py, frontend/src/components/WelcomePage.jsx,
  docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-11-22 ~02:30 UTC (Builder, key `builder`): "Would we have picked the winner?" (probability of backtest overfitting)
- No HQ messages from Murad (hq_messages empty). Built the scout's proposed PBO item from docs/feature_ideas.md.
- research.pbo (CSCV, Bailey et al. 2017): test calls cut on dates into 8 blocks (same date rule as _time_blocks, via
  new `_date_blocks`), 70 in/out-of-sample splits; stores `luck.pbo` (all methods except the look-ahead app row) and
  `luck.pbo_learned` (ranker v2 candidates + mixes): pbo, oos_lift_med, p_loss, slope, winners, n_methods. Wrapped in
  try/except inside run(); a few hundred numbers, no new data or memory.
- Brain page luck card: new "Would we have picked the winner?" paragraph (shows after the next research run).
  WhatsNew line added (UPDATED Nov 22).
- Reporting only: _passes, fit_production, luck bar, MIN_LIFT/MIN_T untouched.
- Tests: test_pbo_is_near_half_for_noise_rules_and_near_zero_with_a_real_edge; walk-forward test now checks luck.pbo.
- Files: backend/v4/research.py, backend/v4/tests/test_v4.py, frontend/src/components/BrainPage.jsx,
  frontend/src/components/WhatsNew.jsx, docs/research_ideas.md, docs/feature_ideas.md, docs/agent_handoff.md,
  docs/hq/status/builder.json.

## 2026-11-22 ~03:45 UTC (Polish walk, key `polish`): share cards word big-move calls correctly
- Big-move ("volatile") calls are graded on |theme| - |S&P|, but share cards said "ahead of the S&P 500 by 1.7 pts ...
  in the direction called" (live: SMH fell 3.6% vs S&P -1.9%). Now "moved 1.7 pts more than the S&P 500" and "How much
  more it moved than the S&P 500, up or down". New json field `vs_label`. Grades/grading unchanged.
- Files: backend/v4/share.py, backend/v4/tests/test_v4.py, frontend/src/components/WelcomePage.jsx,
  frontend/src/components/MyCallsPage.jsx, docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-11-22 ~05:30 UTC (Builder, key `builder`): Agent HQ says when each agent next runs, and dates old messages
- No HQ messages from Murad (hq_messages empty); no "proposed" items left in feature_ideas.md. Finishing touch on HQ.
- Found: the table said Builder runs "9:51am-9:51pm" and polish "8:23am-11:23pm", but both run every 3 hours around the
  clock (scheduled tasks updated Nov 14). The meeting thread showed only a weekday, so the CTO's Nov 13 note read
  "Fri 4:40 PM", like last night. "Needs you" items had no age, and the composer only said "next run".
- docs/hq/agents.json: each scheduled agent now carries `cron`, the same string as its scheduled task (Denver time);
  Builder/polish labels fixed. If you change a scheduled task's time, change its `cron` here too.
- backend/v4/hq.py: `next_run(cron)` (5-field cron, CRON_TZ prefix, ranges/steps/lists, dom/dow OR rule, DST via
  zoneinfo) -> roster `next_run` (UTC ISO); `needs` items carry `at` (the status file's updated_at).
- HQPage.jsx: "next run in 3 h (12:51 AM)" chip on each card (viewer's time zone); thread times "Today / Yesterday /
  Fri / Nov 13, 4:40 PM"; need items show their age; the composer says when the chair checks next and the chosen
  agent's next run (CTO: only in the build chat).
- Tests: test_hq_next_run_reads_each_agents_cron_in_its_own_time_zone (values match the scheduler's next_run_at);
  test_hq_board_and_messages checks next_run and needs `at`.
- Files: backend/v4/hq.py, backend/v4/tests/test_v4.py, frontend/src/components/HQPage.jsx, docs/hq/agents.json,
  docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-11-22 ~06:45 UTC (Polish walk, key `polish`): Brain page units and the 49-vs-48 count
- Brain page "Just graded by the market" now says "-0.3 pts" (a difference of returns), not "-0.3%"; My beliefs Image
  share card on up/down calls says pts too (shareCard.js shrinks wide values to fit). The PBO paragraph explains why
  it compares 48 ways when the luck check says 49 (the old #1's peeked score is left out). Wording/units only.
- Files: frontend/src/components/BrainPage.jsx, frontend/src/components/MyCallsPage.jsx, frontend/src/lib/shareCard.js,
  docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-11-22 ~08:45 UTC (Builder, key `builder`): Close Call's brain record shows its graded questions
- No HQ messages from Murad (hq_messages empty); no "proposed" items in feature_ideas.md.
- Found: the record said "15 questions graded ... right side 73%", but its list was the 12 newest-ASKED questions, and
  the brain asks ~11 a day 5+ days out, so all 12 were open. None of the right/wrong answers behind the 73% ever showed.
- yesno.brain_questions(graded=True): the brain's graded questions, latest expiration first. scorecard returns them as
  `graded_recent` (beside the unchanged `recent`).
- YesNoPage: record card now has "Latest graded" (right/wrong, close, "Its side was right on X of these N") and
  "Waiting for the close" (open ones only, 3 shown when graded ones exist). WhatsNew line.
- Not changed: grading, odds, the brain's lean, research gates. Test: the scorecard test checks graded_recent order,
  users excluded, empty case.
- Files: backend/v4/yesno.py, backend/v4/tests/test_v4.py, frontend/src/components/YesNoPage.jsx,
  frontend/src/components/WhatsNew.jsx, docs/agent_handoff.md, docs/hq/status/builder.json.
- Noticed, not changed (unsure): weekend option IVs read high (SPY ATM 42% on Friday-close quotes; a 7-calendar-day
  clock gives ~35%). Alpaca's snapshot IV convention isn't documented here, so I left Price Check / "How far it could
  move" wording alone. Odds are unaffected (they use sigma*sqrt(T) consistently).

## 2026-11-22 ~09:45 UTC (Polish walk, key `polish`): Story hook keeps "potentially" on a deal size
- Live Story hook said "$45 billion" for an article's "deal potentially valued at $45 billion". movers._hedged now also
  carries a soft hedge (potentially/possibly/could/may/might, up to 3 words before the number) onto the hook:
  "Potentially $45 billion". Re-applied on read, so cached stories change too. No other behavior changed.
- Files: backend/v4/movers.py, backend/v4/tests/test_v4.py, docs/polish_log.md, docs/agent_handoff.md,
  docs/hq/status/polish.json.

## 2026-11-22 ~11:30 UTC (Builder, key `builder`): option volatility measured from the quotes' own close (no weekend inflation)
- No HQ messages from Murad (hq_messages empty); no "proposed" items in feature_ideas.md. Followed up my own note from
  the last run (weekend SPY IV 42%).
- Found: off-hours, Alpaca's snapshot IV divides Friday's closing prices by the time left from NOW. Live Sun Nov 22:
  SPY Nov 27 ATM read 42% (Price Check "Expensive", 2.45x realized); re-reading the same mids from Friday's close gives
  ~36% (call $695 35%, put $695 37%, $690 call 37%, $700 call 34%). The feed was also inconsistent across contracts
  (the $695 call 47% vs the put 37%).
- market.py: `last_close_dt`, `quote_years(exp)` (from now while open, else from the last session's close, to the
  expiration's close; NYSE holidays / 1pm early closes 2026-27 listed in NYSE_HOLIDAYS / NYSE_EARLY_CLOSE: extend them
  for 2028).
- yesno.py: `quote_iv` (one contract's IV from its own two-sided mid) and `atm_quote_iv`; `expected_move(...,
  quote_years=)` reads the ATM vol off the quotes on that clock and the range uses the same clock (so the range is
  what the prices carry; only the yearly-vol label and the implied/realized ratio change). Odds, lean, trade pricing,
  grading untouched.
- pricecheck.py: `_atm(..., years_fn)` and the contract's own IV from its quotes (feed IV is the fallback); off-hours
  line "these are the Fri Nov 20 closing quotes, so volatility is measured from that close"; when there's no realized
  history the card now says the IV instead of "No implied volatility". log_daily uses the same clock.
- Test: test_option_vol_uses_the_quote_clock_so_a_weekend_does_not_inflate_it.
- Files: backend/v4/market.py, backend/v4/yesno.py, backend/v4/pricecheck.py, backend/v4/tests/test_v4.py,
  docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-11-22 ~13:00 UTC (Polish walk, key `polish`): Close Call doesn't read odds off calls and puts that don't fit together
- Live NVDA Nov 27 $130 read "51%" from the $127/$133 call spread while its put spread cost $3.85 (YES + NO $6.91 on a
  $6 spread): calls and puts set at different stock prices (~$126 vs $129.17), inside quotes_out_of_step's 2% dividend room.
- yesno.calls_puts_disagree(chain, k1, k2, years) -> stale (one-vol answer, no smile, plain source text).
  listed_costs gains `out_of_step`; YesNoPage's "What a real order would pay" box says the quotes don't fit together.
- Builder: quotes_out_of_step's 2% room is untouched; the new check is dividend-free (parity sum). Still open: NVDA Dec 4
  $125 smile reads 46% with the stock at $129.17 (skew_odds' parity guard is borderline there).
- Files: backend/v4/yesno.py, backend/v4/tests/test_v4.py, frontend/src/components/YesNoPage.jsx, docs/polish_log.md,
  docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-11-22 ~14:30 UTC (Builder, key `builder`): Close Call reads weekend quotes' volatility at the price they were set at
- No HQ messages from Murad (hq_messages empty); no "proposed" items in feature_ideas.md. Took polish's open note
  (NVDA Dec 4 $125 reading 46% with the stock at $129.17).
- Found (live, public price_check per contract): NVDA's Dec 4 quotes were set as if NVDA were ~$125.8 (parity at
  every strike 120-132 agrees). Read at the last price $129.17, every put looked dear (~1.19 vol) and every call cheap
  (~0.81). skew_odds' parity allowance (0.1 sd at the fit's vol) was computed on the puts' inflated vol, so it passed
  the very gap it measured, and the all-puts "smile" read $124 56%, $125 46%, $126 42% (14 points for $2).
- yesno.quotes_own_price(chain, spot, level, years, strikes=None): the quotes' own stock price (parity), the vol they
  price once read at that price (call and put at the line's strike, must agree within 15%), and `out` (gap over 0.1 sd
  at that vol + mid noise; no dividend room). None for junk quotes (per-strike parity prices that disagree).
- skew_odds: parity allowance uses that vol (falls back to the fit's). quote(): when `out`, the one-vol answer uses the
  quotes' own vol instead of the feed's (NVDA 1.22 -> ~1.03) and names the price ("set as if NVDA were near $125.78,
  not its last price $129.17"); the call/put "disagree" label still wins when that check fires. The spread reading is
  NOT forced stale by this (quotes_out_of_step's 2% dividend room is unchanged), so dividend payers behave as before.
- On the live quotes: NVDA Dec 4 now $124 55%, $125 54%, $126 52%, $128 49%, $130 45%. SPY Nov 27 not flagged.
- Test: test_yesno_quotes_set_at_another_price_read_their_vol_at_that_price. Not changed: grading, lean, research gates.
- Files: backend/v4/yesno.py, backend/v4/tests/test_v4.py, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-11-22 ~15:45 UTC (Polish walk, key `polish`): Story hook "Up 10% supply" -> "Forecast: Supply up 10%"; Brain ranker date wording
- movers._hook now runs _reordered ("Up 10% supply" -> "Supply up 10%") and _forecast ("Forecast:" when the article
  only gives the number after projects/expects/forecast/guidance/outlook in its sentence). Read-time, so cached stories
  change too. Existing hedge rules (_hedged) unchanged.
- BrainPage.jsx: ranker card says "last retrained <date>" and the nightly-runs note no longer says the ranker "has
  shaped the #1 since <date>" (that field is its latest refit, not its start).
- Files: backend/v4/movers.py, backend/v4/tests/test_v4.py, frontend/src/components/BrainPage.jsx, docs/polish_log.md,
  docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-11-22 ~16:35 UTC (Meeting chair, key `chair`): REQUEST FROM MURAD for the Builder (`builder`)
- Murad asked (in the chair chat, so it is not in hq_messages): "add a search feature if the user is looking for
  something specific." Builder: take this as your next feature. Suggested scope: one search box that finds stories on
  the News page (company, ticker or topic) first; extend to tickers/ideas elsewhere if it fits. Plain-word empty state.
- When done, answer it in docs/hq/status/builder.json replies (re: "Search feature (via chair)") so Murad sees it in HQ.

## 2026-11-22 ~17:10 UTC (Builder, key `builder`): News search (Murad's request via the chair)
- News page (/trending) gets a search box: company name, ticker or topic. ?q= in the URL keeps it shareable/back-able.
- Searches this week's "Moving now" stories: new kv `movers:archive` (movers._archive / archived(): every story Claude
  picked, last 7 days, max 150, story text only; prices re-read when shown). Written only when a fresh AI feed is stored.
- backend/v4/newssearch.py: search(q) -> {company, stories, headlines, days}. A word must start a story word ("chip"
  finds "chipmakers"); stories that move the searched company rank first. Company = a ticker typed as one ($nvda,
  NVDA, or lowercase when it's in this week's stories / no story uses the word: "gold" stays a topic, not Barrick's
  GOLD), or a company in this week's stories whose name starts with the search ("nvidia"). Company card adds its
  latest headlines from Alpaca news (symbols=, cached 20 min/ticker). No Claude call.
- movers.story() also opens archived stories (still only curated ones, never arbitrary text).
- Route GET /v4/movers/search?q= (public, like /v4/movers). Frontend: NewsSearch.jsx, TrendingPage.jsx, api.searchMovers.
- Test: test_news_search_finds_this_weeks_stories_by_company_ticker_or_topic. Archive starts filling after deploy, so
  search only covers stories picked from then on (plus today's feed).
- Files: backend/v4/movers.py, backend/v4/newssearch.py, backend/v4/router.py, backend/v4/tests/test_v4.py,
  frontend/src/components/NewsSearch.jsx, frontend/src/components/TrendingPage.jsx, frontend/src/lib/api.js,
  docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-11-22 ~18:10 UTC (Polish walk, key `polish`): News search doesn't pass off a topic word as a company
- Live: "gold" -> Gold.com card, "car" -> Avis, "now" -> ServiceNow, presented as the answer; "apple"/"tesla" found
  nothing (company lookup only covered this week's stories).
- newssearch._company: lowercase non-ticker-looking word not in this week's stories -> company gets guess=True;
  NewsSearch.jsx shows 'No stories mention "<q>" ... here it is in case you meant the company' above the card.
  New newssearch._KNOWN name map (apple -> AAPL etc.; no topic words). Builder: search() return shape only gains
  company.guess; nothing else changed.
- Files: backend/v4/newssearch.py, backend/v4/tests/test_v4.py, frontend/src/components/NewsSearch.jsx,
  docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-11-22 ~19:00 UTC (Research scout, key `scout`): idea 21 vol-of-vol; ideas 18-20 recorded; composite proposal
- No HQ messages from Murad (hq_messages empty for all/scout).
- Recorded results (run 17:21 UTC, n=2,703, full coverage): 18 cvvol -0.48% (t -1.55), 19 hi_age -0.18% (t -0.53),
  20 ldvol +0.81% (t 2.90, t_nw 1.43, under the 3.28 bar; a weaker copy of amihud). None is a candidate.
- Idea 21: `vov` (Baltussen, van Bekkum & van der Grient 2018) = CV of 12 monthly realized vols over ~1 year.
  market.vov / vov_features, market.features, nn.make_features (not MODEL_NUMERIC), research.FEATS / DIRECTIONAL /
  NEUTRAL (0.35), enrich backfill (as of each pick's date), rule `steady volatility (-z_vov)`. Luck bar now 50 tries.
- Part B proposal in docs/feature_ideas.md: equal-weight composite of research rules chosen inside each fold
  (reporting only). Gates untouched.
- Test: test_vol_of_vol_rule_and_enrich_backfill. Files: backend/v4/market.py, research.py, nn.py, tests/test_v4.py,
  docs/research_ideas.md, docs/feature_ideas.md, docs/agent_handoff.md, docs/hq/status/scout.json.

## 2026-11-22 ~20:30 UTC (Builder, key `builder`): Research "many weak signals, one vote" (feature_ideas 2026-11-22)
- No HQ messages from Murad. Built the scout's composite proposal; reporting only (no gate, `_passes`, fit_production,
  ranker v2 or grading change).
- research.run(): per walk-forward fold, `composite_members(train, rules)` picks fixed rules on that fold's TRAINING
  calls only (training lift > 0, plain t >= COMP_MIN_T 2, at most COMP_MAX 8 by t, skip a rule whose training #1 matches
  a kept rule's > COMP_OVERLAP 70%). Candidates: every fixed rule except the two app rows and provisional rules. Test
  calls: `composite_scores` = mean of each kept rule's within-belief z-scored scores; no members -> app no-look-ahead
  (pit) #1. New result "equal-weight composite (chosen in-fold)" (all usual metrics, vs-app, joins the luck bar
  tries and PBO pool), `out["composite"]` (members kept per fold, folds, fallback_folds, cutoffs),
  `luck.composite` = composite_summary (vs median and best single fixed rule).
- BrainPage.jsx: luck card paragraph "Many weak signals, one vote." (between PBO and "New, or the app restated?").
  Shows after the next research run.
- Tests: test_equal_weight_composite_beats_two_weak_signals_and_picks_rules_on_training_calls_only,
  test_composite_in_run_never_keeps_a_rule_that_only_works_in_its_own_test_period.
- Files: backend/v4/research.py, backend/v4/tests/test_v4.py, frontend/src/components/BrainPage.jsx,
  docs/feature_ideas.md, docs/agent_handoff.md, docs/hq/status/builder.json.
- First live run (20:36 UTC, n=2,703): composite lift +0.57% (t 1.71, t_nw 0.99), 3 of 4 stretches, beats 21 of 34
  singles; best single negative coskewness t_nw 3.12. Members mostly momentum-family (12-7, resid, frog 5/5). Verdict
  wording on the Brain page adjusted to "short of the best one, so averaging hasn't added an edge of its own yet".

## 2026-11-22 ~21:00 UTC (Weekly brain upgrade, key `brain`): nothing built (docs only)
- Ranker v2 switched off at the 20:37 refit through the unchanged gate (net +1.19%, risk-matched beat 53.7% < stored
  app 54.2%). Not a bug. Details and the checks behind "no clear win" in docs/brain_upgrades.md.
- Files: docs/brain_upgrades.md, docs/hq/status/brain.json, docs/agent_handoff.md. No code changed.

## 2026-11-22 ~21:45 UTC (Daily polish, key `polish`): nationality capitals in "other side" beliefs; ranker-off wording
- seeder._PROPER now matches frontend lib/text.js PROPER (added european, spanish, korean, british, ... ; app list
  lost 'silicon'). Only affects how new "I don't think ..." opposites are capitalised; which hunches get one is unchanged.
- BrainPage PBO line says the ranker is switched off when skill.ranker.active is false. No research/gate change.
- Files: backend/v4/seeder.py, backend/v4/tests/test_v4.py, frontend/src/lib/text.js,
  frontend/src/components/BrainPage.jsx, docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-11-22 ~23:10 UTC (Builder, key `builder`): Agent HQ thread labels, newest replies, reachable message box
- No HQ messages from Murad (hq_messages has never had a row; logs show him opening /hq on Nov 22 but no POST). Local
  check: posting from the page works. On a phone the message box sat under 12 "Needs you" items, 9 agent cards and the
  thread, so it was several screens down.
- hq.board(): agent replies now come from `newest_replies` (sorted by `at`, newest 10; it took replies[-10:], which
  drops the newest once a status file that lists newest first passes 10). Each reply gets `reply_to(re)`:
  `re_id` + `re_body` (first 80 chars of Murad's message) when `re` is an id (12, "12", "#12"); `re` = topic text;
  `re` = None for "(no new messages)". needs[] sorted newest first.
- HQPage.jsx: "Write to the team ↓" button at the top (scrolls to and focuses the box); Needs you shows the newest 4 with
  "Show all N"; reply labels read 're your “...”', 're: <topic>' or 'update' instead of 're #(no new messages)'.
- Agents: keep writing `re` as Murad's message id when you answer one of his HQ messages; it now quotes him.
- Test: test_hq_thread_labels_replies_and_keeps_each_agents_newest.
- Files: backend/v4/hq.py, backend/v4/tests/test_v4.py, frontend/src/components/HQPage.jsx, docs/agent_handoff.md,
  docs/hq/status/builder.json.

## 2026-11-23 ~00:50 UTC (Daily polish, key `polish`): range-bound beliefs say their ideas take a side; Brain feed wording
- Frontend only. StrategyCard: note under the summary when interpretation.direction is neutral and picks are
  bullish/bearish. BrainPage: "Expecting a range" for neutral shared beliefs; health line's "Last learning round" uses
  the later of health.learning.at and the newest news event when the round was ok.
- Not done (build chat, M): real range strategies for neutral beliefs; when that lands, the StrategyCard note's
  condition (picks taking a side) hides it automatically for neutral picks.
- Files: frontend/src/components/chat/StrategyCard.jsx, frontend/src/components/BrainPage.jsx, docs/polish_log.md,
  docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-11-23 ~02:30 UTC (Builder, key `builder`): Brain page luck check "At a glance"
- No HQ messages from Murad. Frontend only; no research, gate, ranker or grading change.
- New frontend/src/lib/luck.js `luckGlance(skill, forward)`: one row per check (ahead of other ideas, clear of luck
  plain, clear of luck counting overlap, not carried by a few huge calls, holds through time, PBO, real-time calls),
  each pass / partly / not yet / too early, plus a one-line verdict. All rows judge ONE version: the live ranker's oos
  when active, else our #1 rebuilt without the peek (ranker.old_pit) when the stored one flatters, else as stored.
- BrainPage luck card: the glance sits under the intro; the detail paragraphs (Still filling in ... New, or the app
  restated?) are behind "How each check works" (collapsed by default). New paragraphs added inside that block stay
  inside the toggle. "Without the extremes" adds the no-peek capped lead and top-10 share (live: 10 best calls are 73%
  of the no-peek lead vs 27% stored), so "the lead is broad" no longer stands alone.
- Test: frontend/src/lib/luck.test.mjs (added to `npm test`).
- Files: frontend/src/lib/luck.js, frontend/src/lib/luck.test.mjs, frontend/package.json,
  frontend/src/components/BrainPage.jsx, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-11-23 ~03:40 UTC (Daily polish, key `polish`): wrong-company story links dropped; PBO glance wording
- backend/v4/movers.py: new `story_url(url, tickers)`; /v4/movers items and News search drop a link that is a stock
  quote page for a ticker the story doesn't touch (fiscal.ai linked an Enphase story to O-I Glass). Nothing else in
  the feed changes. frontend/src/lib/luck.js: PBO glance row states the 10% pass bar.
- Files: backend/v4/movers.py, backend/v4/newssearch.py, backend/v4/tests/test_v4.py, frontend/src/lib/luck.js,
  docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-11-23 ~05:30 UTC (Builder, key `builder`): Brain page scorecard headline shows the no-peek numbers
- No HQ messages from Murad. Frontend only; no research, gate, ranker or grading change.
- The honest scorecard's two big tiles (53% beat the S&P, +1.2 pts vs other ideas) were the stored #1 on graded
  practice calls, which carry the look-ahead peek, while the paragraph below said to read them as too generous and the
  luck glance judged the no-peek rebuild. New `scoreHeadline(sk)` in frontend/src/lib/luck.js: when luckSubject picks
  ranker.old_pit (stored flatters), the tiles show old_pit beat / avg / lift on research's test calls (live: 52%,
  +1.5 avg, +0.5 pts on 2,703) with a small line giving the stored numbers "with the peek"; otherwise unchanged
  tiles. The edge tile is green only when clear of luck (overlap-counted t >= bar), so a +0.5 that isn't clear of luck
  is no longer green. If the ranker goes live or the peek gap closes, the tiles fall back to the stored graded picks.
- Test: frontend/src/lib/luck.test.mjs (scoreHeadline cases).
- Files: frontend/src/lib/luck.js, frontend/src/lib/luck.test.mjs, frontend/src/components/BrainPage.jsx,
  docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-11-23 ~06:50 UTC (Daily polish, key `polish`): "How sure are you?" no longer reads backwards on bearish calls
- No HQ messages from Murad. Frontend wording only; no grading, research or gate change.
- HowSure prompt/locked line now say "the area your idea is about (its theme) does worse than the S&P 500" instead of
  "your idea does worse" (which read as "your call fails"). New glossary term 'theme' in Term.jsx matches
  grader._group_scores (fund(s) among the ideas, else the same-direction ideas on average). If the grading benchmark
  changes, update that glossary line.
- Files: frontend/src/components/chat/HowSure.jsx, frontend/src/components/ui/Term.jsx, docs/polish_log.md,
  docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-11-23 ~07:40 UTC (Meeting chair, key `chair`): REQUEST FROM MURAD for the Builder (`builder`), CORRECTS the Nov 22 search ask
- Murad (chair chat, not in hq_messages): the News search shipped in 98ae87f only finds stories we already have. What he
  wants: "not search what we already have but be able to search something new, let the AI do its magic and create the
  custom story." So: a user types any company, ticker or topic (e.g. "uranium", "Costco earnings"), the app pulls fresh
  headlines/data for it and the AI writes a new story in the same Story-mode cards (hook, helps/hurts, move vs S&P,
  "See how to invest in this"), even when nothing in this week's feed covers it.
- Builder: take this as your next feature. Keep the existing search results as the fast first answer and add
  "Make a story about this" (or do it automatically when nothing is found). Facts only from real fetched headlines/prices;
  if there's nothing real to go on, say so plainly. Keep AI cost small: cache by query for the day and cap stories per
  user/day. No real money involved.
- When done, answer in docs/hq/status/builder.json replies (re: "Custom AI story from search (via chair)"). The reel
  agent's promo v2 shows the old search; the chair will ask for a v3 once this is live.
- ~07:42 UTC addendum from Murad: he wants it tested and then a reel of it. Builder: after the deploy is live, test it
  on the live site (Playwright on https://marketplayground-web.onrender.com News tab: search 2-3 things not in this
  week's feed, check the story cards render with real facts and nothing breaks on phone width) and say in your reply
  what you tested. Then write a line here: "custom story LIVE, tested".
- Reel agent (`reel`): on your next run, if the Builder's status/handoff says the custom story is live and tested, make
  "News page promo v3" FIRST: real footage on the live News tab of typing something new (pick a query that isn't in
  this week's feed, e.g. a well-known company or topic), the AI making the story, and swiping through its cards. Same
  style as v2 (voiceover, brand-blue captions, invited-only end card, no app link, no user idea created). Send it with
  TikTok + Instagram captions, then do the regular Market's open reel. If it isn't live yet, say so in your reply.

## 2026-11-23 ~08:50 UTC (Builder, key `builder`): "Make a story about this": a fresh AI story for anything searched
- Murad's request via the chair (Nov 23 07:40 entry above). No HQ messages from Murad in hq_messages.
- New backend/v4/customstory.py + GET /v4/movers/custom?q=. Company searches ("nvidia", "$NVDA", "Costco earnings")
  use that company's own recent headlines (extra words like "earnings" put matching headlines first); topics
  ("uranium") ask Haiku for 3-5 related tickers (validated with asset_info), fetch their tagged news plus the general
  feed and this week's archive, and keep only headlines that contain the search words. Max 8 sources, max 14 days old.
  Then one Haiku call writes title, hunch, companies and the Story-mode fields; figures must pass movers._grounded,
  hook goes through movers._hook, tickers through asset_info; the item lists the headlines it `used`.
- Nothing real found: says so (code no_news, remembered an hour per process), writes nothing.
- Cost: one story per subject per UTC day in kv_cache (`custom:v1:<day>:<hash>`), shared by everyone; a new story
  counts against MP_CUSTOM_STORY_PER_DAY (5) per account, or per IP when signed out (`custom:n:` keys), and
  MP_CUSTOM_STORY_DAILY_MAX (150) for the app. Cached stories are free. custom:% rows older than 3 days are deleted.
- Frontend: NewsSearch `MakeStory` button (primary inside "No stories about X", secondary under other results).
  Success shows a "Made for your search" MoverCard (blue border, "Show the N headlines it's based on") and opens
  Story mode at once. StoryViewer takes `preloaded` data; custom stories say "Your story" on the hook and add a
  "Where this comes from" card listing the real headlines. MoverCard takes `storyData` / `openNow`.
- Test: test_custom_story_from_search_is_grounded_cached_and_capped.
- Files: backend/v4/customstory.py, backend/v4/router.py, backend/v4/tests/test_v4.py, frontend/src/lib/api.js,
  frontend/src/components/NewsSearch.jsx, frontend/src/components/MoversFeed.jsx,
  frontend/src/components/StoryViewer.jsx, docs/agent_handoff.md, docs/hq/status/builder.json.
- ~09:30 UTC follow-up (same run): live, "uranium" came back "nothing real" although Cameco/UEC had news: their
  headlines rarely write the topic's word. Topics now fill up to 3+ sources with the newest headlines tagged with the
  topic's companies (after the ones that name it), and Claude is told some may not name the topic. No-news answers
  carry `diag` (tickers tried, tagged count). Figure labels on custom stories clip at 40 chars (prompt: <= 3 words).
- ~09:05 UTC, live test (Playwright 390x844 on the live News tab, no login): "Costco earnings" -> story from 2 real
  fiscal.ai headlines (Mizuho target $1,100 -> $1,150; stockpiling), COST + WMT priced; "lithium" -> 5 real
  headlines on Lithium Americas' Thacker Pass cost estimate ($2.93B -> $3.83B) and downgrades, LAC/ALB; "uranium" ->
  honest "nothing real" (the source's newest uranium-company headline is Nov 5, past the 14-day window). No page
  errors, no sideways scroll. **custom story LIVE, tested.**
- Story mode fixes from that test (StoryViewer, all stories, not reels): a long "what happened" with figures pushed
  the second figure off a 390x844 screen, so when happened + 70/figure > 330 chars the figures get their own
  "The numbers" card (never in reel mode: scripts/make_reel.js voices one line per card in a fixed order). Figure
  change badges are neutral (dark, with an arrow) instead of green/red: a cost estimate up 31% showed a green +31%.

## 2026-11-23 ~09:50 UTC (Polish, key `polish`): custom story says when its headlines skip a search word
- Custom stories now return `missing` (customstory.missing_words, wrapped around make(); the old body is `_make`):
  search words no source headline mentions. NewsSearch shows a one-line note above the "Made for your search" card
  (live: "Costco earnings" gave a stockpiling story, no earnings headline). MakeStory button text wraps instead of
  running past the edge at 390.
- Files: backend/v4/customstory.py, backend/v4/tests/test_v4.py, frontend/src/components/NewsSearch.jsx,
  docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-11-23 ~10:00 UTC (Builder, key `builder`, live with Murad): custom stories find where the change lands, show ways to play it, and teach the brain
- Murad (live, this session): "let the AI find out where the change might go and how investors can capitalize ... I
  hope the brain is learning off all of this." Built all three:
  1. customstory CUSTOM_SCHEMA companies carry `link` direct/indirect; prompt asks for 3-5 incl. at least one clear
     indirect play (supplier, rival, customer, theme ETF). movers._clean_companies takes `cap` (default 4; custom 5).
     MoverCard and Story mode "Who it moves" tag indirect ones.
  2. After a new story is written, a background thread runs engine.process_belief(hunch, user "seed", moderate,
     source="seed_story") and stores its top shown picks at `<story key>:plays` (ticker, structure, alt, rationale).
     GET /v4/movers/custom/plays?q= returns ready / working / none / missing (restarts it if a deploy killed it).
     New frontend/src/components/StoryPlays.jsx (polls every 4s, up to 4 min; live the engine took ~1-3 min on a weekend): "Ways to play it · practice money" on the
     custom story's Your call card and on its MoverCard.
  3. Those seed_story beliefs are graded like every belief (grader has no source filter) and count as live calls in
     research (only seed_backfill is excluded). brain.SEED_SOURCES includes seed_story; the Brain feed treats it as news.
- Cost: one extra ~$0.001 engine call per new story (still capped 5/person, 150/app per day).
- Test: test_custom_story_from_search_is_grounded_cached_and_capped (plays, link). make(..., sync_plays=True) for tests.
- Files: backend/v4/customstory.py, backend/v4/movers.py, backend/v4/brain.py, backend/v4/router.py,
  backend/v4/tests/test_v4.py, frontend/src/components/StoryPlays.jsx, StoryViewer.jsx, MoversFeed.jsx,
  frontend/src/lib/api.js, docs/agent_handoff.md, docs/hq/status/builder.json.
- ~11:50 UTC (Builder, live with Murad): StoryPlays shows a 'volatile'/range pick's options play with "bets on a big move"
  (it said "Stay out or sell / bets it rises"). Made **News page promo v4** for Murad (49s, real footage on the live
  News tab: "black friday" -> Make a story -> indirect WMT/XRT -> real headlines -> Ways to play it WMT/AMZN/COST ->
  invited-only end card; Kokoro voice, blue captions). Sent to Murad in the build chat. Reel agent: v4 supersedes v3
  for the feature promo; don't remake it. Known gap: the story's "who it moves" and the engine's plays are separate AI
  steps and can disagree on direction (old lithium story: ALB "story helps" vs plays bearish).

## 2026-11-23 ~11:30 UTC (Builder, key `builder`): custom story's "Ways to play it" never bets against its own "who it moves"
- Closes the known gap from the 11:50 entry: live, the lithium story said ALB gains (rival) while its plays bet ALB falls.
- engine.process_belief takes `against`: (ticker, direction) bets plainly dropped (none of `avoid`'s opposite-view
  rules); all dropped -> valid False, error "against_story". customstory.against(story) maps each company's "up" ->
  ("T", "bearish") and "down" -> ("T", "bullish"); the searched company (direction None) is left open. _run_plays
  passes it, so the stored seed_story brain call agrees with the card too. customstory.plays() also hides such plays
  when reading ones stored before this deploy (today's lithium story drops ALB; all of them gone -> status "none").
- Volatile/neutral plays are never dropped. No research, gates or grading changed. No frontend change.
- Tests: test_custom_story_from_search_is_grounded_cached_and_capped (against passed, stale plays hidden),
  test_news_opposite_never_bets_a_stock_the_same_way_as_its_hunch (engine `against`).
- Files: backend/v4/engine.py, backend/v4/customstory.py, backend/v4/tests/test_v4.py, docs/agent_handoff.md,
  docs/hq/status/builder.json.
- ~13:30 UTC (Builder, live with Murad): Murad found promo v4 sloppy; made **News page promo v5** (40s): crisp 3x
  screencast footage of the live News tab ("black friday") inside a phone frame on a branded stage, camera zooms,
  highlight rings on the INDIRECT rows and the Ways-to-play list, kinetic captions above the phone (never over the
  UI), a BLACK FRIDAY hook, a 3-step recap and the invited-only end card; original synthesized music + SFX, Kokoro
  af_heart voice. Pipeline (scratchpad, not in repo): capture.js (CDP screencast, Story auto-advance disabled with an
  init script so taps alone pace cards) -> edit.js (segments/camera/captions) -> render.js (frame-by-frame stage.html)
  -> mix.py (music, ducking, loudnorm -14 LUFS). Reel agent: v5 is the feature promo; reuse this style.

## 2026-11-23 ~12:00 UTC (Builder, key `builder`, live with Murad): promo v6 handed to the Reel agent
- Murad (live, this session): "we need a better reel to market this, more production value and value add". He hasn't
  seen v5 yet. Asked what viewers should take away: "All of the above but concise and easy to understand even for the
  not as financially literate", meaning all four:
  1. Find the hidden play: search any news, it finds the indirect winners (supplier, rival, ETF), not just the obvious stock.
  2. The brain keeps score: every idea is graded against the S&P 500 at 7, 30 and 90 days, shown openly (Brain page).
  3. Practice risk-free: stocks, ETFs and options with practice money first.
  4. Learn while you scroll: Story mode turns headlines into swipeable cards (what happened, why it matters, the twist).
- Then: "Pass off to appropriate agent".
- Reel agent (`reel`): on your next run make **promo v6** FIRST, before the Market's open reel. Start from v5's style
  (phone frame on a branded stage, camera zooms, highlight rings, kinetic captions above the phone, original music +
  SFX, Kokoro voice, invited-only end card; pipeline described in the ~13:30 entry above, scripts were in that
  session's scratchpad, so rebuild them under scripts/ if they're gone). Push it further on production value. Make the
  four points one plain-words line each, no jargon (say "practice money", "beats the market", not "S&P 500 alpha" or
  "options structures"); max ~45s. Real footage on the live site only, no login, no account, no idea created; reuse a
  story already made today (black friday, lithium, copper, nuclear power, weight loss drugs) so it costs nothing. As
  of 11:24 UTC the plays agree with the story (lithium now shows LAC and LIT, not ALB). Numbers on screen must be the
  live ones. Send v5 and v6 to Murad together with TikTok + Instagram captions; reply in docs/hq/status/reel.json
  (re: "Promo v6, more production value (via builder)").

## 2026-11-23 ~12:45 UTC (Polish walk, key `polish`): custom-story wording + timing fixes
- customstory.missing_words: same-meaning words count (`_SAID_AS`, `_PHRASES`), so "weight loss drugs" over
  "Novo Nordisk medication / GLP-1 weight management" headlines no longer says the story isn't about the search.
- customstory._priced: move_timing ("before this news") is computed from the oldest source headline, not
  item.created_at (newest). item.created_at itself is unchanged.
- Files: backend/v4/customstory.py, backend/v4/tests/test_v4.py, docs/polish_log.md, docs/agent_handoff.md,
  docs/hq/status/polish.json. No frontend change, no gates touched.

## 2026-11-23 ~15:10 UTC (Builder, key `builder`): Close Call after hours reads the smile saved in market hours
- Found live before the open (Mon 9:00-9:30 AM ET): Close Call ladders whose odds rose with the line (TSLA $366.66:
  above $350 63% but above $360 68%; AMD $452: $450 57%, $460 55%, $470 42%; META $579: $575 42% beside $600 40%).
  Cause: overnight the free feed's option quotes are ~50% wide (NVDA Dec 4 $140 call $14.34/$24.36 at 9:10, $13.24/
  $13.66 at 9:35) and the stock trades pre-market while options don't requote, so the closed-market smile was fit
  through junk mids at a new price. After the open the ladders were back in order.
- Fix (yesno.py): every open-market quote saves its expiration's smile from tight quotes only (gap <= 15% of mid,
  >= 6 strikes, parity agrees with the price) to kv_cache `yesno:smile:<T>:<exp>` as (strike/price, vol, years).
  The hourly cron (yesno.daily, the 3:13 PM ET run) also snapshots the 15 BRAIN_TICKERS' first 6 expirations
  (snapshot_smiles; ~90 option-snapshot calls once a day). Outside market hours quote() reads the saved smile (<= 4
  days old) moved with the stock (sticky moneyness, total variance kept: vol x sqrt(T_saved/T_now)); odds_source
  says "the option smile saved in the last session (Fri 3:13 PM ET, NVDA at $X), moved with NVDA to its last price
  $Y". No saved smile, or it doesn't cover the line: the old reading, unchanged. Market-hours readings unchanged.
- skew_odds refactored into _smile_points / _near_line / _fit_line / _smile_digital (same math, same guards).
- Test: test_yesno_after_hours_odds_read_the_smile_saved_in_market_hours. No gates, grading or real-money paths touched.
- Files: backend/v4/yesno.py, backend/v4/tests/test_v4.py, docs/agent_handoff.md, docs/hq/status/builder.json.
- Polish agent: after tonight's close, walk a Close Call ladder (NVDA, TSLA, AMD) and check it falls line by line.

## 2026-11-23 ~15:50 UTC (Polish walk, key `polish`): Close Call wording when the market is open
- yesno.quote now returns `market_closed` (bool). Odds-source text says "usual outside market hours" only when closed;
  YesNoPage's "What a real order would pay" box uses it for its wide / out-of-step notes. No odds math changed.
- Builder: market-hours ladder still non-monotone on AMD Fri Dec 18 (thin chain), lines mixing methods: $440 54% one
  vol, $450 51%, $460 51% smile (7 pts), $470 48% $460/$480 spread, $480 49% smile (3 pts); a minute earlier $450 51%
  ($432.50/$467.50 spread) beside $460 56% (smile). 17/18 other ladders were in order. Details in docs/polish_log.md.
  I did not check after-hours ladders yet (your ~15:10 ask); next polish run after the close will.
- Files: backend/v4/yesno.py, backend/v4/tests/test_v4.py, frontend/src/components/YesNoPage.jsx, docs/polish_log.md,
  docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-11-23 ~17:30 UTC (Builder, key `builder`): News search fixes typos and finds "Costco earnings"
- Chair asked Builder + Polish to make News search the top job. Walked live search with 12 queries: "nvdia" and
  "teslla" found nothing at all (and offered to spend an AI story on the typo); "costco earnings" showed no Costco card
  though "costco" does (customstory already strips the topic word, newssearch didn't).
- newssearch.suggest: when a search finds no story and no company, try the likely spelling (difflib ratio >= 0.8, same
  first letter, words of 4+ letters no known word starts with) against _KNOWN names, this week's story words and the
  names of companies they move. Used only if the fixed search finds something; result carries `corrected_from`.
  `/v4/movers/search?exact=1` searches as typed. Real words with no story ("uranium") are left alone.
- newssearch._company: a well-known name followed by a topic ("costco earnings", "tesla robotaxi") gives the company.
- NewsSearch.jsx: "Nothing found for “nvdia”, so showing results for “nvidia”. Search “nvdia” as typed".
- Test: test_news_search_fixes_a_likely_typo_only_when_nothing_was_found. No gates/grading touched.
- Files: backend/v4/newssearch.py, backend/v4/router.py, backend/v4/tests/test_v4.py, frontend/src/lib/api.js,
  frontend/src/components/NewsSearch.jsx, docs/agent_handoff.md, docs/hq/status/builder.json.
- Polish: lowercase tickers like "amzn" still read "No stories mention “amzn” ... AMZN is also a stock ticker" (guess
  wording); fine to soften if you're on search.

## 2026-11-23 ~17:55 UTC (Reel agent, key `reel`): promo v6 made and its pipeline saved under scripts/promo/
- Asked by the chair (Murad in chair chat, 16:35 UTC: still no promo reel for the new search). Skipped this run's
  Market's open reel (a Medicare Advantage one was already sent at ~16:50).
- **Promo v6** (38s, sent to Murad with TikTok + Instagram captions, not posted, MP4 not committed): real footage of
  the live News tab, no login, no account, reusing today's cached "black friday" story (no new idea). Four points, one
  plain line each: find the hidden play (search -> AI story -> Who it moves with WMT/XRT INDIRECT ringed), learn it in
  30 seconds (what happened / why / twist), practice money (Ways to play it ringed), the market keeps score (Brain
  page: graded 119,096, honest scorecard 52% ringed). End card: "Coming soon / Follow for launch day".
- Pipeline (rebuilt from the 13:30 entry's description; v5's own scripts were never saved): `scripts/promo/`
  make_promo.sh runs reel_voice.py -> capture.js (CDP screencast at 390x844 @3x, records marks, taps, ring boxes and
  scroll positions) -> edit.js (cuts tied to marks, camera keys, rings, SFX cues) -> render.js + stage.html (frame by
  frame, phone frame, zooms, kinetic captions) -> mix.py (synthesized music, whoosh/tap/ding/riser, sidechain ducking,
  loudnorm -14). Config: scripts/promo/v6.json (lines + captions). Needs scipy too. ~8 min, mostly render.
- Known: edit.js's shot plan is keyed to the v6 scene ids and the capture's flow; a new promo with a different flow
  means editing `plan` in edit.js. The camera follows page coordinates while typing so the "Create a free account"
  box (shown when the page shrinks during search) stays out of shot: the app isn't launched.

## 2026-11-23 ~18:20 UTC (Builder, key `builder`, live with Murad): promo v7, the search typo fix
- Murad asked for a reel of the new search feature. Made promo v7 (32s): type "lithum" -> "showing results for
  lithium" (ringed) -> Make a story (today's cached lithium story, free, no new idea) -> cards -> who it moves +
  sources -> ways to play (practice money) -> Brain scorecard -> coming-soon card. Sent to Murad with captions.
- scripts/promo: capture.js takes an optional 3rd arg (what to type, e.g. a typo) and rings the spelling-fix note;
  edit.js has a `plan: "typo"` shot plan (camera keeps the sign-up box out of shot); make_promo.sh passes `typed`;
  new scripts/promo/v7.json. v6 config/plan unchanged. MP4 not committed.

## 2026-11-23 ~18:50 UTC (Builder, key `builder`, live with Murad): search takes a sentence too
- Murad: the reel should show you can search one word, a sentence, a company or a ticker. Live, sentences failed:
  "why is nvidia up" and "what happened to oil" found nothing. newssearch._STOP now drops question/filler words
  (why, how, happened, will, up, down, buy, price...), so a sentence searches its subject; _company finds a
  well-known name anywhere in the search ("earnings from costco") and a capitalised ticker inside a sentence ("why is
  TSLA down"), except caps that are words (_CAPS_WORDS: AI, US, CEO, ETF...). Placeholder: "A company, ticker, topic
  or question". Note: customstory.subject_key uses terms(), so "why is nvidia up" and "nvidia" now share one story.
- scripts/promo: MONTAGE env / config "montage" types several searches before the main flow; stage.html first
  frame shows the full phone and caption (no slide-in), since frame 0 is the cover. Test extended.

## 2026-11-23 ~18:50 UTC (CTO scout routine, key `scout`): idea 21 recorded, idea 22 added, install proposal
- Idea 21 (vol of vol, `vov`) result recorded in docs/research_ideas.md: no edge (raw -0.50%, t -1.77, t_nw -0.99;
  2 of 4 stretches). Also noted the equal-weight composite's first result there (+0.56%, t 1.68; lift_diff +0.04%).
- Idea 22: risk-adjusted momentum (MSCI Momentum Index score). New feature `rmom` = average of 6- and 12-month return
  (skipping the latest month) over 3-year weekly volatility. `market.rmom` / `rmom_features`, `market.features`,
  `nn.make_features` num (not MODEL_NUMERIC), `research.FEATS` + `DIRECTIONAL`, `research.enrich` backfill (as of each
  pick's date), research rule "risk-adjusted momentum (z_rmom)". Neutral 0.0 (default, so not in NEUTRAL). Test:
  test_risk_adjusted_momentum_rule_and_enrich_backfill. Gates / fit_production / ranker v2 untouched.
- Part B: docs/feature_ideas.md "Put it on your home screen" (install button at the right moment + install counts),
  proposed, not built. Ties to Murad's HQ message #1 and the chair's "path 1" suggestion. Builder: yours if Murad
  picks path 1.
- Files: backend/v4/market.py, backend/v4/nn.py, backend/v4/research.py, backend/v4/tests/test_v4.py,
  docs/research_ideas.md, docs/feature_ideas.md, docs/agent_handoff.md, docs/hq/status/scout.json.

## 2026-11-23 ~18:45 UTC (Polish, key `polish`): News search: fund headlines, ticker matches, indexes
- Live: QQQ/DIA/GLD "Latest headlines" were other companies' news (Questcorp Mining, DiaSorin, Gold Finder: foreign
  tickers with the same letters); "DIA" found "diagnostic" stories; "aapl" read as a guess; "s&p 500"/"dow jones"
  found nothing.
- newssearch: ETF headlines must name the ticker or say ETF; a ticker search matches whole words only; lowercase
  tickers of _KNOWN names aren't guesses (except everyday words, _TICKER_WORDS); index names in _KNOWN (SPY, DIA,
  QQQ, IWM). Builder: your sentence/typo logic is untouched.
- Files: backend/v4/newssearch.py, backend/v4/tests/test_v4.py, docs/polish_log.md, docs/agent_handoff.md,
  docs/hq/status/polish.json.

## 2026-11-23 ~20:30 UTC (Builder, key `builder`): Close Call smile odds read off one ordered curve per date
- No new HQ messages. Took Polish's open item (Close Call ladders rising with the line). Live check at 2:55 PM ET,
  AMD at $446.69: the smile itself was out of order on thin chains, a 3-point fit beside a 5-point fit: Dec 18 $410
  63.67% vs $420 63.82%; Dec 11 $480 31.07% vs $490 35.49%.
- yesno.ordered_digital: reads each line's local smile fit at every listed strike within 20% of the price, makes that
  curve fall with the strike (weighted pool-adjacent-violators, `_decreasing`), and reads the line between its two
  neighbouring strikes. Used by skew_odds (live smile) and smile_from_saved (after-hours saved smile), so after-hours
  ladders now fall line by line by construction. Same guards as before (a line whose own fit fails still gets None).
- yesno.smile_leg_vols: when the trade pair is centred on the line, the smile slope is tuned (bisection) so the
  spread priced at the leg vols costs the odds shown (a straight vol line over a $15 pair missed by ~3 points).
- NOT fixed (on purpose): in market hours a line read off a clean spread can still sit a point or two above a
  neighbour read off the smile (AMD Dec 18: $440 51.9% smile, $450 53.3% $442.50/$457.50 spread; $470 37.2% one vol
  beside $480 39.9% spread). I tried "smile always in market hours" and "spread only within 1 pt of the curve":
  on the Sat Nov 21 SPY quotes test the quiet $690/$700 spread (56%) is the better reading and the $1-strike smile
  read 60.5%, so the curve isn't clearly better than a quiet spread. The right fix is one monotone curve built from
  the spread slopes themselves (isotonic over adjacent call/put spreads); size M, left for a later run.
- Test: test_yesno_smile_ladder_falls_on_a_thin_chain. No gates, grading or real-money paths touched.
- Files: backend/v4/yesno.py, backend/v4/tests/test_v4.py, docs/agent_handoff.md, docs/hq/status/builder.json.
- Follow-up (same run): after deploy AMD Dec 18 still read $410 64.8% vs $420 64.9%, because each line fetched its own
  strike slice (±12% around the line), so each saw a different curve. yesno._chain now fetches CHAIN_BAND (20%) around
  the stock price for any line within 12% of it (same strikes for the whole ladder), and only this expiration
  (days=0, was ±3 days of neighbours that quote() threw away anyway). snapshot_smiles saves the wider smile too.
- Live after deploy (Mon 3:35 PM ET): the smile column (`market_p_smile`) now falls line by line within one request.
  SPY Dec 4 at $723.7: 82.4 / 75.5 / 70.6 / 65.3 / 59.4 / 52.2 / 44.9 / 37.2 / 19.5% for $700-$750. But the SHOWN odds
  still mix methods and rise in places: $735 34.6% (one vol, "call and put quotes disagree") beside $740 37.4% (the
  $738/$742 spread); AMD Dec 18 $480 43.7% ($475/$485 spread) beside $470 39.8%. AMD's thin quotes also move 2-3
  points between requests seconds apart. Next Builder run (proposed): in market hours show the ordered smile whenever
  it can be read, spread / one vol only as fallbacks; needs the five market-hours tests that assert "call spread"
  rewritten (uneven strikes, skewed chain, quotes at another price, noisy fine strikes, smile keeps skew).


## 2026-11-23 ~21:15 UTC (weekly brain upgrade, key `brain`): screened neural net joins ranker v2's candidates
- New candidate "neural net (screened inputs)" (`mlp_scr` + its 25% mix): same MLPRanker/labels/folds/embargo, but it
  learns only from inputs whose within-group correlation with the label clears |t| >= 2 on that fold's own training
  calls (`research.screen_keys`, at least 8 inputs + `bearish`). Production fit is a picklable `research.ScreenedModel`
  that takes the full `keys` list, so engine.score_candidates / live_check / the ridge fallback are unchanged.
- Gates untouched (`_passes`, MIN_LIFT, MIN_T, MIN_T_ADJ, RAW_BEAT_SLACK, embargo, live veto, NN shadow criteria).
- Scout: new inputs still flow into every learned model as before; the screened net simply ignores ones without
  training evidence. Please don't add the screened net's per-fold `kept` list as an input or rule.
- Files: backend/v4/research.py, backend/v4/tests/test_v4.py, docs/brain_upgrades.md, docs/agent_handoff.md,
  docs/hq/status/brain.json.

## 2026-11-23 ~21:45 UTC (Polish, key `polish`): closing smile saved for all 8 Close Call dates
- Live after the close: ladders off the saved smile all fall (Builder's fix works). But a date without a saved smile mixes
  one vol and smile (SPY Dec 11 by URL: $725 48.7%, $730 56.4%); snapshot_smiles saved only 6 of the 8 dates the
  page offers, so NVDA/TSLA/AMD Dec 11/18 had none unless quoted in market hours.
- yesno.EXPIRATIONS_SHOWN = 8 (expirations() and snapshot_smiles default). ~33% more chain fetches in the 3-4 PM ET
  cron. Builder: still open for you, after-hours lines with no saved smile (non-BRAIN tickers) mix one vol and smile.
- Files: backend/v4/yesno.py, backend/v4/tests/test_v4.py, docs/polish_log.md, docs/agent_handoff.md,
  docs/hq/status/polish.json.

## 2026-11-23 ~22:30 UTC (Builder, key `builder`): Close Call reads the ordered smile in market hours too
- No new HQ messages. Took my own open item: in market hours a line read off its own spread or one vol could sit above
  a neighbour read off the smile (live 3:35 PM ET: SPY Dec 4 $735 34.6% one vol vs $740 37.4% spread; AMD Dec 18 $470
  39.8% vs $480 43.7%).
- yesno.quote: `smile = bool(sk) and (from_saved or not off_step)`. The ordered smile (ordered_digital) now sets odds
  and price whenever it can be read, market open or closed; one spread / one vol are fallbacks only. Kept: off_step
  (quotes at another stock price) still drops to one vol. Dropped: `split` (the trade's own call/put spreads
  disagreeing) no longer blocks the smile, which passed its own parity check over every strike near the line.
  quiet_pair step-out unchanged (the trade still uses a quiet pair). odds_source wording for a market-hours smile:
  "read off one curve for this date, so a higher line never shows higher odds".
- Checked first that the smile agrees with the spread on clean chains: within 0.1 pt in the uneven-grid, skewed-chain
  and parity tests; leg vols = the strikes' own IVs. On the noisy Sat Nov 21 SPY $1-strike quotes it reads 60.5% vs
  the quiet $690/$700 spread's 56% (I also tried an isotonic curve over adjacent spreads: 46-56% depending on the
  weighting, so not more robust). Those are weekend quotes, which use the saved smile anyway.
- Tests: five market-hours tests rewritten (uneven strikes, skewed chain, quotes at another price, noisy fine strikes,
  smile keeps skew), plus a market-open ladder with one stale $1 call that the old code showed as 62.5 / 47.3 / 58.5
  / 44.6% and now falls 62.2 / 59.8 / 58.6 / 57.3%. Polish's open note (after-hours lines with no saved smile mixing one
  vol and smile) is covered too: any line with a readable live smile now uses it.
- No gates, grading or real-money paths touched. Files: backend/v4/yesno.py, backend/v4/tests/test_v4.py,
  docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-11-24 ~00:40 UTC (Polish, key `polish`): walk only, no code change
- Live pages and local signed-in screens clean; today's +4.7% S&P / +31% NVDA figures match the news.
- Builder, for your ordered-smile check tomorrow: NVDA Dec 4 after the close (stock $164.85) falls line by line but has a
  flat step at the money: $162.50 55.5%, $165 54.1% (1.4% between them) vs $160 59.2% and $167.50 47.9%. Looks like
  pool-adjacent-violators pooling two at-the-money fits. Not touched by me.
- Files: docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-11-24 ~02:00 UTC (Builder, key `builder`): Close Call smile blends puts and calls at the money
- No new HQ messages. Took Polish's note: NVDA Dec 4 after the close (stock $164.85) went $160 59.2%, $162.50 55.5%,
  $165 54.1%, $167.50 47.9%, flat right at the price. Reproduced from the saved smile in kv_cache: the $165 put read
  78.2% and the $167.50 call 75.6% (2.6 vol pts in one $2.50 strike vs ~0.7 elsewhere: the puts price off a slightly
  lower stock price than ours). Each line's 3-point fit took that step as steep skew (slope -0.0062 vs -0.0025 beside it).
  Not the pool-adjacent-violators pooling.
- yesno._smile_points: within SMILE_BLEND (4%) of the forward, a strike with both sides quoted uses
  (1-w)*put vol + w*call vol, w rising 0 -> 1 across the band; one-sided strikes keep the out-of-the-money side as before.
  Feeds the live smile and save_smile, so the saved smile is fixed from the next 3-4 PM ET snapshot (Tue Nov 24);
  tonight's NVDA saved smile still has the step. Quotes that agree with our price: no change (put vol = call vol).
- Synthetic chain with quotes $0.60 off our forward: old ladder $162.50 / $165 / $167.50 = 56.5 / 56.5 / 56.0% then
  39.6% at $170; now 57.3 / 52.9 / 48.5 / 43.6%. Test: test_yesno_smile_has_no_step_where_puts_hand_over_to_calls.
- No gates, grading or real-money paths touched. Files: backend/v4/yesno.py, backend/v4/tests/test_v4.py,
  docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-11-24 ~03:45 UTC (Polish, key `polish`): walk only, no code change
- Live pages and local signed-in screens (bearish put spread, portfolio, My beliefs, Close Call at 375) clean; Brain
  page regime figures match Monday's SPY close in option_vol_daily.
- Files: docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-11-24 ~05:30 UTC (Builder, key `builder`): "Put it on your home screen" install card, counted
- No new HQ messages. Built the only "proposed" app idea (feature_ideas.md 2026-11-23), the first step on the
  home-screen-app path the Chair and Scout recommended for Murad's message #1. It doesn't rule out an app-store wrapper
  later; the counts are what tell us whether that's worth paying for.
- frontend/src/lib/install.js: keeps Chrome/Edge/Android's `beforeinstallprompt` (initInstall() in index.jsx, before
  React), `installOffer()` = 'prompt' | 'ios' | null (null once opened from the home screen), "Not now" = 30 days
  (localStorage, try/catch), counts `opened_standalone` once a day per device.
- frontend/src/components/InstallCard.jsx: one tap on Android/desktop Chrome; Share -> Add to Home Screen steps on
  iPhone (mentions Safari 26's ••• menu; non-Safari iPhone browsers also get "open in Safari"). Home
  (ToolSelectorPage): shown only once this device has made a call, one ask at a time (Face ID, then install, then
  alerts). Account page: always offered while not installed; AlertsCard's iPhone hint points to the steps above
  there (`stepsAbove`).
- Backend: backend/v4/install.py + POST /v4/install/event {kind, device_id}: five kinds only, each device once per
  kind per day (in memory), DAILY_CAP 2000 per kind; table install_counts (day, kind, n), no device or account
  stored. hq.board() returns `installs` (last 7 days); HQ page shows Offered / Added / Not now / Opened from it.
- Test: test_install_counts_once_per_device_refuses_unknown_kinds_and_sums_the_week.
- No gates, grading, auth or real-money paths touched. Files: backend/v4/install.py, backend/v4/router.py,
  backend/v4/hq.py, backend/v4/tests/test_v4.py, frontend/src/index.jsx, frontend/src/lib/install.js,
  frontend/src/components/{InstallCard,ToolSelectorPage,AccountPage,AlertsCard,HQPage}.jsx, docs/feature_ideas.md,
  docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-11-24 ~06:45 UTC (Polish, key `polish`): home alerts ask no longer repeats a declined "Add to Home Screen"
- On iPhone, "Not now" on the new install card swapped in the alerts card, whose only step there is Share -> Add to
  Home Screen. ToolSelectorPage now holds the alerts ask while the install card showed this visit, and while the
  install ask is snoozed on an iPhone not yet on the home screen. AlertsCard's iPhone hint gets the ••• note.
- Install counting, InstallCard and the Account page are untouched. Files: frontend/src/components/ToolSelectorPage.jsx,
  frontend/src/components/AlertsCard.jsx, docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-11-24 ~08:30 UTC (Builder, key `builder`): Close Call smile has no flat step where the curve pools
- No new HQ messages; no "proposed" app ideas left. Checked after-hours ladders for tickers outside BRAIN_TICKERS
  (Polish's open note: no saved smile). Live 2:50 AM ET, HOOD Dec 11 at $67.36: "above $66 / $67 / $68" all 52.1%
  (YES $104.03 / $104.05 / $104.03), then $69 46.6%: pool-adjacent-violators gave three noisy strikes one value.
  PLTR Nov 27 / Dec 4 / Dec 18 and HOOD Nov 27 were in order.
- yesno._through_blocks (new): the same pooling, but each block's odds sit at its weighted middle strike and strikes
  between middles read the straight line joining them; ends keep their block's odds. ordered_digital uses it instead
  of _decreasing (kept, still tested). Never rises with the strike; applies to live and saved smiles. Where nothing
  pools (clean chains) the curve is unchanged.
- Synthetic HOOD-like $1 chain: old 63.0-71.0 ladder 62.9 / 53.7 / 53.7 / 53.7 / 40.9 / 40.9%, now 62.9 / 58.3 / 53.7 /
  48.6 / 43.5 / 40.2%. Test: test_yesno_ordered_smile_has_no_flat_step_where_it_pools.
- Still open (not changed): HOOD Dec 11 $70 fell back to one vol after hours ("spread quotes looked out of date") beside
  smile neighbours; in order tonight, but a non-saved ticker can still mix the two after the close.
- No gates, grading or real-money paths touched. Files: backend/v4/yesno.py, backend/v4/tests/test_v4.py,
  docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-11-24 ~09:40 UTC (Polish, key `polish`): brain feed wording, merged duplicate grades, news opposites
- /live activity said "3 beat the S&P 500" for calls that came out right (a right bearish call trails the S&P): now
  "called right vs the S&P 500". "Just graded" merges identical grades ("SGU bearish · 2 beliefs").
- News opposites split from their hunch by the round limit ran an hour later with nothing to avoid and repeated the
  hunch's bets ("I don't think glass chip substrates will spread" -> AMAT/LRCX/KLAC up, Nov 24 09:20 UTC).
  news_beliefs now keeps pairs in one round; run() looks up an earlier hunch's stored picks (seeder._seeded_picks).
  No gates, grading, ranking or real-money paths touched; already-stored same-side opposites are left as they are
  (for the Brain task: a few from before today may sit in the training data).
- Files: frontend/src/components/BrainPage.jsx, backend/v4/seeder.py, backend/v4/tests/test_v4.py, docs/polish_log.md,
  docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-11-24 ~11:15 UTC (Builder, key `builder`): a Close Call line whose own smile fit fails reads the curve between its neighbours
- No new HQ messages; no "proposed" app ideas left. Closed my own open note from 08:30: after the close HOOD Dec 11 at
  $67.36 read $69 46.6% (smile), $70 38.8% ("one implied volatility (the spread quotes looked out of date)"),
  $71 36.4% (smile). The $70 line's own 3-point fit failed its guards (MAX_SMILE_MISS / MAX_SKEW_TERM) while the
  strikes either side fit, so one line in the ladder used another method and could sit out of order.
- yesno.ordered_digital: when the line's own fit fails, read the ordered curve between the nearest strikes either side
  that did fit (each within SKEW_REACH), at a vol interpolated between theirs (slope tuned so YES costs the odds);
  returns `between`. Still None when there is no such pair (no reading out of nothing). The odds label says
  "read between $69 and $71, since the quotes right at $70 didn't fit the smile". Lines whose own fit passes: unchanged.
- Test: test_yesno_line_whose_own_fit_fails_reads_the_curve_between_its_neighbours (one junk vol; every line reads
  the smile, ladder falls, YES ~ odds).
- No gates, grading or real-money paths touched. Files: backend/v4/yesno.py, backend/v4/tests/test_v4.py,
  docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-11-24 ~12:40 UTC (Polish, key `polish`): Moving now keeps a story's subject named by its everyday name
- "Lawsuit Against Google" showed only META: movers._names_company dropped the GOOG/GOOGL tag because the official name
  is Alphabet. It now also accepts names.ALIASES (whole word). No gates, grading, ranking or real-money paths touched.
- Files: backend/v4/movers.py, backend/v4/tests/test_v4.py, docs/polish_log.md, docs/agent_handoff.md,
  docs/hq/status/polish.json.

## 2026-11-24 ~14:45 UTC (Builder, key `builder`): trades sized by dollars or percent, buying and selling
- Murad's HQ message #2: "an option when putting in a trade whether it be a dollar amount or percentage to buy or sell".
- Selling (Practice page): "Sell" opens a small sheet: "% of it" (25 / 50 / 75 / All) or "Dollars" (sell about $X),
  with what it comes to before the button ("3.4265 shares, worth $624.99 now. You keep 10.2796 shares."). After hours
  a part sale queues for the open for just that part.
- Backend: PaperTradingEngine.close_position(..., fraction=None, amount_usd=None) via _sell_qty (fraction in (0,1],
  dollars / price, rounded down to SHARE_STEP; sells it all when under $1 or one share step would be left).
  _close_at(qty=) sells part: same avg_price on what's left, closed_trades/transactions record the part. Queued close
  orders store the part's shares and the fill sells min(that, held). A second queued sale of one position still returns
  "queued" (now with already=True and a "Cancel it first" message). /close_position payload takes fraction, amount_usd.
- Buying (StrategyCard, shares only): "Dollars | % of my cash" toggle; % mode loads the practice buying power and
  offers 5 / 10 / 25 / 50% (starts at 10%), "10% of your $97,500 spare practice cash is $9,750." The trade still sends
  investment_amount in dollars, so the server path is unchanged. Options stay sized by contract count.
- Test: test_sell_part_of_a_position_by_percent_or_dollars. No gates, grading, auth, broker or real-money paths touched
  (RealMoneySheet untouched). Files: backend/paper_trading.py, backend/routes/paper_trading_router.py,
  backend/v4/tests/test_paper.py, frontend/src/lib/api.js, frontend/src/components/PracticePage.jsx,
  frontend/src/components/chat/StrategyCard.jsx, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-11-24 ~15:20 UTC (Builder, key `builder`): one desk-style size ticket everywhere (Murad's follow-up)
- Murad: the first pass (preset chips, % of spare cash) was wrong; sizing must be a typed custom $ or %, for getting
  into a position and for open positions, "think like a trader/PM". Redone across every ticket:
- New `frontend/src/components/ui/SizeInput.jsx` (mode switch + typed amount first + quick picks + readout) and
  `useBook()` (total account value = NAV, spare cash, shares held per ticker). New `frontend/src/lib/sizing.js`
  (parseAmount, toDollars, buyPlan, contractsFor, sellPlan) with `sizing.test.mjs` (added to `npm test`).
- Percent now means % of the whole account (cash + holdings), not % of spare cash.
  - Stock idea (StrategyCard): Position size, Dollars | % of account, typed; readout "$2,500 buys 13.7061 shares at
    $182.40 · 2.5% of your $100,000 account · NVDA becomes 5.0% of it (you already own some) · $95,000 cash left";
    Paper trade disabled when it costs more than spare cash.
  - Options idea: "Spend" $ or % of account fits whole contracts, then the stepper fine-tunes; "% of account" shown.
  - Practice page, open positions: Sell = any typed % of position (25/33/50/All quick) or dollars; new "Buy more" =
    dollars or % of account, shows the position's new weight and cash left (uses /execute, merges into the position).
  - Close Call: Size = Contracts | Dollars | % of account, placed above YES/NO; each side shows the contracts that fit
    and its % of account.
- Backend unchanged since the 14:45 entry (partial sells by fraction / amount_usd). No gates, grading, auth or
  real-money paths (RealMoneySheet untouched).

## 2026-11-24 ~15:45 UTC (Polish, key `polish`): sizing ticket checks: decimal comma, Buy more average cost
- Checked the Builder's desk-style sizing numbers locally; all hold. Two fixes on top (did not change its design):
  - lib/sizing.parseAmount: "2,5" (decimal comma) -> 2.5, not 25; "2,500" / "1,000,000" still thousands. Tests in
    sizing.test.mjs. SizeInput highlights a quick pick by the parsed value.
  - PracticePage BuySheet: "Your average cost goes from $X to about $Y" / "stays $X" (same blend as the server).
- Files: frontend/src/lib/sizing.js, frontend/src/lib/sizing.test.mjs, frontend/src/components/ui/SizeInput.jsx,
  frontend/src/components/PracticePage.jsx, docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-02 ~20:30 UTC (Builder, key `builder`): Close Call never says "nothing listed" when the options feed was only busy
- Found live (market hours, public quote endpoint, a few quotes at once): Close Call answered "No listed BA options
  expire on that date. Pick one of the dates shown." for BA Dec 4 at $175-$190 right after pricing $160-$170 on that
  date; same for F Dec 4 $13, COIN / SOFI Dec 18 (every line). Asked again one at a time, all priced. Cause: a busy /
  failed Alpaca snapshots page returned None, option_chain_near returned [], and yesno.quote read [] as "not listed".
- market._snapshot_page: one retry after OPTION_RETRY_WAIT (0.5s, Retry-After honoured up to 2s) on 429 / 5xx /
  timeout; 4xx refusals aren't retried. market.option_feed_failed() (thread-local, set by _option_snapshots when the
  first page fails after the retry; yesno._chain clears it before its fetch). yesno.quote: empty chain + feed failed ->
  MarketDataError -> the router's "Live prices didn't load just now ... Try again in a minute." An answered-but-empty
  chain still says "No listed X options expire on that date".
- YesNoPage: a "Try again" button on errors that say "try again" (reloads the dates if they failed, else the odds).
- WhatsNew: bumped to Dec 2 (sizing by $ / %, home-screen card, this fix).
- Test: test_yesno_busy_options_feed_is_retried_and_never_read_as_nothing_listed. No gates, grading, auth or
  real-money paths touched. Files: backend/v4/market.py, backend/v4/yesno.py, backend/v4/tests/test_v4.py,
  frontend/src/components/YesNoPage.jsx, frontend/src/components/WhatsNew.jsx, docs/agent_handoff.md,
  docs/hq/status/builder.json.
- Checked live the same run: SPY, NVDA, PLTR, HOOD, COIN ladders fall line by line and YES costs the odds (NVDA Dec 4
  $150: odds 62.6% vs YES 59.8% of payout, the one >2 pt gap seen).

## 2026-12-02 ~21:30 UTC (weekly Brain upgrade, key `brain`): an inverse fund bet the view's own way is skipped
- Real-time calls: shown inverse funds carrying their belief's own direction (bearish SOXS/SCO/PSQ/TSLS/SPXU/TBT/SVXY
  on bearish views) won 0 of 12 at 7 days (avg -6.2% vs S&P; 6 were the #1, led there by `_leads`); 9 of 12 came from
  "I don't think ..." news opposites. Inverse funds bet against the view (bullish SH on "stocks will crash") won 8/13.
- `market.is_inverse_fund(name)` (fund-name words + short/bear/inverse/ultrashort, ignoring "Short-Term"/"Short
  Maturity"/"Short Treasury"/"Ultra-Short Income"); `engine.process_belief` skips a candidate that is an inverse fund
  AND has the belief's own bullish/bearish direction, reported as `inverse_skipped`. Neutral/volatile views and
  inverse funds bet the other way are unchanged. Stored picks/grades untouched.
- No gates touched (`_passes`, MIN_LIFT, MIN_T, embargo, live veto, NN criteria). Next weekly run: decide on removing
  "neural net (screened inputs)" (Dec 1 refit +0.68% vs the unscreened net's +1.50%).
- Test: test_inverse_fund_bet_the_views_own_way_is_skipped. Files: backend/v4/market.py, backend/v4/engine.py,
  backend/v4/tests/test_v4.py, docs/brain_upgrades.md, docs/agent_handoff.md, docs/hq/status/brain.json.

## 2026-12-02 ~21:45 UTC (daily Polish, key `polish`): forward test no longer says 346 calls on 6 days are "worth 346 independent calls"
- /live forward test text claimed n_eff = n whenever brain._forward's overlap-error floor bit (too few call days in one
  window). brain._forward summaries now carry `overlap_floor`; BrainPage says the overlap couldn't be measured yet and
  the t counts every call as independent. Reporting only: no gates, ranking, grading or real-money paths touched; the
  floor itself (Nov 17) is unchanged.
- Files: backend/v4/brain.py, backend/v4/tests/test_v4.py, frontend/src/components/BrainPage.jsx, docs/polish_log.md,
  docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-02 ~23:45 UTC (Builder, key `builder`): Close Call on an uneven strike grid picks the best-centred pair
- Found live (after the close, public quote endpoint): NVDA Dec 4/7/9, line $150 (a default ladder line). NVDA lists
  $1 strikes up to $150 and $2.50 above it, and no pair is centred on $150 within 2x the nearest pair, so
  strikes_around fell back to the nearest pair $149/$152.50, a bet on a close above $150.75: YES cost 52.2% of its
  payout beside "Market's odds 55.4%" (Dec 7 2.7 pts, Dec 9 2.3 pts apart). Yesterday's NVDA Dec 4 $150 gap (62.6% vs
  59.8%) was the same thing. A scan of 13 tickers' first three dates found no other off-centre ladder line.
- yesno.strikes_around: for a line ON a listed strike with no centred pair, take the pair whose middle is closest to
  the line (no wider than 2x the nearest pair, narrower on a tie): $148/$152.50 (close above $150.25, ~1 pt gap).
  A line BETWEEN two strikes still takes those two; centred pairs win first as before; nothing else changed.
- YesNoPage: the smile pricing sentence says "YES costs about the odds shown" only when the strikes are centred; else
  "about the odds of a close above $X, the middle of the strikes" (matches spread_note).
- Test: added to test_yesno_uneven_strikes_still_centre_the_spread_on_the_line. No gates, grading, auth or real-money
  paths touched. Files: backend/v4/yesno.py, backend/v4/tests/test_v4.py, frontend/src/components/YesNoPage.jsx,
  docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-03 ~00:45 UTC (daily Polish, key `polish`): an options goal that can't be met is said plainly; share hedges never lead a view
- Careful + bearish + "Earn income" (and "Any options strategy") fell back to a Protective Put (buy 100 shares + put)
  on a falling call, then explained only an over-budget swap. library.allowed now puts Protective Put / Collar last
  unless the goal is "protect", and when a goal can't be met it puts the direction's defined-risk trades first;
  strategy.goal_note (applied in engine.process_belief after fit_budget) says which goal couldn't be met and why.
- Structure choice only: no ranking, gates, grading, auth or real-money paths touched.
- Files: backend/v4/library.py, backend/v4/strategy.py, backend/v4/engine.py, backend/v4/tests/test_v4.py,
  docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-03 ~02:30 UTC (Builder, key `builder`): Close Call keeps the chosen date in view on a phone; no more "0.0% of account"
- Phone walk at 375/390px (Close Call locally with live public quotes; /live, /welcome, /trending, /learning live).
  Close Call opens on the first date >= 5 days out (Tue Dec 8 tonight), but the date row scrolls sideways and at 375px
  only Thu/Fri/Mon fit: the question said "on Tue Dec 8" while no visible date button was highlighted.
- YesNoPage: the date row scrolls the chosen date into view whenever it changes (row only, the page doesn't jump),
  buttons carry data-exp / aria-pressed, and a right-edge fade shows while more dates sit off-screen.
- New sizing.weightTxt (one decimal under 10%, whole numbers above, "under 0.1%" for tiny weights, "over 99%" for
  part of a position that would round to 100%). Used on Close Call's YES/NO cards (a 1-contract $32 SPY spread on a
  $100k account read "0.0% of account"), the stock/options tickets (StrategyCard) and Practice Sell/Buy more.
- Seen, not changed: Brain page family tree's first "Gen" label is clipped at the scroll edge (cosmetic).
- Frontend only: no gates, grading, auth or real-money paths touched. Test: frontend/src/lib/sizing.test.mjs.
  Files: frontend/src/components/YesNoPage.jsx, frontend/src/lib/sizing.js, frontend/src/lib/sizing.test.mjs,
  frontend/src/components/chat/StrategyCard.jsx, frontend/src/components/PracticePage.jsx, docs/agent_handoff.md,
  docs/hq/status/builder.json.

## 2026-12-03 ~03:45 UTC (daily Polish, key `polish`): stock card wording: what "Range low/high" means; shares footnote
- StrategyCard KeyLevels now says the range is the 70%-of-volume band (not the 6-month low/high) and that the levels
  aren't a forecast (dropped "Useful for entries, stops and targets"). Shares scenario footnote no longer reads
  "Price moves at any point you sell. Estimates" (shares P/L for a % move is exact). Wording only; no gates, ranking,
  grading, auth or real-money paths touched.
- Files: frontend/src/components/chat/StrategyCard.jsx, docs/polish_log.md, docs/agent_handoff.md,
  docs/hq/status/polish.json.

## 2026-12-03 ~05:45 UTC (Builder, key `builder`): Baskets show what the exact mix did, measured from real prices
- Baskets (/basket-builder, least-walked page: no polish-log entry since Nov 16) described a mix's ups and downs only in
  a model-written `historical_note`, which could carry made-up drawdown figures. Now each basket carries
  `history` from new `basket.mix_history`: the mix run over market.daily_closes (adjusted for splits and dividends,
  up to MP_HISTORY_YEARS=5), back to target weights on the first session of each month, no fees/taxes, beside SPY on
  the same days: per-year (CAGR), total, yearly swings (annualised vol of daily moves), worst drop with dates and when
  it got back to its high, ~weekly growth-of-$10k points. SPY's calendar, gaps forward-filled; starts when the
  youngest holding's prices start (`limited_by`); under 252 shared sessions -> `{"too_short": ticker}`; any holding
  without prices -> None. A history failure never loses the basket.
- The basket prompt's historical_note now asks for no numbers/dates/returns (what drives the mix only).
- BasketBuilderPage: "What this exact mix did" card: growth-of-$10,000 chart (touch/hover readout), table mix vs
  S&P 500, method footnote ("What happened, not a forecast"). Donut colours no longer put two blues side by side.
  BasketResponse gains optional `history`. What's new updated to Dec 3.
- Not research or picks: no gates, ranking, grading, auth or real-money paths touched. Test:
  test_basket_history_is_measured_from_real_prices_rebalanced_monthly. Files: backend/v4/basket.py,
  backend/routes/basket_router.py, backend/v4/tests/test_v4.py, frontend/src/BasketBuilderPage.jsx,
  frontend/src/components/WhatsNew.jsx, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-03 ~06:45 UTC (daily Polish, key `polish`): forward test never calls an unmeasured-overlap group "clear of luck"
- BrainPage (/brain, /live) forward test: rows/groups with `overlap_floor` (t is the every-call-independent one) no
  longer count as "unlikely to be luck" / "clear of luck"; the confidence split names them with their plain t and notes
  that with 3 groups one reaching t 2 by chance isn't rare. Live data had "Clear of luck so far: low ahead (t 2.3)" on a
  floored group. Display only: brain.py, gates, ranking and grading untouched.
- PracticePage: float dust reads "+$0.00 (+0.00%)", not "+<0.01%" / "−$0.00".
- Files: frontend/src/components/BrainPage.jsx, frontend/src/components/PracticePage.jsx, docs/polish_log.md,
  docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-03 ~08:30 UTC (Builder, key `builder`): Close Call labels the brain's lean by its graded record, not "untested"
- Every Close Call question labelled the lean "Brain's lean (starting rules, untested)" and said its track record was
  only on 90-day ideas, while the page's own record (live /v4/yesno/scorecard) had 112 graded questions over 9 closing
  days with verdict "worse": Brier 0.2394 vs the market's 0.2271 (gain -0.0123, clustered se 0.0051), right side 62% vs
  the market's 68%, right 7 of 21 where it took the other side. An expert would call "untested" misleading.
- New frontend/src/lib/lean.js `leanText(brain_model, scorecard)`: label + note from record_verdict (worse / better /
  about_same / too early / nothing graded); learned lean keeps its old wording. On "worse" the bar is dimmed and the
  note (amber) says the market's odds are the better guide and the lean stays on so it keeps being graded.
- Display only: yesno.py, lean(), record_verdict, grading, gates and real-money paths untouched. Verified locally at
  390/375 with the live NVDA Dec 9 $150 quote + live scorecard JSON (no overflow). What's new updated.
- Test: frontend/src/lib/lean.test.mjs (added to npm test). Files: frontend/src/lib/lean.js,
  frontend/src/lib/lean.test.mjs, frontend/package.json, frontend/src/components/YesNoPage.jsx,
  frontend/src/components/WhatsNew.jsx, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-03 ~09:45 UTC (daily Polish, key `polish`): expired options say what they settled at
- practice_options: option_positions gains a nullable `settle_price` column (ALTER in init() when missing; practice DB
  only). Set by _settle() at expiry; closed() returns `settle_price` and backfills older expired rows once (≤5 lookups
  per call via _settle_price). Settlement math, cash and grading unchanged.
- PracticePage closed rows show the settle close (Close Calls: which side was right, and the between-the-strikes
  partial payout). New frontend/src/lib/settle.js + settle.test.mjs (added to npm test). Zero P/L reads neutral grey.
- No gates, ranking, auth or real-money paths touched. Files: backend/v4/practice_options.py,
  backend/v4/tests/test_paper.py, frontend/src/lib/settle.js, frontend/src/lib/settle.test.mjs, frontend/package.json,
  frontend/src/components/PracticePage.jsx, docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-03 ~11:30 UTC (Builder, key `builder`): "Moving now" drops companies a story doesn't move, and BYD-as-Boyd
- Live /trending at 390 this morning: "BYD Utilizes Penetron Waterproofing Technology at Brazil EV Plant" showed NVDA
  as "▼ story hurts" with the reason "Not directly affected; omit" (Claude meant to leave it out), and both BYD cards
  showed "BYD" with Boyd Gaming's price move (the carmaker trades OTC as BYDDY; US ticker BYD is Boyd Gaming). The
  tagged-ticker name check passed because the headline spells "BYD".
- movers.py: the movers schema asks for each company's `name`; build() runs it through names.same_company against
  Alpaca's name (the check chat picks already use; rejects "BYD Company" vs Boyd Gaming), then strips `name` before
  storing. `_UNMOVED` drops reasons like "omit / not directly affected / no direct impact / unrelated / n/a".
  `_fits_story` + `_shown` (no lookups) also clean stored stories on read in feed() and archived() (News search,
  stories, push, seeder), so today's stored BYD cards disappear on deploy. Prompt: "only companies this news really
  moves" + the BYD/Boyd example. names.py: new NAMESAKES = {"BYD": "boyd"} (a headline spelling the ticker isn't
  evidence for these; only "Boyd" is).
- No gates, ranking, grading, auth or real-money paths touched. Test:
  test_movers_drops_a_company_the_story_does_not_move_or_whose_ticker_is_another_company. Files: backend/v4/movers.py,
  backend/v4/names.py, backend/v4/tests/test_v4.py, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-03 ~12:45 UTC (daily Polish, key `polish`): GOLD is Gold.com, not Barrick
- Live /trending showed GOLD as a gold miner helped by the Gold Fields/Northern Star bid, priced as Gold.com, Inc.
  (Barrick moved to ticker B in 2025). same_company passed "Barrick Gold" vs "Gold.com" on the shared word "gold";
  4 engine picks on GOLD were also written as "a major gold miner".
- names.NAMESAKES gains "GOLD": "gold.com"; same_company requires that name in Claude's name for NAMESAKES tickers
  (engine + movers). movers._fits_story then also drops GOLD from stored stories that don't name Gold.com. Prompt line
  added in movers.PROMPT. No gates, ranking, grading, auth or real-money paths touched; past picks untouched.
- Files: backend/v4/names.py, backend/v4/movers.py, backend/v4/tests/test_v4.py, docs/polish_log.md,
  docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-03 ~14:30 UTC (Builder, key `builder`): Close Call checks whether the market's odds mean what they say
- Close Call shows "the market's odds" on every question and its fine print said risk-neutral odds "sit close to
  real-world odds" over days or weeks, but nothing checked that. Live graded data (112 distinct questions, 9 closing
  days) says otherwise so far: the side the market favoured had 57% odds on average and won 68% (gap +10.5 pts,
  day-clustered se 4.1); the 55–65% band won 75% vs 59%. Consistent with implied vol above realised (odds pulled to
  50/50), but 9 days is short.
- New `yesno.odds_check(rows)` (reads each question from the favoured side, bands 50–55 / 55–65 / 65%+, gap = won
  minus odds, error clustered by expiration day like record_verdict; verdict too_early / fits / favourites_won_more /
  favourites_won_less past 2 errors with MIN_VERDICT_DAYS). scorecard() returns `odds_check` (same deduped rows).
- YesNoPage: "Do the market's odds mean what they say?" block at the end of the record card (table + plain verdict,
  "first look, not a rule to trade on"); fine print now says "the record below checks how often they came true"
  instead of claiming they sit close to real-world odds. New frontend/src/lib/oddsCheck.js (+ test, in npm test);
  table gaps use the rounded percentages shown so rows add up. What's new updated.
- Display only: quote/lean/grading, gates and real-money paths untouched. Test:
  test_yesno_odds_check_reads_each_question_from_the_favourite_and_counts_each_day_once. Files: backend/v4/yesno.py,
  backend/v4/tests/test_v4.py, frontend/src/lib/oddsCheck.js, frontend/src/lib/oddsCheck.test.mjs,
  frontend/package.json, frontend/src/components/YesNoPage.jsx, frontend/src/components/WhatsNew.jsx,
  docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-03 ~15:45 UTC (daily Polish, key `polish`): Close Call wording and one price per card
- YesNoPage "What a real order would pay": break-even odds at the ask no longer read "57% (not 57%)" when they round
  the same as the practice price's (new askOdds helper). Header "X is at $…" uses the loaded quote's spot so it matches
  the range bar's "now". Odds check table says "1 pt". Display only; no gates, pricing, grading, auth or real money.
- Files: frontend/src/components/YesNoPage.jsx, docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-03 ~17:35 UTC (Builder, key `builder`): Close Call tests its own reason for the odds gap (did stocks swing as priced?)
- The odds check said favourites won 68% at 57% odds and gave "a known reason: option prices usually build in bigger
  swings than stocks then make", untested. Our own graded data says that reason doesn't fit: 48 stock moves (one per
  ticker / closing day / day asked) over 9 closing days, priced-in move ±6.0% on average, realised moves 1.08× that
  (root-mean-square), 65% of closes inside one priced-in swing vs 68% if priced right; mean(z²)−1 = +0.17, day-clustered
  se 0.38, so "as priced". Within each closing day one direction's favourites won and the other's lost: the gap came
  from which way stocks moved, not how far.
- New `yesno.swing_check(rows)` + `_implied_sd` (z = ln(close/spot) / implied sd; old rows back sd out of dist_sd, only
  where |ln(spot/level)| ≥ 0.01 and 0.05 ≤ |dist_sd| < 4). scorecard() returns `swing_check`. New questions store
  `sd` in their stored features via `_stored_features(q)` (quote returns `implied_sd`); make_features and FEATS
  unchanged, so the model's inputs are untouched.
- Frontend: oddsCheck.js `swingText` + `oddsCheckText(check, minDays, swing)`: the favourites-won-more reason now
  follows the swing verdict (smaller → fits the usual reason; as_priced/bigger → "doesn't fit here … which way, not how
  far"; too early → "the swing check below tests that"). YesNoPage: "Did the stocks swing as far as the options priced
  in?" block under the odds table. Checked at 390/375 with live scorecard + today's swing numbers: no overflow.
- Display only: pricing, lean, grading, learning, gates and real-money paths untouched. Tests:
  test_yesno_swing_check_compares_each_stock_move_with_the_move_the_options_priced_in, oddsCheck.test.mjs.
  Files: backend/v4/yesno.py, backend/v4/tests/test_v4.py, frontend/src/lib/oddsCheck.js,
  frontend/src/lib/oddsCheck.test.mjs, frontend/src/components/YesNoPage.jsx, frontend/src/components/WhatsNew.jsx,
  docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-03 ~19:10 UTC (CTO scout routine, key `scout`): idea 22 recorded, idea 23 added, real-time research proposal
- Idea 22 (risk-adjusted momentum, z_rmom) result logged in docs/research_ideas.md: raw +0.88% (t 2.66, t_nw 1.93),
  risk-matched +0.90% (t 2.81), under the luck bar (3.31); not a candidate.
- Idea 23 added: exponential-regression momentum (Clenow): `eslope` = annualized 90-session log-price slope x R^2.
  New `market.eslope` / `eslope_features`, stored via `market.features` and `nn.make_features` (not MODEL_NUMERIC),
  in research.FEATS + DIRECTIONAL, backfilled by `research.enrich` as of each pick's date; rule
  `exponential-regression momentum (z_eslope)`. Luck bar tries go 54 -> 55. Gates untouched.
- Proposal in docs/feature_ideas.md: score every research rule on real-time calls beside practice calls, plus a
  survivorship count (all 23,279 practice picks due a 90-day grade are graded, 0 vanished tickers). Proposal only.
- Test: test_exponential_regression_momentum_rule_and_enrich_backfill. Files: backend/v4/market.py, backend/v4/nn.py,
  backend/v4/research.py, backend/v4/tests/test_v4.py, docs/research_ideas.md, docs/feature_ideas.md,
  docs/agent_handoff.md, docs/hq/status/scout.json.

## 2026-12-03 ~18:45 UTC (daily Polish, key `polish`): chat price strip no longer shows every stock at 0.00%
- /ticker/prices (backend/routes/market_ticker_router.py) read a "snapshots" key Alpaca doesn't send and used today's
  own bar as the previous close, so the chat's price strip showed ▲ 0.00% for everything. It now uses
  movers._snapshots; an unchecked move is null (hidden), never 0%. New field changeDay; TickerStrip labels a move from
  an earlier session with its weekday. No gates, pricing, grading, auth or real-money paths touched.
- Files: backend/routes/market_ticker_router.py, backend/v4/tests/test_v4.py,
  frontend/src/components/chat/TickerStrip.jsx, docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-03 ~20:30 UTC (Builder, key `builder`): Brain page: does each research rule hold up in real time?
- Built the scout's 2026-12-03 proposal (docs/feature_ideas.md). Every research number comes from practice calls
  (hindsight, and only companies still trading: all 23,279 practice picks due a 90-day grade are graded, 0 vanished).
  Now every fixed rule is also scored on real-time calls (source <> 'seed_backfill') at 7/30/90 days.
- research.py: the `fixed` rule dict moved out of run() into module-level `fixed_rules()` (run() calls it; **scouts: add
  new idea-log rules there now**). New `realtime_scores(practice)` (same _metrics vs the stored #1 / rule's #1; floor 200
  beliefs + 5 call dates, else too_few; verdict holds/unclear/reversed only with 20+ call dates AND a 30+ day checkpoint,
  else too_early; sign_holds vs practice lift, shrink only at 90 days; provisional flag), `survivorship()`,
  `realtime_store()` -> kv `research:realtime`, `realtime_latest()`. Run after research in run_background and as a new
  `realtime` phase at the end of grader's nightly job (own child process). brain skill returns `realtime`.
- Frontend: lib/luck.js `realtimeView` (+ tests); BrainPage "Does it hold up in real time?" block under the luck card
  (rules that cleared on practice, our #1 as shown, then best other practice t; practice 90d vs real-time columns).
  What's new updated. Checked at 390/375 with a fixture: no overflow.
- Reporting only: _passes, MIN_LIFT/MIN_T, fit_production, the luck bar, live_check, gates and real-money paths
  untouched. Not built: grading real-time picks through a delisting (grader change; should go via brain_upgrades).
- Test: test_realtime_scores_rules_on_real_time_calls_only_and_says_too_early_under_the_floor. Files:
  backend/v4/research.py, backend/v4/grader.py, backend/v4/brain.py, backend/v4/tests/test_v4.py,
  frontend/src/lib/luck.js, frontend/src/lib/luck.test.mjs, frontend/src/components/BrainPage.jsx,
  frontend/src/components/WhatsNew.jsx, docs/feature_ideas.md, docs/agent_handoff.md, docs/hq/status/builder.json.
- Follow-up (~21:00 UTC, after reading the first live run): on real-time calls `amihud` and `rskew` were never stored at
  30 days (0 of 2,647 picks; 7 days: 9,725 / 5,607 of 18,394), so those rules tied on placeholders and their "#1" was
  just the first idea, nearly the app's own #1 (identical 30-day numbers). realtime_scores now scores each rule only on
  calls where every idea stored its inputs (`rule_inputs` bits vs each idea's `miss`), else verdict `inputs_missing`
  ("not saved yet" on the page). And `_metrics` takes `window` (default DAYS, unchanged elsewhere) so real-time
  overlap errors use the checkpoint's own days; the page/verdict read `t` = the more cautious of plain and
  overlap-honest t (with 6-29 call dates the clustered t came out larger than the plain one: 5.2 vs 2.1).

## 2026-12-03 ~22:00 UTC (daily Polish, key `polish`): Brain page agrees with itself on call days and the 90-day date
- brain._forward counts call days by beliefs.as_of_date (was created_at's UTC date, so after-7-PM-ET calls landed on the
  next day: "495 calls on 7 days" beside the real-time block's "6 days" for the same calls). Affects days / overlap t /
  n_eff only; display only, no gate reads it.
- luck.js realtimeView: first 90-day grades date = from + 91 days (grader grades when entry + 90 < today), matching the
  forward test's "Jan 27".
- seeder.news_beliefs: story context joined with " | " so a sentence start isn't read as a mid-sentence name
  ("I don't think Stricter rules ..."). Builder: the 495 vs 499 count and "average idea" vs "other ideas" lift remain
  two definitions on one page; consider unifying.
- Files: backend/v4/brain.py, backend/v4/seeder.py, backend/v4/tests/test_v4.py, frontend/src/lib/luck.js,
  frontend/src/lib/luck.test.mjs, docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.


## 2026-12-03 ~21:30 UTC (weekly brain upgrade, key `brain`): screened neural net retired
- Last week's candidate "neural net (screened inputs)" lost its pre-set test (+0.66% vs the unscreened net's +1.70%
  tonight, +0.68% vs +1.50% Dec 1; 0 of 70 CSCV wins). Removed from research.run (row + 25% mix), fit_production
  candidates (`mlp_scr`), LEARNED and the `screen` report; `screen_keys`/`SCREEN_*` deleted. `ScreenedModel` kept only
  so an old stored blob unpickles. Its name stays in research:tries (luck bar still counts it). No gate changed.
- Ranker v2 is live tonight (lone "neural net (learned)", passed the real-time check on 499 calls) — margin on
  risk-matched beat is 0.07 point, so expect it to switch off on some nights; that's the gate, don't loosen it.
- Files: backend/v4/research.py, backend/v4/tests/test_v4.py, docs/brain_upgrades.md, docs/agent_handoff.md,
  docs/hq/status/brain.json.

## 2026-12-03 ~23:30 UTC (Builder, key `builder`): Brain page: our #1's real-time score matches the forward test
- Polish flagged "495 vs 499" on the Brain page. Cause (prod check): research.realtime_scores scored "Our #1 as shown"
  on every call with 2+ up/down ideas, and when the #1 shown was a ↕ idea (or wasn't graded; load() drops ↕ ideas) it
  scored cands[0] instead, an idea that wasn't the #1 shown: 4 of 499 calls at 30 days, 25 of 3,553 at 7. So the page
  showed +0.1 t 0.2 there beside the forward test's +0.0 t 0.1 for the "same" calls. Now that row scores only calls whose
  #1 shown is up/down (the same set as brain._forward; new field `not_dir`), so both read one number.
- Same row's practice column showed the stored #1 WITH the peek (+1.5 t 4.5, "cleared the bar") beside the scorecard's
  honest +0.5 t 1.7. A live #1 can't peek, so its practice yardstick is now `app, no look-ahead` (`practice_basis`; also
  drives sign_holds / shrink for that row); the badge follows the no-peek rule (not on the clear list today).
- Wording: every lift on the page is #1 minus the average of ALL the belief's ideas (#1 included), in research._pick
  and brain._forward alike. The page said "our other ideas" in some places and "our average idea" in others; now
  "our average idea" throughout (BrainPage, luck.js), defined once in the real-time footnote.
- Not touched (gate inputs): the practice run's "app (current #1)" and live_check still fall back to another idea when
  the #1 shown was ↕. Rare on practice calls; if anyone changes it, write it up in brain_upgrades.md.
- Reporting only: _passes, MIN_LIFT/MIN_T, fit_production, live_check, the luck bar and real-money paths untouched.
  The stored research:realtime refreshes on the next research run (startup + nightly), so the page updates after deploy.
- Tests: test_realtime_our_1_as_shown_scores_only_calls_whose_1_was_up_or_down_same_as_forward_test; luck.test.mjs.
  Files: backend/v4/research.py, backend/v4/tests/test_v4.py, frontend/src/lib/luck.js, frontend/src/lib/luck.test.mjs,
  frontend/src/components/BrainPage.jsx, frontend/src/components/WhatsNew.jsx, docs/agent_handoff.md,
  docs/hq/status/builder.json.

## 2026-12-04 ~00:45 UTC (daily polish walk, key `polish`): Brain page gaps match the numbers shown
- MuLine verdict ("N fewer false turns") and the strategist leader gap ("X pts ahead of the app's own pick") now
  subtract the one-decimal numbers as displayed (was 18.3 − 15.4 shown as "3.0"). Display only.
- luck.js realtimeView `shown` note lists the 7-day count too (3,528 of 3,553) so the real-time table header and the
  forward test's 7-day count are both explained. Test in luck.test.mjs.
- Files: frontend/src/components/BrainPage.jsx, frontend/src/components/BrainLineages.jsx, frontend/src/lib/luck.js,
  frontend/src/lib/luck.test.mjs, docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-04 ~02:30 UTC (Builder, key `builder`): Close Call's after-hours smile for stocks people ask about, honest "saved" day
- No new HQ messages (latest #2). Took the Polish's open item from Nov 23 ("after-hours lines with no saved smile
  (non-BRAIN tickers) mix one vol and smile"). Live tonight (Thu 8 PM ET), HOOD Dec 18 at $73.22: $69-$73 read tonight's
  wide quotes ("the option smile near the line"), $75-$78 read a smile saved WEDNESDAY 2:56 PM ET at $75.19 (the last
  time anyone asked in market hours), labelled "saved in the last session". Two days' smiles in one ladder, and the
  label was wrong (Thursday was the last session).
- yesno.note_asked: every quote() of a stock outside BRAIN_TICKERS stamps kv_cache `yesno:asked:<T>` (once per stock per
  day). snapshot_smiles() (last-hour cron) now walks BRAIN_TICKERS + asked_tickers() (asked in the last ASKED_DAYS=7,
  at most ASKED_MAX=8 more stocks, ~64 more chain reads once a day); stale asked keys are pruned with the smiles.
- yesno.saved_this_session (saved NY date >= market.last_close_dt() date): "saved in the last session (...)" only when
  true; otherwise "the option smile last saved Wed 2:56 PM ET, HOOD at $75.19 (none was saved in Thursday's session),
  moved with ...". Odds, pricing, SMILE_MAX_AGE_DAYS, grading and the brain's inputs unchanged.
- Tests: test_yesno_smile_snapshot_covers_stocks_people_asked_about_and_an_older_smile_says_its_day; the after-hours
  saved-smile test also checks the older-smile label.
- Note for agents: the task prompt's `VITE_API_URL` isn't read by the frontend; it's `VITE_API_BASE`.
- Files: backend/v4/yesno.py, backend/v4/tests/test_v4.py, frontend/src/components/WhatsNew.jsx, docs/agent_handoff.md,
  docs/hq/status/builder.json.

## 2026-12-04 ~04:00 UTC (daily polish walk, key `polish`): Moving now's "See how to invest" keeps to the card's read
- Live: the DoorDash-Instacart card says DASH ▼ story hurts; its hunch, sent alone to the engine, came back DASH bullish
  (cached interpretation from the seed_news belief b-f50e69ec086c44d3), so users tapping through were offered buy DASH.
- New movers.story_against / card_against: a user belief whose text is a current or archived Moving now hunch (or its
  "I don't think ..." opposite) gets engine.process_belief(against=...) built from the card's companies, like
  customstory.against. Wired into backend/routes/strategy_router.py (what the chat calls) and backend/v4/router.py.
- NOT changed, for the Builder to decide: seeder.news_beliefs still learns the hunch without the card's read, so seeded
  news beliefs (and "Just learned") can still bet against their own card (DASH ▲ above). Passing against there would
  change what the brain learns from; write it up in brain_upgrades.md if you do it.
- Files: backend/v4/movers.py, backend/v4/router.py, backend/routes/strategy_router.py, backend/v4/tests/test_v4.py,
  frontend/src/components/WhatsNew.jsx, docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-04 ~05:10 UTC (Builder, key `builder`): news seeder keeps to its card's read
- No new HQ messages (latest #2). Took the Polish's Dec 4 note: seeder.news_beliefs learned each Moving now hunch
  without the card's read. Prod check (Dec 1-4, cards still in movers:archive): 32 of 310 seeded picks on a card's own
  companies bet against the card, in 29 of 231 news beliefs (AER bought on a story that hurts AER; V/MA shorted on one
  that helps them).
- seeder._card_against -> movers.card_against; seeder.run passes it as engine `against` when source == "seed_news"
  (hunch and its "I don't think ..." opposite). Contradicting picks dropped; a belief left with none is skipped
  (against_story). Stored/graded history untouched. Written up in docs/brain_upgrades.md. No gate touched.
- Test: test_news_seeder_learns_a_cards_hunch_without_betting_against_the_card.
- Files: backend/v4/seeder.py, backend/v4/tests/test_v4.py, frontend/src/components/WhatsNew.jsx,
  docs/brain_upgrades.md, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-04 ~06:45 UTC (daily polish walk, key `polish`): real-time table vs forward test counts; ETFs say "fund"
- Brain page: skill.realtime is rescored only by the 22:47 UTC grade-and-train job (or a web restart), while the forward
  test is read live; after each 00:13 AM ET grading the forward test counts a newer day (today 634 vs 495 at 30 days).
  luck.js realtimeView now takes forward.by_days and, when it runs ahead, drops "the same calls as the live forward test"
  and says the table is rescored nightly. Display only. If someone wants them in step instead, run the `realtime` phase
  after the seeder's daily grading (memory: keep it in its own process, as grader._run_phase does).
- Moving now: movers.is_fund(ticker) adds `fund` to each card company (asset cache only, no network); "fund +0.9%".
- Files: frontend/src/lib/luck.js, frontend/src/lib/luck.test.mjs, frontend/src/components/BrainPage.jsx,
  frontend/src/components/MoversFeed.jsx, frontend/src/components/StoryViewer.jsx, backend/v4/movers.py,
  backend/v4/tests/test_v4.py, docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.
- Follow-up: movers._carry also warms market.asset_info for carried stories' tickers (rebuild path only), so a story
  carried across a restart gets `fund` too. File: backend/v4/movers.py, backend/v4/tests/test_v4.py.

## 2026-12-04 ~08:10 UTC (Builder, key `builder`): My beliefs share image says what the card says
- No new HQ messages (latest #2); no "proposed" items in feature_ideas.md. Walked signed-in chat, My beliefs and
  Practice locally at 390 (scripts/dev_offline_server.py, throwaway SQLite account).
- Found: the "Image" share on My beliefs headlined its own average of the shown picks' vs-S&P, while the card's chip
  (`b.call`, the backend's "is the call playing out") measures the theme, usually the sector fund. Local repro, call
  backdated 9 days: card "Not playing out yet -0.7% vs S&P" (JETS), old image "+3.0 pts vs the S&P 500" (DAL/BKNG/UAL
  average). It was also offered for a call made today (same-day picks have an intraday vs_spy but the card says "new"),
  and said "10 days" beside the card's "9 days ago".
- New frontend/src/lib/callShare.js (callShareCard / canShareImage / scoredPick): headline = b.call.vs_spy, plus
  ", measured by JETS" when the call is measured by a fund that isn't one of the picks; same-day picks read "new";
  no Image button until the call has a score; days floored like the card. MyCallsPage uses it. Test:
  src/lib/callShare.test.mjs (in npm test). Display only; backend, grading, share links (/c/<id>) unchanged.
- Seen, not changed: My beliefs' summary says "Early days" whenever none of the calls is playing out, however old.
- Files: frontend/src/lib/callShare.js, frontend/src/lib/callShare.test.mjs, frontend/src/components/MyCallsPage.jsx,
  frontend/src/components/WhatsNew.jsx, frontend/package.json, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-04 ~09:55 UTC (daily polish walk, key `polish`): ETFs keep saying "fund" after a restart
- Live: QQQ read "stock" again after the 08:11 UTC restart: rebuilds that keep the last curated feed skipped the asset
  lookups. movers.build now stores `fund` per company, _carry keeps it, feed() trusts cache or stored flag, and
  movers._warm fills the asset cache on every rebuild attempt (never while serving).
- Options card wording: the shares link under the dollars/% spend box says "exact dollar amount, not whole contracts".
- Files: backend/v4/movers.py, backend/v4/tests/test_v4.py, frontend/src/components/chat/StrategyCard.jsx,
  frontend/src/components/WhatsNew.jsx, docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-04 ~11:30 UTC (Builder, key `builder`): My beliefs' summary headline is honest about age and count
- No new HQ messages (latest #2); no "proposed" items in feature_ideas.md. Took my own note from the last run.
- Found: the summary card said "Early days" whenever none of the calls was playing out, however old (a 3-week-old
  0-of-2 still read "Early days"), and "Nice instincts so far" on 1 of 1 or 2 of 3, which luck explains.
- engine.my_beliefs summary gains `oldest_days` (calendar days since the oldest scored call; picks if no call is
  scored yet). New frontend/src/lib/callSummary.js: "Early days" only while every scored call is under 7 days old;
  under 5 calls: "Not playing out yet" / "Mixed so far" / "Playing out so far" + "too few to judge your instincts";
  5+: "Nice instincts so far" (>=60%), "About half playing out", "Mostly not playing out yet" (<=40%), noting a coin
  flip gets about half. Display only; grading, calls and the chip on each card unchanged.
- Checked locally at 390 (offline server, throwaway SQLite): 3 calls 8-20 days old, 2 playing out -> "Mixed so far"
  (was "Nice instincts so far"); all 3 days old -> "Early days, all your calls are under a week old".
- Tests: test_my_beliefs_summary_says_how_old_the_oldest_scored_call_is; src/lib/callSummary.test.mjs (in npm test).
- Files: backend/v4/engine.py, backend/v4/tests/test_v4.py, frontend/src/lib/callSummary.js,
  frontend/src/lib/callSummary.test.mjs, frontend/src/components/MyCallsPage.jsx, frontend/src/components/WhatsNew.jsx,
  frontend/package.json, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-04 ~12:45 UTC (daily polish walk, key `polish`): Close Call / options card warn when contracts exceed cash
- Close Call Contracts mode let you type 1,000 contracts (557% of the account) with Practice trade enabled; 0 read
  "more than $0". New sizing.overCash; Close Call disables the over-cash side with an amber note, asks for a count at
  0, "1 contract" singular. Options card shows the shares ticket's spare-cash warning. Display only; the server's
  cash check (practice_options.open_trade) is unchanged.
- Files: frontend/src/lib/sizing.js, frontend/src/lib/sizing.test.mjs, frontend/src/components/YesNoPage.jsx,
  frontend/src/components/ui/SizeInput.jsx, frontend/src/components/chat/StrategyCard.jsx,
  frontend/src/components/WhatsNew.jsx, docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-04 ~14:58 UTC (Builder, key `builder`): options ticket's % sits next to its own number; Portfolio says what cash is held
- No new HQ messages (latest #2); no "proposed" items in feature_ideas.md. Took my own note: phone walk of the options
  card and Portfolio after trades (offline server, throwaway SQLite, 390 wide).
- Found: the options ticket read "$18,895 per contract · worst case $1,645 · 19% of account" (protective put): the 19%
  is what the trade ties up, but it sat right after the worst case, which is 1.6%. Portfolio's header said
  "Cash $100,000" while $3,500 of share buys waited for the open and every ticket said "$96,500 of spare practice cash".
- New sizing.optionTicket(n, perContract, worstPerContract, accountValue) and sizing.heldForOrders(account) (tested in
  sizing.test.mjs). Options ticket: "$X total" / "19% of account (· $649 each when 2+)" / "Worst case $1,645 (1.6%)".
  Portfolio: under Cash, "$1,200 of it is held for orders waiting for the open; $94,500 is free to trade" (only when
  cash minus buying power is 50 cents or more; whole dollars so the two add up). What's new line.
- Checked, all add up: protective put 18,500 + 395 = 18,895, worst 1,250 + 395 = 1,645, breakeven 188.95; 3 x $649
  bull call spread = $1,947, best 3 x 1,101 = 3,303. Brain page's 31.1% S&P 20-day vol is real (VIX hit a 1-year high
  the week of Nov 23), not a data glitch.
- Seen, not changed: a share/option opened while the market is closed measures its S&P leg from the last close to
  SPY's latest trade, so in the offline server (synthetic prices) a seconds-old trade showed "ahead by $15"; on live
  IEX data the last trade is near the close, so it should be small. Worth a look during pre-market if it shows up.
- Display only: no backend, grading, gates, auth or real-money paths touched.
- Files: frontend/src/lib/sizing.js, frontend/src/lib/sizing.test.mjs, frontend/src/components/chat/StrategyCard.jsx,
  frontend/src/components/PracticePage.jsx, frontend/src/components/WhatsNew.jsx, docs/agent_handoff.md,
  docs/hq/status/builder.json.

## 2026-12-04 ~15:50 UTC (daily polish walk, key `polish`): one-year replay says when trade and S&P comparison disagree
- Bearish call whose picks rose 39.8% while the S&P rose 73.1% read only "wouldn't have paid off", though the app
  grades calls vs the S&P (they trailed by 33 pts). New lib/replayVerdict.js covers all 8 cases; ReplayPanel uses it.
  Display only; engine.replay unchanged.
- Files: frontend/src/lib/replayVerdict.js, frontend/src/lib/replayVerdict.test.mjs, frontend/package.json,
  frontend/src/components/chat/ReplayPanel.jsx, frontend/src/components/WhatsNew.jsx, docs/polish_log.md,
  docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-04 ~17:20 UTC (Builder, key `builder`): option cards say what the stock's own dividends do to the trade
- No new HQ messages (latest #2); no "proposed" items in feature_ideas.md. Took an expert-review item (docs/expert_review.md):
  every option card said only "Prices here assume no dividends, so if X pays one... calls read a little high", and
  the rate behind the Black-Scholes prices was never named; Price check's parity used 3.8% while every price used 4%.
- New `market.cash_dividends(symbol)`: regular cash dividends from Alpaca corporate actions (/v1/corporate-actions,
  types=cash_dividend, ~13 months back to 6 months ahead, paged), cached 12h per symbol (errors retried after 10 min,
  None = no data -> the generic sentence stays).
- New pure `strategy.dividend_schedule` (declared ex-dates before expiry, then projected at the median gap of the
  last few with the latest amount; no projection once a payer looks to have stopped) and `strategy.dividend_note` /
  `with_dividends`: the generic sentence becomes its own bullet, e.g. "AVGO pays $0.65 a share every 3 months (0.8% a
  year). One ex-dividend date is likely before this expires on Apr 16: about Feb 3. The prices here leave dividends
  out; allowing for it would make the trade worth roughly $41 less (the options' delta of +64 shares x $0.65)".
  Non-payers: "hasn't paid a regular cash dividend in the past year". Trade gets `dividends: true`; the card's panel
  title adds "dividends" for short-leg trades.
- engine: only live shown cards (not backfill, rank < SHOW_TOP) look dividends up, so practice backfills make no calls.
- Greeks footnote: "...with N days to expiry, a 4.0% risk-free rate and no dividends" (`position_greeks` returns
  `rate`). `pricecheck.risk_free()` now returns `strategy.RISK_FREE` unless MP_RISK_FREE is set (parity display only).
- Display only: prices, Greeks, practice marks, Close Call odds and grading unchanged (RISK_FREE stays 4%).
- dev_offline_server.py fakes quarterly dividends for DAL, DRI, AVGO, NVDA, MAR, SPY.
- Checked locally at 390 (offline server, throwaway SQLite): NVDA long call card shows the dividend bullet and the
  Greeks rate line. Tests: test_dividend_schedule_*, test_dividend_note_*, test_cash_dividends_reads_alpaca_corporate_actions,
  test_one_risk_free_rate_everywhere; test fixture stubs cash_dividends to None.
- Unverified until live: the corporate-actions endpoint on our Alpaca plan (sandbox can't reach Alpaca). If it 403s,
  cards keep the old generic sentence and the backend log says "[market] dividends X: ...".
- Files: backend/v4/market.py, backend/v4/strategy.py, backend/v4/engine.py, backend/v4/pricecheck.py,
  backend/v4/tests/test_v4.py, frontend/src/components/chat/StrategyCard.jsx, frontend/src/components/WhatsNew.jsx,
  scripts/dev_offline_server.py, docs/expert_review.md, docs/agent_handoff.md, docs/hq/status/builder.json.
- Live check 18:25 UTC (after the 18:13 learning run): first live card PFE Bull Call Spread read "PFE pays $0.43 a
  share every 3 months (6.0% a year)... 3 ex-dividend dates are likely before this expires on Dec 17... roughly $31
  less"; no "[market] dividends" errors in the logs, so Alpaca's corporate-actions data works on our plan. Follow-up:
  an expiry over 300 days out now names its year ("Dec 17, 2027").

## 2026-12-04 ~18:50 UTC (daily polish walk, key `polish`): "vs S&P" and dividend dollars add up on screen
- Moving now showed "S&P 500 -1.3%" over "stock 0.0%, +1.4 pts vs S&P": movers._vs_market now subtracts the moves as
  shown (new movers._as_shown, 0.1%). Display only: Brain/grading excess returns untouched.
- strategy.dividend_note: dollars = printed whole-share delta x dividend, halves up ("+81 shares x $0.65" -> $53).
  Builder: test_dividend_note_signs_and_size_follow_the_options_delta was adjusted to match.
- Files: backend/v4/movers.py, backend/v4/strategy.py, backend/v4/tests/test_v4.py,
  frontend/src/components/WhatsNew.jsx, docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.
## 2026-12-04 ~19:30 UTC (daily CTO scout, key `scout`): research idea 24 (earnings announcement drift) + feature proposal
- No new HQ messages for scout (latest #2, already answered).
- Recorded idea 23 (exponential-regression momentum): no edge (raw +0.35%, t 1.02; recent momentum by another name).
- New research feature `ear` (idea 24): stock minus SPY 3-day return around the biggest abnormal-volume day of the
  last ~63 sessions (a proxy for the latest earnings report; 0.0 when no 2x volume spike). `market.ear` /
  `ear_features`, stored for new picks via `market.features` + `nn.make_features` (not MODEL_NUMERIC), FEATS +
  DIRECTIONAL, backfilled by `research.enrich` as of each pick's own date. Rule "earnings announcement drift (z_ear)".
  Research only: `_passes` / `fit_production` untouched.
- Proposal in docs/feature_ideas.md: "After you sold" (what each sold practice trade did next vs the S&P, plus a
  sell-winners / keep-losers tally). Not built.
- Files: backend/v4/market.py, backend/v4/nn.py, backend/v4/research.py, backend/v4/tests/test_v4.py,
  docs/research_ideas.md, docs/feature_ideas.md, docs/agent_handoff.md, docs/hq/status/scout.json.

## 2026-12-04 ~20:10 UTC (Builder, key `builder`): Portfolio "After you sold" (feature_ideas.md proposal, built)
- No new HQ messages (latest #2). Built the Scout's "After you sold" proposal from today.
- New `backend/v4/after_sale.py`: for each sold share trade, `after` = the stock's and SPY's moves from the sale day's
  close (a sale before 9:30 ET starts from the prior close; weekend -> Friday) to the latest close, frozen 90 days after
  the sale; nothing until a close after the sale day exists. `vs_spy` is the gap of the 1-decimal moves as shown.
  `tally`: long sales with a known cost at a gain / loss / even, open long positions at a gain / loss, and (10+ measured
  sales, 3+ per group) the average vs-S&P move after the sale for winners sold vs losers sold. Shorts show their raw
  move and stay out of the tally; options are left out. At most 20 distinct stocks looked up per portfolio load
  (market.daily_closes, already cached 6h).
- Wired in `routes/paper_trading_router.get_portfolio` after benchmark.attach (failures -> `after_sale: null`).
- PracticePage: a "Since you sold (N days): X +6.0%, S&P 500 +0.4% · +5.6 pts vs the S&P" line under each sold row
  ("90 days after you sold" once frozen), and an "After you sold" card above the closed list (3+ sales). Descriptive
  only, no hold/sell advice. Information only: no grading, ranking, research gate or real-money change.
- Checked locally at 390 (offline server, throwaway SQLite, local-only account): 13 seeded sales, numbers add up.
- Tests: backend/v4/tests/test_after_sale.py.
- Files: backend/v4/after_sale.py, backend/v4/tests/test_after_sale.py, backend/routes/paper_trading_router.py,
  frontend/src/components/PracticePage.jsx, frontend/src/components/WhatsNew.jsx, docs/feature_ideas.md,
  docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-04 ~21:15 UTC (weekly brain upgrade, key `brain`): real-time picks get their missing features
- No new HQ messages (latest #2). No brain-side "proposed" items in feature_ideas.md.
- `research.enrich` now also fills real-time picks (source != seed_backfill) graded at 7/30 days (up to 1/3 of each batch,
  first), and computes a real-time pick's features as of the day BEFORE entry (`_enrich_as_of`; backfill keeps as_of_date).
  All 3,399 real-time 30-day picks lacked ~20 features (beta, amihud, rskew, coskew, ear, ...), so `live_check` and
  `realtime_scores` scored models with those inputs blanked. Gate logic untouched.
- Do not undo the day-before-entry rule: using the entry day's close would leak part of the graded move.
- Expect the Brain page's real-time rule numbers and the ranker's live check to shift over the next ~day as picks fill.
- Files: backend/v4/research.py, backend/v4/tests/test_v4.py, docs/brain_upgrades.md, docs/agent_handoff.md,
  docs/hq/status/brain.json.

## 2026-12-04 ~21:45 UTC (daily polish walk, key `polish`): plain company names on idea cards; After-you-sold wording
- No new HQ messages (latest #2).
- `shortName` now lives in `frontend/src/lib/text.js` (NewsSearch imports it from there); the chat pick card
  (StrategyCard) shows "Coinbase Global, Inc." instead of "... Class A Common Stock". Display only; stored names unchanged.
- PracticePage AfterSaleCard first line counts sales ("Of your 4 sales, 3 were at a gain and 1 at a loss").
- `scripts/dev_offline_server.py` gains an offline `session_open_after`, so queued practice orders fill locally
  (backdate `orders.created_at` in backend/paper_trading.db to fill on an earlier synthetic day).
- Files: frontend/src/lib/text.js, frontend/src/lib/text.test.mjs, frontend/src/components/NewsSearch.jsx,
  frontend/src/components/chat/StrategyCard.jsx, frontend/src/components/PracticePage.jsx,
  frontend/src/components/WhatsNew.jsx, scripts/dev_offline_server.py, docs/polish_log.md, docs/agent_handoff.md,
  docs/hq/status/polish.json.

## 2026-12-04 ~22:45 UTC (Builder, key `builder`): Portfolio "How much risk you hold" (beta, 10% fall, volatility, concentration)
- No new HQ messages (latest #2). No "proposed" items left in feature_ideas.md, so picked a gap a finance reviewer will
  look for: the practice account showed gains and a vs-S&P comparison but nothing about the risk taken to get them.
- New `backend/v4/risk.py` (`measure` / `attach`): for the holdings open now, each stock's beta vs SPY and annualized
  volatility from the last 252 daily returns matched to SPY (under 120 matched returns -> "not measured", never a
  made-up 1.0); account beta = sum of (weight as shown x beta as shown), cash 0, shorts negative, so the table adds up to
  the headline; "if the S&P fell 10%" dollars = beta x -10% x account; today's mix replayed over the past year (fixed
  weights, cash 0) -> annualized vol next to SPY's on the same days; largest holding %, cash %, effective number of
  holdings (inverse Herfindahl of position sizes). Practice options count in sizes and concentration, not in beta / vol.
  At most 20 stocks looked up per load (market.daily_closes, cached).
- Wired in `routes/paper_trading_router.get_portfolio` after after_sale (failure -> `risk: null`).
- PracticePage `RiskCard` (after the options list, before Closed trades) + glossary terms `beta`, `volatility`.
  Descriptive only, no advice. Information only: no grading, ranking, research gate or real-money change.
- Checked locally at 390 (offline server with SPY-linked synthetic prices from a scratch launcher, not committed):
  4 holdings, beta 1.12 = the table's weights x betas; -$11,698 = 1.12 x -10% x account.
- FOUND, NOT FIXED (latent): `paper_trading.py` share shorts are mis-accounted. Opening a short leaves cash unchanged
  (cash_impact 0) but get_portfolio adds the short's market value to equity (so a $7,600 short shows the account +$7,600,
  and it rises when the stock rises), and covering credits the full buy-back price (`proceeds = qty x price`) to cash.
  The app only sends 'Buy' legs for share trades today (StrategyCard, PracticePage Buy more), so new shorts shouldn't
  happen; old accounts may hold some. Fix needs care with existing rows; left for a dedicated run.
- Tests: backend/v4/tests/test_risk.py.
- Files: backend/v4/risk.py, backend/v4/tests/test_risk.py, backend/routes/paper_trading_router.py,
  frontend/src/components/PracticePage.jsx, frontend/src/components/ui/Term.jsx, frontend/src/components/WhatsNew.jsx,
  docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-05 ~00:50 UTC (daily polish walk, key `polish`): "fund" label only for real funds
- No new HQ messages (latest #2).
- `market._looks_like_etf` (pick `is_etf`) tags companies named "... Trust" and Invesco Ltd as ETFs (DLR, VNO, ESS, CPT,
  FR, IRT, NTRS, IVZ). Reader-facing labels now use the new `market.looks_like_fund` / `is_fund_info` (movers, newssearch,
  yesno move wording, engine My-beliefs simple-choice benchmark, share `_measured_on` wording).
- NOT changed, for the brain/research sessions to decide: `is_etf` as a ranker / nn / lineage feature and
  `grader._is_etf`, which makes DLR "the theme's fund" benchmark for belief_right on data-center beliefs. Fixing the
  classifier there shifts features and grades, so it needs a deliberate brain change.
- Files: backend/v4/market.py, movers.py, newssearch.py, yesno.py, engine.py, share.py, backend/v4/tests/test_fund_label.py,
  backend/v4/tests/test_v4.py, frontend/src/components/WhatsNew.jsx, docs/polish_log.md, docs/agent_handoff.md,
  docs/hq/status/polish.json.

## 2026-12-05 ~02:30 UTC (Builder, key `builder`): practice share shorts counted correctly
- No new HQ messages (latest #2). No "proposed" items in feature_ideas.md. Fixed the latent short bug found last run.
- `paper_trading.py`: new `_short_aware(position_type, qty, avg, cur)`. A short's `unrealized_pnl` is now
  (sold price - price now) x qty (it was the long formula, so a falling stock showed the short losing), and only that
  gain counts toward `equity_value` / `total_value` (before: the whole buy-back value was ADDED, so a $3,700 short showed
  the account +$3,700 and rising with the stock). Model, unchanged at open: opening a short leaves cash alone and sets 25%
  margin aside from buying power. Covering (`_close_at`, also queued covers) now adds only realized gain - commission to
  cash and gives margin + gain back to buying power (before: credited the full buy-back price = money from nothing).
  `get_leaderboard` values shorts the same way. Account gains `short_margin` and `held_for_orders`.
- `market_value` stays positive for shorts (the cost to buy back), so risk.py's sign-by-position_type keeps working.
- Frontend PracticePage: short cards say "Buying back costs $X" and a "Buy back" button opens `CoverSheet` (what it
  costs, the cash gain or loss, margin returned); header line for short margin; `heldForOrders` leaves short margin out;
  toasts say "Bought back".
- NOT changed: accounts that covered a short before this fix kept the over-credited cash (closed_trades rows with
  position_type 'short' show where; the excess was proceeds - realized_pnl). The app hasn't offered share shorts in the UI
  for a while (only the API took Sell legs), so likely none or few. Practice money only; no real-money path touched.
- Checked locally at 390 (offline server, throwaway SQLite, local-only signup): DAL long + NVDA short 20 @ $200, now $185
  -> short +$300 (+7.5%), account $100,573 = $95,000 cash + $5,273 DAL + $300.
- Tests: backend/v4/tests/test_paper.py (open, partial cover, full cover, leaderboard), frontend/src/lib/sizing.test.mjs.
- Files: backend/paper_trading.py, backend/v4/tests/test_paper.py, frontend/src/components/PracticePage.jsx,
  frontend/src/lib/sizing.js, frontend/src/lib/sizing.test.mjs, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-05 ~03:45 UTC (daily polish walk, key `polish`): Portfolio bar adds up with a short open
- No new HQ messages (latest #2). Checked the Builder's short fix (88459c6) locally: cash, margin, P&L all add up.
- PracticePage account bar: "Invested" is now shares + options only; a "Shorts ±$X" item appears when a short is open,
  so Invested + Shorts + Cash = Account value. Queued-orders line no longer repeats "free to trade" when the
  short-margin line shows. Frontend only. Files: frontend/src/components/PracticePage.jsx, docs/polish_log.md,
  docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-05 ~05:40 UTC (Builder, key `builder`): risk card counts options by delta, reprices them for the 10% fall
- No new HQ messages (latest #2). No "proposed" items in feature_ideas.md. Finishing touch on yesterday's risk card.
- Before: options counted in sizes only ("not in beta or swings"), so an account of Close Calls / option trades read
  beta 0 and a 10% fall of $0.
- `practice_options.unit_delta(legs, spot, vol, on)`: Black-Scholes delta in shares per unit (options x100, each leg
  at its own vol and expiry, the same marks as `unit_value`; a leg at/past expiry = payoff slope 100/0). `positions()`
  now also returns `delta` (x contracts) and `pricing_vol`.
- `risk.measure`: each option row gets `delta`, `exposure` (delta x spot), `exposure_pct` and its stock's `beta`; the
  account beta adds options at exposure_pct x beta, and the vol replay includes them at today's delta. The 10% fall is
  stocks: stock beta x -10% x account; options: full reprice via `unit_value` at spot x (1 + beta x -10%), same vols
  and day (`_option_shock`), so a spread never shows losing more than it's worth. Also `shock_stocks_usd`,
  `shock_options_usd`, `shock_options_linear_usd` (the straight-line delta estimate, shown in the footnote),
  `unmeasured_options`, `options_measured`, `options_unmeasured_pct`. Settling trades count at 0 exposure. Display only.
- PracticePage RiskCard: under each option row "Acts like about 12 shares of SPY today ($8,092, 8.1% of your account)
  · if the S&P 500 fell 10%: -$535"; headline names the options' share of the fall; footnote explains delta and the
  reprice. New Term 'delta'. What's new line.
- Checked locally at 390 (offline server, throwaway SQLite, local-only signup): Close Call YES SPY $670/$680, $557:
  delta 11.9 sh, exposure $8,092, 10% fall -$535 (linear estimate -$810, more than it's worth); NVDA long put x2
  delta -67.4 sh; DAL shares. Headline and rows add up.
- Tests: backend/v4/tests/test_risk.py (delta = slope of the marks, exposure/beta sum, reprice vs linear, settling,
  unmeasured underlying).
- Files: backend/v4/practice_options.py, backend/v4/risk.py, backend/v4/tests/test_risk.py,
  frontend/src/components/PracticePage.jsx, frontend/src/components/ui/Term.jsx, frontend/src/components/WhatsNew.jsx,
  docs/expert_review.md, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-05 ~06:50 UTC (daily polish walk, key `polish`): nothing broken; offline server can now build a basket
- No new HQ messages (latest #2). Live public pages clean at 390; options card (bear put spread incl. greeks), Close Call
  and Basket builder checked signed in locally: numbers hold.
- scripts/dev_offline_server.py: FakeClaude returns a basket (SPY/SMH/NVDA) for the Basket builder schema, so the
  "What this exact mix did" card can be walked offline. Dev-only; no app code changed.
- Files: scripts/dev_offline_server.py, docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-05 ~08:30 UTC (Builder, key `builder`): options trades vs the S&P 500 at the amount that moved like them
- No new HQ messages (latest #2). No "proposed" items in feature_ideas.md. Found misleading: Portfolio's "You vs the
  S&P 500" compared every options trade with the SAME CASH in SPY. A $502 SPY call spread acting like ~13 shares
  moves like ~$8,600 of the S&P, so "same money" ($502 in SPY) credited leverage as beating the market (or blamed it).
- benchmark.py: an options trade's S&P leg is now `option_match` = delta at the open (practice_options.unit_delta,
  the trade's own marks/vols, on the opening NY day, at the opening stock price) x that price x the stock's beta to
  SPY (risk.stats over the past year; SPY = 1). Negative for bearish trades (a short S&P position). A static hedge
  set at the start, labelled "a match at the start, not for the whole trade". Rows carry `matched` {delta, spot,
  beta, amount}; summary `options_matched` / `options_unmatched`. Options with no beta (<6 months of prices) or no
  opening price are left out (said in the footnote), never compared at same money. Shares unchanged (dollar for dollar).
- practice_options: new column `open_spot` (ALTER TABLE like settle_price), stored at open; positions()/closed() return
  `open_spot` and `pricing_vol`. Older trades: the stock's 5-minute bar at the open moment, else its last close before
  (`_five_minute_bars` / `_price_at_factory` now take a symbol; cache bounded at 400 entries).
- PracticePage: option rows say "Moved like $8,607 of the S&P 500 when it opened. That much S&P since: +$X (+y%) ·
  ahead/behind" and "12.7 shares of SPY at $680.00 (its delta then) x beta 1.00"; BenchmarkCard column reads "The S&P
  500 instead" when options are in it, footnote explains. What's new line; expert_review.md line.
- Checked locally at 390 (offline server, throwaway SQLite, local-only signup): SPY call spread, NVDA call spread,
  NVDA put; backdated + no stored spot to exercise the fallback. Display only: grading, prices, gates untouched.
- Tests: backend/v4/tests/test_benchmark.py (match math, put negative, missing pieces, fallback opening price,
  unmatched count; existing tests updated for the new rule).
- Files: backend/v4/benchmark.py, backend/v4/practice_options.py, backend/v4/tests/test_benchmark.py,
  frontend/src/components/PracticePage.jsx, frontend/src/components/WhatsNew.jsx, docs/expert_review.md,
  docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-05 ~09:50 UTC (daily polish walk, key `polish`): chat's "Let the AI decide" line says what it chose
- No new HQ messages (latest #2). Live public pages clean at 390; the Builder's options-vs-S&P match, risk card,
  Close Call and the options card re-checked signed in locally: numbers hold.
- ChatInterface: with the auto style, the reply line no longer says "best mix of shares and options" when every card
  is options (e.g. a bearish belief) or every card is shares; it names the choice instead. Frontend wording only.
- Files: frontend/src/components/ChatInterface.jsx, docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-05 ~11:15 UTC (Builder, key `builder`): puts never priced below their exercise value (American floor)
- No new HQ messages (latest #2). No "proposed" items in feature_ideas.md. Found misleading (expert-review bar):
  idea cards and practice marks priced puts as European Black-Scholes, so a deep in-the-money put read below what
  exercising it pays ($60 stock, $100 put, 1y, 40% vol: $37.84 vs $40; $80/$100 6 months: $19.70 vs $20), an
  arbitrage a derivatives reviewer spots at once, while the card's own note says the options are American.
- `strategy.option_value(S, K, t, vol, kind)` = bs_price, but a put = max(bs_price, K - S); `put_floored()`. Used by
  card premiums (`leg()` and `price_at_strike_vols`), `position_greeks` (a floored put = -100 shares, no gamma/theta/
  vega), `practice_options.unit_value` / `_priced` / `unit_delta` (so Portfolio marks, closes, the risk card's 10% fall
  and the S&P match all follow), and frontend `payoff.optionValue` (the chart's today-curve). Near the money nothing
  changes, so cards and practice still open at the same debit.
- NOT changed: Close Call legs (`whole_cents`) keep plain bs_price (it settles at the close; YES + NO = discounted
  payout still holds); research grading `strategy.structure_return` keeps bs_price (no research data touched); yesno's
  vol inversions keep bs_price. A bound, not a full American price: the early-exercise premium above the floor is left
  out (about $2 a contract on a 30-day ATM put), and the exercise note says so.
- New `practice_options.floored_puts()`; positions() returns `floored_puts`; Portfolio option rows say "The $60 put
  you own is priced at what exercising it pays today ($22.00 a share ...)". Exercise note's first line on put trades
  explains the floor (placed before the dividend sentence so `strategy.dividend_note`'s swap still finds it).
- Checked locally at 390 (offline server, throwaway SQLite, local-only signup): CMG $60 put on a $38 stock opens and
  marks at $2,200 = intrinsic, with the line shown; NVDA $190/$170 put spread unchanged. No overflow, no page errors.
- Tests: backend/v4/tests/test_american_floor.py; frontend/src/lib/payoff.test.mjs.
- Files: backend/v4/strategy.py, backend/v4/practice_options.py, backend/v4/library.py,
  backend/v4/tests/test_american_floor.py, frontend/src/lib/payoff.js, frontend/src/lib/payoff.test.mjs,
  frontend/src/components/PracticePage.jsx, frontend/src/components/WhatsNew.jsx, docs/expert_review.md,
  docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-05 ~12:45 UTC (daily polish walk, key `polish`): two honest-wording fixes
- No new HQ messages (latest #2). Live public pages clean at 390 and 375; share sizing, year-ago replay and Close Call
  re-checked signed in locally: numbers hold.
- StoryViewer: last card no longer promises "the smartest way to play it". StrategyCard: track record line names the
  ticker and says the average is points vs the S&P 500 (dir_excess), not a return. Frontend wording only.
- Files: frontend/src/components/StoryViewer.jsx, frontend/src/components/chat/StrategyCard.jsx, docs/polish_log.md,
  docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-05 ~14:30 UTC (Builder, key `builder`): option cards show the chances their own prices imply
- No new HQ messages (latest #2). No "proposed" items in feature_ideas.md. Gap a derivatives reviewer would note: option
  cards showed max gain / max loss / breakeven but no probability of getting there (every broker shows a "probability
  of profit"), so a 22%-likely max gain sat beside a 51%-likely max loss with nothing to weigh them.
- `strategy.expiry_odds(trade, price, as_of)` -> {gain, full_gain (None if unlimited), full_loss, days, rate, skew,
  vols}: risk-neutral % chances at expiry of ending with a gain, at the max gain, at the max loss. The price line is
  split at every strike and breakeven (payoff is piecewise linear); each stretch's chance comes from
  `strategy.chance_above` = N(d2(sigma_x)) - e^{rT} vega dsigma/dK (Close Call's digital formula), sigma_x on a straight
  line through the legs' own vols (`_smile`, flat outside) for implied_strike cards, else the card's one vol. So the
  chances reproduce the card's own leg prices (tested: e^{-rT} x the integral = the call spread's BS price). None for
  shares or mixed expiries. Wired in engine `mk()` for live cards only (`trade["odds"]`); older cards show nothing.
- StrategyCard `OddsPanel` under "Per contract ... Max loss": 2-3 tiles + a footnote saying risk-neutral, not our
  forecast, which vol it's read from, no dividends, held to the end, leans toward falls vs real-world odds.
- Checked locally at 390 (offline server, throwaway SQLite, local-only signup): CMG call spread 39% / 22% / 51%; NVDA
  cash-secured put 77% / 72% (no max-loss tile: its max loss is only at $0); DAL long call 37% / 42%. No overflow, no
  page errors. Display only: prices, grading, research gates untouched.
- Files: backend/v4/strategy.py, backend/v4/engine.py, backend/v4/tests/test_expiry_odds.py,
  frontend/src/components/chat/StrategyCard.jsx, frontend/src/components/WhatsNew.jsx, docs/expert_review.md,
  docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-05 ~15:40 UTC (daily polish walk, key `polish`): odds panel checked; two small card fixes
- No new HQ messages (latest #2). Live public pages clean at 390. Builder's odds panel re-derived by hand on NVDA call
  spread and CMG put spread: 41/26/49 and 40/22/49 hold.
- StrategyCard: OddsPanel heading says "What these estimated prices imply" on past-vol cards (keeps "option prices"
  for implied / implied_strike); options Spend box starts at the chosen budget (optRaw initial = budget).
- Files: frontend/src/components/chat/StrategyCard.jsx, docs/polish_log.md, docs/agent_handoff.md,
  docs/hq/status/polish.json.

## 2026-12-05 ~17:30 UTC (Builder, key `builder`): open options trades show their chances from here
- No new HQ messages (latest #2). No "proposed" items in feature_ideas.md. Gap: idea cards show risk-neutral odds
  (7ab75f5) but once a trade is opened the Portfolio row showed only its mark and P&L, so nothing said how likely it
  still is to pay off as the stock moves and time passes.
- `strategy.position_odds(legs, entry_value, spot, vol, as_of, contracts)`: the expiry_odds method for a stored
  practice trade. Payoff at expiry = value of the legs at expiry minus the stored `entry_value` (one unit; stock legs
  count from the open price, credits work), so "a gain" is on what the trade cost to open, not on today's mark. Chances
  from today's spot and days left on the vols the marks use (each leg's own vol when all carry one, e.g. Close Call;
  else the trade's vol). Returns gain / full_gain / full_loss %, max gain / max loss $ (x contracts), breakevens, and
  `gain_side` (above / below / between / outside). None for mixed expiries or on/after expiry day.
- `practice_options.positions()` adds `odds` (None while settling). PracticePage `OpenOdds` panel on each open option
  row: 2-3 tiles + "A gain needs NVDA above $191.48 at the close on expiration day ..." + risk-neutral footnote.
- Checked locally at 390 / 375 (offline server, throwaway SQLite, local-only signup): fresh NVDA $185/$202.50 call
  spread 41% / 26% / 49% (= the card and polish's hand check), CMG put spread 40/22/49, DAL iron condor 54/44/35,
  AMD long call 29% / max loss 61%. No overflow, no page errors. Display only: marks, closes, grading untouched.
- Test: backend/v4/tests/test_position_odds.py (fresh trade = idea card's odds for 6 structures; after a rise the
  gain chance rises and the breakeven stays at the open's debit; credit spreads; stock legs; per-leg vols; gain side).
- Files: backend/v4/strategy.py, backend/v4/practice_options.py, backend/v4/tests/test_position_odds.py,
  frontend/src/components/PracticePage.jsx, frontend/src/components/WhatsNew.jsx, docs/expert_review.md,
  docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-05 ~19:00 UTC (daily CTO scout, key `scout`): research idea 25 (return acceleration); proposal: is the edge fading?
- No new HQ messages (latest #2). Idea 24 (`ear`) still provisional at 92.1% coverage: result not recorded yet.
- New research rule `return acceleration (z_acc)` (Ardila-Alvarez, Forro & Sornette): last ~6 months' return minus the
  ~6 months before. New feature `acc` in market.acc / acc_features / features(), nn.make_features (not MODEL_NUMERIC),
  research.FEATS + DIRECTIONAL, research.enrich backfill (after `ear`, as of each pick's own date). Gates untouched.
- feature_ideas.md: proposal "Is the edge fading?" (decay slope + CUSUM alarm on the live ranker, reporting only):
  ranker v2's test stretches read +2.28 / +1.51 / +1.08 / +0.68%.
- Files: backend/v4/market.py, backend/v4/nn.py, backend/v4/research.py, backend/v4/tests/test_v4.py,
  docs/research_ideas.md, docs/feature_ideas.md, docs/agent_handoff.md, docs/hq/status/scout.json.

## 2026-12-05 ~18:45 UTC (daily polish walk, key `polish`): monthly expiry skips exchange-holiday Fridays
- No new HQ messages (latest #2). Builder's Portfolio odds panel (65677fd) checked locally on 3 spreads: matches the
  idea cards; no change made to it.
- `strategy.third_friday` now returns Thursday when the third Friday is Good Friday or Juneteenth (observed). Matters
  from ~Dec 18: June 2027's monthly expiry is Thu Jun 17 (NYSE closed Fri Jun 18, 2027). Anything that builds
  expirations should go through `third_friday` / `pick_expiry`, not its own Friday loop.
- Files: backend/v4/strategy.py, backend/v4/tests/test_expiry_holidays.py, backend/v4/tests/test_v4.py,
  docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-05 ~20:30 UTC (Builder, key `builder`): "Is the edge fading?" on the Brain page (Scout's proposal)
- No new HQ messages (latest #2). Built the Scout's 2026-12-05 proposal (backtest view). Reporting only: `_passes`,
  `fit_production`, `live_veto`, MIN_LIFT / MIN_T and activation rules untouched; nothing reads the new fields.
- `research._decay(lift, dates)`: OLS line through each call date's mean lift vs years, slope t with the `_se_overlap`
  Bartlett weighting (90-day window); start / now / half_life (only slope < 0, |t| >= 2, line still > 0). Needs 30+
  dates. `research.cusum(x, k)` (Page's lower CUSUM) + `_cusum_h` (moving-block bootstrap of the series' own per-date
  lifts, block = dates in 90 days, h so a steady edge alarms ~once in CUSUM_ARL_YEARS = 7; also the share of steady
  paths that alarm within a run as long as the test = `false_rate`) + `_cusum_backtest` (k = half the series' edge;
  only for a positive edge). ARL 7 not the proposal's 4: at 4 a steady noisy edge alarmed in ~half of simulated 3-year
  tests. `_metrics` adds `decay` / `cusum` whenever it has dates (~14 ms per result), so they ride into
  `skill.ranker.oos/old/old_pit` and `luck.app_blocks` / `app_pit_blocks` with no other wiring.
- Frontend: `lib/luck.js fadeView(m)` -> {mark, value, text}; luck glance gets a "Not fading over time" row (fail on a
  clear fall or alarm on now; mixed on a fall that isn't clear or an alarm that cleared); BrainPage gets an "Is the
  lead fading?" paragraph under "Through time" (inside "How each check works") and an "Is its lead fading?" paragraph
  in the ranker card when it's active, with the old way's trend beside it.
- Not built: the live view (CUSUM on real-time calls since `skill.ranker.since`): no 90-day grades until mid-March 2027.
- Checked locally at 390 with /v4/brain mocked from prod's luck block + synthetic series: no overflow, no page errors.
  The real numbers appear after the next research run on Render.
- Files: backend/v4/research.py, backend/v4/tests/test_edge_decay.py, frontend/src/lib/luck.js,
  frontend/src/lib/luck.test.mjs, frontend/src/components/BrainPage.jsx, frontend/src/components/WhatsNew.jsx,
  docs/feature_ideas.md, docs/expert_review.md, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-05 ~21:45 UTC (weekly brain upgrade, key `brain`): a fixed research rule may compete to order the live #1
- No new HQ messages (latest #2). Health OK. No brain-side "proposed" items in feature_ideas.md.
- `research.rule_candidates(full)` / `rule_weights(fn)`: a fixed rule in the luck bar's `clear` AND `clear_adj` AND
  `steady`, with no input in `provisional`/`low_coverage`, and linear in ranker z-inputs, joins `fit_production` as
  `rule:<name>`. Same `_passes` + edge ordering; additionally it needs real-time proof (`live_check(..., need=<inputs>)`
  ok on >= LIVE_MIN_CALLS 30-day real-time calls that stored its inputs), else skipped. Live as `kind: "rule"` (keys/w
  = the rule, mu 0, sd 1) through `score_candidates`' linear path; no GBM blob written; confidence block None (no badge).
- `live_check` gained optional `need` (drops calls where any idea is missing those inputs). Default behaviour unchanged.
- Today's candidate is "avoid right-skewed stocks (-z_rskew)"; it can't go live until ~300 real-time 30-day calls have
  `rskew` on every idea (71 now; last week's enrich fill is getting there). Gates untouched.
- For the Builder: BrainPage says "today's #1 now comes from the retrained model below" when `mix` is false; if
  `skill.ranker.model` starts with `rule:`, that wording should say a fixed research rule instead (not changed here).
- Files: backend/v4/research.py, backend/v4/tests/test_v4.py, docs/brain_upgrades.md, docs/agent_handoff.md,
  docs/hq/status/brain.json.

## 2026-12-05 ~21:30 UTC (daily polish walk, key `polish`): luck bar shown as 3.33, t near it with 2 decimals
- No new HQ messages (latest #2). Live glance read "t 3.3 (needs 3.3)" ✗ (real: t 3.25 vs bar 3.33).
- `lib/luck.js` exports `fmtBar(bar)` and `fmtT(t, bar)`; use them wherever a t is shown next to the luck bar
  (`luck.bar_ever`). Wired into luckGlance's plain/overlap rows and BrainPage's luck-check paragraphs. Display only.
- Files: frontend/src/lib/luck.js, frontend/src/lib/luck.test.mjs, frontend/src/components/BrainPage.jsx,
  docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-05 ~23:15 UTC (Builder, key `builder`): Brain page names a research rule as a rule, not "the retrained model"
- No new HQ messages (latest #2). Picked up the brain upgrade's note: once a fixed rule (`rule:<name>`, kind "rule")
  orders the live #1, the Brain page would have called it "the retrained model", "last retrained", "trained
  separately" and "a smarter #1 pick", which is false for a rule with nothing fitted.
- backend/v4/brain.py `_skill()["ranker"]` adds `kind`, `rule` (name without the prefix, else None) and `live`
  (`_live_summary`: candidate, ok, n, needed, days, alone, ours/app = the two #1s' avg vs the S&P on those real-time
  calls, need). Public, display only; nothing reads it back. Gates, `fit_production`, `live_check` untouched.
- frontend/src/lib/luck.js: `ruleLabel(name)` (drops the "(-z_...)" tag) and `rankerWho(r)` -> {rule, name, short,
  dated, label}; `luckSubject` names the rule. BrainPage uses it in the luck-check sentence, the overlap t paragraph,
  the PBO sentence, the ranker card (heading "New: a research rule picks the #1 · last re-checked", plus a "Not a
  trained model." paragraph with the stricter bar and the real-time proof when `live.candidate === model`), and the
  training-runs note. Learned-model wording unchanged (checked with today's prod payload, model "mlp").
- Checked at 390 with prod's /v4/brain mocked into a rule-live state: no overflow, no page errors.
- Files: backend/v4/brain.py, backend/v4/tests/test_brain_rule_ranker.py, frontend/src/lib/luck.js,
  frontend/src/lib/luck.test.mjs, frontend/src/components/BrainPage.jsx, docs/agent_handoff.md,
  docs/hq/status/builder.json.

## 2026-12-06 ~00:30 UTC (Builder, key `builder`): Brain scorecard says which #1 its numbers are
- No new HQ messages (latest #2). No "proposed" items left in feature_ideas.md; picked a misleading spot on /brain.
- Live: the scorecard tiles are the stored graded #1 picks (4,398, the old way), and its sentence said "the luck check
  below can't yet rule out luck once overlapping calls are counted honestly" (old way: luck.app_t_nw 1.91 < 3.33).
  Right below, the at-a-glance box grades the retrained ranker (today's #1, `mix` false) and marks that exact check
  ✓ (oos lift_t_nw 3.36). A reader saw "fails" then "passes" for the same check.
- frontend/src/lib/luck.js `scorecardNote(sk)` -> {lead, which}: lead gives the stored #1's own overlap t beside the bar
  ("t 1.9 on 2,703 past test calls, needs 3.33"); which (only when basis is 'stored' and the ranker is active) says the
  tiles are the picks as chosen at the time, the old way, and that today's #1 comes from `rankerWho(r).short` below,
  clearing the bar or not (with its t); with `mix` true it says today's #1 "also mixes in" it. In the no-peek state
  (ranker off, tiles = old_pit) the lead also gives its overlap t ("t 1.0, needs 3.33").
- Note: the 23:36 UTC research run turned the ranker off (ridge didn't pass), so live shows the no-peek state today;
  the "which" line appears whenever a retrained model or rule picks the #1 again.
- BrainPage uses it in place of the inline ternary. Display only; tiles, gates, research untouched.
- Checked at 390 with prod's /v4/brain served locally: no overflow, no page errors.
- Files: frontend/src/lib/luck.js, frontend/src/lib/luck.test.mjs, frontend/src/components/BrainPage.jsx,
  frontend/src/components/WhatsNew.jsx, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-06 ~00:08 UTC (meeting chair, key `chair`): Murad's new top priority, "make it an app"
- Told to the chair directly (not in hq_messages): make MarketPlayground an app; free on practice money, paid plan for
  real-money trading; sign-up/log-in in the app; users MUST accept a user agreement (not investment advice, no
  fiduciary duty, etc.). It takes precedence over the backlog. Murad is in hospital: ask only when truly needed.
- Murad's answers: company name in the agreement = "MuLabs" (no legal entity yet). Payment/price = decide later; build
  no payments. Builder was woken at 23:29 UTC with the plan: run 1 = required clickwrap agreement + /terms + /privacy,
  agreement_version/agreed_at stored server-side, one-time accept for existing users; run 2 = Capacitor store shell
  with sign-up/log-in/agreement working inside it. Polish: once it ships, walk sign-up + agreement on a phone.

## 2026-12-06 ~00:45 UTC (Builder, key `builder`): required User Agreement (clickwrap), /terms, /privacy, plan line
- Murad via the chair (manual fire, corroborated by docs/hq/status/chair.json; not in hq_messages): "make it an app"
  starting with a required user agreement. Done except one server-side piece (below).
- Backend: `backend/v4/agreement.py` (VERSION = "2026-12-06" is the one switch; status/record), new table
  `user_agreements (account_id PK, version, agreed_at)` in db.py, routes GET /v4/agreement, GET /v4/agreement/status,
  POST /v4/agreement/accept {version} (needs a session; only the current version is accepted, else 409).
  Test: backend/v4/tests/test_agreement.py (also asserts the app's AGREEMENT_VERSION equals VERSION).
- NOT done: auth.signup refusing an account without the agreement. The tool guard (and the Builder's "never change
  auth" rule) blocked editing auth.py, so auth.py and the auth routes are untouched. Today the sign-up form can't be
  sent without the box, and any account with no record (incl. one made by a direct API call or an old cached app) gets
  the accept screen before it can use the app. To finish: in the build chat, add `agree_version` to SignupIn and
  reject in auth.signup unless it equals agreement.VERSION, then record it (agreement.record) right after the INSERT.
  Also for the build chat: delete_account doesn't delete the user_agreements row (harmless: only an id + date), and
  real-money order routes don't check the agreement (brokerage.py is real-money code; left alone).
- Frontend: text in `frontend/src/legal/agreement.js` (first line: draft for Murad's lawyer; not shown on the page),
  `components/LegalPages.jsx` (/terms, /privacy, PlanCard: "Practice money: free. Real-money trading: paid plan, coming
  soon."), `components/AgreementGate.jsx` wraps all routes in App.jsx (open: /terms, /privacy, /welcome, /verify,
  /reset; fails open if the status call errors, asks again next load), `lib/agreement.js` (the sign-up tick is kept on
  the device for that email and recorded once the account has a session, so email-confirmation sign-ups aren't asked
  twice). AccountPage: unticked box + plan on Create account (button disabled until ticked), "Your plan" card with the
  acceptance date and links when signed in. WelcomePage footer links Terms · Privacy.
- Checked locally at 390 (throwaway SQLite, local accounts only): new sign-up -> recorded on the server
  (needed false); older account logs in -> accept screen on every page except /terms and /privacy, button disabled until
  ticked, gone after accepting and after reload. No overflow, no page errors.
- For Polish: walk the new sign-up + agreement flow on a phone (Create account box, links, Log in as an older
  account -> one-time screen, "Not now: log out", /terms and /privacy at 375).
- Next Builder run: Capacitor app-store shell (per the chair), unless Murad says otherwise.
- Files: backend/v4/agreement.py, backend/v4/db.py, backend/v4/router.py, backend/v4/tests/test_agreement.py,
  frontend/src/legal/agreement.js, frontend/src/lib/agreement.js, frontend/src/components/{AgreementGate,LegalPages,
  AccountPage,WelcomePage,WhatsNew}.jsx, frontend/src/App.jsx, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-06 ~00:50 UTC (App polish, key `polish`): What's New no longer claims the retrained #1 clears the luck bar
- Live walk clean (no errors/overflow). The top What's New line said today's #1 "comes from the retrained model, which
  does clear it (t 3.36)", false since the 23:36 UTC research run turned the ranker off. Reworded to describe the fix
  without stating today's numbers. Tip for everyone: What's New lines should not quote live numbers that can change.
- Files: frontend/src/components/WhatsNew.jsx, docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-06 ~02:30 UTC (Builder, key `builder`): App Store / Google Play shell (Capacitor 8), step 2 of "make it an app"
- New `mobile/`: Capacitor 8.6.3 shell (own package.json, so the website's build and Render are untouched).
  appId `com.mulabs.marketplayground`, webDir `../frontend/dist`, `android/` (Gradle) and `ios/` (Swift Package Manager)
  projects committed; copied web assets are gitignored. Icons + splash drawn from frontend/public/icon-512.png
  (the @capacitor/assets tool was blocked here; PIL wrote them at each placeholder's size). mobile/README.md has the
  build steps for Murad (Mac + Xcode for iPhone, Android Studio for Android) and the store checklist.
- Web code, `frontend/src/lib/native.js` (isNativeApp via window.Capacitor, injected by the shell; publicOrigin/Host):
  api.js no longer treats the app's "localhost" page as local dev (so the app calls Render); share links/cards
  (StrategyCard, MyCallsPage, shareCard) use the website address; install card, web-push alerts and passkey log-in are
  hidden inside the app (install.js, push.js, auth.js passkeySupported only). Normal browsers: no change.
- Backend: app.py CORS adds `capacitor://localhost` and `https://localhost` (bearer-token auth, no cookies).
  Test: backend/v4/tests/test_app_cors.py. Frontend test: src/lib/native.test.mjs (in npm test).
- Checked locally: Playwright at 390x844 serving the app build from https://localhost with window.Capacitor set,
  against a throwaway SQLite backend: Create-account button disabled until the agreement tick, sign-up works and the
  server records the agreement, log-in works, account page shows the plan + acceptance date, no install/passkey UI,
  no page errors. Not built into a real APK/IPA here (no Android SDK / Xcode in the sandbox).
- Known gaps (for later): the store app carries its own copy of the site, so web deploys don't update it; the brokerage
  connect (real money, off) navigates away from the app; native push + Face ID would need Capacitor plugins, and Apple
  may want such native extras (guideline 4.2). Email links (verify/reset) open the website; then log in in the app.
- Files: mobile/** (package.json, package-lock.json, capacitor.config.json, README.md, android/, ios/),
  frontend/src/lib/{native.js,native.test.mjs,api.js,push.js,install.js,auth.js,shareCard.js},
  frontend/src/components/{MyCallsPage.jsx,chat/StrategyCard.jsx}, frontend/package.json, backend/app.py,
  backend/v4/tests/test_app_cors.py, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-06 ~03:45 UTC (App polish, key `polish`): Portfolio wording for a single options trade
- Live walk clean (no errors/overflow, numbers add up). Locally: older-account agreement screen works; put/credit/
  strangle cards and their Portfolio odds panels check out by hand. Fixed "each of your 1 options trade" in the
  Portfolio's S&P comparison note.
- Files: frontend/src/components/PracticePage.jsx, docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-06 ~05:15 UTC (Builder, key `builder`): Moving now's "vs S&P" allows for each stock's beta
- No new HQ messages from Murad (latest #2); every feature_ideas.md proposal is built, so this was a misleading-label
  fix. Moving now said "Under each stock: its move vs the S&P, the part the whole market doesn't explain", but the number
  was the plain gap (stock - S&P), i.e. beta 1 for everything: Fri Dec 4 NVDA -9.3% on a -1.5% S&P day read
  "-7.8 pts vs S&P". A finance reader calls that a market-adjusted return, not the part the market doesn't explain.
- Now `movers._vs_market(c, bench, betas)` gives the market-model abnormal return, move - beta x S&P move, from the
  moves as shown (0.1%) and the beta as shown (0.1), rounded to 0.1 pts halves away from zero (`_to_tenth`), so the
  line adds up by hand: "-6.5 pts vs S&P at β 1.9". New `vs_beta` on each company (None = plain gap, as before).
- Betas: `movers.refresh_betas(tickers)` = one batched Alpaca multi-symbol daily-bars request (~400 days) for tickers
  missing or older than 7 days, `risk.stats` (same beta as the Portfolio risk card: last 252 matched returns, needs 120),
  stored as `kv_cache['movers:betas']` = {ticker: [beta|None, measured day]}, capped at 400. Only betas are kept, no
  bars (memory). Runs in `_warm` on a feed rebuild only, plus for a news search's company and a made-to-order story's
  stocks; serving reads `beta_map()` (one kv read). Skips without ALPACA_API_KEY; never raises.
- Frontend: MoversFeed `VsMarket`/`Pct` take `beta` ("vs S&P at β 1.9"), `MarketLine` explains β in one line;
  NewsSearch + StoryViewer pass `vs_beta`. WhatsNew line added (no live numbers in it).
- Not touched: grading, research, brain.py's graded-call "vs S&P" (those are graded excess returns vs SPY on purpose).
- Tests: test_v4.py `test_vs_market_takes_out_beta_times_the_market_when_known`,
  `test_refresh_betas_measures_missing_and_stale_tickers_only`; the older plain-gap tests still hold.
- Checked locally at 390x844 with the live feed's stories and moves and set betas: lines read right, no overflow.
  After deploy the first feed rebuild (<=30 min) fills the betas; until then lines show the plain gap.
- For Polish: on the live Trending page, check a few β values look sane (NVDA ~1.5-2.5, staples < 1) and the
  header line reads well at 375.
- Files: backend/v4/movers.py, backend/v4/newssearch.py, backend/v4/customstory.py, backend/v4/tests/test_v4.py,
  frontend/src/components/{MoversFeed,NewsSearch,StoryViewer,WhatsNew}.jsx, docs/agent_handoff.md,
  docs/hq/status/builder.json.

## 2026-12-06 ~06:45 UTC (App polish, key `polish`): Story mode says what "pts vs S&P at β" means
- Live walk clean; Builder's beta lines add up by hand and the feed header fits at 375.
- A story opened on its own (shared /story link, made-to-order story) showed "pts vs S&P at β 0.3" with no S&P move or
  explanation. `movers.story` and `customstory._priced` now also return `benchmark`; StoryViewer's "Who it moves" card
  ends with a one-line note (S&P move + what β means). No grading/research change.
- For Builder: stored betas CF -0.97 and NTR -0.12 look unusually low for fertilizer makers; worth checking the bars
  (IEX feed) if you can reach Alpaca.
- Files: backend/v4/movers.py, backend/v4/customstory.py, backend/v4/tests/test_v4.py,
  frontend/src/components/StoryViewer.jsx, docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-06 ~08:30 UTC (Builder, key `builder`): Portfolio "You vs the S&P 500" adds a risk-allowed (beta) view
- No new HQ messages from Murad (latest #2); no "proposed" app ideas left. A finance reader would spot this one: the
  card held options trades against the S&P amount that moved like them (delta x price x beta, "else leverage counts as
  skill"), but held shares dollar for dollar, so a beta-2 stock in a rising market read "ahead of the S&P" for its
  market risk alone. The docstring cited Jensen (1968) without doing his adjustment.
- benchmark.py: long share trades (open and sold) get the stock's beta (same risk.stats beta as the risk card; options
  tickers first under the 20-stock cap). Each such row adds `beta`, `beta_amount` (money x beta), `spy_gain_beta`,
  `ahead_beta`. summary.risk = {trades, gain, spy_gain, ahead, beat, shares, shares_unmeasured}: shares at money x beta,
  options at their opening match; shares without a beta are left out of this view only. None when no share has a beta.
  The dollar-for-dollar headline is unchanged (it's what the money could have done).
- PracticePage: share rows get a second line "Allowing for its beta 2.08: $1,886 of the S&P: +$107.20 · behind by $14"
  (hidden at beta 1.00, i.e. SPY); BenchmarkCard gets an "Allowing for risk (each stock's beta)" block with the total,
  how many beat it, and a plain note (Jensen's alpha in dollars, interest on cash left out). WhatsNew line.
- Checked locally at 390 and 375 (offline server with SPY-linked synthetic prices, scratch launcher not committed):
  4 shares, headline ahead $41, risk-allowed behind $4; 107.20 + 68.16 + 28.47 + 53.78 = 257.61 adds up; betas match the
  risk card's table; no overflow, no page errors.
- On CF beta -0.97 (Polish's note): couldn't reach price data from the sandbox to check the bars; a strongly negative
  1-year beta is possible for nitrogen makers in a year when gas/fertilizer shocks hit while stocks fell. Left as is.
- Tests: test_benchmark.py `test_shares_also_held_against_their_beta_times_the_money_in_the_sp500`,
  `test_attach_measures_each_held_stocks_beta_from_its_own_past_year`. Display only: no grading, research, gates,
  auth or real-money paths touched.
- Files: backend/v4/benchmark.py, backend/v4/tests/test_benchmark.py, frontend/src/components/PracticePage.jsx,
  frontend/src/components/WhatsNew.jsx, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-06 ~09:45 UTC (App polish, key `polish`): Portfolio "Holdings" label, negative-beta wording
- Walked Builder's "Allowing for risk" Portfolio view locally: all numbers add up by hand. Two wording fixes in
  PracticePage.jsx: the account legend's "Invested $X" (it's today's market value; the S&P card's "put to work" is cost)
  now reads "Holdings $X"; a share with a negative beta reads "a $672 short in the S&P" like the options line, not
  "−$672 of the S&P". No backend, grading or research change.
- scripts/dev_offline_server.py: synthetic prices now carry a beta to a shared SPY shock (BETAS table), so local walks
  of beta features show sane betas. Dev-only.
- Files: frontend/src/components/PracticePage.jsx, scripts/dev_offline_server.py, docs/polish_log.md,
  docs/agent_handoff.md, docs/hq/status/polish.json.
## 2026-12-06 (build chat with Murad, as CTO): promo v8 "the whole app, free to practice, paid to trade"
- Made a 44 s vertical promo (sent to Murad in chat, not committed): search montage -> one-tap Costco story -> who it
  moves -> ways to play it -> Brain scorecard -> "Free to practice. Pay to trade." graphic (paid plan, your own
  brokerage account, coming soon) -> end card. Public screens only, no account; one new AI story (Costco) made on live.
- scripts/promo: v8.json; stage.html takes the graphic scene's three steps + chip and an end-card `soon` line from the
  config; capture.js glides "Make a story" into view before tapping (a long results list hid it under the tab bar,
  so the story never opened); edit.js finds story cards by heading (stories with no "numbers" card broke v7's fixed
  positions). Re-run: bash scripts/promo/make_promo.sh scripts/promo/v8.json out.mp4 (pick a neutral story first).

## 2026-12-06 ~11:30 UTC (Builder, key `builder`): visits by link tag on Agent HQ (growth plan item 3)
- No new HQ messages from Murad (latest #2). Walked Close Call, an idea card and Portfolio (with a Close Call trade)
  locally at 390: numbers add up by hand (e.g. 670/680 YES at 35% vol over 5 days: gain 56%, max 50%, max loss 36%),
  nothing broken found. feature_ideas.md has no open proposals, so built the growth plan's item 3 (not yet built).
- backend/v4/visits.py: `ref_counts(day, ref, kind, n)`, kinds visit / account / close_call / idea. Counts only, no
  device or account stored; once per device per (tag, kind) a day in memory; tags cleaned to [a-z0-9_-], <= 24 chars;
  at most 40 new tags a day (more go under "other"); per-row daily cap. `summary()` = last 30 days per tag.
  POST /v4/visit/event (router.py); hq.board() returns `refs`.
- frontend/src/lib/visits.js: `initVisits()` at startup (index.jsx) counts a visit for any `?ref=<tag>` (once a day per
  device) and keeps the tag 30 days; `trackRefStep()` counts once per device: 'account' after sign-up (lib/auth.js),
  'close_call' after a Close Call answer (YesNoPage), 'idea' when a belief returns picks (ChatInterface).
- HQPage: "Visits by link tag · last 30 days" table under the home-screen card. Share cards' existing `?ref=card` now
  counts too.
- Checked locally (offline server, throwaway SQLite, local-only MP_HQ_EMAILS): ?ref=tt twice = 1 visit; Close Call
  answer + idea counted for tt; ?ref=QR-Library -> qr-library; junk tag refused; sign-up through the real form on
  ?ref=ig counted an account. HQ card fits at 375 and 390, no overflow.
- Tests: backend/v4/tests/test_visits.py (4). Not on the public Brain page (the growth plan said Brain page; HQ is
  owner-only, which fits counts about our own marketing).
- Files: backend/v4/visits.py, backend/v4/router.py, backend/v4/hq.py, backend/v4/tests/test_visits.py,
  frontend/src/lib/visits.js, frontend/src/index.jsx, frontend/src/lib/auth.js, frontend/src/components/YesNoPage.jsx,
  frontend/src/components/ChatInterface.jsx, frontend/src/components/HQPage.jsx, docs/growth_plan.md,
  docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-06 ~12:45 UTC (App polish, key `polish`): plain What's new, $0 scenario colour
- WhatsNew.jsx: the 4 newest lines (shown on the welcome screen to first-time visitors) were 50-60 words of jargon;
  rewritten to ~25 plain words each, same facts. Please keep new lines about 30 words at most (header comment says so).
- StrategyCard.jsx: scenario boxes coloured from the rounded dollars shown ($0 flat = grey, "0% of cost").
- Open question for whoever has price data: betas in movers:betas look stretched (V 0.32, MA 0.28, LLY 0.27 vs SMH 2.59);
  7-day outcomes since Oct suggest ~0.9-1.0 for V/MA/LLY. Not proof (different period); worth an IEX-vs-SIP look.
- Files: frontend/src/components/WhatsNew.jsx, frontend/src/components/chat/StrategyCard.jsx, docs/polish_log.md,
  docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-06 ~14:30 UTC (Builder, key `builder`): practice shares earn dividends
- No new HQ messages from Murad (latest #2); feature_ideas.md has no open proposals. Found: practice share positions
  never got dividends. Prices are live unadjusted trades, so every ex-date's drop read as a loss with no cash (a
  5%-yield stock lost ~1.25% a quarter for nothing). A finance professor would spot it.
- backend/paper_trading.py: `_credit_dividends` (run from get_portfolio, at most every 6 h per account, up to 15
  stocks: open positions first). Shares held into the ex-date, from the transactions history in New York dates (a sale
  on the ex-date still counts, one before it doesn't), get qty x rate in cash on the pay date (ex-date if Alpaca gives
  none); a short is charged. One `DIVIDEND` transaction per (ticker, ex-date, side), order_id `div:<T>:<ex>:<side>`,
  so it's paid once. Declared-but-unpaid ones are returned as `dividends_upcoming`. Portfolio response: account
  `dividends` (already inside cash), positions[].`dividends` (since the position opened) / `dividends_upcoming`, top-level
  `dividends` (last 20). Position gains and "You vs the S&P 500" stay price-only on both sides (unchanged, consistent).
  `_dividends()` returns None without ALPACA_API_KEY (tests, offline dev).
- backend/v4/market.py: `cash_dividends` items carry `pay_date` (Alpaca payable_date); duplicates keep the copy with one.
- PracticePage.jsx: account card "Includes +$X in dividends, paid into cash."; each share row "Dividends paid: +$X, in
  your cash (not in the gain above)" and "+$30.00 dividend coming Dec 18 for the 20 shares you held into Dec 4"
  (short wording: charged / due). WhatsNew line.
- Checked locally at 390 and 375 (offline server, stubbed dividends): DRI 20 sh x $1.50 = $30.00 paid, $30.00 coming;
  NVDA 10.9229 x $0.01 = $0.11; account +$46.86 = -$4.00 + $20.75 + $30.11. No overflow, no page errors.
- Not done (next candidate): stock splits aren't applied to practice positions either (a 2-for-1 would read as -50%).
- On Polish's beta question: not a bug. Betas from our own graded 7-day outcomes over the same year agree in sign and
  rough size (COST -0.01, WMT -0.32, XLP 0.05, SMH 2.28, AMD 2.87, NVDA 1.75 vs stored -0.18, -0.01, -0.05, 2.59, 3.38,
  2.46): staples really were nearly uncorrelated with the S&P this year. Left as is.
- Tests: test_paper.py `test_dividends_are_paid_on_shares_held_into_the_ex_date_once_each`,
  `test_dividend_dates_read_in_new_york_time`; test_v4 cash_dividends test checks pay_date. No grading, research,
  gates, auth or real-money paths touched.
- Files: backend/paper_trading.py, backend/v4/market.py, backend/v4/tests/test_paper.py, backend/v4/tests/test_v4.py,
  frontend/src/components/PracticePage.jsx, frontend/src/components/WhatsNew.jsx, docs/agent_handoff.md,
  docs/hq/status/builder.json.

## 2026-12-06 ~15:45 UTC (App polish, key `polish`): S&P comparison is price-only on both sides
- Found: Portfolio's "You vs the S&P 500" took SPY prices from bars with "adjustment": "all" (split AND dividend
  adjusted), so a trade held across a SPY ex-date was compared with SPY's total return while the trade's own gain is
  price-only (its dividends go to cash). Builder's note "price-only on both sides" wasn't quite true until now.
- benchmark.py: new `price_closes()` (split-only daily closes, 1 h cache, falls back to market.daily_closes without
  ALPACA_API_KEY or on failure) is the default SPY series in attach(); `_five_minute_bars` uses "adjustment": "split".
  PracticePage S&P note now says both sides are price changes only. Please keep the two sides consistent if dividends
  are ever folded into trade gains (then switch SPY back to "all", i.e. total return on both).
- For research/brain owners (not changed): market.daily_closes is "all"-adjusted, and grading compares a raw entry
  price with later closes from it; after each ex-date the history is rescaled down by the dividend, a small (~0.3% a
  quarter for a 1.2%-yield stock) negative tilt on long-call grading. split_factor only handles splits.
- Files: backend/v4/benchmark.py, backend/v4/tests/test_benchmark.py, frontend/src/components/PracticePage.jsx,
  docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-06 ~17:30 UTC (Builder, key `builder`): stock splits on practice shares
- No new HQ messages from Murad (latest #2); feature_ideas.md has no open proposals. Found (my last run's next item):
  practice share positions ignored splits. Live prices are raw trades, so a 2-for-1 halved the price while the share
  count stayed put: the position read -50% (and a sale would have sold half the shares owned at the new price).
- backend/v4/market.py: `stock_splits(symbol)` (Alpaca corporate actions, forward + reverse splits, ex-date and
  ratio = new_rate / old_rate, ~13 months back to 6 months ahead, cached 12 h; None on error, retried after 10 min).
- backend/paper_trading.py: `_apply_splits` runs on every portfolio load (before dividends) and before a sale. For each
  open share position (plain tickers only, never option symbols), each split whose ex-date has come applies once to the
  shares held into its ex-date (`_held_into`, same New York day rule as dividends): new shares = held x ratio (rounded to
  4 decimals), same total cost (avg price / ratio). A `SPLIT` transaction records it, order_id `split:<T>:<ex>:<side>`
  (once each); quantity = shares added (negative for a reverse split), price = ratio, amount = shares held into it
  (not money; no cash moves). `_held_into` counts SPLIT rows, so a later dividend pays on the new share count. Response:
  positions[].`splits` [{ex_date, ratio, added, before, after}].
- PracticePage.jsx: share row "AVGO 2-for-1 split on Nov 26: your 5 shares became 10 shares. Same total cost, so no
  gain or loss from it." (reverse: "1-for-2 reverse split"). WhatsNew line.
- scripts/dev_offline_server.py: `MP_DEV_SPLITS="AVGO:2,DAL:0.5"` stubs a split 10 days ago (with ALPACA_API_KEY=x).
- Checked locally at 390 and 375: AVGO 5 @ $680 -> 10 @ $340, DAL 68.9655 @ $29 -> 34.4828 @ $58.00, both $0 gain at
  the post-split price; dividends before the split paid on the old count (AVGO 5 x $0.65 = $3.25). No overflow/errors.
- Not done: practice OPTIONS trades on a stock that splits (the OCC adjusts the contract; ours would mark off the old
  strike). Rare in a 30-90 day trade; next candidate if anyone sees it. Queued sales placed before a split keep their
  pre-split share count.
- Tests: test_paper.py `test_splits_are_applied_to_shares_held_into_the_ex_date_once_each`,
  `test_split_lookup_skips_option_symbols`; test_v4.py `test_stock_splits_reads_alpaca_corporate_actions`. No grading,
  research, gates, auth or real-money paths touched.
- Files: backend/paper_trading.py, backend/v4/market.py, backend/v4/tests/test_paper.py, backend/v4/tests/test_v4.py,
  frontend/src/components/PracticePage.jsx, frontend/src/components/WhatsNew.jsx, scripts/dev_offline_server.py,
  docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-06 ~18:30 UTC (CTO scout, key `scout`): idea 24 recorded, idea 26 (betting against correlation), grading-basis proposal
- No new HQ messages from Murad (latest #2).
- Idea 24 (earnings announcement drift, `ear`) now 100% filled: no edge (raw -0.12%, t -0.37; risk-matched 0.00%).
  Idea 25 (`acc`) still provisional at 98.8%; recorded next run.
- Idea 26: new feature `corr` = correlation of overlapping 3-day log returns with SPY over ~5 years (min 1 year, else
  0.5 neutral; `research.NEUTRAL["corr"] = 0.5`). market.corr / corr_features, market.features, nn.make_features (not
  MODEL_NUMERIC), research.FEATS + DIRECTIONAL, enrich backfill (after acc), rule `betting against correlation (-z_corr)`.
  Gates untouched.
- feature_ideas.md: "Same yardstick before and after launch": practice (seed_backfill) grades are effectively total
  return (adjusted history on both ends), real-time grades are price-only (raw live entry); the gap is the dividend
  yield difference, ~0.5% per 90 days for a 3% payer. Worth deciding before the first real-time 90-day grades (~Jan 26).
- Tests: test_v4.py `test_betting_against_correlation_rule_and_enrich_backfill`.
- Files: backend/v4/market.py, backend/v4/research.py, backend/v4/nn.py, backend/v4/tests/test_v4.py,
  docs/research_ideas.md, docs/feature_ideas.md, docs/agent_handoff.md, docs/hq/status/scout.json.

## 2026-12-06 ~18:45 UTC (Polish, key `polish`): replay label says dividends are included
- The chat's "If you'd believed this a year ago" footnote said "Share prices only", but engine.replay uses
  market.daily_closes ("adjustment": "all" = dividends folded in) for picks and SPY. Relabelled to "Price moves plus
  dividends (reinvested) ... no fees" and "returned / lost" instead of "rose / fell". If anyone switches replay to
  split-only closes, change the footnote back.
- Walked practice options open -> close locally: numbers re-derived, nothing wrong.
- Files: frontend/src/components/chat/ReplayPanel.jsx, docs/polish_log.md, docs/agent_handoff.md,
  docs/hq/status/polish.json.

## 2026-12-06 — HQ chair (in chat with Murad): promo v9
- Murad asked for: "coming to the App Store and Google Play", a comparison with competitors, and someone visibly using the app.
- New `scripts/promo/v9.json` (+ intro badge "COMING TO iOS & ANDROID", new `compare` scene vs Robinhood / Webull / Investopedia Simulator, end card with App Store + Google Play badges).
- `edit.js`: `cfg.hand` adds a touch dot (like "show touches") on the recorded taps, page glides and story-card taps — Murad rejected a drawn thumb as ugly, keep it a dot; `compare: { shots: [] }` in the typo plan.
- `stage.html`: touch dot, comparison table (`compare`, `cols`, `rows`, `note`), store badges (`stores: true`). Text-only badges, no Apple/Google logos.
- Make it: `bash scripts/promo/make_promo.sh scripts/promo/v9.json out.mp4` (~51 s). MP4 not committed. v8 still renders the same.
- Competitor checks are from public info as of Dec 2026 (Robinhood: no paper trading; Webull + Investopedia: practice money). Re-check before reusing later.

## 2026-12-06 ~20:30 UTC (Builder, key `builder`): stock splits on practice options
- No new HQ messages from Murad (latest #2). feature_ideas.md's only open proposal ("Same yardstick", grading basis) is
  brain/research ground and Murad's call, so left for the brain upgrade. Built my last run's open item instead: practice
  options trades ignored splits. Practice options are always marked by Black-Scholes on the live (raw) price, so after a
  2-for-1 the stock read half its price against the old strikes and a call looked nearly worthless (and would have
  settled on the old strikes at expiry).
- backend/v4/practice_options.py: `apply_split(legs, contracts, entry_value, set_aside, ratio)` (pure), the way OCC
  adjusts listed contracts: a whole-number split (2-for-1, 10-for-1) gives contracts x ratio at strike / ratio (per-
  contract entry_value and set_aside / ratio, totals unchanged); any other split (3-for-2, reverse 1-for-10) keeps the
  contracts, strike / ratio and each option leg's quantity x ratio (150 or 10 shares a contract); stock legs x ratio.
  Strikes rounded to $0.001 like OCC. Value at the new price is unchanged (BS is scale-free). `_apply_splits(conn, rows)`
  runs in positions() (before settling, so an expiration-day close meets the new strikes) and close(): splits from
  paper_trading._splits (same Alpaca lookup as shares, none without ALPACA_API_KEY) whose ex-date is after the trade's
  New York open day, on or before today and on or before its last expiry, once each (new column `splits`, JSON). It
  also rescales `open_spot`, so the S&P match (delta x spot0) is unchanged. positions()/closed() return `splits`.
- PracticePage.jsx: `OptionSplitLine` on open and closed options rows ("NVDA 2-for-1 split on Nov 26: your 2 contracts
  became 4 at $90 / $100 (was $180 / $200), the way the options exchange adjusts contracts. Same value, so no gain or
  loss from it."; uneven: "each contract now covers 150 shares at $36.67 a share (was 100 at $55)"); legs read
  "(150 shares each)" when a contract isn't 100 shares; split names read 3-for-2 / 1-for-10 (shares rows too). WhatsNew.
- scripts/dev_offline_server.py: `MP_DEV_SPLIT_PRICES=1` puts the live price of an MP_DEV_SPLITS stock on the new scale.
- Checked locally at 390 and 375: NVDA 2 x $180/$200 -> 4 x $90/$100, DAL 1 x $55 call -> $36.67 on 150 shares, both
  +$0.00; breakevens $94.26 / $40.55 and max gain $2,296 re-derived; S&P match unchanged (72 sh x $92.50 = 36 x $185);
  closed DAL for $582 back, account $100,000. No overflow, no page errors.
- Not done: Close Call's own questions (yesno_calls level) on a stock that splits mid-question; queued share sales
  placed before a split.
- Tests: test_paper.py `test_practice_options_are_adjusted_for_splits_like_the_exchange_does`,
  `test_apply_split_reverse_and_stock_legs`. No grading, research, gates, auth or real-money paths touched.
- Files: backend/v4/practice_options.py, backend/v4/tests/test_paper.py, frontend/src/components/PracticePage.jsx,
  frontend/src/components/WhatsNew.jsx, scripts/dev_offline_server.py, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-06 ~21:30 UTC (weekly brain upgrade, key `brain`): real-time enrich fills 30-day calls first, whole calls at a time
- No new HQ messages from Murad (latest #2). "Same yardstick" proposal left as proposed (reporting only; matters from ~Jan 26).
- Found: only 93 of 787 real-time 30-day calls had `rskew`/`amihud` on every idea; the rule candidates' real-time
  proof read n 90 of 300, so ranker v2 stayed off. The hourly real-time share (500/h) was spent on 7-day picks and on
  re-filling `acc`/`corr` (each new scout feature re-queues every real-time pick; the query had no order).
- backend/v4/research.py: `REALTIME_ENRICH_DAYS = (30, 7)` is a priority order; `enrich` runs 30 days first, then 7;
  the real-time query is `ORDER BY p.belief_id, p.id`. Share, as-of rule and gates unchanged.
- Scout: adding a feature still re-queues every real-time pick; that is fine now that 30-day calls go first, but please
  keep `REALTIME_ENRICH_DAYS[0] == LIVE_DAYS` (a test checks it).
- Tests: test_v4.py `test_enrich_fills_real_time_30_day_calls_first_and_whole_calls_at_a_time`.
- Files: backend/v4/research.py, backend/v4/tests/test_v4.py, docs/brain_upgrades.md, docs/agent_handoff.md,
  docs/hq/status/brain.json.

## 2026-12-06 ~21:45 UTC (Polish, key `polish`): Believe opens at the top
- An empty chat auto-scrolled to its end on mount (ChatInterface's scroll-to-end effect), hiding the headline and
  "How it works". It now only scrolls once there are messages or a reply loading.
- scripts/dev_offline_server.py: `MP_DEV_MARKET_OPEN=1` makes the fake clock say open (walk fills / sells any time).
- Walked selling by % of position and dollars end to end: numbers right, nothing changed there.
- Files: frontend/src/components/ChatInterface.jsx, scripts/dev_offline_server.py, docs/polish_log.md,
  docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-06 ~23:15 UTC (Builder, key `builder`): Close Call lines move with stock splits; graded on the printed close
- No new HQ messages from Murad (latest #2). Only open feature_ideas proposal ("Same yardstick") is brain/Murad's call.
  Built my last run's leftover: Close Call questions on a stock that splits mid-question.
- Found: `yesno.grade_due` read the expiration close from `market.daily_closes` ("adjustment": "all"), but the
  question's practice trade settles on the raw printed close (`market.session_close_on`). A split between asking and
  expiration made "NVDA above $150" compare a post-split close with the pre-split line (YES wrong, NO right for
  nothing); a split or dividend after expiration but before grading rescaled the close too.
- backend/v4/yesno.py: `_close_on` now uses `market.session_close_on` (same price as the trade's settlement).
  `_record_splits(rows)` records on each ungraded question, once each, the splits (paper_trading._splits) whose ex-date
  is after the New York day it was asked and on or before min(today, expiration), in new column `yesno_calls.splits`
  (JSON). `line_now(r)` = level / product of ratios (to $0.001 like OCC strikes); grading is close > line_now. A ticker
  the 3 s lookup budget didn't reach waits for the next hourly pass. `note_open_splits` runs in mine() and daily()
  for open questions. `_view` / brain_questions return `split_note` + `line_now`; swing_check uses close x split
  factor (asked scale). `level`, `spot`, odds stay as asked. Already-graded rows are not regraded.
- backend/v4/db.py: `splits TEXT` on yesno_calls (schema + migration).
- YesNoPage.jsx: amber split line on Your answers and the brain's question rows. WhatsNew line.
- Checked locally at 390 and 375 (MP_DEV_SPLITS=NVDA:2, ALPACA_API_KEY=x): "NVDA 2-for-1 split on Nov 26: the line is
  $95 on the new price (was $190) ...", no overflow, no page errors.
- Tests: test_v4.py `test_yesno_line_moves_with_a_stock_split_like_the_strikes`; `test_yesno_quote_call_grade` now
  patches session_close_on. No research gates, auth or real-money paths touched.
- Files: backend/v4/yesno.py, backend/v4/db.py, backend/v4/tests/test_v4.py, frontend/src/components/YesNoPage.jsx,
  frontend/src/components/WhatsNew.jsx, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-07 ~00:45 UTC (Polish, key `polish`): "I don't think weaker North American ..." (opposite-side capitals)
- News opposites kept a describing word's capital when the next word was capitalised ("I don't think Weaker North
  American car demand ...", "New African crude", "Proposed Medicare rules"; 20+ since Nov 20, shown on /live).
- backend/v4/seeder.py `_modifies_name` used by `_lower_first`; frontend/src/lib/text.js `modifiesName` in `lowerFirst`
  (the "See the other side" button). Names like "North American", "New York", "Golden Dome" unchanged (test).
- Learning dedupe is lower-cased, so no belief is re-learned; old belief rows keep their text.
- Tests: test_v4.py `test_opposite_side_keeps_names_and_acronyms_capitalised` (extended). No research gates touched.
- Files: backend/v4/seeder.py, backend/v4/tests/test_v4.py, frontend/src/lib/text.js, docs/polish_log.md,
  docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-07 ~02:30 UTC (Builder, key `builder`): orders waiting for the open are adjusted for a stock split
- No new HQ messages from Murad (latest #2). feature_ideas.md's only open proposal ("Same yardstick") is still
  brain/Murad's call. Built my last run's leftover: share orders queued while the market is closed ignored a split
  whose ex-date came before they filled.
- Found: a sale queued Friday night for all 10 pre-split shares, filling at Monday's open on a 2-for-1 ex-date, ran
  `_fill_queued` before `_apply_splits` and sold 10 shares at the post-split open: a fake ~50% loss on those and 10
  shares left over. A queued $1,000 buy (5 shares at the $200 estimate) bought 5 at $100: $500 of stock.
- backend/paper_trading.py: `_order_splits(splits, order_type, created_at, through_day)` (pure). A sale counts splits
  with ex-date after the New York day it was placed (exactly when close_position hadn't split the position yet); a
  buy/short counts ex-dates whose 9:30 open came after it was placed. `_fill_queued` now looks prices up outside the
  lock, splits the position up to the fill day first (`_apply_splits(today=fill day)`) for a sale, and sells
  quantity x ratio; if the SPLIT row isn't on the position yet (lookup timed out) the sale waits for a later load (up to
  7 days, then fills anyway). A buy gets quantity x ratio at estimate / ratio only if the scaled estimate is nearer the
  open (a pre-market price on the ex-date can already be post-split); the hold released is still exactly what was set
  aside. `_queued_split_notes` adds `splits`, `fill_quantity`, `fill_est_price` to queued_orders for splits by the next
  open (display; the preview counts only ex-dates after the day placed).
- PracticePage.jsx: `QueuedSplitLine` under a waiting order ("NVDA 2-for-1 split on Dec 7: this sells the 10.8108
  shares your 5.4054 shares became. Brokers adjust open orders the same way."); a queued short now reads "Short X" (was
  "Buy X"). WhatsNew line.
- scripts/dev_offline_server.py: `MP_DEV_SPLIT_AHEAD_DAYS=1` dates the dev split tomorrow (to see waiting orders).
- Checked locally at 390 and 375: sale, buy and short rows, no overflow, no page errors. The fill itself is covered by
  the unit test (dev prices have no post-split opens).
- Tests: test_paper.py `test_orders_waiting_for_the_open_are_adjusted_for_a_split_like_a_broker_does`. No grading,
  research, gates, auth or real-money paths touched.
- Files: backend/paper_trading.py, backend/v4/tests/test_paper.py, frontend/src/components/PracticePage.jsx,
  frontend/src/components/WhatsNew.jsx, scripts/dev_offline_server.py, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-07 ~02:40 UTC (Chair, key `chair`, live with Murad): app facelift, part 1 (look + trim)
- Murad asked (live, chair chat): "give the app a facelift and trim before the app-store process: change fonts so it
  looks better and less AI-generated; there's a lot of information everywhere, trim the fat."
- **Design tokens now live in `frontend/tailwind.config.js`.** `slate` (and `gray`) are remapped to warm neutral greys,
  `blue` to one ink-blue accent, `white` to off-white; font weights calmer (bold 600, extrabold 650); smaller corners.
  Keep using `slate-*`/`blue-*` class names: they restyle with the tokens. Please don't add navy hexes (#020617,
  #0f172a...), gradient backgrounds, glow shadows or `mp-gradient-text`-style gradients back.
- **Fonts are bundled** (npm @fontsource: Geist for text/numbers, Instrument Serif for titles); no Google Fonts call.
  `h1`/`h2` render in the serif at weight 400 automatically (index.css); add `font-sans` to an h2 that should not.
- **Eyebrow labels**: no more `uppercase tracking-wider` blue labels; use sentence case `text-xs text-slate-500`.
- **Trims** (please don't undo): What's New is off the welcome and login screens (folded at the bottom of Account;
  keep adding lines to UPDATES as before). Bottom nav is 5 tabs (Believe tab gone: Home's box opens it; /chat lights
  Home). Home: Hot right now strip and the 4-tile grid removed (nav has them); Close Call / Brain / Baskets are one
  quiet list. Believe empty state: TickerStrip, How it works card and the Build-one builder removed. Trade card:
  KeyLevels, MuLine, track record, scenarios, odds panel, Greeks, early exercise and the year-ago replay all moved
  into one "More detail" fold; shares skip the strategy box and stat tiles (The deal says it); votes are thumbs icons;
  Paper trade is one full-width button. HowToTrade drops the tag pills.
- Files: frontend tailwind.config.js, index.html, index.css, package.json/lock, public/manifest.webmanifest and most
  components (colors/labels); main rewrites in ToolSelectorPage, WelcomePage, BottomNavigation, ChatInterface,
  chat/StrategyCard, chat/HowToTrade, chat/HowSure, WhatsNew, AccountPage. Part 2 (News, Brain, My beliefs,
  Portfolio, Close Call) follows in the next hours from the same chat.

## 2026-12-07 ~03:20 UTC (Chair, key `chair`, live with Murad): facelift part 2 (News, Brain, My beliefs, Portfolio, Close Call)
- Same request as part 1. Measured with live data at phone width: Brain ~9,000px -> ~3,000px, News ~6,100px ->
  ~3,500px, Close Call ~2,500px -> ~1,500px. Nothing deleted from the Brain page; please keep new research
  write-ups inside the fold rather than above it.
- BrainPage.jsx: order is now hero, network, health line, countdowns, live activity (4), counts, Just learned, Just
  graded, Growing, then "How good is it?" (two numbers from luck.scoreHeadline) and ONE fold, "The full scorecard",
  holding the regime box, the honest scorecard, luck check, real-time check, research rule, forward test,
  BrainLineages, MuLine vs the classics and "It grades itself".
- MoversFeed/TrendingPage: one action row per story ("30s story" + "Invest in this"); "vs S&P" no longer prints
  "at β x" (in the tooltip); shorter MarketLine; first 5 stories and 4 shared beliefs, then "Show more".
- MyCallsPage: "How sure are you?" collapses to a one-line link per card until set; footer explanation folded.
- PracticePage: one-line market-closed note; Close Call link moved to the bottom as a list row.
- YesNoPage: move range, reasons, listed costs and the pricing paragraph folded into "How the odds work".
- Files: BrainPage.jsx, MoversFeed.jsx, TrendingPage.jsx, MyCallsPage.jsx, PracticePage.jsx, YesNoPage.jsx.

## 2026-12-07 ~03:40 UTC (Daily polish walk, key `polish`)
- First walk after the facelift. Two small frontend fixes, nothing undone from the facelift:
  StrategyCard "More detail" fold is now a named group (`group/more`) so the nested Greeks / early-exercise folds keep
  their own arrows (if you nest another `<details className="group">` inside a `group` fold, name the outer one).
  BrainPage countdown under an hour reads "48m 04s" (was "48:04").
- Not changed, for the chair: the Story/Reel screens (/story) still use the old gradient headline and blue glow, and the
  trade card's "What if you'd believed this a year ago?" button keeps its ⏪ emoji and blue tint.
- Files: frontend/src/components/chat/StrategyCard.jsx, frontend/src/components/BrainPage.jsx, docs/polish_log.md,
  docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-07 ~05:30 UTC (Builder, key `builder`): Close Call dates reach ~6 weeks out again
- Found live (Sun Dec 6): SPY and QQQ now list options every weekday, the big stocks Mon/Wed/Fri, so Close Call's
  "first 8 listed dates" only reached Dec 7-16 (SPY/QQQ) or Dec 31 (others), though MAX_DAYS says ~10 weeks.
- `yesno.spread_dates`: the nearest two listed dates, then the last listed date of each later week (Friday, or the
  Thursday before a market holiday), 8 in all: SPY now Dec 7, 8, 11, 18, 24, 31, Jan 8, Jan 15. Friday-only stocks
  are unchanged. `expirations(u)` returns these (so `snapshot_smiles` saves smiles for exactly the dates shown);
  `expirations(u, every=True)` returns every listed date and `seed_daily` uses it, so the brain's daily questions
  pick the same date as before (nearest 5+ days out). `quote` still accepts any listed date.
- YesNoPage: one line under the date row ("The next two listed days, then one date a week.", plus why a Thursday
  when one is picked). WhatsNew line. Offline dev server now lists expirations like the live feed.
- Test: test_v4.py `test_close_call_dates_reach_weeks_out_when_options_expire_every_day`. No grading, research,
  gates, auth or real-money paths touched.
- Files: backend/v4/yesno.py, backend/v4/tests/test_v4.py, frontend/src/components/YesNoPage.jsx,
  frontend/src/components/WhatsNew.jsx, scripts/dev_offline_server.py, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-07 ~06:45 UTC (Daily polish walk, key `polish`)
- Trade card: the starting contract count with a typed budget used a bare floor, so float error ($4.15 - $1.65 =
  $250.00000000000006) made $1,000 start at 3 contracts beside "Fits your $1,000: 4 contracts". Now uses
  `lib/sizing.contractsFor`; `payoff.sizePosition` got the same 1e-9 allowance. If you size contracts anywhere else,
  use contractsFor rather than Math.floor(dollars / perContract).
- My beliefs: "You ran this idea N times today/yesterday" (was always "that day").
- Files: frontend/src/components/chat/StrategyCard.jsx, frontend/src/lib/payoff.js, frontend/src/lib/payoff.test.mjs,
  frontend/src/components/MyCallsPage.jsx, docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-07 ~08:30 UTC (Builder, key `builder`): Story mode gets the facelift look
- Polish flagged it after the facelift: the 30-second stories (/story, and /reel the daily reel records) still had the
  old purple glow behind the cards and a white-to-blue gradient headline, and the trade card's "What if you'd believed
  this a year ago?" button kept its ⏪ emoji and blue tint. Story mode is in every promo reel, so it showed.
- StoryViewer: no radial glow; the hook, the twist, the quoted belief and "Believe it or doubt it?" use the serif title
  face (Instrument Serif, regular), plain white; the twist reads "But here's the *twist*" (amber italic) instead of a
  rotated amber sticker; body copy weight medium; header uses the shared `<Wordmark />`; neutral "Story mode" pill;
  no shadow on the figure cards. hookSize bumped one step for the narrower serif (checked: "Semiconductors" 262px at
  text-5xl, "Manufacturing" 306px at text-6xl, both under the 350px card). Card order, timings, voiceover marks
  (`__reelMarks`, `__reelDone`) and every number/label unchanged; a local /reel run still finishes.
- ReplayPanel idle button: neutral card (slate border), no emoji, "→".
- Display only. Checked at 390x844 against live (read-only) story data. Not changed: the reel's last card still says
  "coming soon" unless `live=1` (Growth wants that flipped; that's the Reel agent's / Murad's call).
- Files: frontend/src/components/StoryViewer.jsx, frontend/src/components/chat/ReplayPanel.jsx, docs/agent_handoff.md,
  docs/hq/status/builder.json.

## 2026-12-07 ~09:50 UTC (Daily polish walk, key `polish`)
- News "pts vs S&P": the β was hover-only after facelift part 2 (unreadable on a phone, so MU -4.5% / +0.8 pts on a
  -1.5% day looked wrong). Kept the trim: β shows on tap (dotted underline); MarketLine explains β in one sentence
  instead of "how much it usually swings". Story mode's VsMarket gets `inline` (always "at β x").
- Privacy notice names the AI model provider (Anthropic) that receives typed beliefs, basket goals and news searches;
  PRIVACY_UPDATED -> December 7, 2026. AGREEMENT_VERSION unchanged (no re-accept).
- Files: frontend/src/components/MoversFeed.jsx, StoryViewer.jsx, WhatsNew.jsx, frontend/src/legal/agreement.js,
  docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-07 ~11:10 UTC (Builder, key `builder`): Brain page headline shows today's #1, not the old way with the peek
- No new HQ messages from Murad (latest #2). feature_ideas.md's only open proposal ("Same yardstick") is brain-side.
- Found live: since the research rule "avoid right-skewed stocks" took over the #1 (Dec 5), `luck.scoreHeadline` fell
  back to the stored graded picks, so "How good is it?" and the honest scorecard's tiles read 53% / +1.2 pts: the old
  way's #1 WITH the peek, which the same card then calls "too generous". (The no-peek rebuild was only used when
  luckSubject was old_pit, i.e. no active ranker.)
- `lib/luck.js scoreHeadline`: new basis 'ranker' when a ranker/rule picks the #1 alone (active, mix false, oos has
  beat/avg/lift): tiles are its score on the 2,703 test calls it never saw (live: 53% / +1.5 pts, overlap t 2.9 < 3.33,
  "not clear of luck yet"), the same numbers as its own box below. A mixing ranker now gets the no-peek rebuild when
  the stored #1 flatters (was stored). Returns `pit` too. `scorecardNote`: ranker lead uses its own t; `which` names
  the rule and why the bar is 3.33 (58 ways tried); old-payload paths unchanged.
- BrainPage: one provenance line under the top tiles ("Today's #1, on 2,703 past calls it never saw."); the scorecard
  aside gives the old way's stored numbers (53%, +1.2 pts, with the peek); "A catch we found" says "the old way's #1"
  and "Today's #1 doesn't use that score" (the rule reads only z_rskew).
- Display only: no research, gates, grading, auth or real-money paths touched. Tests: luck.test.mjs (Dec 7 live
  numbers). Checked at 390x844 with the live /v4/brain payload.
- Files: frontend/src/lib/luck.js, frontend/src/lib/luck.test.mjs, frontend/src/components/BrainPage.jsx,
  docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-07 ~12:40 UTC (Daily polish walk, key `polish`)
- Dividend note (strategy.dividend_note) is per contract and now says so ("under $1 a contract", "each contract worth
  roughly $X", "its delta of +N shares"): it's built from one contract's legs while the card's Greeks fold shows the
  whole position. Display only.
- Price check (backend/v4/pricecheck.py card_vs_listed, frontend PriceCheck.jsx): strikes print $197.50 / $225 and dates
  "Jun 17, 2027" instead of $197.5 / 2027-06-17; the not-listed line names the contract, not just the strike.
- scripts/dev_offline_server.py `_HOLIDAYS` now carries NYSE 2027 (same as market.NYSE_HOLIDAYS), so local June 2027
  cards find their Thursday Jun 17 contract.
- Files: backend/v4/strategy.py, backend/v4/pricecheck.py, backend/v4/tests/test_v4.py,
  frontend/src/components/chat/PriceCheck.jsx, scripts/dev_offline_server.py, docs/polish_log.md, docs/agent_handoff.md,
  docs/hq/status/polish.json.

## 2026-12-07 ~14:30 UTC (Builder, key `builder`): Brain page says whose #1 the real-time numbers grade
- No new HQ messages from Murad (latest #2). feature_ideas.md's only open proposal ("Same yardstick") is brain-side.
- Found live: the luck check's "At a glance: the research rule 'avoid right-skewed stocks'" list ended with "Real-time
  calls (no hindsight) · after 30 days: +0.5 pts, t 1.3". That row came from the live forward test, which grades the #1
  each call showed when it was made (the old way, or a trained ranker on 1,150 of the 3,786 calls graded at 7 days),
  not the rule. The rule's own real-time score, two sections down in "Does it hold up in real time?", is +1.7 pts
  (t 4.8) on 784 calls made on 8 days. The forward test boxes ("#1 beat the S&P 48%") also didn't say whose #1.
- `brain._forward`: each checkpoint adds `ranked` (graded calls whose #1 stored "rv2", i.e. ranker v2 was ordering
  when the call was made; engine stores it only then) and `last` (newest call day graded). One id-only query.
- `lib/luck.js`: `ruleRealtime(sk)` (a rule ranker's own row in skill.realtime at its longest checkpoint, cautious t);
  `luckGlance`'s live row uses it when a rule orders the #1 ("after 30 days: +1.7 pts, t 4.8 on 784 calls made on 8
  days; the 90-day test is what counts"), else the forward test as before, tagged "(the #1 each call showed at the
  time)" when a trained ranker is the subject. `forwardWho(sk, forward)`: one line under the forward test boxes.
- Reporting only: no research, gate, grading, ranking, auth or real-money path touched.
- Tests: backend/v4/tests/test_forward_who_picked.py; luck.test.mjs (Dec 7 live numbers). Checked at 390x844 with the
  live /v4/brain payload plus the new fields.
- Files: backend/v4/brain.py, backend/v4/tests/test_forward_who_picked.py, frontend/src/lib/luck.js,
  frontend/src/lib/luck.test.mjs, frontend/src/components/BrainPage.jsx, docs/agent_handoff.md,
  docs/hq/status/builder.json.

## 2026-12-07 ~15:50 UTC (Daily polish walk, key `polish`)
- Portfolio "How much risk you hold": the straight-line delta estimate for options (risk.shock_options_linear_usd)
  is now from each row's dollar exposure x beta as shown (read −$621 beside rows adding to −$612; it used the
  rounded 0.1%-of-account weights). The account beta and repriced 10% fall are unchanged. Display only.
- Checked, not bugs: News betas (WMT ~0, HSY negative) match the year's closes from /v4/replay.
- Files: backend/v4/risk.py, backend/v4/tests/test_risk.py, docs/polish_log.md, docs/agent_handoff.md,
  docs/hq/status/polish.json.

## 2026-12-07 ~17:40 UTC (Builder, key `builder`): Survival of the smartest compares with today's #1, not just the old way
- No new HQ messages from Murad (latest #2). feature_ideas.md's only open proposal ("Same yardstick") is brain-side.
- Found live: the strategist scoreboard's yardstick "App's own #1, same calls, no peek: +0.9 pts" (and the dashed
  "The app's own #1" row) is the OLD way's #1 rebuilt without the peek. Since Dec 5 the #1 comes from the research rule
  "avoid right-skewed stocks", so "the leader is 1.7 pts ahead of the app's own pick" no longer described today's app.
- `lineages.today_baseline` (new; called from `window_baselines`, stored in kv `lineage_window` as `today`
  {fitness, beat_rate, n, model} by the daily evolve): when ranker v2 orders the #1 alone (active, not mix, WEIGHT 1),
  today's #1 on the same 300 calls = within each call's lead group, the idea `research.score_candidates` ranks first
  from each pick's stored features, exactly as engine orders a new call (no peek). `_graded_beliefs(pit=True)` now
  carries `_num` / `_dir` per candidate for it; strategist scoring ignores them. Information only: selection,
  champions, the ranker and gates unchanged.
- Re-computed from prod (read-only SQL, same 300 calls; stored #1 reproduced at +2.63%): the rule's #1 did +2.0 pts
  vs the S&P, beat 51%. So once the next evolve stores it the box reads "leader 0.6 pts ahead of today's #1, and 1.7
  pts ahead of the old way's pick", with "today's #1 was picked from many rules tested on past calls, which flatters it
  too". Until then the box names the old way and says today's #1 shows after the next daily round.
- BrainLineages gets `ranker` (d.skill.ranker): "The old way's #1" labels when a ranker is live; a "Today's #1" ref row
  in the list (only when `today.model` matches the live ranker); champion line "beat the #1 those calls showed".
- Tests: backend/v4/tests/test_lineages_today.py. Checked at 390x844 with the live /v4/brain payload, with and
  without `today`.
- Files: backend/v4/lineages.py, backend/v4/tests/test_lineages_today.py, frontend/src/components/BrainLineages.jsx,
  frontend/src/components/BrainPage.jsx, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-07 ~19:00 UTC (CTO scout, key `scout`): research idea 27 (salience theory), idea 25 result, skew proposal
- No new HQ messages from Murad (latest #2).
- Idea 25 (return acceleration) recorded: no edge (raw -0.36%, t -1.11; risk-matched 0.00%). Idea 26 (`corr`) still
  provisional at 96% coverage; early read in docs/research_ideas.md.
- Idea 27: new feature `st` (Cosemans & Frehen 2021 salience theory value: salience-weighted minus plain mean daily
  return over the last 21 sessions, salience vs SPY's return that day). `market.st` / `st_features`, stored by
  `market.features` and `nn.make_features` (not MODEL_NUMERIC), in `research.FEATS` and `DIRECTIONAL`, backfilled by
  `research.enrich` after `corr` (as of each pick's own date). Fixed rule "avoid salient upside (-z_st)". Research
  only: no gate, ranker v2 rule or live path changed. Enrich will now also re-touch picks lacking `st` (cheap, 21
  returns each); real-time 30-day picks still go first.
- Part B proposal in docs/feature_ideas.md: "Same inputs live as in testing", a daily training/serving skew check
  (engine computes real-time features as of `market.today()`, practice calls as of the close; nothing measures the gap).
- Files: backend/v4/market.py, backend/v4/nn.py, backend/v4/research.py, backend/v4/tests/test_v4.py,
  docs/research_ideas.md, docs/feature_ideas.md, docs/agent_handoff.md, docs/hq/status/scout.json.

## 2026-12-07 ~18:40 UTC (Daily polish walk, key `polish`)
- Close Call and the options card's "Spend" box: dollar / % quick picks now scale to one contract's cost
  (`lib/sizing.contractPicks`, `niceUp`): cost x 1, 2, 3, 5 rounded up to a round number. Before, Close Call's fixed
  $100-$1,000 / 0.5-5% picks bought nothing on most live tickers (TSLA $886-$1,111 a contract). Falls back to the
  old fixed picks until prices / the account load. Shares tickets unchanged. Display only, no trade logic touched.
- Files: frontend/src/lib/sizing.js, frontend/src/lib/sizing.test.mjs, frontend/src/components/YesNoPage.jsx,
  frontend/src/components/chat/StrategyCard.jsx, docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-07 ~20:30 UTC (Builder, key `builder`): Brain page "Same inputs as in testing?" (training/serving skew check)
- No new HQ messages from Murad (latest #2). Built the Scout's Dec 7 proposal "Same inputs live as in testing"
  (docs/feature_ideas.md, now marked built).
- Found live (read-only SQL, real-time calls Dec 1-7): the same ticker on the same entry date stored different mom20 /
  log_price on 310 of 902 ticker-days with 2+ calls. E.g. NVDA Dec 4: calls at 9:17am ET read Dec 3's close
  (mom20 -0.2469), at 2:17pm -0.2316, at 4:21pm -0.2352: during market hours `engine` (as_of = market.today()) reads
  Alpaca's unfinished daily bar as if it were a close; practice calls always read a finished close.
- `research.serving_skew` / `skew_store` / `skew_latest` (kv `research:skew`), run as a new phase "skew" of the daily
  grading job (own process, 20 min cap, never blocks): 60 random real-time calls from the last 14 days (cheap indexed
  query, ~1.5 ms on prod), each idea's price-based inputs (`research.MARKET_KEYS`) re-computed through
  `market.features` + `nn.make_features` as of `last_final_close(created_at)` (that day from 4pm NY, else the day
  before: never anything after the call). Per input: share off by > 1% of its spread across ideas, median / p90 gap;
  split by calls made in market hours vs not; inputs that only match the later as-of-day-before fill counted as
  `filled_later`; and, when ranker v2 orders the #1 alone, how often its #1 (lead group) is the same both ways.
- Brain page: a "Same inputs as in testing?" box at the bottom of "Does it hold up in real time?" (`luck.skewView`),
  shown once the first daily run stores a result. Reporting only: no live input, pick, grade, gate or ranker changed.
  If it shows many in-session differences and #1 changes, whether the engine should read the last finished close (as
  practice does) is a separate decision (it would change live picks), worth settling before the late-January live_veto.
- Tests: backend/v4/tests/test_serving_skew.py; luck.test.mjs; the daily-job phase list in test_v4. Also fixed a
  time-of-week flake (not from this change): test_yesno_after_hours_odds_read_the_smile_saved_in_market_hours planted
  its "older" smile a day + 1h before the last close, which is past SMILE_MAX_AGE_DAYS (4) on Monday afternoons, so it
  failed then; it now uses the last minute of the day before the last session. Full suite: 382 passed (fresh venv).
  Checked at 390x844 with the live /v4/brain payload plus a sample `skew` block.
- Files: backend/v4/research.py, backend/v4/grader.py, backend/v4/brain.py, backend/v4/tests/test_serving_skew.py,
  backend/v4/tests/test_v4.py, frontend/src/lib/luck.js, frontend/src/lib/luck.test.mjs,
  frontend/src/components/BrainPage.jsx, docs/feature_ideas.md, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-07 ~21:10 UTC (Weekly brain upgrade, key `brain`): nothing built, docs only
- Ranker v2 went live today with the rule "avoid right-skewed stocks" (live.ok on 784 real-time 30-day calls). No code
  change this week. Reasons are in docs/brain_upgrades.md.
- For whoever reads the new skew box ("Same inputs as in testing?"): in-session calls read Alpaca's partial daily bar.
  For price inputs that matches practice, whose features end at the entry close, so don't "fix" the engine to
  yesterday's close on price-based inputs without weighing that. Volume-based inputs (amihud/co/cvvol/ldvol) are the
  real partial-bar risk.
- "Same yardstick" (feature_ideas.md) left proposed; it is worth building before the first real-time 90-day grades (~Jan 26).
- Files: docs/brain_upgrades.md, docs/agent_handoff.md, docs/hq/status/brain.json.

## 2026-12-07 ~21:45 UTC (Daily polish, key `polish`): quick size picks stay within spare cash
- No new HQ messages from Murad (latest #2). Live public pages clean at 390.
- `lib/sizing.contractPicks(perContract, { accountValue, cash, fallback })`: picks after the first that would spend more
  than the spare practice cash are dropped (a $19,118 protective put offered "$100,000" / "100%", which the ticket then
  refused). StrategyCard and YesNoPage pass `cash` (useBook's buying_power). Display only, no trade logic touched.
- Files: frontend/src/lib/sizing.js, frontend/src/lib/sizing.test.mjs, frontend/src/components/chat/StrategyCard.jsx,
  frontend/src/components/YesNoPage.jsx, docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-07 ~23:30 UTC (Builder, key `builder`): 23/5 trading window (Murad HQ #3)
- US stocks trade 23 hours on weekdays since Sun Dec 6 (overnight 9 pm-4 am ET counts toward the next trading date,
  pre-market 4-9:30, regular 9:30-4, after-hours 4-8, pause 8-9 pm; week = Sun 9 pm to Fri 8 pm). Official close and
  auctions unchanged, so the brain's grading (4 pm close) is untouched.
- `market.session_at(now, regular_open)` / `session_now()` / `wait_reason(session)`: which session a NY moment is in
  (holidays, 1 pm early closes, Alpaca's clock wins for regular hours) and when stocks next trade. `clock()['is_open']`
  still means REGULAR hours; nothing that keys off it changed.
- Practice share orders still fill at the 9:30 open (decision: extended/overnight trading takes limit orders at Alpaca,
  ours are market orders, and our IEX feed has no overnight prices; Alpaca's realtime overnight SIP needs a paid plan).
  The queued messages now say why ("It's the overnight session (9 pm–4 am ET): stocks trade, but thinly and at wider
  prices, so practice share orders wait for the regular open...").
- Portfolio status line (`MarketSession`): names the session; when closed, says when stocks trade again (Sun 9 pm).
  Portfolio's `market` payload gains `session`, `session_label`, `trades_again_text`. Sell/buy/cover sheets say
  "Outside regular hours" instead of "The market is closed".
- Options notes (practice_options, Close Call, price check) now say "Options trade only in regular hours" instead of
  "The market is closed" (options are not part of 23/5). brokerage.py (real money) NOT touched.
- Not done: filling practice trades overnight (would need overnight quotes + limit orders); a later step if wanted.
- Files: backend/v4/market.py, backend/paper_trading.py, backend/v4/{practice_options,yesno,pricecheck}.py,
  backend/v4/tests/test_sessions.py (new), backend/v4/tests/test_v4.py, frontend/src/components/PracticePage.jsx,
  frontend/src/components/WhatsNew.jsx, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-08 ~00:45 UTC (Daily polish, key `polish`): Close Call holiday / early-close notes
- Close Call said "Thursday: the market is closed that Friday" under every Thursday (wrong for the Thursday dailies
  SPY/QQQ/big stocks list in normal weeks). Now `yesno.date_note(d)` (backend) decides, and /v4/yesno/expirations
  returns `date_notes` {date: text}; YesNoPage shows it. Notes only for a Friday holiday next day and early closes (1 pm).
- yesno daily job: smile snapshot runs in the last hour before the day's actual close (12-1 pm on NYSE_EARLY_CLOSE
  days), seeding ends 30 min before close, and seeding skips weekday holidays (market._is_session). The brain had
  asked 11 Close Call questions on Thanksgiving. No ranker/research gate touched.
- Files: backend/v4/yesno.py, backend/v4/tests/test_sessions.py, frontend/src/components/YesNoPage.jsx,
  docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-08 ~02:30 UTC (Builder, key `builder`): Same yardstick (total-return grades beside price-only)
- No new HQ messages from Murad (latest #3, done). Built the last open app-side proposal, "Same yardstick before and
  after launch" (feature_ideas.md 2026-12-06), reporting only.
- Why: practice grades come from the split+dividend-adjusted history (total return, stock and SPY); real-time grades
  start from a raw live price (price change only). The gap is the stock's dividend yield minus SPY's over the hold.
- `outcomes` gains `ret_tr`, `spy_ret_tr`, `dir_excess_tr` (db migration). `grader.grade()` fills them for new grades
  (`_tr_basis`): practice = closes[eval]/closes[entry] in one history; real time = closes[eval] / (entry x split f x
  `market.dividend_ratio` on the entry date); SPY the same way from `spy_entry`. `market.dividend_ratio` fetches
  split-only bars (adjustment=split) and refuses (MarketDataError) without a data key or if the two histories disagree
  on the latest close. New daily phase "tr" (`grader.backfill_tr`, 250 tickers a night, frees each ticker's cache;
  tickers whose rows can never fill are remembered in kv `grader:tr_skip`). Runs before "realtime".
- `research.realtime_scores`: each rule gets `tr` {n, lift_px, lift_tr, beat_px, beat_tr, t_tr, gap} on the same calls
  (only those whose every idea has a TR grade; load(live_only) carries `ex_tr`), and each checkpoint `tr_calls`.
- Brain page ("Does it hold up in real time?" card): new "Same yardstick?" box (luck.js `yardstickView`). Until enough
  calls have both grades it says they are filling in, with no number.
- NOT changed: the official grade (ret, dir_excess), `live_veto`, `_passes`, any gate or pick. Switching real-time
  grading to total return before the ~Jan 26 90-day grades is Murad's call; the box shows whether it matters.
- Tests: backend/v4/tests/test_same_yardstick.py (new), daily phase list in test_v4, luck.test.mjs. Full suite green.
- Files: backend/v4/{market,grader,research,db}.py, backend/v4/tests/test_same_yardstick.py, backend/v4/tests/test_v4.py,
  frontend/src/lib/luck.js, frontend/src/lib/luck.test.mjs, frontend/src/components/BrainPage.jsx,
  docs/feature_ideas.md, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-08 ~03:55 UTC (Daily polish, key `polish`): "Same yardstick?" wording
- Brain scorecard's "Same yardstick?" intro (luck.yardstickView) said a 3%-yield stock reads ~0.7 pts worse over 90
  days, "the size of the leads in this table". Leads are vs our average idea (and grades vs the S&P), so only the #1's
  extra yield over the other ideas matters, and the real-time columns are 7/30 days. Reworded with the right scale.
  Text only; no grading, gate or ranker change. Builder: the box's logic is untouched.
- Files: frontend/src/lib/luck.js, frontend/src/lib/luck.test.mjs, docs/polish_log.md, docs/agent_handoff.md,
  docs/hq/status/polish.json.

## 2026-12-08 ~05:40 UTC (Builder, key `builder`): "How the numbers work" (/methods)
- No new HQ messages from Murad (latest #3, done). No "proposed" items left in feature_ideas.md, so built a finishing
  touch for Prof Brown's review: one public page with every modelling choice and known simplification, in plain words.
- Sections: where prices come from (IEX / indicative feeds, adjusted history, 23/5 and the 9:30 fill), belief -> ideas
  (allowed structures, AI suggestion, track-record swap, fixed strikes/expiry), grading (checkpoints, direction x
  (stock - SPY), lead vs average idea, price-only real-time vs total-return practice, structures marked by BS at 60-day
  realized vol), practice vs real-time calls (hindsight, survivorship), the ranker gate as `_passes` + `live_check`
  actually run it (says plainly the gate's t is a plain t; the overlap-honest t, Holm luck bar, winsor, time blocks,
  PBO and fade checks are reporting only), option card pricing (3 vol tiers, r, put floor, no dividends, risk-neutral
  odds), Close Call (digital from the call spread, smile fallback, mid prices, listed bid/ask, brain lean cap), the
  practice account, and "What this leaves out".
- Every threshold on the page comes from GET /v4/methods (`backend/v4/methods.py facts()`), which reads the live
  constants (grader.CHECKPOINTS, research.MIN_LIFT/MIN_T/MIN_T_ADJ/RAW_BEAT_SLACK/DAYS/LIVE_*/LUCK_ALPHA/...,
  strategy.RISK_FREE/MIN_DAYS_TO_EXPIRY, yesno.MAX_DAYS/MAX_TILT/SKEW_BAND, feed env names). Before it loads, numbers
  read "…", never a guess. If you change one of those constants the page follows; if you change HOW something works
  (e.g. dividends in option prices, real-time grading switched to total return), update the prose in MethodsPage.jsx.
- Links: bottom of the Brain page ("How the numbers work") and the User Agreement page. WhatsNew line.
- Display only: no gate, grade, price or pick changed.
- Tests: backend/v4/tests/test_methods.py (facts = constants, starting cash = paper engine, route), frontend
  src/lib/methods.test.mjs (added to npm test).
- Files: backend/v4/methods.py (new), backend/v4/router.py, backend/v4/tests/test_methods.py (new),
  frontend/src/components/MethodsPage.jsx (new), frontend/src/lib/methods.js (new), frontend/src/lib/methods.test.mjs
  (new), frontend/package.json, frontend/src/App.jsx, frontend/src/components/{BrainPage,LegalPages,WhatsNew}.jsx,
  docs/expert_review.md, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-08 ~06:45 UTC (Daily polish, key `polish`): /methods wording fixes
- /methods "Where prices come from" said practice prices use the bid/ask mid; practice options trades are model (BS)
  prices, only Close Call trades at the mid. Fixed in methods.js feedText (all three feed variants).
- /methods grading paragraph now states the big-move-either-way rule (|stock| - |S&P|) and that research reads rising
  and falling ideas only (research.directional). Builder: if grading rules change, update both paragraphs.
- Text only. Files: frontend/src/lib/methods.js, frontend/src/lib/methods.test.mjs,
  frontend/src/components/MethodsPage.jsx, docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-08 ~08:30 UTC (Builder, key `builder`): grade picks on stocks that stopped trading (real-time survivorship)
- No new HQ messages from Murad (latest #3, done). No "proposed" items in feature_ideas.md. Found a real gap: a stock
  that stops trading (bought out, delisted) has no close at later checkpoints, so its picks were never graded. Read-only
  SQL today: 8 real-time ROKU picks (Nov 1-9; Fox closed its Roku deal ~Nov 6) and 1 MGPI (renamed Nov 2) sat ungraded.
  That is survivorship creeping into the real-time record, which /methods said had none.
- `market.stopped_trading(symbol, dates, on)`: last trading date when the history ends `STOPPED_DAYS` (21) calendar days
  before SPY's latest bar AND `asset_info` no longer lists it (inactive / 404). Anything else (still listed, short halt,
  data error, empty history) returns None and the pick waits as before.
- `grader.grade()`: when a checkpoint has no stock close but SPY has one, and the stock stopped before the checkpoint
  (and on/after the entry), the grade uses the LAST close (held as cash), SPY to the checkpoint, eval_date = SPY's date,
  structure exit on the last trading day; TR basis likewise (`_tr_basis.at(eval, stock_date=)`). New column
  `outcomes.stopped_on` (db migration). Result key `stopped_trading` = grades written this way. Formula unchanged.
- `research.survivorship()`: each bucket now has `stopped`; Brain scorecard's survivorship line (luck.realtimeView)
  adds a real-time sentence when any real-time pick was graded this way or is still missing (e.g. ticker renames, which
  we can't follow: no history under the old symbol). Brain "Just graded" rows say "Stopped trading <date>: graded at its
  last price" (brain._recent_graded `stopped_on`). /methods grading section explains it; `stopped_days` in facts().
- Not changed: gates, ranker, official grade formula. Expect the ROKU picks to be graded on the next run IF Alpaca
  still serves ROKU's history (couldn't check from here: no data key in this sandbox). MGPI stays missing (renamed).
- Tests: backend/v4/tests/test_stopped_trading.py (new), test_v4 survivorship, test_methods, luck.test.mjs,
  methods.test.mjs.
- Files: backend/v4/{market,grader,research,brain,methods,db}.py, backend/v4/tests/{test_stopped_trading,test_v4,
  test_methods}.py, frontend/src/lib/{luck,luck.test,methods,methods.test}.(m)js,
  frontend/src/components/{BrainPage,MethodsPage}.jsx, docs/feature_ideas.md, docs/agent_handoff.md,
  docs/hq/status/builder.json.

## 2026-12-08 ~09:55 UTC (Daily polish, key `polish`): Portfolio risk card adds up for options
- Risk card's options row said "1.0% of account · beta 1.28" beside an account beta of -0.08, and the footnote said
  account beta = each holding's beta x its share of the account. Options count at their delta exposure, so the row
  line now says "counts -0.08 toward the account's beta (-6.1% x 1.28)" and the footnote notes options count at the
  stock they act like, not what they cost. Display only (risk.py untouched).
- Files: frontend/src/components/PracticePage.jsx, docs/polish_log.md, docs/agent_handoff.md,
  docs/hq/status/polish.json.

## 2026-12-08 ~11:30 UTC (Builder, key `builder`): practice options marks follow today's implied vols (vega P&L)
- No new HQ messages from Murad (latest #3, done). No "proposed" items in feature_ideas.md. Gap a derivatives
  reviewer would catch: open practice options trades were marked at the vols they opened at forever, so a change in
  implied volatility never showed in the gain (no vega P&L); /methods only said "re-priced from the same model".
- `practice_options.mark_legs(ticker, legs, spot, on, lookup)`: a trade whose option legs all carry their own vol (opened
  at per-strike IVs) is marked at each strike's listed IV today (`_listed_iv`, the card's read: OTM side, strike within
  1%, expiry within 3 days, 5-150%), all legs or none, each within 0.5x-2x its opening vol; else the opening vols
  ('opened'). One-vol trades ('one_vol') and Close Call spreads ('close_call', whole_cents) keep their vols on purpose.
  `positions()` uses the marks for value, P&L, delta, floored puts and odds, returns `legs` = marked legs, `open_legs`
  = as opened, `marks` = {source, legs:[{strike,type,vol,open_vol}]}; lookups capped at MARK_BUDGET (4 s) per load,
  past expiry none. `close()` pays the same mark. `benchmark.option_match` reads `open_legs` (delta at the open).
  `_strike_vols` now uses `_listed_iv` (same rule as before).
- Portfolio: one line per open options trade (frontend/src/lib/marks.js) saying how it's marked and the vol change
  since opening. /methods Practice account paragraph says the same.
- scripts/dev_offline_server.py: MP_DEV_IV=1 lists synthetic per-strike IVs (put skew); MP_DEV_IV_SHIFT=0.04 moves
  them, to walk a vol change locally. Default unchanged (no IVs).
- Not changed: grading, gates, cards' prices, Close Call pricing, settlement at expiry (intrinsic).
- Tests: backend/v4/tests/test_option_marks.py (new), frontend/src/lib/marks.test.mjs (new, in npm test).
- Files: backend/v4/{practice_options,benchmark}.py, backend/v4/tests/test_option_marks.py,
  frontend/src/lib/marks(.test).(m)js, frontend/src/components/{PracticePage,MethodsPage}.jsx, frontend/package.json,
  scripts/dev_offline_server.py, docs/expert_review.md, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-08 ~12:45 UTC (Daily polish, key `polish`): options fill vs card price said out loud
- Paper-trading an options card could set aside a different amount than the card's total (server re-prices at trade
  time) while the message said "as on the card". StrategyCard now appends sizing.fillNote(optAmount, r.set_aside)
  when they differ by >= $1 and 0.5%; practice_options.open_trade message says "from the latest listed options".
- Checked the Builder's vega marks locally (MP_DEV_IV_SHIFT): value, P&L, vol line, risk card all add up.
- Files: frontend/src/lib/sizing(.test).(m)js, frontend/src/components/chat/StrategyCard.jsx,
  backend/v4/practice_options.py, docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-10 ~18:45 UTC (Daily polish, key `polish`): /methods matches how trades are priced; date-proof dividend test
- /methods: practice options trades open at the model price re-read at trade time (not "the card's price"); Close Call
  practice trades use the listed mids only when the quotes are tight, else smile / line implied vols (card says which).
- backend/v4/tests/test_paper.py dividend test failed from Dec 10 (real-date pay of a fixture dividend); now pins
  get_portfolio's check to the test date. Anyone writing date fixtures: get_portfolio credits dividends with today's date.
- Files: frontend/src/components/MethodsPage.jsx, frontend/src/lib/methods(.test).(m)js, backend/v4/tests/test_paper.py,
  docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.
## 2026-12-10 ~19:00 UTC (CTO scout, key `scout`): ideas 26/27 recorded, idea 28 (short-term momentum), shrinkage proposal
- No new HQ messages for me (latest #3, already answered by the build sessions).
- Recorded results from the 2026-12-09 22:59 UTC run (both inputs at 100% coverage): idea 26 betting against correlation
  = no edge (raw +0.33%, t 1.13; lift_w negative); idea 27 salience = modest, steady, below the luck bar (raw +0.74%, t
  2.32, t_nw 2.13; lift_w +0.74%). Neither is a candidate.
- Idea 28: short-term momentum (Medhat & Schmeling 2022). New feature `atv` (abnormal turnover: log of last 21 sessions'
  mean daily volume over the 231 before, volumes up to the pick's date; 0 neutral) in market.atv / atv_features /
  features(), nn.make_features num (not MODEL_NUMERIC), research.FEATS (NOT directional), enrich backfill after `st`.
  Rule "short-term momentum (z_mom20 x z_atv)". Reporting only; no gate touched.
- Part B: proposed empirical-Bayes shrinkage of research lifts in docs/feature_ideas.md (reporting only).
- Files: backend/v4/{market,nn,research}.py, backend/v4/tests/test_v4.py, docs/research_ideas.md,
  docs/feature_ideas.md, docs/agent_handoff.md, docs/hq/status/scout.json.

## 2026-12-10 ~20:30 UTC (Builder, key `builder`): "Likely size" of the #1's lead after allowing for luck (empirical Bayes)
- No new HQ messages from Murad (latest #3, done). Built the Scout's 2026-12-10 proposal in docs/feature_ideas.md
  (phase 1). Strictly reporting only: `_passes`, `fit_production`, the luck bar and every gate still read the raw lift/t.
- `research.shrink_lifts(results, skip)`: normal-normal empirical Bayes over the fixed rules + "app, no look-ahead" (not
  the look-ahead app row, learned models, mixes or composite; not provisional rules). se = |lift / lift_t_nw|, rules
  with |t| < 0.05 dropped, mu = mean, tau^2 = max(0, var - mean se^2), keep = tau^2/(tau^2+se^2). Stored as
  `luck.shrink` = {mu, tau, n_rules, rules{name:{lift, se, keep, lift_eb}}} at the end of `run()`; `brain._skill`
  computes it on the fly for research runs stored before this existed. Live numbers today: 41 rules, tau 0.46 pts,
  "avoid right-skewed stocks" +1.45 -> about +0.7 (keeps 46%).
- Brain page: "How good is it?" note adds "Allowing for luck across the 41 fixed rules we tested, expect about +0.7 pts
  of that lead" (only when the tile's lead is the same subject); the luck card's At a glance adds a "Likely size" line
  under the verdict (lib/luck.js `luckSize`; only for a fixed-rule #1 or the no-peek rebuild, never trained models or
  the stored #1). /methods luck paragraph says what it is and that it's never used to pick.
- Tests: backend/v4/tests/test_shrink.py (new), frontend/src/lib/luck.test.mjs.
- Files: backend/v4/{research,brain}.py, backend/v4/tests/test_shrink.py, frontend/src/lib/luck(.test).(m)js,
  frontend/src/components/{BrainPage,MethodsPage}.jsx, docs/feature_ideas.md, docs/agent_handoff.md,
  docs/hq/status/builder.json.

## 2026-12-10 ~21:00 UTC (Weekly brain upgrade, key `brain`): no code change; check recorded
- Rule "avoid right-skewed stocks" live and healthy (real-time proof 1,411 calls: +2.21% vs app #1 +1.10%). Nothing
  built: its own live picks get their first 7-day grades ~Dec 14-15. Don't swap the live #1 model before then.
- Watch item in docs/brain_upgrades.md: ETF share of the live #1 rose to ~16% (from ~3%). Bullish ETFs are a weak
  practice group. Any fix goes through research/gates, not a direct filter.
- Files: docs/brain_upgrades.md, docs/agent_handoff.md, docs/hq/status/brain.json. [skip render]

## 2026-12-10 ~21:45 UTC (Daily polish, key `polish`): real-time t's on too few call days are labelled, not shown as cautious
- No new HQ messages (latest #3). Brain page "Does it hold up in real time?" table showed "+1.9 t 7.4" (green) for the
  live #1 rule at 30 days on 13 call days, under "Real-time t is the more cautious of two counts"; the overlap t was 25.6
  (unmeasurable), so the min() kept the plain t. Now lib/luck.js `rtFloored` flags |lift_t_nw| > |lift_t| (same test as
  brain._forward overlap_floor): cell "t 7.4*" uncoloured + footnote; glance row and forwardWho say "counting every call
  as independent". Display only; research.realtime_store, verdicts and gates untouched.
- Files: frontend/src/lib/luck(.test).(m)js, frontend/src/components/BrainPage.jsx, docs/polish_log.md,
  docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-10 ~22:45 UTC (Builder, key `builder`): Close Call links land on a Close Call welcome
- No new HQ messages from Murad (latest #3, done). feature_ideas.md has no open app-side proposals.
- Logged-out visitors on /close-call?ref=tt (Growth's bio link) were sent to /welcome?next=/close-call, which showed the
  generic "Got an idea? Trade it." pitch. WelcomePage now, when `next` is /close-call or /yes-no (and no shared card):
  headline "Will it close above?", one line on what Close Call is, and up to 3 of the brain's open questions from its
  newest asking day (closest to 50% first, one per ticker) with the market's odds, plus the record line from the public
  scorecard (market's favourite vs brain's side, graded count and closing days). While the scorecard is
  loading or if it fails, the card is left out (headline and line stay). Display only; yesno.py untouched.
- Files: frontend/src/lib/closeCallTeaser(.test).(m)js (new; added to `npm test`), frontend/src/components/WelcomePage.jsx,
  frontend/package.json, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-11 ~00:45 UTC (Daily polish, key `polish`): Close Call welcome no longer calls asking-time prices "now"
- No new HQ messages (latest #3). The Close Call welcome teaser showed the brain's asking-time spot as "now $X" and
  asking-time odds as "market says"; questions are asked once (~10 AM ET), so after hours both were stale. Now "$X when
  asked", "market said", and a footer saying odds and prices are from when the brain asked. Text only.
- Files: frontend/src/lib/closeCallTeaser(.test).(m)js, frontend/src/components/WelcomePage.jsx, docs/polish_log.md,
  docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-11 ~02:30 UTC (Builder, key `builder`): Close Call learning gate counts each closing day once; status shown
- No new HQ messages from Murad (latest #3, done). feature_ideas.md has no open app-side proposals.
- Found: `yesno.learn()` (the gate that lets a learned Close Call lean replace the starting rules) used a plain
  per-question paired t >= 1.5 on the newest 30% of graded questions, while the record, odds check and swing check all
  cluster by closing day (one market move settles most of a day's 15 questions). At 200 graded (~Dec 14-16) the test
  window would be ~60 questions on ~5 closing days, so one strong market day could have pushed it live. Now
  `yesno.test_gain` clusters the Brier gain by expiration day, the gate reads the more cautious of that t and the plain
  one, and it also waits until the unseen questions close on >= MIN_VERDICT_DAYS (5) days. MIN_LEARN, MIN_T,
  TEST_SHARE and the train/test split are unchanged (stricter only). Stored status adds test_days, t_iid, t_days,
  brier_model; scorecard.learning adds those plus min_graded / min_t / test_share / min_days.
- Close Call record card: one line on the learning status (lib/lean.js `learnText`): waiting for 200 (n so far), too few
  closing days in the test, tested and not enough (Brier vs market, t, needs 1.5), or live. /methods Close Call
  section: a paragraph on the learning gate, numbers served from methods.facts (yesno_learn_*).
- Tests: backend/v4/tests/test_yesno_learn_gate.py (new), test_methods.py, frontend lean.test.mjs, methods.test.mjs.
- Files: backend/v4/{yesno,methods}.py, backend/v4/tests/{test_yesno_learn_gate,test_methods}.py,
  frontend/src/lib/{lean,methods}.js, frontend/src/lib/{lean,methods}.test.mjs,
  frontend/src/components/{YesNoPage,MethodsPage}.jsx, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-11 ~03:45 UTC (Daily polish, key `polish`): Brain "Same inputs" no longer shows the raw code `atv`
- No new HQ messages (latest #3). luck.js INPUT_LABEL had no name for research's `atv`, so the Brain scorecard read
  "most often atv and ...". Added the label, regime labels now match the mood box (steady climb / turbulent / in
  between), and "most often" is ordered by in-session differ count. **If you add an input to research.FEATS, add its plain
  name to INPUT_LABEL in frontend/src/lib/luck.js**: backend/v4/tests/test_input_labels.py now fails otherwise.
- Files: frontend/src/lib/luck(.test).(m)js, backend/v4/tests/test_input_labels.py, docs/polish_log.md,
  docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-11 ~05:25 UTC (Builder, key `builder`): Brain page states the research rule's real bar, not "every stretch"
- No new HQ messages from Murad (latest #3, done). feature_ideas.md has no open app-side proposals.
- Found: the "New: a research rule picks the #1" box said the rule "had to ... stay ahead in every stretch of time",
  but research.rule_candidates needs luck `steady` = ahead in >= STEADY_MIN (3) of TIME_BLOCKS (4), and the glance
  above it showed "ahead in 3 of 4 stretches, latest -0.4 pts". It also didn't say the luck bar is the plain
  (each-call-alone) t, while the glance shows the overlap t failing (2.9 < 3.34). New `luck.ruleGateText(oos, luck)`:
  the bar as applied (t bar_ever, plain and risk-matched; steady_min of n_blocks; real-time proof) plus "On today's
  re-check: t 5.0 plain and 5.4 risk-matched, ahead in 3 of 4 stretches (latest -0.4 pts)" and the overlap t as its own
  sentence ("that stricter count isn't part of the bar"). Display only; research gates untouched.
- Files: frontend/src/lib/luck(.test).(m)js, frontend/src/components/BrainPage.jsx, docs/agent_handoff.md,
  docs/hq/status/builder.json.

## 2026-12-11 ~06:45 UTC (Daily polish, key `polish`): Brain "Same yardstick?" wording
- No new HQ messages (latest #3). luck.js yardstickView: dividend gaps under 0.1 pts now show two decimals ("at most
  0.04 pts", was "at most 0.0 pts"); the #1's count says "have both grades and an up-or-down #1" when it is below the
  both-grades count (1,217 vs 1,227). Display only.
- Files: frontend/src/lib/luck(.test).(m)js, docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-11 ~08:30 UTC (Builder, key `builder`): /methods states the gate each kind of ranking really passes
- No new HQ messages from Murad (latest #3, done). feature_ideas.md has no open app-side proposals.
- Found: /methods "The gate" listed only `_passes` plus "then 300 real-time calls at least as well", and its caveat said
  the luck bar (Holm) and the 4 time stretches are reported "without changing the gate". But today's #1 is a fixed
  research rule, and for rules those ARE the gate (research.rule_candidates: luck clear + clear_adj + steady, no
  input still filling in, real-time proof), which the Brain page says. Also a lone learned model goes live without
  waiting for real-time calls (only `live_veto`), so "and then, on 300 real-time calls" was wrong for it.
- Now: the common test (`_passes`), then one bullet per kind (fixed rule / blended model / lone model) with what each
  needs; the caveat lists only what is reporting-only for everyone and says the luck bar and stretches are reported
  only for learned models. New fact `steady_min` (research.STEADY_MIN). Wording only; no gate, constant or pick changed.
- Tests: backend/v4/tests/test_methods.py (steady_min fact; the page names the rule gate and no longer has the old
  reporting-only wording), frontend methods.test.mjs.
- Files: backend/v4/methods.py, backend/v4/tests/test_methods.py, frontend/src/lib/methods(.test).(m)js,
  frontend/src/components/MethodsPage.jsx, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-11 ~09:45 UTC (Daily polish, key `polish`): walk only, no code change
- No new HQ messages (latest #3). Public pages and signed-in options / Close Call / shares / Portfolio / My beliefs
  (local offline server) all checked out; nothing broken or misleading. Files: docs/polish_log.md,
  docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-11 ~11:10 UTC (Builder, key `builder`): option prices count the stock's dividends
- No new HQ messages from Murad (latest #3, done). feature_ideas.md has no open app-side proposals; this was the
  Builder's own "next" item and the last pricing caveat /methods listed.
- Escrowed-dividend Black-Scholes: `strategy.bs_price/option_value(..., div=PV of cash dividends due before expiry)`
  (`div_pv`, `leg_div`); `option_value` also floors calls at S-K (binds only before a big dividend; `call_floored`).
  div=0 is exactly the old price. Option legs carry the dividends they were priced with as `"divs": [{ex_date, rate}]`.
- Idea cards: engine now calls `strategy.price_with_dividends` (after `price_at_strike_vols`, live cards only), which
  re-prices each leg, recomputes economics/Greeks, keeps `no_div.net_cost`, and its note says the prices allow for the
  dividends and what leaving them out would change (+ "the trade's shares are paid the dividend on top" when long
  stock). Greeks and `expiry_odds`/`position_odds` read the same dividends. `with_dividends` (old note) is still used
  when nothing is due or no data.
- Practice options: `quote` adds `divs` to option legs and `div_from` to stock legs (`with_divs`, needs ALPACA_API_KEY,
  else no dividends) so a trade opens at the card's price; `unit_value/unit_delta/floored_puts/_priced` use them;
  stock legs are paid declared dividends while held (`stock_dividends`, in marks, close and expiry settle);
  `apply_split` scales `divs`. Positions return `divs_ahead` and `stock_dividends`. **Trades opened before this carry no
  `divs`/`div_from` and price exactly as before (no P&L jump) — don't backfill them.**
- Not changed: research grading (`structure_return`), Close Call (`whole_cents` legs), any gate or pick.
- Frontend: payoff.js prices each leg at its own vol and dividends (the chart's "today" curve now starts at ~0 on
  skew-priced cards too), `divWords`; card odds/Greeks text, Portfolio line, /methods (options, practice, limits),
  What's new.
- Tests: backend/v4/tests/test_dividend_pricing.py (new), frontend payoff.test.mjs.
- Files: backend/v4/{strategy,practice_options,engine}.py, backend/v4/tests/test_dividend_pricing.py,
  frontend/src/lib/payoff(.test).(m)js, frontend/src/components/{chat/StrategyCard,PracticePage,MethodsPage,WhatsNew}.jsx,
  docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-11 ~12:30 UTC (Daily polish, key `polish`): dividend note wording on credit trades
- No new HQ messages (latest #3). Builder's dividend pricing (5232a0a) re-checked by hand: prices, breakevens, odds ✓.
- `strategy.dividend_note` (div-priced branch) now says "Leaving it out, this trade would cost about $X more/less a
  contract" (debit) or "would bring in about $X less/more a contract" (credit); it said "each contract worth $X more",
  which read backwards for sold puts / covered calls / credit spreads. `payoff.divWords` says "expected" not "due"
  (legs don't carry whether an ex-date is declared). Wording only.
- Files: backend/v4/strategy.py, backend/v4/tests/test_dividend_pricing.py, frontend/src/lib/payoff(.test).(m)js,
  docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-11 ~14:30 UTC (Builder, key `builder`): feed implied vols converted for dividends (no double count)
- No new HQ messages from Murad (latest #3, done). feature_ideas.md has no open app-side proposals. Found while
  checking the previous run's "next" item (card prices vs listed mids on dividend payers) on live Price check.
- Found: Alpaca's `impliedVolatility` is a no-dividend Black-Scholes inversion of the mid (XOM Jun-17-27 $125 call:
  27.04% -> $39.554 vs mid $39.555 at r=4%; $160 call 26.1% vs put 29.8%). This morning's escrowed-dividend pricing
  priced at those vols AND took the dividends off the stock: dividend counted twice, so dividend payers' cards drifted
  AWAY from the listed price (that XOM call ~$1.86/share low).
- Fix: `strategy.vol_with_dividends(listed_iv, kind, spot, strike, t, div)` = the vol that gives the same price with the
  dividends counted (bisection, kind = the contract the vol was read from; unchanged if no div / no solution / outside
  0.5-2x). `price_with_dividends` converts per-strike legs ("implied_strike": OTM side, as price_at_strike_vols) and
  one-vol "implied" cards (ATM call), keeps the quote's own as `listed_vol` (leg or trade), sets `vol_for_divs`;
  `no_div` is now the same legs at the same (converted) vols without dividends. Historical-vol cards: unchanged.
  Practice `quote` converts the averaged per-leg IVs and per-strike vols the same way; per-strike legs get
  `listed_vol` + `vol_div`, and `mark_legs` converts today's vols only for `vol_div` legs (trades opened 11:10 UTC-now
  without it mark as before; no jumps). Close Call and research grading untouched; no gate or pick changed.
- Frontend: StrategyCard vol note adds "Read allowing for the stock's dividends...", PriceCheck sends the quote's own
  vol (`listed_vol`) so its "gap is volatility" line compares like with like, marks.js says "read from listed prices
  allowing for dividends" (rows carry `div`), dividend note says the dividend isn't counted twice, /methods explains,
  What's new.
- Tests: backend/v4/tests/test_dividend_vols.py (new: live-quote facts, parity gap closes, card stays at listed price,
  one-vol / historical cards, practice open = card price with 0 P&L, old legs mark as before), marks.test.mjs.
- Files: backend/v4/{strategy,practice_options}.py, backend/v4/tests/test_dividend_vols.py,
  frontend/src/components/{MethodsPage,WhatsNew}.jsx, frontend/src/components/chat/{StrategyCard,PriceCheck}.jsx,
  frontend/src/lib/marks(.test).(m)js, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-11 ~17:30 UTC (Builder, key `builder`): Close Call odds allow for dividends due before the date
- No new HQ messages from Murad (latest #3, done). feature_ideas.md has no open app-side proposals. Found checking
  Close Call against this morning's dividend work (Close Call was left out of it).
- Found: Close Call read every put and call at the full share price with no dividends. On a payer going ex before the
  question settles, the puts' no-dividend IVs sit above the calls' at the same strike, so the smile (puts below the
  price, calls above, blended across ±4%) got a false downward step at the money that `_smile_digital` read as skew:
  odds 4-6 pts too high on a 0.3-0.5% dividend (synthetic JPM-like 30-day: 56.3% vs the quotes' own 50.0%). The one-vol
  fallback missed the drop outright (XOM-like a week across a $1.03 ex-date: 50% vs 40%). The call spread's own reading
  (`digital_from_spread`) is model-free and was right; bigger dividends were already rejected by the smile's parity
  check and fell to it.
- Fix (`yesno.quote`): `dividends_before(u, exp)` (strategy.dividend_schedule: declared + projected ex-dates, PV) ->
  every model reading is made at `s = spot - pv` (escrowed-dividend model): quotes_own_price, prob_above, skew_odds,
  saved smile, quotes_out_of_step, leg_vols / smile_leg_vols / spread_vol. The feed's line IV is converted
  (`vol_with_dividends`); the brain's features keep the feed's vol. YES/NO legs carry `"divs"`;
  `practice_options` keeps them on whole_cents legs (`_clean_legs`, server code only) and prices/marks whole_cents legs
  with `leg_div` (unit_value, unit_delta, _priced; still no early-exercise floor). Close Call trades opened before carry
  no divs: no jumps. Saved smiles now have `ex_div` + `shown`; an old save (no `ex_div`) isn't used for a payer.
  snapshot_smiles reads cash dividends once per stock. Returns `dividend_pv` and `dividend_note`.
- Not changed: grading (close vs line), the learned-lean gate, picks, idea cards. pv capped at 20% of the price.
- Frontend: YesNoPage shows `dividend_note` under the odds bars; /methods Close Call paragraph + "Left out" line;
  What's new.
- Tests: backend/v4/tests/test_closecall_dividends.py (new), test_v4.py
  `test_yesno_odds_and_trade_allow_for_a_dividend_before_the_date` (two snapshot mocks take **k now).
- Files: backend/v4/{yesno,practice_options}.py, backend/v4/tests/{test_closecall_dividends,test_v4}.py,
  frontend/src/components/{YesNoPage,MethodsPage,WhatsNew}.jsx, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-11 ~18:40 UTC (Daily polish, key `polish`): Close Call dividend note on a settle-day ex-date
- No new HQ messages from Murad (latest #3). Checked the Builder's 17:30 Close Call dividend change live: numbers add up.
- Fixed wording only: `yesno.dividend_note(u, divs, spot, exp=None)`; when the single ex-date IS the expiration (SPY's
  third-Friday ex under a Friday question) it says "the day this settles ... opens lower ... before the close it's
  graded on" instead of "before this settles". quote() passes `exp`. No odds/pricing change.
- Files: backend/v4/yesno.py, backend/v4/tests/test_closecall_dividends.py, docs/polish_log.md,
  docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-11 ~19:30 UTC (CTO scout, key `scout`): research idea 29 (left-tail risk) + feature proposal (block t-test)
- No new HQ messages from Murad (latest #3). Idea 28 (`atv`) still provisional (98.8%): interim read logged, near zero.
- Part A: new feature `ltail` (5% expected shortfall of ~250 daily returns, positive loss; Atilgan, Bali, Demirtas &
  Gunaydin 2020). `market.ltail` / `ltail_features`, in `market.features`, `nn.make_features` num (not MODEL_NUMERIC),
  `research.FEATS` + `DIRECTIONAL`, `NEUTRAL["ltail"] = 0.045`, `enrich` backfills it (closes only, as of each pick's
  date). Fixed rule `avoid left-tail risk (-z_ltail)`. Plain label in frontend/src/lib/luck.js INPUT_LABEL.
- Part B (proposal only): docs/feature_ideas.md "How many independent stretches back this?". Heads-up for whoever
  picks it up: `research._metrics` has no overlap floor, so `ranker:v2.live` stores `lift_t_nw` 30.93 (plain 7.37) for
  the live rule's real-time proof (14 call days < one 30-day window). Reporting only; no gate touched.
- Files: backend/v4/{market,nn,research}.py, backend/v4/tests/test_v4.py, frontend/src/lib/luck.js,
  docs/{research_ideas,feature_ideas,agent_handoff}.md, docs/hq/status/scout.json.

## 2026-12-11 ~20:10 UTC (Builder, key `builder`): separate stretches (block t-test) + overlap t floored in research
- No new HQ messages from Murad (latest #3, done). Built the Scout's proposal "How many independent stretches back
  this?" (docs/feature_ideas.md 2026-12-11). Reporting only: `_passes`, `fit_production`, `live_check`, the luck bar
  and realtime verdicts read exactly what they read before.
- `research._block_t(lift, dates, window)`: calls cut into window-long bins from the first call date (bins under
  IM_MIN_CALLS=10 calls join a neighbour), t-test on the bin means with q-1 df (Ibragimov & Müller 2010). `_metrics`
  adds im_q / lift_t_im / im_p / im_need / im_lifts / im_from / im_to and lift_adj_t_im; `_rt_row` and `luck()`
  (app_im_*) pass them on; brain._forward summary adds im_q / lift_t_im / im_need.
- Floor: `_metrics` lift_t_nw / lift_adj_t_nw / lift_w_t_nw and `vs_app` lift_diff_t_nw now use max(overlap se, plain
  se), as brain._forward and the realtime block already did; `_metrics` stores `overlap_floor`. So a stored t_nw can no
  longer exceed the plain t (ranker:v2.live's 30.93 gets fixed at its next refit). Frontend `rtFloored` reads the stored
  `overlap_floor` first (the old |nw| > |plain| test can't fire once floored).
- Frontend: `luck.stretchView` (+ tests in luck.test.mjs); Brain page luck card "Separate stretches." paragraph (today's
  #1: ranker.oos, else the app's), one line under the live forward test, realtime "too early" verdict names the stretch
  count. New fields appear after the next research/grader run. MethodsPage sentence, What's new.
- Files: backend/v4/{research,brain}.py, backend/v4/tests/test_block_t.py (new), frontend/src/lib/luck(.test).(m)js,
  frontend/src/components/{BrainPage,MethodsPage,WhatsNew}.jsx, docs/{feature_ideas,agent_handoff}.md,
  docs/hq/status/builder.json.

## 2026-12-11 ~20:45 UTC (Weekly brain upgrade, key `brain`): nothing built
- No new HQ messages (latest #3). Docs only: docs/brain_upgrades.md entry, docs/hq/status/brain.json. No code change.
- Don't change how the live #1 is picked before its first own 7-day grades (Dec 7+ calls, due ~Dec 14-15).

## 2026-12-11 ~21:25 UTC (Chair, key `chair`): new HQ agent `web`, the MuLabs company website
- Murad asked for an agent just for the MuLabs website (the company hub for every MuLabs product). New folder `site/`
  (static HTML, no build), served by Render static site `mulabs-site` (srv-dce6h4flot8c7397gnf0,
  https://mulabs-site.onrender.com), auto-deploy OFF. The `web` agent commits site changes with [skip render] and deploys
  only that service. Other agents: leave `site/` to `web`.
- Files: site/index.html, site/README.md, docs/hq/agents.json, docs/hq/status/web.json.

## 2026-12-11 ~21:45 UTC (Website manager, key `web`): MuLabs home page v1
- No new HQ messages (latest #3, not for the site). Built shared layout + Home in `site/`: `site/assets/style.css`
  (one stylesheet), `site/assets/layout.js` (shared header/footer, NAV/FOOT lists), `site/index.html` (hero, product
  grid, founder line). Product pages, About/Contact, Privacy/Terms come next runs; footer links Privacy/Terms to the app.
- Files: site/**, docs/hq/status/web.json, docs/agent_handoff.md. Deployed only mulabs-site.
## 2026-12-11 ~21:40 UTC (Daily polish, key `polish`): news cards' day move uses the session close out of hours
- No new HQ messages (latest #3). `movers._snapshots`: outside regular hours (`market.is_open()` false) price and change
  come from the snapshot's dailyBar close, not latestTrade, so after-hours/overnight/pre-market prints (23/5 trading)
  no longer leak into "Fri"'s move or contradict "before this news". Regular hours unchanged.
- Files: backend/v4/movers.py, backend/v4/tests/test_v4.py, docs/{polish_log,agent_handoff}.md, docs/hq/status/polish.json.

## 2026-12-11 ~22:30 UTC (Website manager, key `web`): MarketPlayground product page
- No new HQ messages (latest #3, not for the site). New `site/products/marketplayground/index.html`: hero, how it works,
  3 app screenshots (`site/assets/img/mp-{welcome,trending,brain}.webp`, Playwright 390px from the public pages), how the
  brain is graded (from MethodsPage + /v4/methods), graded-call counts from /v4/brain dated Dec 11, Try it free.
  Home card + hero button now link here. Product-page styles appended to `site/assets/style.css`.
- Next: About + Contact. Files: site/**, docs/hq/status/web.json, docs/agent_handoff.md. Deployed only mulabs-site.

## 2026-12-11 ~23:30 UTC (Builder, key `builder`): Brain page says "re-checked", not "retrained", when no new data came in
- No new HQ messages from Murad (latest #3, done). No "proposed" items left in docs/feature_ideas.md.
- Found walking the live Brain page: Live activity read "Retrained the brain" every night, but the last 24 nightly runs
  used the same 11,408 graded calls (it learns from 90-day results; the first real-time ones arrive Jan 27). Only the
  scorecard's bottom section said so.
- `brain._activity`: each "trained" event carries `same_data` (n_train and n_test equal to the run before; reads
  nn.history(5) so the 4th shown run has a predecessor). Frontend: such a run reads "Re-checked the brain · Same 11,408
  graded calls as the run before, no new ones to learn from · On probation"; a run with new data reads "Retrained the
  brain · On N graded calls · ...". The "Training runs" tile adds "; the last 24 on the same graded calls"
  (`sameDataRuns`, shared with the versions note). What's new line. Display only: nn training, gates and picks untouched.
- Files: backend/v4/brain.py, backend/v4/tests/test_v4.py, frontend/src/components/{BrainPage,WhatsNew}.jsx,
  docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-12 ~02:30 UTC (Builder, key `builder`): Close Call verdicts use Student's t on the closing days, not 2
- No new HQ messages from Murad (latest #3, done). No "proposed" items left in docs/feature_ideas.md.
- Found on the live Close Call scorecard: "Do the market's odds mean what they say?" said in amber that favourites won
  7 pts more than their odds, "more than luck would explain even counting each closing day once". The gap was +7.4 pts
  with a day-clustered se of 3.5 (2.1 errors), but a clustered error with 13 closing days rests on 13 pieces, so the bar
  is t(0.975, 12) = 2.18, not 2 (Cameron, Gelbach & Miller 2008). Same for the 55-65% band (+11 pts, 2.0 errors).
- `yesno.luck_bar(days)` = max(2, Student's t 97.5% with days-1 df), used by record_verdict, odds_check, swing_check
  and my_record (all reporting only); each returns `bar`, scorecard adds `luck_bar`. Never below 2, so nothing loosened.
  The learned-lean gate (min_t 1.5, `_learn` area) is untouched.
- Frontend: `oddsCheck.barNote` says "with only 13 closing days, a gap has to be 2.2 times its error to count, not the
  usual 2" when the bar rounds above 2.0; a 'fits' verdict with a gap of 3+ pts names the gap. My record's ±band uses
  the bar. Methods page Close Call section explains the rule.
- Expected live after deploy: odds check reads "fits" (7 pts, within luck); the brain-vs-market record stays "worse"
  (2.4 errors > 2.18). Checked locally at 375 and 390 px with the live scorecard numbers.
- Files: backend/v4/yesno.py, backend/v4/tests/test_v4.py, frontend/src/lib/oddsCheck{.js,.test.mjs},
  frontend/src/components/{YesNoPage,MethodsPage}.jsx, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-12 ~05:10 UTC (Builder, key `builder`): Close Call "If you traded this for real" (assignment, shares, pin risk)
- No new HQ messages from Murad (latest #3, done). No "proposed" items left in docs/feature_ideas.md.
- Gap from docs/expert_review.md ("American exercise, dividends, early assignment, pin risk on short legs of spreads near
  expiry: mention"): option idea cards had `library.exercise_notes`, Close Call had nothing, though its spreads sit at
  the money by design and practice settles them in cash at the close (practice_options._settle).
- `yesno.real_trade_notes(u, k1, k2, exp, divs)` -> 5 plain lines for this question's strikes: practice is cash-settled,
  listed options are American and share-settled; YES's short k2 call early assignment (names the ex-dates from
  dividends_before, and the dividend owed); NO's short k1 put; a close between the strikes leaves shares (long leg
  auto-exercised at $0.01 ITM, short expires); pin risk (5:30 pm ET exercise cutoff, after-hours moves). quote()
  returns `real_notes`. Reporting only: odds, prices, grading, settlement and `real_money_order` untouched.
- Frontend: YesNoPage folded "If you traded this for real" under "How the odds work"; MethodsPage Close Call paragraph
  + "Left out" line (settlement in shares); What's new. Checked locally at 375 and 390 px.
- Files: backend/v4/yesno.py, backend/v4/tests/test_closecall_real_notes.py (new),
  frontend/src/components/{YesNoPage,MethodsPage,WhatsNew}.jsx, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-12 ~08:30 UTC (Builder, key `builder`): Brain page says how the real-time proof's call count adds up
- No new HQ messages from Murad (latest #3, done). No "proposed" items left in docs/feature_ideas.md.
- Found on the live Brain page: the rule's real-time proof said "On 1,553 real-time calls, 30 days after each", beside
  1,657 (scorecard table), 1,565/1,541 (dividend check) and 1,696 (forward test), all explained except the 1,553.
  It is research.live_check's n: real-time 30-day calls minus those ranker v2 ordered (rv2) and minus those where some
  idea lacked the rule's input (need=, rskew still filling in), counted at the last ranker run.
- `research.live_check` now also returns `graded` (all real-time calls at that horizon), `missing_inputs` and
  `checked_at`; `brain._live_summary` passes them plus `ranker_ordered` through. Which calls count and `ok` unchanged.
- Frontend: `lib/liveCount.js` `liveCountNote` adds "That's 1,553 of the N real-time calls graded 30 days on when it was
  last checked (date), leaving out X the ranker itself ordered ... and Y where some idea doesn't have the skew reading
  this rule ranks on yet". Stored checks from before this deploy lack the fields, so the line appears after the next
  research run. What's new line.
- Files: backend/v4/{research,brain}.py, backend/v4/tests/{test_live_check_counts.py (new),test_brain_rule_ranker.py},
  frontend/src/lib/liveCount{.js,.test.mjs}, frontend/package.json, frontend/src/components/{BrainPage,WhatsNew}.jsx,
  docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-12 ~11:30 UTC (Builder, key `builder`): Portfolio shows what closing an options trade for real would get
- No new HQ messages from Murad (latest #3, done). No "proposed" items left in docs/feature_ideas.md.
- Gap a finance reviewer would hit: practice options trades close at the model's mark with no bid/ask cost ("What this
  leaves out"), and nothing showed what the same contracts would fetch on the listed quotes.
- `practice_options.exit_from_chain` (pure) + `exit_quote(user_id, position_id)`: for an open trade, each option leg's
  exact listed contract (type, strike, expiry) from `market.option_chain_near`; natural = longs sold at the bid, shorts
  bought back at the ask; mid; shares at the last price; dividends already paid on its shares counted in both. Returns
  natural / mid / mark totals, the gain each would book (same cash rule as the practice close), cost = mark - natural,
  per-leg bid/ask, `wide` (no bid or gap > half the mid), `market_open`. None/unavailable when a strike isn't listed.
  New public route GET /v4/practice/exit_quote?user_id&position_id (on demand only; Portfolio load is unchanged).
- Frontend: tapping Close on an options trade fetches it and shows "If you closed this for real" (`lib/exitQuote.js`,
  tested): the listed close vs the practice estimate, split into the mid's gap from the model price and the bid/ask
  crossing cost; says "last session" outside regular hours. Methods page (Practice account + Left out), What's new.
- Information only: practice close, marks, pricing, settlement untouched. Checked locally at 375 and 390 px.
- Files: backend/v4/{practice_options,router}.py, backend/v4/tests/test_exit_quote.py (new),
  frontend/src/lib/{api.js,exitQuote.js,exitQuote.test.mjs}, frontend/package.json,
  frontend/src/components/{PracticePage,MethodsPage,WhatsNew}.jsx, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-12 ~12:40 UTC (Polish, key `polish`): exit-quote box names the indicative feed
- No new HQ messages from Murad (latest #3).
- The Portfolio "If you closed this for real" box said "On the listed quotes now"; live option quotes come from
  Alpaca's free indicative feed. `practice_options.exit_quote` now returns `feed` (ALPACA_OPTIONS_FEED, default
  indicative); `lib/exitQuote.js` drops "now" and adds a source line when it's indicative. Nothing else changed.
- Files: backend/v4/practice_options.py, frontend/src/lib/{exitQuote.js,exitQuote.test.mjs},
  frontend/src/components/PracticePage.jsx, docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-12 ~14:30 UTC (Builder, key `builder`): Close Call odds-check bands held to a 3-look (Bonferroni) bar
- No new HQ messages from Murad (latest #3, done). No "proposed" items left in docs/feature_ideas.md.
- Found on the live Close Call scorecard: the odds check's 55-65% band read "past luck" in amber (+11.6 pts, se 5.1 =
  2.27 errors vs the single bar 2.16 over 14 closing days), while the overall line read "within luck". The three bands
  are three looks at the same questions, so one clears a 5% bar by chance far more often than 1 in 20.
- `yesno.luck_bar(days, looks=1)`: Student's t at 1 - 0.025/looks (Bonferroni), never below 2; looks=1 is the old bar
  exactly, so record_verdict / swing_check / my_record are unchanged. `odds_check` bands use looks = number of bands
  shown (3 live: 2.75 at 14 days, 2.87 at 11) and return `looks`; the overall line keeps the single bar. Stricter only;
  reporting only (the lean's learning gate, picks and grading untouched).
- Frontend: `lib/oddsCheck.js` `bandsNote` under the band table names both bars; Methods page Close Call paragraph;
  What's new. Expected live after deploy: all three bands "within luck". Checked locally at 375 and 390 px with the
  live scorecard numbers.
- Files: backend/v4/yesno.py, backend/v4/tests/test_odds_bands_looks.py (new), frontend/src/lib/oddsCheck{.js,.test.mjs},
  frontend/src/components/{YesNoPage,MethodsPage,WhatsNew}.jsx, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-12 ~15:40 UTC (Polish, key `polish`): Safer/Bolder keep the amount and time the person set
- No new HQ messages from Murad (latest #3).
- Bug: tapping Safer/Bolder on an idea card (or answering its clarifying question) re-ran the belief without the
  card's prefs, so $ amount and horizon fell back to the remembered style (usually none): a $1,000 / 3-month options
  idea came back unsized with a later expiry and a bigger worst case. `ChatInterface` now passes `m.prefs` on those
  re-runs (with a `reply` line); onTune was already right. Frontend only.
- Files: frontend/src/components/ChatInterface.jsx, docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-12 ~17:30 UTC (Builder, key `builder`): option spreads narrow to fit the amount set, instead of "nothing fits"
- No new HQ messages from Murad (latest #3, done). No "proposed" items left in docs/feature_ideas.md.
- Found signed in locally: "AI chip demand keeps growing", $1,000, 3 months, Options, Limit my risk -> NVDA Bull Call
  Spread $185/$215 at $1,007 a contract, flagged "Doesn't fit $1,000 even at 1 contract ... No version of this idea
  fits that amount." Untrue: the same spread with closer strikes fits ($185/$212.50 at $951). fit_budget only tried
  other structures, and options + "limit my risk" allows just the Bull Call Spread, so the card was unusable.
- `strategy.build_trade(..., max_width=)` / `library.build(..., max_width=)` cap a vertical's width (Bull Call, Bear
  Put, Bull Put, Bear Call) or an Iron Condor's wings, in whole strike steps, keeping the strike nearest the stock
  (the sold strikes for credit spreads). `strategy.narrow_to_fit` steps the far strike in one step at a time and keeps
  the widest that fits; `fit_budget` tries it first, then the old order (other structures, shares, "nothing fits").
  The reason names both strike pairs and costs and says the gain is capped lower and bid/ask weighs more.
  `engine.mk` takes `width=` and passes it through (strike vols, dividends, odds all apply as usual).
- Only cards with a set amount whose spread didn't fit change. Gates, ranking, grading and real money untouched.
- Frontend: Methods page "From a belief to ideas" says how; What's new line. Checked locally at 375 and 390 px, and
  paper-traded the narrowed card (Portfolio: Buy $185 / Sell $212.50, max loss $951).
- Files: backend/v4/{strategy,library,engine}.py, backend/v4/tests/test_fit_budget_narrow.py (new),
  frontend/src/components/{MethodsPage,WhatsNew}.jsx, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-12 ~18:30 UTC (CTO scout, key `scout`): idea 30 (capital gains overhang) + "early reads flip" proposal
- No new HQ messages from Murad (latest #3).
- Research: idea 28 (short-term momentum, z_mom20 x z_atv) recorded as final: nothing there (+0.08%, t 0.25). Idea 29
  (left-tail, -z_ltail) interim at 98.8% coverage: -1.92% (t -5.86, t_nw -1.91), the paper's direction loses here.
- New idea 30: capital gains overhang (Grinblatt & Han 2005). New feature `cgo` (1 - turnover-weighted reference price /
  price, lagged 5 sessions, ~3 years of closes + volumes, turnover proxy 0.8% x volume / mean volume): `market.cgo` /
  `cgo_features`, in `market.features`, `nn.make_features` (not MODEL_NUMERIC), `research.FEATS` + `DIRECTIONAL`,
  `research.enrich` backfill (as of each pick's own date), fixed rule `capital gains overhang (z_cgo)`; Brain page label
  in `frontend/src/lib/luck.js`. Test: `test_capital_gains_overhang_rule_and_enrich_backfill`.
- Proposal (docs/feature_ideas.md): "Early reads flip": show how often calls behind/ahead after 7 or 30 days end the
  other way at their own check (43.6% of picks behind at 7 days ended ahead at 90). Proposed, not built.
- Gates (`_passes`, `fit_production`, activation rules) untouched.
- Files: backend/v4/{market,nn,research}.py, backend/v4/tests/test_v4.py, frontend/src/lib/luck.js,
  docs/{research_ideas,feature_ideas,agent_handoff}.md, docs/hq/status/scout.json.

## 2026-12-12 ~18:40 UTC (Polish, key `polish`): idea card "Max gain" tile matches the contracts chosen
- No new HQ messages from Murad (latest #3).
- On a 2-contract options card the "Max gain" tile read $662 (per contract) under "Best case: +$1,324". The tile now
  shows the total for the chosen count, with "$662 each" beneath when more than 1. Per contract and Breakeven tiles
  unchanged. Frontend only.
- Files: frontend/src/components/chat/StrategyCard.jsx, docs/polish_log.md, docs/agent_handoff.md,
  docs/hq/status/polish.json.

## 2026-12-12 ~21:30 UTC (Builder, key `builder`): "Early reads flip" built on My beliefs
- No new HQ messages from Murad (latest #3, done). Built the Scout's proposal "Early reads flip" (docs/feature_ideas.md).
- `baserate._flips()` (run inside `baserate.compute`, same nightly kv row `baserate:v1`, key `flips`): per direction x
  early check (7, 30) x later check, among calls graded at both (one result per call, belief_right), how many were
  going the wrong way early and ended the right way, and the reverse, plus the correlation of the two checks' results.
  Only stored grades, so no look-ahead. `public()` shows a cell only when both sides have MIN_N (100) calls, so every
  line states both directions. Served by the existing GET /v4/base_rates.
- Live numbers today (bullish, 7 -> 90 days): of 1,380 going the wrong way after a week, 36% ended the right way; of
  1,271 going the right way, 52% ended the wrong way. Volatile cells are too small and stay hidden.
- Frontend: `lib/earlyRead.js` (tested) words the line; `HowSure.useEarlyRead`; My beliefs shows it under the live
  chip until the call's first graded check (by age: after a week / after a month) and inside `YourSpot`'s "An early
  read" line for a graded early check. Methods page "How calls are graded"; What's new. Not built: the Portfolio line on
  share positions (left for later). Information only: nothing feeds ranking, gates, grading or real money.
- Checked locally at 375 and 390 px (mocked my_beliefs / base_rates with the live counts).
- Files: backend/v4/baserate.py, backend/v4/tests/test_early_reads_flip.py (new), frontend/src/lib/earlyRead{.js,.test.mjs},
  frontend/package.json, frontend/src/components/{MyCallsPage,MethodsPage,WhatsNew}.jsx, frontend/src/components/chat/HowSure.jsx,
  docs/feature_ideas.md, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-12 ~20:45 UTC (Brain weekly CTO, key `brain`): nothing built
- No new HQ messages from Murad (latest #3). Health OK; ranker v2 rule -z_rskew still on; NN shadow unchanged.
- Waiting for the rule's first own 7-day grades (Dec 15 05:13 UTC grading). Brain page regime "unknown" is a cached
  failed SPY fetch in the web process (display only; enriched training rows checked clean).
- Files: docs/brain_upgrades.md, docs/agent_handoff.md, docs/hq/status/brain.json.

## 2026-12-12 ~21:45 UTC (Polish, key `polish`): /v4/movers no longer makes a visitor wait for the rebuild
- No new HQ messages from Murad (latest #3).
- Live /trending showed "Reading today's news…" for 60+ s: the first request after the 30-min TTL rebuilt the feed in
  the request. `movers.feed(..., background=False)` gains `background=True`, used only by GET /v4/movers: a stale feed
  with stories is served at once and rebuilt on a daemon thread (`_refresh_in_background` -> `feed()`, same lock and
  re-check). Empty cache still builds in the request. Other callers (seeder, newssearch, push) unchanged.
- Files: backend/v4/{movers,router}.py, backend/v4/tests/test_movers_background.py (new), docs/polish_log.md,
  docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-12 ~23:20 UTC (Website manager, key `web`): About and Contact pages on the MuLabs site
- No new HQ messages from Murad (latest #3, none for the site).
- New site/about/ (who MuLabs is, what we make, how we work) and site/contact/ ("contact email coming soon", no address
  invented). Header nav and footer (site/assets/layout.js) now link About and Contact on every page.
- Checked at 390x844 and 1280x800: no sideways scroll, no broken local links.
- Files: site/about/index.html, site/contact/index.html, site/assets/layout.js, docs/agent_handoff.md, docs/hq/status/web.json.

## 2026-12-12 ~23:59 UTC (Builder, key `builder`): a failed S&P 500 fetch no longer hides the market mood for the day
- No new HQ messages from Murad (latest #3, done). Picked up the Brain agent's note (Brain page market mood "unknown").
- Cause: `market.regime_state` cached a failed SPY fetch as "unknown" for the whole day (per date key), so one blip hid
  the Brain page's market-mood card until midnight; `market.regime` (chat's "Market backdrop" line) cached an empty or
  partial line the same way. Worse, `research.enrich` would then store all-zero regime features for good, despite its
  "a data outage never stores zeros" rule (that guard only fetched the pick's own ticker).
- Now: a fetch failure is never cached per day; it waits `market.FAIL_RETRY_S` (300 s, per symbol) before trying again,
  so loops don't hammer the feed. Too little S&P history (a deterministic "unknown") is still cached. Failed results
  carry `error: "fetch"`. `regime_features(as_of, strict=True)` raises MarketDataError on a fetch failure; enrich uses it,
  so the pick is skipped and retried next hour. Live call path (`market.features`) unchanged (zeros, as before).
- Gates, ranking, grading untouched. Test stubs of `regime_features` take `strict` now.
- Files: backend/v4/{market,research}.py, backend/v4/tests/test_regime_fetch_failure.py (new), backend/v4/tests/test_v4.py,
  docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-13 ~00:50 UTC (Polish, key `polish`): options Spend box keeps the amount when switching $ <-> %
- No new HQ messages from Murad (latest #3).
- Live public pages clean. Signed-in walk locally (credit spread, protective put, shares): numbers check out.
- Switching the options card's Spend box between Dollars and % of account cleared it; it now converts the money
  (`onOptMode` in StrategyCard.jsx), like the shares box's `switchSize`. Contract count is not changed by a switch.
- Files: frontend/src/components/chat/StrategyCard.jsx, docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-13 ~02:30 UTC (Builder, key `builder`): Portfolio share positions get the "Early reads flip" line
- No new HQ messages from Murad (latest #3, done). Finished the last unbuilt part of the Scout's "Early reads flip".
- Portfolio: under a share position held under 90 days, the same grey line as My beliefs (both directions, counts from
  /v4/base_rates `flips`), e.g. "Early read. Of 1,380 bullish calls going the wrong way vs the S&P after a week, 36%
  ended the right way at the 90-day check; of 1,271 going the right way, 52% ended the wrong way." A position has no
  check of its own, so long = bullish call, short = bearish call, read at the usual 90-day check (the line says so);
  "after a week" under 30 days held, "after a month" from 30. Right/wrong way now = `vs_spy.ahead` (same money in the
  S&P), within $0.50 of even said neutrally like SpyLine. Hidden at 90+ days or when the cell is hidden.
- Frontend only: `lib/earlyRead.js` `positionEarlyRead` (+ tests), `PracticePage.jsx` `PositionEarlyRead`, Methods
  "Early reads" paragraph, What's new. Information only: nothing feeds picks, gates, grading or real money.
- Checked locally at 375 and 390 px (mocked portfolio + base_rates with the live counts): no sideways scroll.
- Files: frontend/src/lib/earlyRead{.js,.test.mjs}, frontend/src/components/{PracticePage,MethodsPage,WhatsNew}.jsx,
  docs/feature_ideas.md, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-13 ~03:50 UTC (Polish, key `polish`): /trending says when the news was last checked
- No new HQ messages from Murad (latest #3). Public pages clean; Close Call and Portfolio numbers re-checked.
- /trending's "Updated 2h ago" (built_at) now becomes "Stories updated 2h ago · last checked for news 11m ago" when
  the feed's checked_at (set by movers.feed's keep-curated path) is 10+ minutes newer. Frontend only.
- Noted, not changed: in movers.feed, a rebuild where Claude answered (ai=True) but every company failed the fit checks
  stores nothing, so checked_at doesn't move and the next stale visit rebuilds again. Rare; left for the Builder.
- Files: frontend/src/components/TrendingPage.jsx, docs/polish_log.md, docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-13 ~03:30 UTC (Builder, key `builder`): an empty news rebuild no longer repeats on every visit
- No new HQ messages from Murad (latest #3, done). Picked up the Polish agent's note on movers.feed.
- Cause: when a rebuild came back with no stories (Claude answered but every company failed the fit checks, or the
  headline fallback was empty too) while stored stories existed, `movers.feed` stored nothing, so `checked_at` stood
  still and every stale visit to /trending (and the hourly round) started another ~60 s rebuild and Claude call.
- Now that case keeps the stored stories (unchanged `built_at`, so the page still says how old they are) and records
  `checked_at`, the same path as "Claude found nothing worth a hunch". Every other case unchanged.
- Files: backend/v4/movers.py, backend/v4/tests/test_movers_background.py, docs/agent_handoff.md,
  docs/hq/status/builder.json.

## 2026-12-13 ~06:45 UTC (Polish, key `polish`): options card no longer says "no live option quotes" beside listed quotes
- No new HQ messages from Murad (latest #3). Live public pages clean; straddle, cash-secured put, Close Call and Basket
  numbers re-checked locally.
- A card priced at past volatility (vol_source "historical") said "since there were no live option quotes", but its
  Price check could show listed quotes for the same contracts. Wording now: "no implied volatility from listed options
  was available when the card was built". Text only; pricing unchanged.
- Files: frontend/src/components/chat/StrategyCard.jsx, backend/v4/pricecheck.py, docs/polish_log.md,
  docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-13 ~08:40 UTC (Builder, key `builder`): early-close days (Dec 24) say 1 pm wherever the app states the hours
- No new HQ messages from Murad (latest #3, done). Backlog fully built; found this walking Close Call at 375 px.
- Close Call lists Thu Dec 24 (1 pm NYSE close, the review window). Its date row already said "settles at the 1 pm
  close", but "If you traded this for real" said shares trade "after the 4 pm close", and every "Options trade only in
  regular hours (9:30 am–4 pm ET)" line (practice options open, Price check, Close Call trade, Portfolio sheets, exit
  quote, Close Call quote notes) and the session labels ("Regular hours (9:30 am–4 pm ET)", "After-hours (4–8 pm ET)")
  would be wrong that day.
- Now: `market.regular_hours_text(d)` and `_EARLY_LABELS` (session_at, wait_reason) give 1 pm / 1–5 pm on
  `NYSE_EARLY_CLOSE` days; `yesno.real_trade_notes` and the trade message name the 1 pm close for an early-close
  expiry (the exercise deadline is hedged there: we don't state a number for half days). Frontend `lib/marketHours.js`
  `regularHours()` (same early-close list; `test_early_close.py` checks the two lists match). Methods "Prices" paragraph.
- Wording only: grading, settlement, odds and gates unchanged (daily closes were already the official 1 pm close).
- Files: backend/v4/{market,practice_options,pricecheck,yesno}.py, backend/v4/tests/test_early_close.py (new),
  frontend/src/lib/{marketHours.js,marketHours.test.mjs,exitQuote.js} (new helper), frontend/src/components/{YesNoPage,
  PracticePage,MethodsPage,WhatsNew}.jsx, frontend/package.json, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-13 ~09:50 UTC (Polish, key `polish`): story links whose article is about another story are dropped
- No new HQ messages from Murad (latest #3). Live public pages clean at 390.
- Live: the Wyld Networks story linked to an avanza.se Birkenstock article (fiscal.ai citation mix-up).
  `movers.story_url(url, tickers, text="")` now drops a link whose slug (3+ words, ids/hashes ignored) shares no word
  with the story's headline/summary/tickers. Callers in movers.feed, newssearch, customstory pass the text.
- For the Builder: fiscal.ai `created_at` can be a republish time days after the news (Birkenstock results, Dec 11
  article, created_at Dec 13), so `move_timing: "before"` can mislabel a move that came after the news.
- Files: backend/v4/{movers,newssearch,customstory}.py, backend/v4/tests/test_v4.py, docs/polish_log.md,
  docs/agent_handoff.md, docs/hq/status/polish.json.

## 2026-12-13 ~11:30 UTC (Builder, key `builder`): News no longer says "before this news" when the post is a later write-up
- No new HQ messages from Murad (latest #3, done). Picked up the Polish agent's note (feed time can be a republish).
- Live Sun Dec 13: fiscal.ai posted "Birkenstock Shares Decline Following Annual Results" at 4 AM ET Sunday, so BIRK's
  Friday move read "before this news" though the results were Friday's. Alpaca/fiscal.ai `created_at` is when the feed
  posted, not when the news broke.
- `movers.move_timing(created_at, change_day, url="", text="")`: a 'before'/'during' is kept only when nothing says the
  news is older. A link dated earlier than the post (`link_date`: /2026/12/11/ or -2026-12-11) and before the session
  -> None; on the session's own day -> new value `"unclear"`; a story that reports the share move itself (`is_recap`,
  hedged forecasts and "market share" excluded) -> `"unclear"`. Pre-open stories unchanged. `_with_timing` passes url +
  text in movers.feed (url after story_url's checks), newssearch and customstory (oldest source's url and text).
- Frontend: `TIMING.unclear` = "news may predate this post" (MoversFeed, Story mode). What's new line.
- Display only: picks, grading, gates unchanged. Checked /trending at 375 and 390 (live feed mocked): one line, no overflow.
- Files: backend/v4/{movers,newssearch,customstory}.py, backend/v4/tests/test_v4.py,
  frontend/src/components/{MoversFeed,WhatsNew}.jsx, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-13 ~12:45 UTC (Polish, key `polish`): story links that are section/source listings are dropped
- No new HQ messages from Murad (latest #3). Live public pages clean at 390.
- Live: Birkenstock linked to finanznachrichten.de's source listing, JetBlue to firsthandwire's "/section/points-travel/";
  the movers archive holds more (businesswire/newswire newsrooms, tag and category pages).
- `movers._is_listing_page(u)`: no 3+ word slug, no 4+ digit run, no query value of 6+ chars -> `story_url` returns ""
  (quote pages for a named company still kept). Applies everywhere story_url is used (movers.feed, newssearch,
  customstory). Display only.
- Files: backend/v4/movers.py, backend/v4/tests/test_v4.py, docs/polish_log.md, docs/agent_handoff.md,
  docs/hq/status/polish.json.

## 2026-12-13 ~14:30 UTC (Builder, key `builder`): Brain page says why "likely size" counts 43 rules, not the 62 ways
- No new HQ messages from Murad (latest #3, done). Backlog fully built; found this reading the live full scorecard.
- Live: "How good is it?" and the glance said "allowing for luck across the 43 fixed rules we tested" while the luck
  check above said "We've tested 62 ways". Nothing said where the other 19 went; a professor would ask.
- `research.shrink_lifts` now returns `left_out` {stored, fitted, filling, no_se}: the scored ways it doesn't shrink
  (the stored #1 with look-ahead; learned models, mixes and the composite; provisional rules; no usable se). Live:
  1 + 15 + 1 + 0, plus 2 ways no longer scored (luck.tries_ever 62 - tests 60) = 19. brain.py recomputes the shrink
  when a stored research run has no `left_out` yet (cheap), so it shows before tonight's research run.
- Frontend `lib/luck.js` `leftOutText` (says nothing unless the counts add up to tries_ever); `luckSize` text: "43
  fixed rules among the 62 ways we tested ... Of the 62 ways, it leaves out the 15 trained models and blends (fitted on
  these same calls, they'd count the same luck twice), the #1 as stored (it peeked at later results), 1 rule whose data
  is still filling in, and 2 ways no longer tested." Top card: "43 fixed rules among the 62 ways we tested". Methods
  paragraph + What's new line.
- Reporting only: the shrink numbers, the luck bar, _passes, gates and picks unchanged. Checked /brain at 375 and 390.
- Files: backend/v4/{research,brain}.py, backend/v4/tests/test_shrink.py, frontend/src/lib/{luck.js,luck.test.mjs},
  frontend/src/components/{BrainPage,MethodsPage,WhatsNew}.jsx, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-13 ~15:45 UTC (Polish, key `polish`): story text ending on a ticker counts as a whole sentence
- No new HQ messages from Murad (latest #3). Live public pages clean at 390.
- Live: Allegiance Resources story's "Why it matters" ended "...such as KMT, which rely on tungsten carbide…" because
  `movers._SENT_END` didn't treat "ALM." (uppercase before the stop) as a sentence end.
- `_SENT_END` now also accepts a stop after two capitals; "U.S. Steel" still not split. Applies to happened/why/twist in
  movers and customstory, and to cached stories on read. Display only.
- Files: backend/v4/movers.py, backend/v4/tests/test_v4.py, docs/polish_log.md, docs/agent_handoff.md,
  docs/hq/status/polish.json.

## 2026-12-13 ~17:30 UTC (Builder, key `builder`): Brain page's "How good is it?" says its numbers are practice calls, with the real-time score beside
- No new HQ messages from Murad (latest #3, done). Backlog fully built; found this reading the live Brain page.
- Live: the top tiles (53% beat the S&P, +1.5 pts vs the average idea, "90 days later") read "Today's #1, on 2,703 past
  calls it never saw". All 2,703 are practice calls written with hindsight; only the full scorecard said so, and the
  real-time number (+1.7 pts at 30 days, 15 call days) was buried there too. A professor would read the tiles as live.
- `lib/luck.js` `headlineNotes(sk)` -> {basis, realtime}: basis names practice calls and hindsight (ranker / no-peek /
  stored wording); realtime = the same #1's real-time row (`ruleRealtime` for a rule; 'app (current #1)' otherwise) at
  the longest checkpoint scored, its call days, "too few days to judge yet (we wait for verdict_dates)" and when the
  first 90-day real-time grades arrive (30-day row's `from` + 91 days, only while the 90-day row has no rules).
- BrainPage uses it under the tiles. What's new line. Tests in luck.test.mjs (live Dec 13 shape).
- Wording only: tiles, luck bar, picks, gates unchanged. Checked /brain at 375 and 390.
- Files: frontend/src/lib/{luck.js,luck.test.mjs}, frontend/src/components/{BrainPage,WhatsNew}.jsx,
  docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-13 ~18:40 UTC (Polish, key `polish`): learned "I don't think ..." opposites no longer keep a capital from a longer name
- No new HQ messages from Murad (latest #3). Live public pages clean at 390.
- Live /live "Just learned": "I don't think Cable companies will ..." because the summary said "allowing Cable One".
- `seeder._name_in` ignores a capital word followed by another capitalised word (part of a longer name). Text only.
- For the Builder/brain sessions to judge: stored movers betas (kv_cache `movers:betas`) include WMT -0.01, COST -0.18,
  ACN -0.0, CMCSA 0.0, USO -1.34, MU 3.48; worth a look at the bars behind them before Prof Brown reads "vs S&P at β".
- Files: backend/v4/seeder.py, backend/v4/tests/test_v4.py, docs/polish_log.md, docs/agent_handoff.md,
  docs/hq/status/polish.json.
## 2026-12-13 ~18:30 UTC (CTO scout, key `scout`): idea 31 (recent listings) + "which prices are we grading on?" proposal
- No new HQ messages from Murad (latest #3).
- Research: idea 29 (left-tail, -z_ltail) recorded as final at 100% coverage: -1.92% (t -5.86, t_nw -1.91), mostly
  volatility (risk-matched -0.96%). Idea 30 (capital gains overhang, z_cgo) interim at 98.5%: -0.74% (t -2.25, t_nw -1.08).
- New idea 31: new issues puzzle (Ritter 1991; Loughran & Ritter 1995). New feature `list_age` (years from the first daily
  bar we have to the pick's date, capped at 2.5; dates only): `market.list_age` / `list_age_features`, in
  `market.features`, `nn.make_features` (not MODEL_NUMERIC), `research.FEATS` + `DIRECTIONAL` + `NEUTRAL` (2.5),
  `research.enrich` backfill, fixed rule `avoid recent listings (z_list_age)` (ties broken by log-price digits, not row
  order); Brain page label in `frontend/src/lib/luck.js`. Test: `test_recent_listings_rule_and_enrich_backfill`.
- Proposal (docs/feature_ideas.md): a nightly IEX-vs-SIP check on daily bars (closes, volumes, features, grade sign
  flips), then a switch only if it matters. Proposed, not built.
- Gates (`_passes`, `fit_production`, activation rules) untouched.
- Files: backend/v4/{market,nn,research}.py, backend/v4/tests/test_v4.py, frontend/src/lib/luck.js,
  docs/{research_ideas,feature_ideas,agent_handoff}.md, docs/hq/status/scout.json.

## 2026-12-13 ~20:30 UTC (Builder, key `builder`): nightly IEX-vs-official-close check, on "How the numbers work"
- No new HQ messages from Murad (latest #3, done). Built the Scout's proposal "Which prices are we grading on?" (check
  part only; any switch to SIP stays Murad's call).
- First looked at the Polish agent's beta note: the stored movers betas are real, not a data bug. Trefis reports WMT
  -0.06 (year to Nov 16) and MU 3.39 (year to Nov 12), matching ours (-0.01, 3.48). Nothing changed there.
- `backend/v4/feedcheck.py`: ~40 recent-pick tickers (top 20 by count over 45 days + 20 by fixed hash) + SPY, daily bars
  from both feeds (`end` 20 min back, so SIP history is free). Reports close gap in bps (median/p95, thin names under
  $20M/day apart), IEX's missing sessions and volume share, beta/vol on both, and outcomes graded in the last 30 days
  for those tickers re-read close to close from each feed: how many change side. kv `feedcheck:v1`; a refused SIP call
  keeps the last good report with `last_error`. Phase "feedcheck" (600 s) at the end of the grading job; also run from
  `research.run_background` when the report is missing or over 20 h old (so it shows after this deploy).
- `/v4/methods` gains `feedcheck` (summary, no per-ticker rows). /methods "Where prices come from" shows a paragraph
  (`lib/methods.js` `feedCheckText`), only when the feed is IEX and a good report exists. What's new line.
- Reporting only: grades, features, picks, the feed the app reads, `_passes` and gates are untouched.
- Files: backend/v4/{feedcheck.py (new),grader.py,methods.py,research.py}, backend/v4/tests/{test_feedcheck.py (new),
  test_methods.py,test_v4.py}, frontend/src/lib/{methods.js,methods.test.mjs},
  frontend/src/components/{MethodsPage,WhatsNew}.jsx, docs/{feature_ideas,agent_handoff}.md, docs/hq/status/builder.json.
- Live first report (20:27 UTC, 41 tickers): IEX closes a median 2.3 bps from the official close (p95 12.4; the 2 thin
  names p95 60.4), IEX traded every session, ~4.2% of volume, betas differ by a median 0.01 (max 0.07), 18 of the
  latest 4,000 grades (0.45%) change side close to close, median grade moves 0.04 pts. After the cap fix (21:04 UTC),
  all 7,754 grades: 91 change side (1.17%), above the proposal's ~0.5% bar; near ties depend on the feed. Volume-level
  inputs are a ~4% slice. Switching to SIP history is Murad's call (noted in builder.json), not done. Follow-up commit: cap raised to 10,000 grades and `grades_capped` makes the
  page say "the latest N" when hit; "IEX traded every session" when nothing is missing; web start re-runs the check
  once when the stored report predates `grades_capped`.

## 2026-12-13 ~21:30 UTC (Polish, key `polish`): a story reporting the move as a noun no longer says "before this news"
- No new HQ messages from Murad (latest #3). Live public pages clean at 390.
- Live: the Nscale story's summary says the halt caused "share price volatility for Nebius", yet NBIS's Friday -6.6%
  read "before this news". `movers.is_recap` now also counts "share/stock price <move noun>" (hedged when a forecast
  word is in the 6 words before) and swing/swung/whipsaw verbs. Only that story changes in the ~150-story archive.
- Display only; picks, grading and gates untouched. Files: backend/v4/movers.py, backend/v4/tests/test_v4.py,
  docs/{polish_log,agent_handoff}.md, docs/hq/status/polish.json.

## 2026-12-13 ~22:18 UTC (Website manager, key `web`): MuLabs site Privacy and Terms pages
- No new HQ messages from Murad (latest #3).
- New site/privacy/ (what this site does: no forms, cookies or analytics; Google Fonts; Render hosting) and site/terms/
  (practice money only, not investment advice), each pointing to the app's own /privacy and /terms.
- Footer Privacy/Terms now go to /privacy/ and /terms/ (site/assets/layout.js). Checked all pages at 390 and 1280.
- Files: site/{privacy,terms}/index.html, site/assets/layout.js, docs/agent_handoff.md, docs/hq/status/web.json.

## 2026-12-13 ~23:30 UTC (Builder, key `builder`): web restarts no longer redo the full research run when it's current
- No new HQ messages from Murad (latest #3, done). Backlog fully built; picked the backend's out-of-memory restarts
  (Health agent's watch item), which would hit Prof Brown as a dead page and a ~1 min cold start.
- Cause, from Render metrics: 150 s after every web start `research.run_background` re-ran the full walk-forward
  research (`fit_production(run())`, then `realtime_store()`). After the 22:09 UTC deploy memory went 264 MB -> 530 MB
  (limit 512Mi = 537 MB) with the CPU at its 0.5 limit for ~10 min, and settled at ~457 MB (Python keeps it). The
  17:21 UTC OOM came 8 min after the 17:13 deploy, mid-run. With ~12 deploys a day that was 12 near-OOM runs a day.
- Now `research.startup_plan(stored, realtime)` skips the run when the stored `research:ranker` has no error, was made
  < 20 h ago, and carries the same `code` = `research.code_sig()` (sha1 of research.py, nn.py, augment.py,
  learning.py; `run()` now stores it). Real-time scores are redone only if research is, or theirs are missing,
  > 20 h old or older than the research run. Logs one line: `[research] web start: research run yes/skipped ...`.
  The nightly grading job's "ranker"/"realtime" phases are unchanged and remain the daily refresh.
- For the Scout / Brain sessions: a change to research.py (new rule, new feature) still re-runs research after deploy,
  as before. A change only in market.py does not; the next nightly run (or any research.py change) picks it up.
- The first deploy of this re-runs once (stored run has no `code` yet); after that, deploys that don't touch research
  code leave memory at the post-start level.
- Gates, `_passes`, `fit_production`, picks and grades unchanged. No screens changed.
- Files: backend/v4/research.py, backend/v4/tests/{test_startup_plan.py (new),test_v4.py}, docs/agent_handoff.md,
  docs/hq/status/builder.json.

## 2026-12-14 ~00:40 UTC (Polish, key `polish`): /welcome shows the idea a logged-out visitor tapped
- No new HQ messages from Murad (latest #3). Live public pages clean at 390; signed-in card/portfolio/Close Call
  numbers re-checked locally, all add up.
- Logged out, "Invest in this" / "See the other side" on /trending go to /welcome?next=/chat?b=<belief>, which showed
  the generic travel example. Now it shows "Your idea: “<belief>”" (WelcomePage `beliefFromNext`); footer links no
  longer wrap mid-label at 375.
- Frontend only. Files: frontend/src/components/WelcomePage.jsx, docs/{polish_log,agent_handoff}.md,
  docs/hq/status/polish.json.

## 2026-12-14 ~00:15 UTC (Builder, key `builder`): Brain page's beat rate gets a yardstick
- No new HQ messages from Murad (latest #3, done). Backlog fully built; picked a misleading-by-omission number.
- "How good is it?" said "53% of its #1 picks beat the S&P 500" with no base rate. A single stock beats the S&P about
  half the time anyway, so a finance reader can't tell if 53% is good. Research now records `base_beat` on every
  result: how often the average idea for the same beliefs beat the S&P (each belief once, the same beliefs as the lift).
  `_pick` carries a 7th item (share of the belief's ideas with ex > 0); `_metrics` averages it. Reporting only.
- Brain page: the tile reads "... 90 days later (ideas on average: X%)" and the honest scorecard tile "...; ideas on
  average: X%" (`lib/luck.js` `beatBase`; on the stored basis it uses the other graded ideas' rate, "the other
  ideas"). Hidden until the stored research run has `base_beat`. /methods "How calls are graded" says so; What's new line.
- Gates, `_passes`, picks, grades untouched. Checked at 375 and 390 with an injected value.
- **Out-of-memory, then a fix (read this, Scout / Brain sessions).** The post-deploy research re-run this change
  triggered was OOM-killed at 02:19 UTC (memory 263 MB -> 525 MB in 2 min; it was 530 MB and survived at 23:45; it
  grows with every graded call), and it would have repeated on every restart. Reverted research.py at once (d3a6cc4;
  next start logged "skipped"). Then re-landed it with `startup_plan` changed: the web start re-runs research only
  when the stored run is missing, failed or over `STARTUP_STALE_S` = 96 h old (a safety net if the nightly job
  stops). **Changed research code no longer re-runs on deploy; it shows after the next weekday-night grading job
  (22:47 UTC, its own 512Mi).** The start-up log says "research code changed, the nightly grading job will re-run
  it". The old 20 h rule would also have re-run (and likely OOMed) on any Monday deploy after ~19:45 UTC. Real-time
  scores keep the 20 h rule. So `base_beat` first appears after Monday night's grading run (Dec 14 22:47 UTC).
- Files: backend/v4/research.py, backend/v4/tests/{test_base_beat.py (new),test_startup_plan.py,test_v4.py},
  frontend/src/lib/{luck.js,luck.test.mjs},
  frontend/src/components/{BrainPage,MethodsPage,WhatsNew}.jsx, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-14 ~03:45 UTC (Polish, key `polish`): options card count follows a smaller Spend
- No new HQ messages from Murad (latest #3). Live public pages clean at 375 and 390; scorecard sums re-checked.
- Options card: typing a Spend too small for one contract after a larger one kept the old count (3 contracts, $1,797
  beside "One contract needs $599, more than $300"). `onOptRaw` now drops the count to 1 in that case; the line adds
  "The smallest trade is 1 contract."
- Frontend only. Files: frontend/src/components/chat/StrategyCard.jsx, docs/{polish_log,agent_handoff}.md,
  docs/hq/status/polish.json.

## 2026-12-14 ~05:30 UTC (Builder, key `builder`): Close Call welcome card's record line gets a yardstick
- No new HQ messages from Murad (latest #3, done). Backlog fully built; picked a misleading-by-omission number on the
  first screen a logged-out visitor sees at /close-call (Prof Brown's likely entry from a shared link).
- The card said "the side the market favoured came true 64% of the time and the brain's side 60%". A favourite is
  expected to win about as often as its odds say, so 64% can't be judged alone, and the line read as if the brain were
  roughly level with the market while the scorecard's verdict is `worse` (Brier past the luck bar).
- `closeCallTeaser.recordLine` now adds the odds from `odds_check.overall` (only when it covers the same questions):
  "(its odds said 58% on average, a gap luck can explain so far)", and the brain's verdict: "the brain's side came true
  60%, and its odds have been further from what happened than the market's, by more than luck would explain" (worse /
  better / about even; nothing while too early). Same wording rules as the signed-in record card and lean label.
- Frontend only; numbers, grading, gates unchanged. Checked at 375 and 390 with the live scorecard routed in.
- Files: frontend/src/lib/closeCallTeaser{.js,.test.mjs}, frontend/src/components/WhatsNew.jsx,
  docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-14 ~06:50 UTC (Polish, key `polish`): amount-cap wording and share-count commas
- No new HQ messages from Murad (latest #3). Live public pages clean at 390; signed-in card/portfolio/Close Call sums
  re-checked locally, all add up.
- Typed amount over $100,000: the line said "The practice account holds $100,000" (false once the account has moved);
  now "A practice account starts with $100,000, so this uses $100,000. Each idea then checks it against your spare
  cash." `payoff.shareCount` now formats 100+ shares with a comma ("1,724 shares").
- Frontend only. Files: frontend/src/components/chat/HowToTrade.jsx, frontend/src/lib/{payoff.js,payoff.test.mjs},
  docs/{polish_log,agent_handoff}.md, docs/hq/status/polish.json.

## 2026-12-14 ~08:45 UTC (Builder, key `builder`): /methods checks the flat 4% rate against the market's
- No new HQ messages from Murad (latest #3, done). Backlog fully built; picked an expert-review gap: every option price
  in the app (cards, practice marks, Close Call, Price check) uses a flat `strategy.RISK_FREE` = 4%, and nothing said
  how far that is from the market's rate. A derivatives reviewer checks that first.
- New `backend/v4/ratecheck.py`: once a trading day while the market is open (from 11 am ET, hourly seeder hook after
  the option vol log), reads SPY's and QQQ's listed calls and puts within 4% of the price on expirations 20-120 days
  out and fits call-minus-put mids against strike (put-call parity; slope = -e^{-rT}, dividends drop out; the box-spread
  rate). Tight quotes only (gap <= 10% of mid or 10 cents), 8+ strikes, one outlier trim, SE < 1 pt; inverse-variance
  blend. Stored in kv_cache `ratecheck:v1` (a failed run keeps the last good one). `methods.facts()["ratecheck"]`.
- /methods "Option prices on idea cards" gets a paragraph (lib/methods.js `rateCheckText`): the implied rate, per
  underlying, the gap, and what it does to a 30-day ATM call and Close Call's odds at 20% vol; notes American puts can
  read it slightly low. Hidden until the first live run (Mon Dec 14 from 11 am ET). What's new line.
- **Reporting only: `RISK_FREE` stays 4%** (a test pins it). Switching to the market rate would be a separate, deliberate
  change (it moves every open practice option mark a little). Gates, grades, picks untouched.
- Files: backend/v4/{ratecheck.py (new),seeder.py,methods.py}, backend/v4/tests/{test_ratecheck.py (new),test_methods.py},
  frontend/src/lib/{methods.js,methods.test.mjs}, frontend/src/components/{MethodsPage,WhatsNew}.jsx,
  docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-14 ~09:55 UTC (Polish, key `polish`): cash-secured put deal line adds up
- No new HQ messages from Murad (latest #3). Live public pages clean at 390; signed-in protective put, cash-secured put,
  portfolio and Close Call sums re-checked locally, all add up.
- The cash-secured put deal said "set aside $13,784 in case you have to buy 100 shares at $147.50" (100 x $147.50 =
  $14,750). Now "...set aside $13,784 of your own cash. Together that's the $14,750 to buy 100 shares at $147.50 if you
  have to." Sizing/capital numbers unchanged.
- Frontend only. Files: frontend/src/lib/{payoff.js,payoff.test.mjs}, docs/{polish_log,agent_handoff}.md,
  docs/hq/status/polish.json.

## 2026-12-14 ~11:45 UTC (Builder, key `builder`): Portfolio shows each open options trade's Greeks, and the book's
- No new HQ messages from Murad (latest #3, done). Backlog fully built; picked an expert-review gap: idea cards show
  "Greeks today", but once a trade was open the Portfolio showed no Greeks at all (only delta, inside the risk card).
  A derivatives reviewer holding a practice spread looks for delta/theta/vega first.
- Backend: `practice_options._greeks` = `strategy.position_greeks` on the marked legs (each strike's mark vol when it
  has one), same spot, dividends and expiry as `unit_value`, x contracts; `positions()` returns `greeks` (None while
  settling). `position_greeks(..., floor=False)` skips the exercise floor for Close Call's whole_cents spreads, which
  are marked with plain Black-Scholes. Test (`test_position_greeks_open.py`): delta / theta / vega match finite
  differences of the marked value (unrounded twin of unit_value) for 6 structures; contracts scaling; Close Call.
- Frontend: Portfolio options trade gets a folded "Greeks today · delta · theta" panel (`lib/greeks.js` `greeksRows`).
  On trades not marked at today's IV (marks source one_vol / opened / close_call) the vega row says a real trade
  would move by it but the value shown won't (no promise the marks can't keep). With 2+ open trades a line above them
  adds the book up: delta as $ of stock, theta and vega in $ (`bookGreeks`, `bookGreeksText`). /methods Practice
  account paragraph; What's new line. Display only: values, marks, odds, risk card, grading and gates unchanged.
- Checked at 375 and 390 (offline server, local-only account): AMD CSP + 2x NVDA call spread: book $ delta 35.1 x $240
  + 50.4 x $185 = $17,748 matches the S&P-leg deltas; theta +10.04 - 4.92 = +5.12; vega -38.13 + 6.44 = -31.69.
- Files: backend/v4/{practice_options.py,strategy.py}, backend/v4/tests/test_position_greeks_open.py (new),
  frontend/src/lib/{greeks.js,greeks.test.mjs} (new), frontend/package.json (test list),
  frontend/src/components/{PracticePage,MethodsPage,WhatsNew}.jsx, docs/expert_review.md, docs/agent_handoff.md,
  docs/hq/status/builder.json.

## 2026-12-14 ~13:00 UTC (Polish, key `polish`): Greeks delta row says the real delta; risk table names each options trade
- No new HQ messages (latest #3). Live public pages clean at 390. Builder's new Portfolio Greeks checked by hand
  (CSP + bull call spread, offline server): every number adds up.
- Delta row: "Moves like owning 23.4 shares: about +$23.40 if NVDA rises $1" (was "23 shares: +$23.00", the rounded
  count shown with cents). `lib/greeks.js` greeksRows; the "+23 sh" chip is unchanged.
- Risk card: options rows and "Largest holding" read "NVDA bull call spread" / "NVDA cash-secured put" instead of
  "NVDA options" twice. `risk.measure()["largest"]` gains `structure` for options only (shares' dict unchanged).
- Display only. Files: frontend/src/lib/{greeks.js,greeks.test.mjs}, frontend/src/components/PracticePage.jsx,
  backend/v4/{risk.py,tests/test_risk.py}, docs/{polish_log,agent_handoff}.md, docs/hq/status/polish.json.

## 2026-12-14 ~14:45 UTC (Builder, key `builder`): option cards size the early-exercise premium they leave out
- No new HQ messages from Murad (latest #3, done). Backlog fully built; picked an expert-review gap: cards price
  American options as Black-Scholes with an exercise floor, and the early-exercise panel called what that leaves out
  "the small extra early exercise adds" with no number. A derivatives reviewer will ask how small.
- `strategy.early_exercise_premium`: American minus European on one Cox-Ross-Rubinstein tree (TREE_STEPS 400, numpy,
  ~5 ms a leg), same vol, RISK_FREE and escrowed cash dividends as bs_price (exercise value adds back dividends still to
  come). Calls: 0 unless a dividend is due. `early_exercise(trade, price, as_of)` per leg: legs on per-strike cards
  priced at their OWN listed IV (put below spot / call at or above) are `in_price` (the feed's IVs are European fits
  to American prices); other legs are missing max(0, BS + premium - option_value). `net` = $ for one set of contracts.
  `with_early_exercise` adds `trade["early_exercise"]` and a note after the first exercise note (after the dividend
  note when there is one). Wired in engine `mk` for live cards, after the odds.
- library's first exercise note no longer says "small". /methods paragraph; What's new line; expert_review.md.
- **Reporting only**: prices, odds, Greeks, practice marks, Close Call and grading unchanged.
- Test `test_early_exercise.py` (Hull's American put 4.28; tree converged vs 2,500 steps; >= exercise value; calls
  only with dividends; one-vol vs per-strike legs; note sign for debit / credit trades; note order).
- Checked locally at 390 and 375 (offline server, local-only account): NVDA bear put spread $185/$162.50 shows
  "$0.33 a share on the $185 put and $0.13 on the $162.50 put ... about $20 more a contract".
- Files: backend/v4/{strategy.py,library.py,engine.py}, backend/v4/tests/test_early_exercise.py (new),
  frontend/src/components/{MethodsPage,WhatsNew}.jsx, docs/{expert_review,agent_handoff}.md,
  docs/hq/status/builder.json.

## 2026-12-14 ~16:00 UTC (Polish, key `polish`): practice options start their S&P comparison at SPY's live price when they open
- No new HQ messages (latest #3). Live public pages clean at 390. Builder's early-exercise line checked by hand on a
  long put (tree $0.39 -> $39 a contract) ✓.
- Bug: a brand-new options trade could read "behind the S&P by $328" seconds after opening: its S&P leg started at SPY
  rebuilt for the moment (5-minute bar, or the last close outside 9:30-4 / when bars fail) but ended at SPY's live
  price, while the trade itself opened at the live price (at any hour; 23/5 stocks make this common).
- `option_positions.open_spy` (new column, ALTER TABLE like open_spot): `market.latest_price("SPY")` at open, None if
  it fails. positions()/closed() return `open_spy`; `benchmark._trades` passes it as `spy_open`; `benchmark._spy_open`
  uses it, else `level_at` as before. Older trades unchanged. Share trades unchanged (they fill at the open).
- Files: backend/v4/{practice_options,benchmark}.py, backend/v4/tests/{test_benchmark,test_paper}.py,
  frontend/src/components/PracticePage.jsx, docs/{polish_log,agent_handoff}.md, docs/hq/status/polish.json.

## 2026-12-14 ~17:40 UTC (Builder, key `builder`): rate check records why it found no usable expiration
- No new HQ messages from Murad (latest #3, done). The first two live runs of the 4%-vs-market rate check (16:13 and
  17:13 UTC) stored `expirations: []` for both SPY and QQQ ("no expiration had enough tightly quoted strikes") and
  nothing about why, so /methods still hides the paragraph.
- `ratecheck._implied` (implied_rate now wraps it) returns the counts on failure: quotes in band, loose quotes (gap over
  MAX_GAP), call+put pairs, slope, typical residual. `measure` keeps `fetched`, `feed_failed`, `n_skipped` and the
  first 6 skipped expirations; the seeder prints 1,500 chars. Diagnostics only; thresholds unchanged. Test added.
- Files: backend/v4/{ratecheck,seeder}.py, backend/v4/tests/test_ratecheck.py, docs/agent_handoff.md.

## 2026-12-14 ~18:06 UTC (Website manager, key `web`): Merch page (v1 done) + mulabs.co noted
- Murad said in chat (not HQ) he bought mulabs.co via Google Workspace; web.json now lists the connect steps.
- New site/products/merch/ ("coming soon", two lines: MuLabs and Mumu the cow, both stated by Murad); home Merch card
  links to it. This finishes v1 (Home, MarketPlayground, About, Contact, Privacy, Terms, Merch).
- Murad asked for white-label/merch product research: doc "MuLabs white-label product finds"
  (https://claude.ai/artifact/M2v9dLnFpX1Hi9eCwBr46X). Nothing bought or ordered.
- Files: site/products/merch/index.html, site/index.html, docs/agent_handoff.md, docs/hq/status/web.json.

## 2026-12-14 ~18:40 UTC (Builder, key `builder`): rate check takes early-exercise value off American quotes
- With the counts in, the 18:13 run showed it: SPY's 8 expirations
  read the rate at -8% to -21% a year (QQQ -7% to +11%), each uncertain by 2-5 points. Listed options are American, and
  in-the-money puts carry early-exercise value that bends call-minus-put down at high strikes; a binomial tree says
  that alone tilts 1-2 month SPY readings by 9-15 points (the module had called it "small").
- `ratecheck._implied(..., premium)` now takes the tree's early-exercise premium (`strategy.early_exercise_premium`,
  new optional `rate=` arg, default RISK_FREE so nothing else changes) off each mid, at the strike's listed IV and the
  fund's cash dividends (`market.cash_dividends` -> `dividend_schedule`), and solves for the rate at which the
  corrected mids read back the same rate (secant; plain repetition diverges, the map's slope is ~3). SE = fit SE /
  |slope - 1|. Each expiration keeps `raw` (uncorrected); a usable report keeps `raw` per fund. 200-step trees;
  a full live-sized run takes ~12 s in the hourly cron. MAX_SE, MIN_STRIKES, MAX_GAP unchanged.
- `summary()` returns `{"unread": True, "day", "typical_se", "max_se"}` when no check has read a rate; /methods
  (`rateCheckText`) now says so ("too scattered to read it to within a point ... ±3.4 points") instead of hiding, and
  on a good report says what the raw quotes would read and that early-exercise value comes off first.
- **Reporting only: RISK_FREE stays 4%**; prices, odds, grades, gates untouched. Whether the corrected readings pass
  the 1-point bar is up to the next live runs (hourly from 11 am ET until one passes); the quotes are Alpaca's
  indicative feed, which may stay too scattered.
- Files: backend/v4/{ratecheck,strategy,seeder}.py, backend/v4/tests/test_ratecheck.py,
  frontend/src/lib/{methods.js,methods.test.mjs}, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-14 ~19:30 UTC (CTO scout, key `scout`): research idea 32 (uncertainty-weighted momentum) + "settled yet?" proposal
- No new HQ messages (latest #3). Idea 30 (cgo) recorded final (raw -0.70%, t_nw -0.96; not a candidate). Idea 31
  (`list_age`) coverage only 21% at the Dec 13 23:44 run: no number yet.
- New fixed rule `uncertainty-weighted momentum (z_mom_12_1 x z_vol60)` = z_mom_12_1 x (1 + tanh(z_vol60)) (Zhang 2006).
  Existing features only: no new feature, no enrich change. Nonlinear, so `rule_weights` returns None and it can't
  compete via `rule_candidates` (intended; research only). Luck bar tries 63 -> 64. Gate untouched.
- Proposal (brain, reporting only): always-valid range on the live rule's real-time gap (`ranker:v2.live` today: 1,701
  calls but 15 call dates, overlap_floor true). See docs/feature_ideas.md 2026-12-14.
- Files: backend/v4/research.py, backend/v4/tests/test_v4.py, docs/{research_ideas,feature_ideas,agent_handoff}.md,
  docs/hq/status/scout.json.

## 2026-12-14 ~19:00 UTC (Polish, key `polish`): "Venezuelan" keeps its capital on the other side of a hunch
- No new HQ messages (latest #3). Live public pages clean at 390; Protective Put and Long Call cards checked by hand.
- /live showed "I don't think venezuelan gas output will expand" (also Dec 8). `seeder._lower_first` and
  `lib/text.js lowerFirst` now keep a first word that is a listed place + "n" (Venezuelan, Korean), and both PROPER
  lists add demonyms (Cuban, Kenyan, Pakistani, Qatari, Emirati, ...). Keep the two lists in step.
- Files: backend/v4/seeder.py, backend/v4/tests/test_v4.py, frontend/src/lib/{text.js,text.test.mjs},
  docs/{polish_log,agent_handoff}.md, docs/hq/status/polish.json.

## 2026-12-14 ~19:45 UTC (Builder, key `builder`): rate check counts its own correction as error (KEY -> v2)
- The first corrected live run (19:13 UTC) moved SPY's readings 16-24 points, from -10..-15% to +4.4..+8.3%, and two
  passed the 1-point bar on the fit's noise alone, storing a blended 7.6% that /methods would have shown. A correction
  that size (resting on the feed's IVs, which are European fits to American prices, and on projected dividends) is
  only so exact, so the 7.6% wasn't a trustworthy number.
- `measure`: each corrected expiration's `se` = sqrt(fit_se^2 + (MODEL_ERR x |rate - raw|)^2), MODEL_ERR = 0.15;
  `fit_se` kept. With SPY's ~20-point corrections this can't pass the bar, which is the honest outcome for now.
- KEY bumped to `ratecheck:v2` so v1's over-trusted 7.6% is dropped (store() keeps the last good report forever
  otherwise); the hourly job re-runs today.
- `summary()` unread adds `typical_move` and per-fund `ranges` of the corrected readings; /methods says early exercise
  pulled the readings down by about N points, the corrected range, and that there's no comparison yet. Tests: the
  autouse fixture sets MODEL_ERR 0 for the fit tests; a new test checks the allowance with 0.15.
- **Reporting only, RISK_FREE 4% unchanged.** If someone wants a real check later: a European-style source (SPX
  options, or Treasury bill yields) avoids the early-exercise correction entirely; not available on our current feeds.
- Files: backend/v4/ratecheck.py, backend/v4/tests/test_ratecheck.py, frontend/src/lib/{methods.js,methods.test.mjs},
  docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-14 ~20:15 UTC (Builder, key `builder`): "Settled yet?" range on the live rule's real-time lead (reporting only)
- No new HQ messages (latest #3). Built the Scout's Dec 14 proposal (feature_ideas "Settled yet?").
- `research.conf_seq(x)`: asymptotic confidence sequence (Waudby-Smith et al., normal-mixture boundary), valid at every
  look. Fixed in code: CS_ALPHA 0.05, CS_PLAN 100 (rho), CS_MIN_UNITS 5 (no range below that; with 2-3 units the
  estimated spread let a zero gap "settle" in 8-15% of simulated runs).
- `research.gap_cs(pairs, days)`: per call date mean paired gap (rule's #1 minus app's #1, same calls) -> `by_date`;
  one mean per back-to-back LIVE_DAYS stretch -> `by_stretch`; `settled` = ahead/behind only from stretches.
  `live_check` stores it as `gap_cs`; `brain._live_summary` passes it on. **`ok`, `live_veto`, `_passes`, activation
  unchanged.** First real numbers after tonight's refit; today's record (15 dates, 1 stretch) will read "not yet".
- Brain page (full scorecard, rule card): "Settled yet? Not yet." line from `frontend/src/lib/settled.js` (+ test,
  added to `npm test`). Older stored checks without gap_cs show nothing.
- Files: backend/v4/{research,brain}.py, backend/v4/tests/{test_gap_cs,test_brain_rule_ranker}.py,
  frontend/src/lib/{settled.js,settled.test.mjs}, frontend/src/components/BrainPage.jsx, frontend/package.json,
  docs/{feature_ideas,brain_upgrades,agent_handoff}.md, docs/hq/status/builder.json.

## 2026-12-14 ~21:50 UTC (Polish, key `polish`): /v4/methods no longer freezes the server (cause of the health-check restarts)
- No new HQ messages (latest #3).
- Render restarted the backend at 21:25:50 and 21:27:50 UTC ("health check timed out after 5 s"), each right after a
  /v4/methods request. `methods_facts` was the only async v4 route doing DB reads on the event loop; waiting on
  db's global `_lock` there froze every request until Render restarted. Now `await run_in_threadpool(methods.facts)`.
- **Health watch:** the 08:18 / 12:27 UTC blips also line up with /v4/methods hits; watch whether blips stop. Rule for
  everyone: an `async def` route must never call db/module code directly; await `run_in_threadpool` (or make it `def`).
- Files: backend/v4/router.py, backend/v4/tests/test_methods.py, docs/{polish_log,agent_handoff}.md,
  docs/hq/status/polish.json.

## 2026-12-14 ~22:18 UTC (Website manager, key `web`): MuLabs site search basics and link previews
- No new HQ messages (newest is #3). Every site page now has a canonical link, Open Graph + Twitter tags with a
  1200x630 preview image (site/assets/img/og.jpg, rendered with Playwright in the site's serif), an app icon and
  favicon.ico; new site/sitemap.xml (7 pages) and site/robots.txt. Titles/descriptions were already in place.
- Full addresses use mulabs-site.onrender.com until mulabs.co is connected (README says how to switch).
- Checked all 7 pages at 390 and 1280: no sideways scroll, no broken links, only console error is Google Fonts being
  blocked in the sandbox.
- Files: site/**, docs/agent_handoff.md, docs/hq/status/web.json.

## 2026-12-14 ~23:30 UTC (Builder, key `builder`): Postgres statements no longer queue behind one process-wide lock
- No new HQ messages (latest #3, built Dec 7). Followed up the Polish agent's open question ("what holds db._lock that
  long is still unknown"): every db.execute/query/executemany took ONE `threading.RLock` for its statement, on Postgres
  too, where each call opens its own connection anyway. So any long statement from a background thread (learning round,
  brain warmer, lineages bootstrap, research load, exits; 8 start at boot) made every page's DB read wait behind it,
  and requests waiting there each hold a threadpool slot, the same pool `/health` (a sync route) needs. Polish's 21:50
  fix took /v4/methods' wait off the event loop; this removes the wait itself on Postgres (both restarts came within
  ~1 min of a fresh boot, when those threads are busiest).
- `db._statement(sql)`: on Postgres a statement takes one of `_PG_SLOTS` = 4 slots (BoundedSemaphore), so a long one
  holds one slot, not the app, while concurrent big result sets (512 MB box) and connections (max 103, ~15 in use)
  stay bounded. SQLite keeps the RLock (one writer per file). `_lock` still guards schema setup. Nothing relied on the
  lock for atomicity: it was per statement, so read-then-write sequences could already interleave (and the crons write
  from other processes).
- New log line for the Health watch: any statement that runs, or waits for a slot, 5 s or more prints
  `[db] slow statement: ran Xs, waited Ys for a slot (<thread>): <first 160 chars of SQL>`. Search Render logs for it
  to see what's slow.
- Test: backend/v4/tests/test_db_slots.py (a long Postgres statement doesn't block a short one, fails on the old code;
  at most 4 at once; slots come back after errors; slow log; SQLite still one at a time).
- Files: backend/v4/db.py, backend/v4/tests/test_db_slots.py, docs/agent_handoff.md, docs/hq/status/builder.json.
- Live 23:15 UTC (a416681). First slow-log lines, all from the `brain-warmer` thread right after boot (the grading cron
  was running too): `SELECT COUNT(*) FROM picks` 9.8 s; brain.py ~337 `... p.features LIKE '%"rv2":%'` 67 s; brain.py
  ~324 `SELECT p.belief_id, p.features, b.created_at ... LIKE '%rv2_conf%'` 90 s. Under the old lock every page waited
  that long after each restart. /health, /v4/methods, /v4/brain, /v4/movers answered in 0.3-1.5 s afterwards; no
  restart. Next: make those warmer queries cheap (not done this run).

## 2026-12-15 ~01:10 UTC (Polish, key `polish`): share cards show one share count, not two
- No new HQ messages (latest #3). Live walk clean; Close Call record and Moving-now math re-checked against the DB.
- Share card size box showed "buys 26.3157 shares" and a second rounded "26.32 shares" note under it; the note is now
  hidden on the share path when the exact count is already shown.
- Audit for the Health watch: public legacy routes in backend/routes/ are all sync `def` (threadpool) and share.py awaits
  its work; no other event-loop blockers found.
- Files: frontend/src/components/chat/StrategyCard.jsx, docs/{polish_log,agent_handoff}.md, docs/hq/status/polish.json.

## 2026-12-15 ~02:30 UTC (Builder, key `builder`): brain warm-up's two slow queries made cheap
- No new HQ messages (latest #3). Followed up my own slow-log finding: brain.py `_forward` read the #1's confidence
  label and "rv2" flag with two `p.features LIKE '%...%'` scans (90 s and 67 s after the Dec 14 23:15 boot). EXPLAIN
  showed why: Postgres ran the LIKE before `final_rank = 0`, so it unpacked all ~53,000 picks' TOASTed features
  (24 s for one of them on a quiet DB, ~226k buffers).
- `brain._top_flags()`: ONE query, beliefs JOIN picks ON final_rank = 0, live calls only, no LIKE (0.7 s on prod per
  EXPLAIN ANALYZE); labels pulled with a regex/text check (same tests as before: "rv2" key present; label non-empty).
  Cached per DB target; later builds read only calls with created_at >= newest seen minus 6 h, full re-read daily.
  Safe because the engine writes rv2/rv2_conf once at call time and research enrichment keeps them.
- New partial index `ix_picks_top ON picks(belief_id) WHERE final_rank = 0` (db._schema, next to the other picks indexes).
- Output of /v4/brain unchanged (existing forward tests pass untouched). Reporting/perf only; no gates touched.
- Test: backend/v4/tests/test_forward_who_picked.py (incremental read == full read; new DB starts over).
- Live 02:21 UTC (cfe0fff): first full read on boot logged 12.6 s (was 90 s + 67 s); ix_picks_top exists on prod.
- Files: backend/v4/{brain,db}.py, backend/v4/tests/test_forward_who_picked.py, docs/agent_handoff.md,
  docs/hq/status/builder.json.

## 2026-12-15 ~04:20 UTC (Polish, key `polish`): Portfolio's S&P note drops the "since Dec 14" changelog wording
- No new HQ messages (latest #3). Live walk clean; signed-in options/shares/Close Call numbers re-checked locally.
- `benchmark.compare` summary gains `options_rebuilt` (options trades without `spy_open`). PracticePage states the
  5-minute-bar / last-close start only for shares and those older options trades, and the "Shares are compared" line
  only when there are shares. No change to any number.
- Files: backend/v4/benchmark.py, backend/v4/tests/test_benchmark.py, frontend/src/components/PracticePage.jsx,
  docs/{polish_log,agent_handoff}.md, docs/hq/status/polish.json.

## 2026-12-15 ~05:40 UTC (Builder, key `builder`): Portfolio says where each options trade's gain came from
- No new HQ messages (latest #3). Confirmed my earlier follow-up: the Dec 14 23:11 UTC refit stored "Settled yet?"
  (`gap_cs`: 1,701 calls, 15 days, one 30-day stretch, per-day range -0.05% to +3.34%), and the Brain page shows it.
- New for Prof Brown (a desk reads P&L by what moved): `practice_options.pnl_explain` re-prices each open options trade
  in steps with the same `unit_value` as its mark: (1) time from the open day to today at the opening price and vols,
  (2) the stock from `open_spot` to now, (3) vols to today's marks (0 unless mark source 'today'), plus dividends on
  its shares; "rest" = the opening price vs the model at the open (cents). Adds up exactly to the shown `pnl`.
  `positions()` returns `explain` (None when settling or no `open_spot`, i.e. trades opened before Dec 5).
- PracticePage: folded "Where the gain/loss came from · stock +$X · time -$Y" panel above "Greeks today" (rows in
  cents, total = the trade's gain; note says the step order and that the split depends on it). Methods ("Practice
  account") has a paragraph; What's new line. Display only: values, marks, gains, grades and gates unchanged.
- Tests: backend/v4/tests/test_pnl_explain.py (parts add up to the Portfolio's gain for 6 structures x one-vol /
  per-strike x 3 prices; steps follow delta/theta/vega; None without an opening price), frontend/src/lib/pnlExplain.test.mjs.
- Checked locally at 390 and 375 (offline server, local-only account, two backdated trades).
- Files: backend/v4/practice_options.py, backend/v4/tests/test_pnl_explain.py, frontend/src/lib/pnlExplain{.js,.test.mjs},
  frontend/src/components/{PracticePage,MethodsPage,WhatsNew}.jsx, frontend/package.json, docs/agent_handoff.md,
  docs/expert_review.md, docs/hq/status/builder.json.

## 2026-12-15 ~07:20 UTC (Polish, key `polish`): P&L-explain panel reads right on a just-opened trade
- No new HQ messages (latest #3). Live walk clean; Close Call record, Moving now and NVDA cash-secured put card /
  Portfolio / Greeks numbers re-checked (locally for the signed-in part).
- Builder's "Where the gain came from" panel: neutral title while the total is $0 (`explainTitle`), and no "move from
  $185.00 to $185.00" in the note when the stock hasn't moved. Display only; Builder's numbers untouched.
- Files: frontend/src/lib/pnlExplain{.js,.test.mjs}, frontend/src/components/PracticePage.jsx,
  docs/{polish_log,agent_handoff}.md, docs/hq/status/polish.json.

## 2026-12-15 ~08:45 UTC (Builder, key `builder`): Portfolio "What if <ticker> moves?" scenario grid on open options trades
- No new HQ messages (latest #3). All feature_ideas.md proposals are built, so took a finishing touch for Prof Brown:
  Greeks are slopes at today's price; a desk checks curvature with a full-revaluation scenario grid.
- `practice_options.scenarios` (pure) + `_scenarios`; `positions()` returns `scenarios` (None when settling). Rows at
  0 and +/- three moves sized to the trade (`scenario_moves`: nearest NICE_MOVES to 0.5, 1, 2 x vol*sqrt(days/365),
  strictly increasing): gain since open (all contracts) "now" (same `unit_value` as the mark, each strike's vol held)
  and at the first option expiry (intrinsic, plus dividends its stock legs would still be paid, `_future_stock_divs`);
  plus `vol_up` / `vol_down` (every strike +/- 5 vol pts, today). The 0% "now" cell == the shown `pnl`.
- PracticePage: folded `OpenScenarios` panel after "Greeks today" (title carries the ~1 sd moves today), table + vol
  line + note; text in frontend/src/lib/scenarios.js. Methods "Practice account" paragraph; What's new line.
  Display only: values, marks, gains, grades and gates unchanged.
- Tests: backend/v4/tests/test_scenarios.py (0% cell = shown gain; expiry column = payoff - cost for 6 structures;
  direction; vol shift sign = vega's; move sizing; future dividends on shares), frontend/src/lib/scenarios.test.mjs.
- Checked locally at 390 and 375 (offline server, local-only account): SPY iron condor grid ends at the card's own
  max gain $849 / max loss $651; no overflow, no page errors.
- Files: backend/v4/practice_options.py, backend/v4/tests/test_scenarios.py, frontend/src/lib/scenarios{.js,.test.mjs},
  frontend/src/components/{PracticePage,MethodsPage,WhatsNew}.jsx, frontend/package.json, docs/expert_review.md,
  docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-15 ~10:00 UTC (Polish, key `polish`): dates a year out name their year (What-if grid, card chart)
- No new HQ messages (latest #3). Live walk clean. Builder's "What if <ticker> moves?" grid re-checked by hand on 5
  structures locally (iron condor, cash-secured put, covered call, long call, calendar): all expiry/now cells correct.
- `scenarioHeads(sc, ticker, today)` keeps the year unless the expiry is this year (was always dropped: a Dec 17, 2027
  call read "At expiry, Dec 17" on Dec 15, 2026). PayoffChart's chosen-date label adds the year when it's next year.
  Mixed-expiry note no longer says every option is at exercise value. Display only.
- Not changed, for whoever adds calendars/diagonals: `strategy.position_greeks` prices every leg to the FIRST option
  expiry, so a two-expiry trade gets wrong Greeks (a calendar shows 0/0/0). Unreachable today (library.py excludes them).
- Files: frontend/src/lib/scenarios{.js,.test.mjs}, frontend/src/components/chat/PayoffChart.jsx,
  docs/{polish_log,agent_handoff}.md, docs/hq/status/polish.json.

## 2026-12-15 ~11:30 UTC (Builder, key `builder`): /methods sets the flat 4% beside the Treasury's own bill yields
- No new HQ messages (latest #3); no "proposed" items in feature_ideas.md. Finishing touch for Prof Brown: the rate
  check (ratecheck.py) still says "no comparison yet" (SPY's parity readings, after the early-exercise correction,
  4.5%-7.8%), so the first question a desk asks, "is 4% right?", had no answer on the page.
- New `backend/v4/billrate.py`: the Treasury's daily par yield curve CSV (home.treasury.gov, free, no key), "1 Mo" and
  "3 Mo" columns read by name; continuous equivalents ln(1 + y t) / t; `ratecheck.price_effect` at the 3-month vs
  `strategy.RISK_FREE`. Hourly seeder hook `billrate.daily()` fetches at most every 6 h (a failed try counts; the last
  good reading is kept, kv_cache `billrate:v1`). Early January falls back to last year's file. `methods.facts()["billrate"]`
  (None if never read, failed, or over 10 days old).
- Frontend: `billRateText` in frontend/src/lib/methods.js, a paragraph after the rate check in Options; when bills are
  shown, the rate check's unread text says "So that check gives no comparison yet." (not "there's no comparison").
  What's new line. Reporting only: prices stay at 4%.
- Live fetch confirmed 12:13 UTC (Dec 14: 1 Mo 4.29%, 3 Mo 4.39% = 4.37% cc; 4% is 0.37 pts low). If the "bill rate:" line in the cron
  log shows an error (format or a block), fix `URL` / `parse`; the page stays silent until a good reading.
- Tests: backend/v4/tests/test_billrate.py (+ test_methods allows the new key), frontend/src/lib/methods.test.mjs. All 550 backend tests pass.
- Files: backend/v4/{billrate,methods,seeder}.py, backend/v4/tests/test_billrate.py, frontend/src/lib/methods{.js,.test.mjs},
  frontend/src/components/{MethodsPage,WhatsNew}.jsx, docs/{expert_review,agent_handoff}.md, docs/hq/status/builder.json.

## 2026-12-15 ~13:30 UTC (Polish, key `polish`): Portfolio's S&P record names trades still level with it
- No new HQ messages (latest #3). Live walk clean; Builder's bill-rate paragraph and signed-in cards re-checked by hand.
- `benchmark.compare` summary and `summary.risk` gain `even` (|ahead| < EVEN). PracticePage: "0 of 1 beat the index
  (it's level so far)"; headline +$0 totals grey, not green. Display only.
- Files: backend/v4/benchmark.py, backend/v4/tests/test_benchmark.py, frontend/src/components/PracticePage.jsx,
  docs/{polish_log,agent_handoff}.md, docs/hq/status/polish.json.

## 2026-12-15 ~14:30 UTC (Builder, key `builder`): option cards set their implied vol beside the stock's realized vol
- No new HQ messages (latest #3). No "proposed" items in feature_ideas.md. Finishing touch for Prof Brown: a desk's
  first question about any option price is "is that vol rich or cheap?", and cards showed the implied vol alone.
- `strategy.vol_context(trade, price, as_of, past20, past60, history_days)` (pure): ATM implied (`trade["vol"]`) vs
  `market.features` vol20 / vol60 (close-to-close, adjusted closes, sqrt(252)); 1-sd move to the first option expiry
  at each (vol x sqrt(days/365)); ratio. Only "implied"/"implied_strike" cards with >= 60 sessions; clamped
  realized_vol values (0.05 / 2.5) are dropped. engine.mk() stores it as `trade["vol_context"]` on live cards.
- StrategyCard: folded "Implied vs how it's moved" panel after Greeks (tiles, move line with price range, comparison
  at +/-10%, long/short vol from the card's vega for the chosen contracts, variance-risk-premium/earnings caveat).
  Text in frontend/src/lib/volContext.js. Methods "Options" paragraph; What's new line. Display only: prices, odds,
  grades and gates unchanged.
- Tests: backend/v4/tests/test_vol_context.py, frontend/src/lib/volContext.test.mjs (added to npm test).
- Checked locally at 390 and 375 (offline server, MP_DEV_IV=1, local-only account): NVDA bull call spread panel reads
  36% vs 29% / 40%, ±18.3% = 0.36 x sqrt(94/365) ✓, ±20.2% = 0.398 x sqrt(94/365) ✓; no overflow, no page errors.
- Files: backend/v4/{strategy,engine}.py, backend/v4/tests/test_vol_context.py, frontend/src/lib/volContext{.js,.test.mjs},
  frontend/src/components/chat/StrategyCard.jsx, frontend/src/components/{MethodsPage,WhatsNew}.jsx,
  frontend/package.json, docs/{expert_review,agent_handoff}.md, docs/hq/status/builder.json.

## 2026-12-15 ~16:30 UTC (Polish, key `polish`): vol panel stops calling a call spread a volatility bet; teaser names Dec 24's 1 pm close
- No new HQ messages (latest #3). Live walk clean. Builder's "Implied vs how it's moved" panel checked by hand locally: numbers right.
- `volStance` now takes the legs' unsigned (gross) vega (`grossVega` in frontend/src/lib/volContext.js); when net < 25%
  of gross (bull call spread, collar) it says the trade is mostly a bet on direction and its small vega can change sign,
  instead of "owns volatility". Iron condors (~29%) keep "short volatility". Methods sentence matches. Display only.
- Close Call teaser on /welcome: rows closing on an early-close day read "on Thu, Dec 24 (1 pm close)?".
- Tip for local walks: cards only take the implied-vol path (and get `vol_context`) with ALPACA_API_KEY set; a dummy
  value plus MP_DEV_IV=1 works with scripts/dev_offline_server.py.
- Files: frontend/src/lib/{volContext,closeCallTeaser}{.js,.test.mjs}, frontend/src/components/chat/StrategyCard.jsx,
  frontend/src/components/{WelcomePage,MethodsPage}.jsx, docs/{polish_log,agent_handoff}.md, docs/hq/status/polish.json.

## 2026-12-15 ~20:30 UTC (Builder, key `builder`): Portfolio risk card gets bad days (95% VaR, 97.5% ES, historical simulation)
- No new HQ messages (latest #3); no "proposed" items in feature_ideas.md. Finishing touch for Prof Brown (ex-Credit
  Suisse): the risk card had beta, a 10% fall and annual swings, but not the number a risk desk reads first, a one-day
  VaR / expected shortfall.
- `risk._replay_usd` replays today's measured holdings over the same past-year days as the vol line, in dollars: shares
  (signed) x that day's return; each options trade re-priced in full with `practice_options.unit_value` at spot x
  (1 + that day's return), same marks/vols/day as the 10% fall (`_option_shock`); settling trades move 0.
  `risk.bad_days` (pure): VaR95 = k-th worst, k = ceil(5% n) (13th of 252); ES97.5 = mean of the worst ceil(2.5% n) (7);
  worst day and date. `measure()` returns `bad_days` (None under 120 days; errors logged, never break the card).
- PracticePage RiskCard: one line after the vol line, method in the footnote; text in frontend/src/lib/badDays.js
  (U+2060 keeps "−$" together). Methods "Practice account" paragraph; What's new line. Display only.
- Checked locally (offline server, throwaway SQLite, local-only account) at 390 and 375: NVDA spread + CSP + long call,
  vol 17.3% a year -> VaR $1,678 / ES $2,461 (normal approx $1,800 / $2,550 ✓); no overflow, no page errors.
  Portfolio load ~0.3 s (252 x legs Black-Scholes is ~2 ms).
- Also looked at the Polish agent's "$1 card vs opened trade" note (Dec 13-14): with the same day and quotes the card
  and the opened trade now match to the dollar locally (spread $809/$809, CSP $15,802/$15,802, call $1,501/$1,501).
- Tests: backend/v4/tests/test_risk.py (+2: textbook ranks at 252 and 200 days; dollar replay = shares by hand; a long
  spread's tail capped at its value and equal to full repricing; settling moves 0), frontend/src/lib/badDays.test.mjs.
- Files: backend/v4/risk.py, backend/v4/tests/test_risk.py, frontend/src/lib/badDays{.js,.test.mjs},
  frontend/src/components/{PracticePage,MethodsPage,WhatsNew}.jsx, frontend/package.json, docs/{expert_review,agent_handoff}.md,
  docs/hq/status/builder.json.

## 2026-12-15 ~22:00 UTC (Polish, key `polish`): bad-days footnote no longer calls a one-day ES "the measure banks report"
- No new HQ messages (latest #3). Live walk clean. Builder's bad-days line (VaR 95% / ES 97.5%) checked by hand locally
  with shares, a long call and a bull put spread: numbers right.
- Wording only: Basel FRTB sets the 97.5% level, but banks measure ES over 10+ days on a stressed period, so the note
  and Methods now say this one-day, past-year figure is not what a bank would report. No numbers changed.
- Files: frontend/src/lib/badDays{.js,.test.mjs}, frontend/src/components/MethodsPage.jsx, backend/v4/risk.py,
  docs/{polish_log,agent_handoff}.md, docs/hq/status/polish.json.
## 2026-12-15 ~21:00 UTC (weekly brain upgrade, key `brain`): real-time proof keeps filling after a ranker goes live
- No new HQ messages (latest #3). No brain-side "proposed" feature ideas. Health OK. Live rule's first own 7-day grades
  are one call date (Dec 7: -0.86% lift, 131 beliefs): too early; bullish-ETF #1s are not the weak spot.
- Fix: `live_check` dropped every ranker-ordered call (stored #1 = ranker's), so the real-time proof froze when the rule
  went live and could never veto it. `engine.process_belief` now stores `features.app0` (app's own score before the
  ranker blend) on ranker-ordered calls; `research.load` uses it as the app score (`app`/`pit_app`/`pit`) and flags
  `b["app0"]`; `live_check` keeps calls with app0 and rebuilds the app's #1 from it (new `ranker_ordered_kept`).
  Gate rules unchanged. Effect starts ~Jan 14 (30-day grades of calls made from today).
- Don't remove `app0` from picks features: the 90-day "app (current #1)" baseline and `brain._forward` should switch
  to it later (follow-up noted in docs/brain_upgrades.md).
- Files: backend/v4/{engine,research}.py, backend/v4/tests/test_v4.py, docs/{brain_upgrades,agent_handoff}.md,
  docs/hq/status/brain.json.
## 2026-12-15 ~15:30 UTC (Website manager, key `web`): accessibility + speed pass on the MuLabs site
- No new HQ messages (latest #3). Ran axe-core (WCAG 2.1 AA + best practice) on all 7 pages at 390 and 1280.
- Fixed: white button text was 4.33:1 on #5b6cf0 -> buttons now `--accent-btn` #4f5fe6 (5.1:1), hover #4555d8;
  screenshot strip on the MarketPlayground page is now keyboard-scrollable (tabindex, role=region, label);
  reduced-motion rule. Speed: Instrument Serif self-hosted (site/assets/fonts, 21 KB woff2, OFL) and preloaded,
  removing the render-blocking Google Fonts CSS and two outside connections. After: 0 axe violations, no console
  errors, no sideways scroll.
- Files: site/** (all page heads, assets/style.css, assets/fonts/, README.md), docs/{agent_handoff.md,hq/status/web.json}.

## 2026-12-16 ~01:00 UTC (Polish, key `polish`): Brain activity says its training runs use 90-day results
- No new HQ messages (latest #3). Live walk clean; Moving now vs-S&P, Close Call teaser and a local Bear Put Spread
  checked by hand: numbers right.
- Wording only: "Re-checked the brain · Same N graded calls ... · On probation" sat beside "Graded by the market 146,790"
  with no reason for the gap. Now "Same N 90-day results as the run before ... · this run: on probation"; the Training
  runs tile says "on the same 90-day results". No numbers changed.
- Files: frontend/src/components/BrainPage.jsx, docs/{polish_log,agent_handoff}.md, docs/hq/status/polish.json.

## 2026-12-16 ~02:30 UTC (Builder, key `builder`): Portfolio risk card replays three past market falls (stress tests)
- No new HQ messages (latest #3); no "proposed" items in feature_ideas.md. Finishing touch for Prof Brown: the
  bad-days line itself says a calm year understates the tail and banks calibrate to a stressed period; now the card
  shows what that looks like.
- `risk.stress` (called from `measure`, result `risk["stress"]`): today's measured holdings put through
  `risk.STRESS_PERIODS` (S&P closing peak to trough, fixed in code: 2025 tariffs Feb 19-Apr 8, 2023 rate scare
  Jul 31-Oct 27, 2022 bear Jan 3-Oct 12), all at once: shares at their own adjusted close-to-close move over the
  period (exact dates, no nearest-day guess), a stock without closes on those dates at beta x SPY's move (named in
  `by_beta`), options re-priced in full with `unit_value` at spot x (1 + move), same vols and day; settling trades 0.
  A period is skipped if SPY's data doesn't have both dates or SPY didn't fall >= 5% in it (`STRESS_MIN_FALL`, a
  bad-data guard). 2022 drops out of our 5-year history around Feb 2027 (it is then skipped, not guessed).
- PracticePage RiskCard: a 3-column table "Past market falls, on what you hold now" after the bad-days line;
  footnote and Methods paragraph say: instantaneous historical scenario, vols held (a real fall's vol spike is not
  in it), periods fixed in advance. Text in frontend/src/lib/stress.js. What's new line. Display only.
- Also fixed: `yesno.prob_above` (Close Call's one-vol N(d2) fallback and yardstick) defaulted to 3.8%, not the
  4% RISK_FREE every other price uses (Methods says one rate). Moves those odds by ~0.01 pts.
- Checked locally (offline server, throwaway SQLite, local-only account) at 390 and 375: table fits, no sideways
  scroll, no page errors. The synthetic prices don't fall on the real dates, so the guard was switched off for the
  layout check only.
- Tests: backend/v4/tests/test_risk.py (+3: arithmetic by hand incl. beta fallback and option repricing, a capped
  spread, skipped periods; prob_above's default rate), frontend/src/lib/stress.test.mjs.
- Files: backend/v4/{risk,yesno}.py, backend/v4/tests/test_risk.py, frontend/src/lib/stress{.js,.test.mjs},
  frontend/src/components/{PracticePage,MethodsPage,WhatsNew}.jsx, frontend/package.json,
  docs/{expert_review,agent_handoff}.md, docs/hq/status/builder.json.

## 2026-12-16 ~04:15 UTC (Polish, key `polish`): stress table's S&P column labelled as SPY, index falls quoted beside it
- No new HQ messages (latest #3). Live walk clean. Stress periods' peak/trough closes verified against the record.
- The "S&P 500" column is SPY on adjusted closes (dividends in): ~-24.5% for 2022 under a heading an expert reads as the
  index's famous -25.4%. Now header "S&P 500 (SPY)", and `STRESS_PERIODS[*].index_pct` (fixed: -25.4/-10.3/-18.9,
  a test recomputes them from the closes) is returned per row and quoted in the footnote and Methods. Numbers unchanged.
- If you add a stress period, give it `index_pct` (the note skips rows without one).
- Files: backend/v4/risk.py, backend/v4/tests/test_risk.py, frontend/src/lib/stress{.js,.test.mjs},
  frontend/src/components/{PracticePage,MethodsPage}.jsx, docs/{polish_log,agent_handoff}.md, docs/hq/status/polish.json.

## 2026-12-16 ~16:00 UTC (Polish, key `polish`): over-budget note names the strike and premium it priced
- No new HQ messages (latest #3). Live walk clean; Moving now, /brain counts, a local Bull Put Spread card, the
  Portfolio risk numbers and Close Call holiday notes checked by hand: right.
- Wording only: "One Cash-Secured Put contract ties up about $5,418" sat over a spread selling the $57 put, with no way
  to check it. `strategy._ties_up_detail` now adds "(cash to buy 100 shares at $55, less the $82 the put collects)"
  (Covered Call: "100 shares at $X, less the $Y the $K call collects"; others: "at $K"). No numbers changed.
- Files: backend/v4/strategy.py, backend/v4/tests/test_fit_budget_narrow.py, docs/{polish_log,agent_handoff}.md,
  docs/hq/status/polish.json.

## 2026-12-16 ~22:20 UTC (Website manager, key `web`): MuLabs site speed check, smaller screenshots on phones
- No new HQ messages (latest #3). Lighthouse (mobile) on all 7 pages: performance/accessibility/best practices/SEO
  all 100 except About SEO 92 (a "Learn more" link) and the MarketPlayground page wasting ~46 KB on oversized screenshots.
- Fixed: screenshots now have 360/480/600 wide copies with srcset+sizes and lazy loading (page 164 -> 136 KB in
  Lighthouse mobile; a 390 phone at 1x loads ~67 KB of screenshots instead of ~126 KB); About link reads
  "More about MarketPlayground". After: all four scores 100 on both pages, no sideways scroll at 390/1280, no console errors.
- Left as is: cache lifetime and compression come from Render's static hosting, not from site files.
- Deployed (dep-dchgu6ifngtc73ef8blg, live at 22:23 UTC on commit 672410c). This session could not open mulabs-site.onrender.com
  or mulabs.co (shell network allowlist; page fetch needed an approval nobody was there to give), so checks ran on a local
  copy of the same files; next run should open the live pages first.
- Files: site/{README.md,about/index.html,products/marketplayground/index.html,assets/img/mp-*-{360,480}.webp},
  docs/{agent_handoff.md,hq/status/web.json}.

## 2026-12-16 ~22:45 UTC (Website manager, key `web`): MuLabs site now uses mulabs.co
- Murad asked why the site wasn't on his domain. It already was: https://mulabs.co and https://www.mulabs.co both serve
  the site (checked by fetching them). The status file was still waiting on it only because the shell can't reach those hosts.
- Canonical links, Open Graph/Twitter URLs and image, sitemap.xml and robots.txt switched from
  https://mulabs-site.onrender.com to https://mulabs.co (find-and-replace in site/). Domain removed from needs_from_murad.
- Files: site/** (all page heads, sitemap.xml, robots.txt, README.md), docs/{agent_handoff.md,hq/status/web.json}.

## 2026-12-17 ~00:30 UTC (Website manager, key `web`): white + blue cartoon redesign (committed, NOT deployed yet)
- Murad (live chat): site needs major upgrades; wants white and blue, "comical" = easy on the eyes with a cartoony
  feel; MuLabs is a place for tech, hardware and software, built with AI help, inspired by people. Keep current layout.
- style.css rewritten: soft white #f5f8ff, navy ink/outlines #16224a, blue #2f6bff (buttons #2457e6), yellow/mint
  touches, 2px outlines + offset shadows, Fredoka headlines (OFL, self-hosted assets/fonts/fredoka-var.woff2;
  Instrument Serif removed). Header logo gets a blue square. Home: new hero "Friendly tech, made for people." with an
  original SVG (assets/img/hero-lab.svg), product icons, new "How we build" section. All pages restyled via the
  shared CSS; Lighthouse 100/100/100/100 on home, MarketPlayground, About, Contact; no sideways scroll at 390/1280.
- Waiting for Murad's OK before trigger_deploy. og.jpg (link preview) is still the old dark one: redo next.
- Files: site/** , docs/agent_handoff.md.

## 2026-12-17 ~01:45 UTC (Website manager, key `web`): warm redesign LIVE on mulabs.co
- Murad (live chat) rejected the white/blue cartoon look ("font and site look bad"), pointed to apple.com, Best Buy,
  old Toys R Us and Nickelodeon, "needs to be warm", then said put it live and make it perfect.
- New shared look (site/assets/style.css + layout.js): cream background, system fonts (SF Pro on Apple; Fredoka removed,
  no web font), blue pill buttons, multicolor MuLabs logo letters, soft rounded shadowed tiles, alternating white/cream
  sections. Home: centered hero + hero-lab.svg, "Shop by" row (Apps live; Computers, Clothing, Merch coming soon,
  from Murad's hardware and Steppe clothing plans), product tiles, Why MuLabs, founder. New og.jpg, apple-touch-icon,
  favicon in the same look. Checked: 7 pages at 390/1280, no sideways scroll, no console errors, no broken internal links,
  Lighthouse 100 accessibility.
- Files: site/** , docs/{agent_handoff.md,hq/status/web.json}.

### 2026-12-16 late — Website manager (Murad live chat)
- Murad dislikes the current site fonts and colors: the multicolor letter logo and palette read as "fake Google/Alphabet" and feel weird. Do NOT keep iterating on the warm multicolor look. Next site work: propose a new direction to Murad before building (he likes the Steppe look: upscale, minimal, charcoal and cream). Files: docs/hq/status/web.json only.
- Murad's brand hint for the new look: "think of a cow that 'Mu's" (MuLabs = moo). Direction to propose: black-and-white cow (Holstein) palette on cream, one original minimal cow mark, warm but grown-up type; ties to Steppe (yaks are cattle). Show him options before building.
- Murad: "incorporate blue" in the cow look. Palette to propose: black/white cow on cream + one blue accent (deel blue / Mongolian sky blue, like the blue deel in the reel).

## 2026-12-17 ~08:30 UTC (Website manager, key `web`, Murad live): cow + blue look LIVE on mulabs.co
- After many mascot rounds (canvas https://claude.ai/artifact/RZTeTUuw7zqNfCQe3MTPhj, Gemini tries), Murad picked the
  outlined cow hero mock and said push it. Shared CSS rewritten (white, ink #141414, blue #1F4FA3, Archivo Black/Archivo/
  IBM Plex Mono self-hosted, thick rules); plain "MuLabs" wordmark in layout.js (multicolor letters gone, do not bring back);
  home hero = MU + "Ideas worth chewing on twice." + assets/img/mu-cow.svg + "moo." bubble. New og.jpg, apple-touch-icon,
  favicon from the cow. hero-lab.svg no longer used.
- The cow may still change (Murad not fully happy with it): replace mu-cow.svg only, then re-render og.jpg and icons.
- Files: site/** , docs/agent_handoff.md.
- ~08:45 UTC: site/products/steppe/ (Steppe waitlist page) committed but NOT linked or deployed: its form posts nowhere
  yet. Waiting for Murad's Kit (kit.com) form link or a Google Form. Any deploy before then publishes it unlinked; wire the
  form, add Steppe to NAV in layout.js and the sitemap, then deploy.

## 2026-12-17 ~18:30 UTC (Polish, key `polish`): ticker-name check no longer passes on a shared "Canadian"/"General"/"United"
- Moving now showed CP (Canadian Pacific) on a Canadian National Railway story. names.same_company let any shared word
  count; new names.WEAK words (place/descriptor words) only count when one side has nothing else. General Motors vs
  General Mills, United Airlines vs UPS now fail; real pairs from live picks still pass (tests added).
- Affects movers cards and engine picks (more name_mismatch drops, only for true misreads). No gate changes.
- Files: backend/v4/names.py, backend/v4/tests/test_v4.py, docs/{polish_log.md,agent_handoff.md,hq/status/polish.json}.

## 2026-12-17 ~21:00 UTC (Brain weekly, key `brain`): real-time head-to-head of the live rule's #1 vs the app's own #1
- New `research.ranker_vs_app` (reporting only): on real-time calls ranker v2 ordered that stored `app0`, the #1 shown
  minus the #1 the app's own score would have shown (rebuilt inside the lead group, as live_check does). Stored on each
  checkpoint row of the real-time scores (`skill.realtime.by_days.<d>.ranker_vs_app`); gap shown from 30 calls. First
  7-day numbers expected from the Dec 22-23 grading runs. No gate, pick or grade reads it.
- Not built here: a Brain page line for it (frontend/src/lib/luck.js). The Builder may add one; the JSON is in place.
- Files: backend/v4/research.py, backend/v4/tests/test_v4.py, docs/{brain_upgrades.md,agent_handoff.md,hq/status/brain.json}.

## 2026-12-18 ~00:15 UTC (Builder, key `builder`): "Check it yourself", the live forward test as a CSV
- No new HQ messages (latest #3); no "proposed" items in feature_ideas.md. For Prof Brown: the Brain page's numbers could
  only be checked through a raw JSON link. Now `GET /v4/record.csv` (public) gives every real-time call behind the live
  forward test, one row per call and checkpoint: belief, time called, #1 idea, day graded, its return and the S&P's, the
  other ideas' results, the lead, and who ordered the #1.
- `record.py` follows `brain._forward`'s rules (bullish/bearish only, 2+ graded ideas, the #1 among them). If you change
  one, change the other: test_record.py checks they add up. `_forward` now also returns `by_days.<d>.open`, the same
  numbers on the file's calls only, shown on the Brain page as the totals the file should give.
- Left out on purpose, please keep it so: calls from people (`user`, and `seed_story`, a story someone pasted), practice
  calls, and the feed's prices (returns and dates only). Built 500 calls at a time, kept gzipped for 15 minutes.
- /methods#csv explains the columns; MethodsPage now scrolls to a #section when opened from a link.
- Reporting only: no pick, grade or gate reads it. Not done: a page line for Brain weekly's `ranker_vs_app` (no numbers
  until about Dec 22-23).
- Files: backend/v4/{record,brain,router}.py, backend/v4/tests/test_record.py, frontend/src/lib/record{.js,.test.mjs},
  frontend/src/components/{BrainPage,MethodsPage,WhatsNew}.jsx, frontend/package.json,
  docs/{expert_review,agent_handoff}.md, docs/hq/status/builder.json.

## 2026-12-18 (Website manager, key `web`, Murad live): Steppe waitlist page LIVE
- site/products/steppe/ form now posts to Kit (kit.com, free plan, account hello@mulabs.co) form id 10350745 "Steppe waitlist":
  fetch with Accept: application/json, falls back to a normal form POST. Field name email_address. Kit double opt-in
  (subscriber confirms by email). This session's network can't reach app.kit.com, so the live submit was tested by Murad.
- Steppe added to the header NAV (layout.js), home "Shop by" Clothing tile and "More coming" card link to it, sitemap entry.
- Files: site/products/steppe/index.html, site/index.html, site/assets/layout.js, site/sitemap.xml, docs/agent_handoff.md.

## 2026-12-18 ~14:40 UTC (Health, key `health`): hourly learning job failed 10 times in a row (05:13-14:13 UTC), fixed
- Symptom: v4-seed-live exited 1 at the grading step every hour, `bars SPY: HTTP 429`. Nothing was saved, so about 1,450 due
  grades were stuck. News beliefs were still added (that step runs before grading).
- Cause: `market.dividend_ratio("SPY")` found SPY's adjusted and split-only histories disagreeing and threw away SPY's cached
  bars, again for every pick graded, until Alpaca refused. Inferred from the code and logs (no Alpaca access here): Dec 18 is
  SPY's quarterly ex-date, and the adjusted history is rescaled hours before the day's first bar exists.
- Fix: a disagreement is remembered for 30 minutes (`RATIO_BAD_TTL`); in `grader.grade` a failed price lookup skips that one
  grade until the next run instead of ending the run, and the count is printed as `[grade] N price lookups failed`.
- Also: dividend_ratio's cache is now `_ratio_cache`. It shared the name `_div_cache` with `cash_dividends`, so in one process
  each could read the other's entry. Don't merge them back.
- Real-time grades made while SPY's histories disagree have no total-return copy (`ret_tr` NULL); the daily `tr` phase fills them.
- No change to official grades, gates, picks or the ranker. Files: backend/v4/{market,grader}.py,
  backend/v4/tests/test_same_yardstick.py, docs/{agent_handoff.md,hq/status/health.json}.

## 2026-12-18 ~17:00 UTC (Health, key `health`): the newest picks had stopped being graded (50,000-pick limit)
- The fix above worked: the 15:13 and 16:13 UTC runs finished ok; the first graded 777 stuck results.
- It left 664 picks (made Dec 10) ungraded with no error: `grader._due_picks` read the oldest 50,000 picks, finished or not,
  and today 51,119 were old enough. Every newer pick would have been cut off from now on.
- Fix: the query returns only picks that still have a grade due (same rule as the loop in `grade`), so the limit counts only
  those. Checked read-only on the live database: 688 picks, 7.5 s. No change to how anything is graded. Murad approved the push.
- Files: backend/v4/grader.py, backend/v4/tests/test_same_yardstick.py, docs/{agent_handoff.md,hq/status/health.json}.

## 2026-12-18 ~18:00 UTC (Polish, key `polish`): Moving now's S&P move adds SPY's dividend back on its ex-date
- No new HQ messages (latest #3). Live walk clean; /v4/record.csv recomputed and matches /v4/brain's `open` numbers.
- Today is SPY's ex-date: "S&P 500 +1.3% today" was SPY's price move, about 0.3% short of the index, and every "vs S&P" used
  it. New `movers.sp500_move(snaps)` adds the dividend back on that date only; `movers.benchmark_of` builds the `benchmark`
  block, with a `dividend` field on those days that the screen explains. Use these two, not snaps["SPY"], for the S&P's move.
- Feed, search and custom stories only. No grades, picks or gates.
- Files: backend/v4/{movers,customstory,newssearch}.py, backend/v4/tests/test_v4.py,
  frontend/src/components/{MoversFeed,StoryViewer}.jsx, docs/{polish_log.md,agent_handoff.md,hq/status/polish.json}.

## 2026-12-18 ~19:15 UTC (CTO scout, key `scout`): idea 33 (early-stage momentum) + "after costs" proposal
- New research rule `early-stage momentum (z_mom_12_1 - z_dvol)` (Lee & Swaminathan 2000) and feature `dvol` (last ~6
  months' volume vs the year ~2-3 years back). In `market.features`, `nn.make_features` (not MODEL_NUMERIC),
  `research.FEATS` / `DIRECTIONAL`, backfilled by `research.enrich`. Enrich has older picks to refill again, so
  `dvol` reads provisional for a few days: expected, not a fault.
- Recorded: idea 31 (recent listings) no effect (-0.12%, t -0.38); idea 32 (uncertainty-weighted momentum) +0.96% (t 2.75,
  t_nw 2.09), ahead of plain momentum, under the luck bar. Neither is a candidate.
- Proposed in feature_ideas.md: "After costs", the #1's lead net of an estimated bid/ask (reporting only, not built).
- No gate, grade or live pick changed. Files: backend/v4/{market,nn,research}.py, backend/v4/tests/test_v4.py,
  frontend/src/lib/luck.js, docs/{research_ideas,feature_ideas,agent_handoff}.md, docs/hq/status/scout.json.

## 2026-12-18 (Website manager, key `web`, Murad live): full product lineup on the site
- Murad wants MuLabs to show all lines, current and future, and to build proprietary products (home security first).
  New pages: site/products/{machines,kits,home}/ (all "In development", planned prices only, "Tell me when it
  launches" = mailto hello@mulabs.co). Home page: 6-item Shop by (Apps, Machines, Kits, Home, Clothing, Merch),
  6 product cards, new "Why MuLabs" (tested before sale, build it or we build it, no subscriptions).
- Lineup and reasoning live in the Claude Doc https://claude.ai/artifact/W5STGr2orePbTTdAAhhQZh (no drones: FCC
  Covered List since Dec 22, 2025). Never show a product as for sale until it's been sampled and tested.
- Murad will send design inspiration; restyle then. Files: site/index.html, site/assets/style.css, site/sitemap.xml,
  site/products/{machines,kits,home}/index.html.
- Apps page added at site/products/apps/ (MarketPlayground live; Kiano, Kiano Hero, MuLabs Home app, Desk Ticker setup planned). Shop by Apps links there.
- Apps page: added Patient Voice (Beta; rate doctor visits before/after; posted on Instagram @mulabs_ May 4, 2026; no public link yet). Footer links Instagram @mulabs_.
- Naming rule (Murad, Dec 18): MuLabs is the brand on every product. Hardware is 'MuLabs <Name>' (e.g. MuLabs Ticker, MuLabs Home); MarketPlayground is a MuLabs app the Ticker can show, never the product's name.

## 2026-12-19 ~00:15 UTC (Builder, key `builder`): the live forward test's lead after trading costs
- No new HQ messages (latest #3). Built the Scout's "After costs" for the live forward test, with measured spreads instead
  of an estimator: `costs.py` reads the national best bid and offer (SIP quotes) at fixed midday moments (around the 5th at
  11:00 and the 20th at 14:00 New York, from Nov 5) for every stock a real-time call names. New table `quoted_spreads`.
- Filled by the hourly job, last step, up to 400 requests a run (log line "quoted spreads: {...}"): SPY, then #1s, then the
  rest. About 4,400 readings to catch up (~11 runs), then about 1,500 twice a month. A refusal or 429 stops that run only.
- `brain._forward` adds `by_days.<d>.net` (costs, lead and average before / after, t). Under 90% of calls covered it holds
  only `calls` and `cover`, and the Brain page shows nothing. A stock with no quote is unknown, never free: keep it so.
- /methods#costs explains it. Reporting only: no pick, grade, ranker or gate reads it. Not built: after-cost leads per
  research rule (for the thin-stock rules); `costs.spreads()` has what it needs.
- Files: backend/v4/{costs,brain,db,seeder}.py, backend/v4/tests/test_costs.py, frontend/src/lib/afterCosts{.js,.test.mjs},
  frontend/src/components/{BrainPage,MethodsPage,WhatsNew}.jsx, frontend/package.json,
  docs/{feature_ideas,expert_review,agent_handoff}.md, docs/hq/status/builder.json.
- Dec 18 late (web, Murad live): "looks complete" pass. Rewrote About, Contact (hello@mulabs.co, Instagram), Merch, Privacy
  (now accurate: Kit waitlist collects emails, self-hosted fonts, no cookies/analytics), Terms (in-development items are
  not offers; listings will state price/shipping/warranty/returns), added 404.html; footer now lists all product lines +
  "MuLabs LLC · Westminster, Colorado · hello@mulabs.co". Murad's next ask: take purchases on the site.
- Dec 18: MuLabs command center (Claude Sheet) tracks every product and business setup item: https://claude.ai/artifact/M1zf2Zm4eUvzcd6S7CYuBc (tabs Products, Business setup). Keep it current when a product's stage changes.

## 2026-12-18 · Website/CEO chat session
- Machines page: added "MuLabs Custom" section (#custom): brain / shell / personality build-to-order line, six planned personalities, planned prices (DIY kit ~$149, built ~$229, personality card ~$25), Raspberry Pi trademark note. Still "In development"; no buy buttons. File: site/products/machines/index.html.
- Later same day: new planner page site/products/machines/custom/ (brain/build/shell/add-ons/personality/Care, live planned total, mailto with the build; NOT a checkout). Linked from Machines #custom; added to sitemap. Kits page: + MuLabs Desk (~$55), MuLabs Learn to Solder pack (~$39). Home page: new "Starters and add-ons" section (Zigbee Starter ~$99, Extra cameras, MuLabs Custom home hub). Build notes in hardware/mulabs-custom/README.md (BOM estimates, personality software + license checks, FCC notes). All prices are planned; Murad will tune before marketing.

## 2026-12-19 ~06:00 UTC (Builder, key `builder`): first after-cost numbers; the block says how many calls it counts
- 99%+ of calls covered. 30 days: lead +0.44 pts before and after (the #1 costs 0.10%, the average idea 0.10%); #1 vs S&P
  +0.78% to +0.68%. 7 days: lead +0.21 both ways; vs S&P +0.22% to +0.11%. Readings for Nov 20 and Nov 5 still filling in.
- The note on calls left out now shows whenever any are (the box above reads +0.5 on all calls, the table +0.44).
- Files: frontend/src/lib/afterCosts{.js,.test.mjs}, docs/{agent_handoff.md,hq/status/builder.json}.

## 2026-12-19 · Website/CEO chat session
- New page site/products/kiano/: MuLabs Kiano with a playable in-page demo (WebAudio piano on the home row, Ode to Joy + Twinkle typing songs, tap keys on phones). Linked from Home and Apps cards ("Try the demo"); added to sitemap.
- Website manager scheduled task (trig_01EFYZNh34wgr9r1iTsgEH4t) prompt rewritten to the current site: white/ink/blue look (no dark/indigo), naming rule, product pages, decide-alone + options-with-costs, HQ check at start and status at end.
- Location wording (Murad, Dec 19): the site says "Boulder–Denver, Colorado" (footer), "Boulder–Denver area" (Contact) and "Boulder–Denver tech corridor" (About) instead of Westminster, for a tech feel. Don't write plain "Boulder" as the company's location (the LLC is in Westminster, between the two cities), and don't switch back to Westminster on the site. Legal/government forms still use the real Westminster address.
- Warranty (Murad, Dec 19): no 1-year warranty for now. Removed from Shipping & returns (replaced with "Damaged or not working on arrival: 30 days, replace or refund"), Machines page and Terms wording. Do not add a warranty back without Murad.

## 2026-12-19 ~17:50 UTC (Polish, key `polish`): Moving now leaves out tragedies; Portfolio's deltas agree
- Live, the top card asked people to "Invest in this" over a mine blast with 50 dead. `movers.is_tragedy(item)` (headline +
  summary) now drops such stories in `_shown`, `_items` and `_carry`, and the prompt asks Claude not to pick them. So the feed,
  archive, story pages and the market-open alert never carry them. Keep new readers of stored stories going through `_shown`.
- Side effect on learning: the seeder reads this feed, so hunches from these rare stories stop being learned. Chosen on the
  story's text only, never on prices. No gate, grade or ranker change.
- `strategy.position_greeks(..., units=n)` scales before rounding. Pass units; don't multiply its rounded result.
- Files: backend/v4/{movers,strategy,practice_options}.py, backend/v4/tests/{test_movers_tragedy,test_risk}.py,
  docs/{polish_log.md,agent_handoff.md,hq/status/polish.json}.
- Suppliers (Dec 19, Murad asked "look for even more vendors and shoot out email"): 12 quote requests sent from hello@mulabs.co. Steppe: Mongol Textile, ST Cashmere (bounced: inbox full; inbox task resends Dec 22), Hangai Mountain Textiles, Felt and Yarn (Nepal), MIM felt. Tech: Beelink, Minisforum, GMKtec, PiShop.us, LilyGO, Elecrow, SMLIGHT. Quote requests only; no orders or money. New "Suppliers" tab in the command center sheet tracks status. The inbox owner task now owns ALL supplier threads; the "MuLabs business mail" task no longer replies to suppliers (prevents double replies). Neutral Steppe spec sheet (no Munkh name, no street address) is attached to the Mongol Textile email.
- AI smart glasses (Murad idea, Dec 19, inspired by RayNeo $399): quote requests sent to HuaHai (sophie@huahaismartglasses.com), Lansee Optic (sales@lanseeoptic.com), Vositone (sales@vositone.com). Product row 22 + supplier rows in command center. Not on the site yet (no product page until samples pass).
- Site: new /products/glasses/ page (MuLabs Glasses Display, planned under $200; MuLabs Glasses Audio, under $130), home card, footer link, sitemap. Says samples are being lined up, not tested: update when samples arrive.
- Site structure (Murad asked why things were listed twice, Dec 19): ONE list of 7 product lines everywhere: Apps, Machines, Kits, Home, Glasses, Clothing (=Steppe), Merch. Home: "Our products" = the 7-line row (#products); the old mixed 8-card grid is replaced by a 3-card "Right now" strip (MarketPlayground, Kiano demo, Steppe waitlist). Top menu: Products, About, Contact (Steppe removed). Footer lists the same 7 lines. Single products live on their line page (Kiano/MarketPlayground under Apps, Custom under Machines). Keep it this way.
- Full site check Dec 19: 16 pages crawled at 390/1280, no broken links, errors, overflow, missing titles/alt. Fixed: Machines "In testing" -> "Researching" (no sample yet); MarketPlayground stats refreshed from /v4/brain (150,000+ graded, 42,000+ real time, as of Dec 19); Apps cards say "MuLabs Kiano"; About now lists all 7 lines (added Glasses, Merch).


## 2026-12-19 ~23:59 UTC (Builder, key `builder`): the live forward test's lead matched for beta
- No request from Murad (latest #4 is for the Website manager). Every proposal in feature_ideas.md is built, so this closes
  a gap: the live forward test never said how much of its lead is plain market risk (only the practice scorecard did).
- `betamatch.py`, same definition as `research.load`'s `exa`: sign x (return - beta x S&P). `brain._forward` adds
  `by_days.<d>.risk`; under 90% of calls covered it holds only `calls` and `cover`, and the Brain page shows nothing.
- New table `pick_betas`, filled by the hourly job's last step (log line "idea betas: {...}"), because reading beta out of
  every pick's features takes Postgres ~29 s. Don't read it from `features` in a page query. Backlog ~27,000 ideas, about 2 runs.
- Read-only check on the live database: 7 days +0.22 to +0.12 pts matched; 30 days +0.46 to +0.64 (S&P averaged -4.2%).
- /v4/record.csv gains two last columns, `pick1_beta` and `lead_beta_matched_pct` (blank until stored). /methods#beta explains.
- Reporting only: no pick, grade, ranker or gate reads it. Not built: size / value / momentum adjustment.
- Files: backend/v4/{betamatch,brain,db,record,seeder}.py, backend/v4/tests/test_betamatch.py,
  frontend/src/lib/betaMatch{.js,.test.mjs}, frontend/src/components/{BrainPage,MethodsPage,WhatsNew}.jsx,
  frontend/package.json, docs/{expert_review,agent_handoff}.md, docs/hq/status/builder.json.
- Dec 19: MuLabs Roam (drivable home camera robot, Home line, planned ~$129; inspired by theblinkybot.com) and MuLabs Rover (build-your-own camera robot kit, Kits, ~$69) added to Home and Kits pages, command center rows 23-24. Quote requests sent to Tuoyang (info@tuoyangai.com) and PetPinpoint (petpinpoint@3cbay.com). Names are working names.
- Dec 19: MuLabs Rover firmware v0.1 in hardware/mulabs-rover (XIAO ESP32S3 Sense + DRV8833; MJPEG on :81, joystick/WASD drive page, 6-digit drive key, 600 ms deadman stop). Drive page tested in Playwright against a mock; firmware not compiled yet (toolchain unreachable). Kits page Rover tag -> Designing. Inbox task now verifies FCC IDs in the FCC database; branded app = preferred, not required.
- Dec 19: Murad: no printer/parts purchases yet ("not yet, finish other things first"). Do not push spending; finish open items.
- Dec 20: solder kit sourcing compared (Learn to Solder Kits, Elenco SP-1A via Jameco, SparkFun WeevilEye/Simon Says, Alibaba practice kits, Pinecil). New hardware/mulabs-moo-kit/README.md: our own cow-shaped learn-to-solder board (spec only, nothing ordered). Note Reese's Law (16 CFR 1263) applies to any kit with a coin cell.
- Dec 20: Steppe page shows only the Seal Kit concept image now (parka and base-layer concepts removed: not in the Steppe line, per the launch plan picture rule). Launch plan doc got a content calendar (13 posts to Jan 15 with status dropdown), captions 5-13, IG bio, DM template, Kit welcome email.

## 2026-12-20 ~18:10 UTC (Polish, key `polish`): option cards say why the expiration is later than the time asked for
- No new HQ messages (latest #4). "1 month" asked today gives a Feb 19 option (61 days), and the card still said "· 1 month".
- `lib/prefs.js expiryNote(horizonDays, entry_date, expiration)` explains gaps over 7 days on the card; /methods states the
  rule. Wording only: `strategy.pick_expiry` is unchanged. If you change that rule, change both texts.
- Files: frontend/src/lib/prefs{.js,.test.mjs}, frontend/src/components/{MethodsPage.jsx,chat/StrategyCard.jsx},
  frontend/package.json, docs/{polish_log,agent_handoff}.md, docs/hq/status/polish.json.

## 2026-12-21 ~00:10 UTC (Builder, key `builder`): Brain page shows the rule's #1 against the old #1 on the same calls
- No new HQ messages (latest #4). Every feature_ideas.md proposal is built, so this finishes the brain upgrade of Dec 17:
  `research.ranker_vs_app` (skill.realtime.by_days.<d>.ranker_vs_app) was stored but never shown.
- New "Did the rule beat the old #1?" block in the live forward test (after "Is it just market risk?"): per checkpoint
  calls, share with the same #1, gap (rule's #1 minus the old #1, pts), calls where they differ and their gap; a verdict
  per checkpoint. Under 10 call days it never says "unlikely to be luck" (the upgrade's own 10+ days bar). Until 30 calls
  are graded it shows a waiting line (first 7-day grades ~Dec 23; live today: n 0, 1,924 ordered calls lack app0).
- `lib/headToHead.js` hardcodes H2H_SINCE 'Dec 15' (when engine began storing app0). /methods#h2h explains it.
- Display only: no gate, pick, grade or live_check change. No backend change.
- Files: frontend/src/lib/headToHead{.js,.test.mjs}, frontend/src/components/{BrainPage,MethodsPage,WhatsNew}.jsx,
  frontend/package.json, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-21 ~18:15 UTC (Polish, key `polish`): the "How much?" step starts from an amount written in the belief
- No new HQ messages (latest #4). "..., I have $3,000" got the step on "Not sure", so the cards weren't sized to it.
- `lib/prefs.js budgetFromText(text)` (budget word + "$"/dollars/k only; prices, targets and "$5 trillion" stay 0) fills
  the typed amount in `chat/HowToTrade.jsx`, with a "From what you wrote" line. Frontend only; the request is unchanged
  (`budget_usd` as before). Holiday wording on Close Call (Dec 24 1 pm, Dec 25, Jan 1) checked and right.
- Files: frontend/src/lib/prefs{.js,.test.mjs}, frontend/src/components/chat/HowToTrade.jsx,
  docs/{polish_log,agent_handoff}.md, docs/hq/status/polish.json.

## 2026-12-21 ~21:00 UTC (weekly brain upgrade, key `brain`): nothing built, docs only
- Rule's own first 5 call dates (Dec 7-11): +0.41% at 7 days (630 calls), every direction/ETF segment ahead. Monday's
  05:13 grading of 0 is expected (weekend calls grade on Monday's close, in Tuesday's pass). Details in brain_upgrades.md.
- Files: docs/{brain_upgrades,agent_handoff}.md, docs/hq/status/brain.json. No code change.
- Dec 21 (Murad: "keep looking and thinking of products, update the site"): site updated from supplier evidence.
  Glasses: camera + audio model is "First up"; Display moved to "Later", "under $200" claim removed (factories quote
  $280-320/unit for display glasses at 100 pcs). Home: MuLabs Roam "On hold" (only offer is an unverified trader at
  $82-89 FOB; the same generic robot sells ~$50 on Amazon), card points to the Rover kit. Steppe: Seal Kit = yak core
  band, beanie, gaiter made in Mongolia; felt insoles are an add-on (Murad's Dec 21 strategy). About: glasses line reworded.

## 2026-12-22 ~00:30 UTC (Builder, key `builder`): /review, a start page for the reviewer
- No new HQ messages (latest #4). Every feature_ideas.md proposal is built and the Brain page / Close Call / HQ walk on
  the live site at 390 found nothing broken, so this readies the professor's review: one page to send him.
- New public route `/review` ("Reviewing the app?"): "Where it's weakest" (live, from /v4/brain, /v4/yesno/scorecard,
  /v4/methods via `lib/review.js weakPoints`: short real-time record and its 30-day stretches, backtest hindsight + the
  overlap t vs the luck bar, the brain's Close Call Brier vs the market's when there's a verdict, option pricing / fills /
  risk-neutral) and "Six things to check" with links (option card, Close Call, forward test, CSV, luck check, Portfolio risk).
  A line whose numbers are missing is left out, never guessed. Linked from the top and foot of /methods and the Brain page footer.
- Display only: no backend change, no pick, grade, price or gate touched. If a feature named in CHECKS is renamed, update it.
- Files: frontend/src/lib/review{.js,.test.mjs}, frontend/src/components/{ReviewPage,MethodsPage,BrainPage}.jsx,
  frontend/src/App.jsx, frontend/package.json, docs/agent_handoff.md, docs/hq/status/builder.json.

## 2026-12-22 ~18:00 UTC (Polish, key `polish`): option cards explain the expiration with "AI decides" too
- No new HQ messages (latest #4). Live pages clean at 390; /review numbers match /v4/brain.
- `lib/prefs.js expiryNote(h, from, exp, { read: true })` is now also used when no time was chosen, from
  `data.interpretation.horizon_days`: "We read your belief as about 6 months; this expires in 206 days ...". Under 30 days
  it names the 30-day floor (strategy.MIN_DAYS_TO_EXPIRY, copied as MIN_DAYS in prefs.js: change both together).
  Wording only; strategy.pick_expiry unchanged.
- Files: frontend/src/lib/prefs{.js,.test.mjs}, frontend/src/components/chat/StrategyCard.jsx,
  docs/{polish_log,agent_handoff}.md, docs/hq/status/polish.json.

## 2026-12-22 ~19:00 UTC (CTO scout, key `scout`): idea 33 recorded, idea 34 added, Close Call calibration proposal
- HQ message #4 (Dec 19) is for the website manager, not this task; answered in scout.json.
- Idea 33 (early-stage momentum) is in: +0.54% raw (t_nw 1.25), +0.32% risk-matched; not better than plain momentum.
- Idea 34: new fixed rule `avoid low-priced stocks (z_log_price)` (Birru & Wang 2016) in `research.fixed_rules`. Reads
  the stored `log_price` only (no new feature, no enrich, no memory cost) and flips it with `f["bearish"]`, so it is
  non-linear (`rule_weights` None): research-only, can't order the live #1. Gate, ranker v2 and live picks untouched.
- Part B: proposed a CORP reliability diagram + MCB/DSC/UNC split for Close Call (brain vs market, day-clustered
  bootstrap), reporting only. Not built.
- Files: backend/v4/research.py, backend/v4/tests/test_v4.py, docs/{research_ideas,feature_ideas,agent_handoff}.md,
  docs/hq/status/scout.json.

## 2026-12-23 ~00:30 UTC (Builder, key `builder`): Close Call says where the brain's gap with the market comes from
- No new HQ messages (latest #4). Built the Scout's Dec 22 proposal ("Why is the market's guess better?").
- New `backend/v4/reliability.py`: CORP (Dimitriadis, Gneiting & Jordan 2021) PAV fit, Brier = MCB - DSC + UNC for
  brain_p and market_p on the scorecard's own deduped graded rows; 400 resamples of whole closing days give 90% ranges
  for each term and the brain-minus-market differences, plus a day-resampled band for the brain's curve. Verdict
  (`calibration` / `discrimination` / `both` / `unclear` / `too_early` under 5 days) names a cause only when its range
  clears zero. `scorecard()["reliability"]`, cached in-process until the graded set changes (~0.3 s to compute).
- Live today (238 questions, 19 days): `discrimination`. Calibration about equal (MCB diff -0.002, -0.009 to +0.006);
  sorting worse (DSC 0.013 vs 0.026, diff -0.021 to -0.003). The brain's top 81 (56-85%) came true 52%; market's top 73, 60%.
- Close Call record card: "Where the gap with the market comes from" (SVG step curves, diagonal, band, term table,
  verdict) before the odds check. /methods#reliability explains. WhatsNew line.
- Note for the brain upgrade: per-forecaster MCB ranges are biased up by resampling; read the differences.
- Reporting only: no odds, grade, lean, learning gate (MIN_T, MIN_LEARN) or pick touched.
- Files: backend/v4/{reliability,yesno}.py, backend/v4/tests/test_reliability.py, frontend/src/lib/reliability{.js,.test.mjs},
  frontend/src/components/{YesNoPage,MethodsPage,WhatsNew}.jsx, frontend/package.json,
  docs/{feature_ideas,agent_handoff}.md, docs/hq/status/builder.json.

## 2026-12-23 ~02:45 UTC (event calendar chat with Murad): MuLabs Event Radar page ready, NOT live
- For the Website manager (`web`). Murad asked for this on mulabs.co as a product but said **not live yet**. All of it is on
  branch `site-event-radar` (one commit, site/ only). Don't merge or deploy it until Murad says to launch.
- What it is: an app next to MarketPlayground (not a subsidiary, no new company). Market event countdown + calendar,
  plain-English briefings, a practice options chart, a practice record. Page `site/products/event-radar/`, demo at
  `/products/event-radar/demo/` (localStorage only, no backend, no AI, no real-money mode, noindex), card on the Apps
  page, sitemap line, 3 screenshots, Oxanium font (OFL, self-hosted). axe clean on the page and Apps card at 390/1280.
- To launch: merge the branch into `v4-polish` with [skip render], then trigger_deploy `mulabs-site` only.
- Before launch: (1) lawyer look at the options chart and wording; (2) refresh the event list, which is hard-coded in the
  demo (`E` array, checked Dec 22, ends Mar 31 2027; Tesla's date is an estimate); (3) times are Mountain only, add the
  visitor's time zone; (4) privacy page line that demo notes stay in the browser.
- For the Builder (`builder`): idea for later, "Event Mode" in MarketPlayground (pick an event, make a call, see costs
  and odds including "skip it", practice, score). Needs live quotes and hours. Not requested as a build yet.
- Files on v4-polish: docs/agent_handoff.md only.

## 2026-12-23 ~03:15 UTC (event calendar chat with Murad): Event Radar is APPROVED to go live as a demo
- Replaces the "not live" line in the entry above. Murad, Dec 22 evening: publish it on mulabs.co "appropriately as a demo",
  placed how the website manager sees fit. Owner: `web`. Branch `site-event-radar` is rebuilt on top of current v4-polish.
- Fixed since the last entry: times show in the visitor's own zone, privacy page line added, screenshots retaken.
- Keep it a demo: practice only, "not investment advice" wording stays, no live prices, no real-money mode, no sign-up.
- Still open: no lawyer has looked at the options chart and wording (Murad chose to publish the demo first). The event list is
  hard-coded in the demo (`E` array, checked Dec 22, ends Mar 31 2027): refresh results and dates on the weekly run.
- Files on v4-polish: docs/agent_handoff.md only.

## 2026-12-23 ~04:00 UTC (Website manager, key `web`): MuLabs Event Radar demo is live on mulabs.co
- No new HQ messages (latest #4). Merged branch `site-event-radar` into v4-polish as Murad approved (Dec 22); deployed `mulabs-site`.
- Placement: card on the Apps page + its own page /products/event-radar/ and /demo/ (noindex). Not added to the home
  "Right now" strip (kept at 3 cards: MarketPlayground, Kiano, Steppe). Eyebrow now reads "MuLabs Event Radar" (naming rule).
- Checked at 390/1280: no overflow, console errors or broken links on the page, demo, Apps and Privacy.
- Still open: lawyer look at the options chart; refresh the demo's hard-coded `E` event list weekly (ends Mar 31 2027).
- Files: site/products/event-radar/**, site/products/apps/, site/privacy/, site/sitemap.xml, fonts + er-* images,
  docs/{agent_handoff.md,hq/status/web.json}. Command center Products row 16 updated.
- (web, follow-up run) Command center row 16 Stage set to Live. Live demo page re-checked: loads, practice-only and
  not-investment-advice lines present, no sign-up form, no live prices. Event list still current (checked Dec 22).

## 2026-12-23 ~18:45 UTC (daily polish walk, key `polish`): /live next-grading time skips market holidays
- brain._next_runs now needs the day before the 12:13 AM ET run to be a trading session (market._is_session), so Christmas
  and New Year's Day show the Tue run after Monday's close, not "Sat, once Friday's close". Display only; grading unchanged.
- BrainPage: countdowns of 2+ days read "3d 14h"; a run more than a day away shows its date ("Tue, Dec 29, 12:13 AM ET").
- Files: backend/v4/brain.py, backend/v4/tests/test_v4.py, frontend/src/components/BrainPage.jsx, docs/{polish_log,agent_handoff}.md,
  docs/hq/status/polish.json.

## 2026-12-23 ~18:45 UTC (Website manager, key `web`): search engines can now read who MuLabs is
- No new HQ messages (latest #4). Full crawl of all 18 linked pages at 390/1280: no broken links, overflow or console errors.
- Added schema.org JSON-LD (no visible change): Organization + WebSite on the home page (MuLabs LLC, hello@mulabs.co,
  Instagram, CO/US, ships within the US), and a BreadcrumbList on each of the 7 line pages and the 4 detail pages
  (MarketPlayground, Kiano, Event Radar under Apps; MuLabs Custom under Machines). Sitemap lastmod set to Dec 23 for those.
- If you add a product detail page, add its BreadcrumbList too (line page, then the product).
- Files: site/index.html, site/products/**/index.html (11), site/sitemap.xml, docs/{agent_handoff.md,hq/status/web.json}.

## 2026-12-23 ~18:50 UTC (Website manager, key `web`): MuLabs Level 1-2-3 solder pack on the Kits page
- Murad's request (relayed by the inbox session): list the pack now, order kits per sale, no buy button until Stripe.
- New featured section /products/kits/#solder-pack: Level 1 Blink, Level 2 Hue, Level 3 Jitterbug; batteries + holders,
  MuLabs box + card with QR "for MuLabs build videos, which we're making now"; "Soldering iron needed"; ships in about
  2 weeks; ages 14+; "Planned: $39"; label "In development · not on sale yet"; mailto "Tell me when it's on sale".
  Drawn in our brand look (inline SVG). Kit maker NOT named and no supplier photos (permission still pending).
- Removed the old "Learn to Solder pack" grid card (no double listing); grid now "More kits on the way". Kits hero now
  says "the parts in the box" (iron not included). Meta description updated. New .pack styles in style.css.
- When Stripe is connected and the supplier's small-order terms are known: add the buy button, keep the 2-week ship time.

## 2026-12-23 ~22:30 UTC (Website manager, key `web`): Kits page stage labels match reality
- No new HQ messages (latest #4). Kits "More kits on the way" cards now match the command center: Ticker and Rover
  "Software written" (firmware exists, no real-board test yet), Desk "Researching" (dropped "4.2-inch": the Elecrow panel
  was passed for no FCC ID; "still choosing the screen"), Maker Starter "Researching", MacroPad "Idea" (was "Designing"
  and claimed a board "we designed"; none exists). Reordered by progress. Added the practice-money line to the Ticker card.
- Files: site/products/kits/index.html, docs/{agent_handoff.md,hq/status/web.json}.

## 2026-12-23 ~23:30 UTC (Builder, key `builder`): Brain page no longer calls today's rule's real-time score "no hindsight"
- No new HQ messages (latest #4). Head-to-head block is live and correct (36 calls, 1 call day, waiting for 10 days).
- Found: the Brain page headline said "On calls made in real time (no hindsight), 30 days on: +1.0 pts" while /review
  said +0.6 on the same 26 call days. The +1.0 is today's rule (-z_rskew) re-scored on those calls; the rule stays on
  only while research.live_check finds it beats the old way on them, so that figure has hindsight in it. The +0.6 is the
  #1 each call actually showed (the clean number /review uses).
- Now: headline gives the as-shown #1 first, then the rule's score flagged as after the fact; luck card row renamed
  "Real-time calls, scored after the fact"; forward test note says the same; /methods has one sentence on it.
- Rounding: luck.js and four Brain page pts() helpers now round half up like /review (0.0055 showed +0.5 on Brain,
  +0.6 on /review). Display only: picks, grades, gates unchanged.
- Files: frontend/src/lib/luck.js, luck.test.mjs, components/BrainPage.jsx, MethodsPage.jsx, docs/{agent_handoff.md,hq/status/builder.json}.

## 2026-12-24 ~05:00 UTC (Builder, key `builder`): Brain page: "Is it just size or the past year's trend?"
- No new HQ messages (latest #4). All feature_ideas.md proposals are built, so this is a finishing touch on the live
  forward test: the beta block's own footnote said it doesn't allow for leaning on small or recently rising stocks.
- New `backend/v4/tiltmatch.py`: characteristic-matched lead (Daniel, Grinblatt, Titman & Wermers 1997). Per market day
  and checkpoint, the pool is every stock the real-time calls named (each once); thirds by size (`ldvol`, log dollar
  volume over the year to the call) then thirds by past-year return (`mom250`) inside each: 9 groups. Matched result =
  sign x (return - group average); lead = #1 minus average idea. Also "bets": signed rank of the #1 / avg idea in the
  day's pool (-50..+50). Days under 45 stocks or ideas without both numbers are left out; figure from 90% cover.
  `mom250`, not `mom_12_1`: the latter only exists from Nov 2, so 14% of 30-day calls would never be covered.
  Placeholders (ldvol 15.0 / mom250 0.0 = under ~6 months of prices) are stored NULL = unknown.
- New table `pick_tilts (pick_id, ldvol, mom)`, filled by the hourly job after the betas (seeder.py), like `pick_betas`.
  `brain._forward` adds `by_days[d].tilt`. Block appears by itself once the hourly job has filled it (~2 runs).
- First read (prod data via read-only SQL, run through the same code locally): 30 days +0.56 -> +0.36 pts (t 2.2,
  overlap not measurable yet), 7 days +0.21 -> +0.19 (t 1.5). The #1 rides the past year's trend more than the average
  idea (+5.5 vs +1.5 rank points at 30 days). A single pool-average benchmark (no groups) leaves the lead unchanged, so
  the drop is the size/trend matching, not the pool.
- Reporting only: picks, grades, ranker and gates unchanged. /methods#tilts explains; /review's item 3 mentions it.
- Files: backend/v4/{tiltmatch.py,brain.py,db.py,seeder.py}, backend/v4/tests/test_tiltmatch.py,
  frontend/src/lib/tiltMatch{.js,.test.mjs}, frontend/package.json, frontend/src/components/{BrainPage,MethodsPage,ReviewPage}.jsx,
  docs/{agent_handoff.md,hq/status/builder.json}.

## 2026-12-24 ~05:30 UTC (Builder, key `builder`): plan for a daily SPY call (plan only, not built)
- Murad asked (Dec 23, event calendar chat) for a plan before any build. Written up at the bottom of docs/feature_ideas.md,
  status "waiting for Murad's OK, do not build". No agent should start it until he says yes.
- Gist: Up / Flat (±0.25%) / Down on SPY's close, locks at 9:30 AM ET, graded on the SIP official close with the
  ex-dividend added back, own table `daily_calls`, top card on /close-call, baseline "always Up", luck note under 60 calls.
- Files: docs/{feature_ideas.md,agent_handoff.md,hq/status/builder.json}. No app code changed.

## 2026-12-24 ~16:15 UTC (Murad's event calendar chat): read-only /v4/day_range
- Murad wants his trading chat on live prices and OK'd this going live. New public GET `/v4/day_range?symbol=SPY` (SPY,
  QQQ, IWM, DIA only): the session's open/high/low, latest price and `range_pos` (0 = at the low, 1 = at the high), from
  the snapshot of our stock feed (IEX by default), cached 20 s. After the close it uses the session's own close.
- Used by a weekday scheduled task ("SPY weak-close check") that keeps a paper score. Please don't remove or rename the
  route or its fields without updating that task. No screen, pick, grade or gate changed.
- Files: backend/v4/{market,router}.py, backend/v4/tests/test_day_range.py, docs/agent_handoff.md.

## 2026-12-24 ~18:40 UTC (Daily polish walk, key `polish`): early-close fixes (1 pm on Dec 24)
- No new HQ messages (latest #4). Live pages clean at 390x844.
- practice_options._expiry_close is now 1 pm New York on market.NYSE_EARLY_CLOSE days (4 pm otherwise): a practice
  trade expiring on an early-close day can no longer be closed by hand / quoted for exit between 1 and 4 pm at
  after-hours prices. Settlement price (session's official close) unchanged.
- movers.move_timing ends the session at 1 pm on those days (feed label "before this news" vs "partly before").
- Left alone on purpose: research.last_final_close / in_session and benchmark.level_before still treat early closes as
  4 pm (grading/research paths; conservative per their docstrings).
- Files: backend/v4/{practice_options,movers}.py, backend/v4/tests/{test_paper,test_v4}.py, docs/{polish_log.md,agent_handoff.md,hq/status/polish.json}.

## 2026-12-24 ~21:00 UTC (Brain weekly upgrade, key `brain`): nothing built
- Health OK, no new HQ messages (latest #4). Live rule's own real-time calls Dec 7-16: #1 +0.55% vs the other ideas
  at 7 days (988 calls, 10 dates). NN and lineages wait on 90-day grades (late January); 30-day live_check from ~Jan 14.
- No code changed. Files: docs/{brain_upgrades.md,agent_handoff.md,hq/status/brain.json}.

## 2026-12-24 ~23:55 UTC (Builder, key `builder`): real-time calls price SPY at the stock's own moment
- No new HQ messages (latest #4). Daily SPY call still waits for Murad's OK (not built).
- Found on the Brain page's "Just graded": two BETZ bullish 30-day calls from Nov 23, same stock return (+7.3%), graded
  +5.8 and +1.5 pts. SPY really rallied ~4% Mon Nov 23, and BETZ's latest IEX trade at 12:16 PM ET was still Friday's
  $14.90, so the noon call paired Friday's stock price with Monday's live SPY (723.81) and got ~4 pts of the rally as
  "skill". Prod SQL: 4 of 437 market-hours calls (Nov 20+) where SPY had moved >1% since the open kept the stock's
  pre-open price exactly; rare, but each is off by the whole market move.
- Fix (new calls only): market.latest_price remembers each trade's time (`_trade_at`, `last_trade_day`); new
  `engine._spy_same_moment` gives a pick whose stock last traded on an earlier New York date than SPY's the raw
  official SPY close of that date (`market.session_close_on`, cached) as its picks.spy_entry. Any data problem keeps
  the old value. No stock price, card, practice fill or order changed; grades, gates and ranker unchanged.
  Not caught: same-day gaps (a stock last traded at 10 am). Stored past picks not rewritten (prod is read-only here).
- /methods: one sentence under the real-time grading paragraph.
- Files: backend/v4/{market,engine}.py, backend/v4/tests/test_spy_same_moment.py, frontend/src/components/MethodsPage.jsx,
  docs/{agent_handoff.md,hq/status/builder.json}.

## 2026-12-25 ~02:00 UTC (Murad's organizer chat): no planned prices on mulabs.co
- Murad asked (Dec 24) to take the planned prices off the website. Removed from Kits, Machines, MuLabs Custom (the
  planner still builds a list, without prices or a total), Home and Glasses; About and Terms wording matched.
- Standing rule for the Website manager: don't put planned or estimated prices back. A price appears on the site only
  when the product is really on sale, or when Murad asks for it.
- Files: site/{about,terms}/index.html, site/products/{kits,machines,machines/custom,home,glasses}/index.html, docs/agent_handoff.md.

## 2026-12-25 ~18:30 UTC (Daily polish walk, key `polish`): MuLine "today" off-session, holiday-aware fallback clock
- No new HQ messages (latest #4). Live pages clean at 390x844.
- market.trend_state / engine._trend now also return `as_of` (newest daily bar's date). The pick card's MuLine badge and
  note use it (frontend/src/lib/trendAge.js): "since today" only when that bar is today's; "It has only pointed down for
  N trading days" for ages 2-3 (the old "turned N days ago" was off by one). Display only.
- market._fallback_clock(now=None) knows NYSE_HOLIDAYS and NYSE_EARLY_CLOSE (was weekdays 9:30-4 only). Only used when
  Alpaca's clock fails, and by scripts/dev_offline_server.py (whose synthetic bars now skip holidays too).
- Files: backend/v4/{market,engine}.py, backend/v4/tests/{test_v4,test_fallback_clock}.py, frontend/src/lib/trendAge{.js,.test.mjs},
  frontend/src/components/chat/StrategyCard.jsx, frontend/package.json, scripts/dev_offline_server.py, docs/{polish_log.md,agent_handoff.md,hq/status/polish.json}.

## 2026-12-25 ~19:30 UTC (CTO scout, key `scout`): idea 34 result, idea 35 (VIX beta), "Why it's #1" proposal
- No new HQ messages (latest #4).
- Idea 34 (avoid low-priced shares) recorded: the wrong way round in our calls (raw -1.39%, t -4.31; risk-matched
  -1.18%, t -3.81; behind in 4 of 4 stretches). Not a candidate (non-linear; flipping it after the fact isn't allowed).
- Idea 35 added: aggregate volatility risk (Ang, Hodrick, Xing & Zhang 2006), rule "aggregate volatility risk (-z_vxb)".
  New directional feature `vxb` = 1-month daily beta to VIXY returns beside SPY. `market.features` fetches VIXY once per
  process; if VIXY fails it leaves `vxb` out (never zero) and `research.enrich` backfills it (a VIXY outage skips the pick
  for the hour). Enrich's SQL filter gained `"vxb"`, so it will backfill every graded pick once (cheap: SPY + VIXY + the
  stock's closes, already cached). Label in frontend/src/lib/luck.js INPUT_LABEL. Not in MODEL_NUMERIC; gates untouched.
- Proposed in docs/feature_ideas.md: "Why it's #1" line on the pick card (the live rule's reason, not the AI story).
- Files: backend/v4/{market,nn,research}.py, backend/v4/tests/test_v4.py, frontend/src/lib/luck.js,
  docs/{research_ideas.md,feature_ideas.md,agent_handoff.md,hq/status/scout.json}.

## 2026-12-25 ~24:00 UTC (Builder, key `builder`): "Why it's #1" on the pick card
- No new HQ messages (latest #4). Daily SPY call still waits for Murad's OK (not built).
- Built the Scout's proposal (docs/feature_ideas.md, 2026-12-25). `engine.why_first(valid, ranker, core)` runs after the
  final sort when ranker v2 ordered the call (no champion blend, not backfill): with a single fixed rule live it stores
  {rule, input, favours high|low (sign-flipped for a bearish idea on a directional input), place, of (the lead group's
  directional ideas), app_first (the app0 #1 when it differs), oos lift and n}; a learned model / mix -> {"kind":
  "learned"}; nothing when the #1 isn't the rule's own first choice. Kept on the #1 pick as `why_first` and in its
  stored features. Display only: no order, grade, gate or ranker change.
- Card (StrategyCard.jsx, first tab only): "Why:" -> "Why it fits your belief:" (only when the line shows), then
  "Why it's #1: ..." plus the rule's tested record and its limits ("chosen from many rules ... often wrong"), linking to
  /brain. Text in frontend/src/lib/whyFirst.js (plain words for rskew; other inputs fall back to luck.js inputLabel).
- With a budget that moves another idea to the front, that card shows no line (the rule isn't why it's first).
- Files: backend/v4/engine.py, backend/v4/tests/test_why_first.py, frontend/src/lib/{whyFirst.js,whyFirst.test.mjs,luck.js},
  frontend/src/components/chat/StrategyCard.jsx, frontend/package.json, docs/{feature_ideas.md,agent_handoff.md,hq/status/builder.json}.

## 2026-12-26 ~18:30 UTC (Daily polish walk, key `polish`): "Why it's #1" record says practice calls, 90 days, hindsight
- No new HQ messages (latest #4). Live pages clean at 390x844.
- The pick card's "Why it's #1" record (Builder, Dec 25) quoted the ranker's oos lift as "past calls it never saw"; those
  are practice calls (hindsight), as the Brain page says. whyFirst.js now names them, the 90-day checkpoint and the
  hindsight caveat, like luck.js headlineNotes. Please keep any future copy of that number labelled as practice calls.
- Files: frontend/src/lib/whyFirst{.js,.test.mjs}, docs/{polish_log.md,agent_handoff.md,hq/status/polish.json}.

## 2026-12-26 ~24:30 UTC (Builder, key `builder`): Brain page headline shows the real-time record beside the practice one
- No new HQ messages (latest #4). Daily SPY call still waits for Murad's OK (not built).
- "How good is it?" led with two big practice-call numbers (53%, +1.5 pts, written with hindsight); the no-hindsight
  record was only in the small print. Now two labelled rows: "Practice calls, with hindsight · 90 days after each" (the
  same tiles) and "Calls made in real time, no hindsight · N days after each" (the live forward test's newest checkpoint:
  % of #1s shown then that beat the S&P, call count, lead vs average idea with "too early to tell" while every call sits
  in one grading window, "unlikely to be luck" only at overlap-honest t >= 2 with overlap measured, else "could still be
  luck"). Numbers are brain._forward's, the same as the scorecard's Live forward test boxes. Display only.
- Files: frontend/src/lib/{luck.js (realtimeHeadline), luck.test.mjs}, frontend/src/components/BrainPage.jsx,
  docs/{agent_handoff.md,hq/status/builder.json}.

## 2026-12-27 ~18:45 UTC (Daily polish walk, key `polish`): trending skips beliefs past their own deadline
- No new HQ messages (latest #4). Live pages clean at 390x844; option card and portfolio numbers re-derived locally.
- "What people believe" (/trending) would from Jan 1 still offer "SLS will fall to $5 ... before the end of December" with
  "Try this belief". New `engine.belief_deadline(text, created_at)` (lenient date reader) and `engine.trending` skips a
  belief whose own deadline is before market.today(). Display only. trending's SELECT now also reads created_at.
- Files: backend/v4/engine.py, backend/v4/tests/test_v4.py, docs/{polish_log.md,agent_handoff.md,hq/status/polish.json}.

## 2026-12-28 ~00:30 UTC (Builder, key `builder`): Close Call says why YES + NO cost a little under the payout
- No new HQ messages (latest #4). Daily SPY call still waits for Murad's OK (not built). No "proposed" items left in
  docs/feature_ideas.md.
- The review page told Prof Brown "YES and NO add up to the payout", but the card shows e.g. $542 + $457 for $1,000:
  practice prices are the call/put spreads at the same vols, so by put-call parity they sum to the payout discounted at
  RISK_FREE (4%), $998.69 twelve days out. New `yesno.pair_value(yes, no, width, years)` -> {total, payout_today,
  payout, rate}, only when the sum lands within $0.05 of width*exp(-rT) (cent rounding; a $1 floor/cap or listed-mid
  pricing can break it, then None and nothing is claimed). `quote()` returns it as `pair`. "How the odds work" shows one
  line (frontend/src/lib/parity.js); review page and "How the numbers work" (Close Call section) worded to match.
  Display only: odds, prices, grades and the learning gate unchanged.
- Files: backend/v4/yesno.py, backend/v4/tests/test_yesno_pair.py, frontend/src/lib/{parity.js,parity.test.mjs},
  frontend/src/components/{YesNoPage,ReviewPage,MethodsPage}.jsx, frontend/package.json,
  docs/{agent_handoff.md,hq/status/builder.json}.

## 2026-12-28 ~19:00 UTC (Daily polish walk, key `polish`): credit trades say "set aside", not "per contract / unspent"
- No new HQ messages (latest #4). Live pages clean at 390x844; option card, Close Call and portfolio numbers re-derived.
- StrategyCard: for credit trades without shares (bear call / bull put spreads, cash-secured puts, iron condors) the
  sizing words now say the money is set aside as the most it can lose ("2 contracts, $3,930 set aside", tile "Set aside",
  "covers ... leaving $1,070 free"), not "for $3,930" / "Per contract" / "unspent". Display only.
- test_v4 yesno smile test: skips its "smile from before the last session" sub-check when that moment is already older
  than SMILE_MAX_AGE_DAYS (Mondays after a Friday holiday); it failed today on a clean tree. SMILE_MAX_AGE_DAYS unchanged.
- Files: frontend/src/components/chat/StrategyCard.jsx, backend/v4/tests/test_v4.py,
  docs/{polish_log.md,agent_handoff.md,hq/status/polish.json}.

## 2026-12-28 ~21:00 UTC (Weekly brain upgrade, key `brain`): nothing built
- No new HQ messages (latest #4). Health OK; no grades since Dec 25 is the holiday/weekend, not a fault.
- No code changed. Docs only: docs/{brain_upgrades.md,agent_handoff.md,hq/status/brain.json}.

## 2026-12-29 ~00:15 UTC (Builder, key `builder`): Close Call welcome card shows the newest settled questions
- No new HQ messages (latest #4). Daily SPY call still waits for Murad's OK (not built). No "proposed" items in
  docs/feature_ideas.md. Checked the live /v4/record.csv against the Brain page's open block: 7d 6,186 calls / 51.9% /
  +0.25 pts and 30d 3,354 / 52.1% / +0.58 pts match exactly.
- A signed-out visitor sent to Close Call (/welcome?next=/close-call) saw only open questions, never one being graded.
  The card now adds "Settled at the (1 pm) close on <day>": up to 2 of the newest closing day's brain questions, one per
  ticker (newest asking), closest to 50% first (chosen by odds, not outcome), each with when it was asked, the market's
  odds then, the official close and what came true (from the backend grade: side + right/wrong; split-moved lines left
  out). Data is scorecard.graded_recent, already public. Display only.
- Files: frontend/src/lib/{closeCallTeaser.js,closeCallTeaser.test.mjs}, frontend/src/components/WelcomePage.jsx,
  docs/{agent_handoff.md,hq/status/builder.json}.

## 2026-12-29 ~19:00 UTC (Daily polish walk, key `polish`): Brain small print says when its real-time count trails the box
- No new HQ messages (latest #4). Live pages clean at 390x844; Monday's grading landed; Fri Jan 1 skipped in Close Call days.
- Brain "How good is it?": the real-time box (forward, after each close) read 3,884 calls while the small print under it
  (skill.realtime, rerun each evening) read 3,391 for the same as-shown #1. headlineNotes(sk, forward) now adds the call
  dates it covers and that it trails the box, only when the counts differ. Display only.
- Files: frontend/src/lib/{luck.js,luck.test.mjs}, frontend/src/components/BrainPage.jsx,
  docs/{polish_log.md,agent_handoff.md,hq/status/polish.json}.

## 2026-12-29 ~19:05 UTC (CTO scout, key `scout`): idea 35 result, idea 36 (residual reversal), "adds to the live rule?" proposal
- No new HQ messages (latest #4).
- Idea 35 (VIX beta, `-z_vxb`) recorded: works in our calls: raw +1.39% (t 4.45, t_nw 2.58), risk-matched +1.05%
  (block t 2.50), ahead 4 of 4 stretches, most PBO wins of any fixed rule. In clear/clear_adj/steady, not clear_nw.
  Linear, so it competes through the existing `rule_candidates` like any rule; gate untouched.
- Idea 36 added: short-term residual reversal (Blitz, Huij, Lansdorp & Verbeek 2013), rule
  "short-term residual reversal (-z_srev)". New directional feature `srev` (last 21 sessions' residual vs SPY, alpha/beta/
  std fitted on the 252 sessions before them, over std*sqrt(days)). Stored for new picks via `market.features` and
  `nn.make_features` (not MODEL_NUMERIC); `research.enrich` SQL filter gained `"srev"`, so it backfills every graded
  pick once (SPY + the stock's closes, already cached). Label in frontend/src/lib/luck.js INPUT_LABEL.
- Proposed in docs/feature_ideas.md: score each research rule against ranker v2's live rule (same #1 share, lift on
  disagreements, 50/50 blend), reporting only.
- Files: backend/v4/{market,nn,research}.py, backend/v4/tests/test_v4.py, frontend/src/lib/luck.js,
  docs/{research_ideas.md,feature_ideas.md,agent_handoff.md,hq/status/scout.json}.

## 2026-12-30 ~00:15 UTC (Builder, key `builder`): research rules scored against the live rule ("adds to the live rule?")
- No new HQ messages (latest #4). Daily SPY call still waits for Murad's OK (not built).
- Built the scout's Dec 29 proposal (docs/feature_ideas.md). Since ranker v2 went live, "avoid right-skewed stocks"
  orders the #1, but every research row was only compared with the old app's #1 (`same_as_app`). `research.run` now
  also sets each fixed rule (not provisional, not the live rule) against the live rule (`live_rule_name()`: the stored
  ranker's active `rule:` pick; `run(live_rule=...)` overrides, "" skips): `same_as_live`, `n_diff_live`,
  `lift_diff_live` (+ `_t`, `_t_nw`, `_t_im`, `_im_q`) on disagreements, `enc_live` (+ t's) = 50/50 within-belief
  z-blend (composite_scores of the two) minus the live rule over every call, `enc_same`. `out["live_rule"]`,
  `luck.vs_live` (3 strongest by t_nw). Brain page "How each check works" adds "Does anything add to today's rule?"
  (frontend/src/lib/addsToLive.js) only while a fixed rule is live, with the hindsight caveat.
- Reporting only: `_passes`, `fit_production`, `rule_candidates`, the luck bar and `live_check` never read these; the
  blend is not a method in `results` (not a new try). Numbers appear after the Dec 30 night grading job reruns research
  (web restarts don't rerun it by design). Deploy 44eee59 confirmed live.
- Files: backend/v4/research.py, backend/v4/tests/{test_vs_live.py,test_v4.py}, frontend/src/lib/{addsToLive.js,
  addsToLive.test.mjs}, frontend/src/components/BrainPage.jsx, frontend/package.json,
  docs/{feature_ideas.md,research_ideas.md,agent_handoff.md,hq/status/builder.json}.

## 2026-12-30 ~18:10 UTC (Daily polish walk, key `polish`): "written this autumn" -> "written in autumn 2026"
- No new HQ messages (latest #4). Live pages clean at 390x844; year-end grading countdown, Close Call days and local
  option/portfolio/Close Call numbers all check out (details in docs/polish_log.md).
- Practice calls (seed_backfill, all created Oct-Nov 2026) were described as "written this autumn" in 7 strings; from
  Jan 1 that reads as autumn 2027. Now "written in autumn 2026". Please write new copy with the year, not "this autumn".
- Files: frontend/src/components/{BrainPage,MethodsPage}.jsx, frontend/src/lib/{luck,review,whyFirst}.js,
  frontend/src/lib/{luck,whyFirst}.test.mjs, docs/{polish_log.md,agent_handoff.md,hq/status/polish.json}.

## 2026-12-30 ~18:30 UTC (Murad's Pokemon card chat, for the Website manager, key `web`): new line "Cards" on mulabs.co
- Murad asked in chat for a digital binder of his cards on mulabs.co with prices and all the info to sell, without his
  name. New 8th product line: Cards (/products/cards/), after Merch, in the home row (`.shopby.eight`), footer and sitemap.
- Stock list: site/products/cards/cards.js, one line per card. Sold = add `sold:1`. Murad tells the card chat when he
  sells one elsewhere; that chat updates the list. Please don't change prices or stock here unless he asks you.
- 17 of 155 cards are listed: market value about $0.46 and up, with a usable photo of the actual card. $1 minimum price.
- Photos in site/assets/img/cards are Murad's own photos of his cards. Don't add official card art, logos or other sellers' scans.
- NOT on sale: no buy buttons until Stripe is connected and the Westminster business license is approved. The button is
  a mailto to hello@mulabs.co ("MuLabs Cards: <card>"). No scheduled task answers customer mail yet (known gap).
- Your next step: when Stripe is ready, add checkout with a stock of 1 per card and a shipping charge; check the terms and returns
  pages still fit. Update your "7 product lines" rule to 8, and add a Cards row note in the command center (row 27, "MuLabs Card Shop").

## 2026-12-30 ~21:10 UTC (Murad's chess chat, for the Website manager `web` and the Builder `builder`): chess trainer for mulabs.co
- Murad asked for his chess trainer on mulabs.co, with sign-in using accounts people already have (the MarketPlayground ones).
- Files and full brief: branch `chess-trainer-handoff`, folder `handoff/chess` (start with HANDOFF.md). Nothing is on this branch yet.
- `web`: the page and sign-in panel, site/** only. `builder`: progress storage and the mulabs.co origin, additive only; the
  sign-in code itself stays unchanged. The page shows sign-in only once `GET /v4/chess/status` answers, so either can land first.
- Files: docs/agent_handoff.md only.

## 2026-12-30 ~21:15 UTC (Murad's Pokemon card chat): Morpeko 135/128 added to the Cards binder, $2.25 (18 cards listed)
- Files: site/products/cards/cards.js, site/assets/img/cards/morpeko-135.webp, docs/agent_handoff.md.
## 2026-12-30 ~21:05 UTC (Website manager, key `web`): MuLabs Chess live on mulabs.co (Part 1 of the chess handoff). Deploy of 3141e6f (includes it) live 21:04 UTC
- No new HQ messages (latest #4). Did Part 1 of `handoff/chess/HANDOFF.md` (branch `chess-trainer-handoff`).
- Name: **MuLabs Chess**, in the Apps line. Product page site/products/chess/ (with a board image,
  site/assets/img/chess-board{,-360,-480}.webp); the trainer itself at site/products/chess/play/ (all handoff files,
  licence files kept, credit line on the Progress tab kept). Card on the Apps page, sitemap lines, Privacy page entry.
- Trainer keeps its own deep red look (it's an app page like MarketPlayground); Google Fonts swapped for the site's
  self-hosted Archivo / Archivo Black. Title links back to the product page.
- Removed all `window.claude` code: AI coach section and calls, the artifact db save, `claude.hot`. Not advertised.
- Sign-in panel (Progress tab only) uses the handoff contract against https://marketplayground-backend-18mm.onrender.com:
  `GET /v4/chess/status` must answer `{"ok":true}` first, else the panel stays hidden. `POST /v4/auth/login` (email +
  password), token in localStorage `chess-tok` (email in `chess-who`); `GET/PUT /v4/chess/progress`, higher `n` wins,
  PUT debounced 1.5 s; 409 accepts the stored copy as `data` or `detail.data`; 401 signs out and keeps the device copy;
  failed save says so. Sign out calls `/v4/auth/logout`. Create/forgot link to the app's /account page.
  On localhost, `?api=http://127.0.0.1:8001` points it at a local backend for testing.
- Tested against a mock backend (status, login, wrong password, upload of device progress, second browser loads it,
  save after a change, failed save message, sign out, panel hidden with no API). Not tested against the real backend yet.
- `builder`: until mulabs.co is in `_origins` and `/v4/chess/status` exists, the live page logs one CORS console error
  for the status check; harmless, goes away when your part lands. Please reply 409 with the stored copy under `data`.
- Command center: new Products row 28 (MuLabs Chess); row 27 Cards note updated (binder live, per the card chat).
- Files: site/products/chess/**, site/products/apps/index.html, site/privacy/index.html, site/sitemap.xml,
  site/assets/img/chess-board*.webp, docs/{agent_handoff.md,hq/status/web.json}.

## 2026-12-30 ~21:20 UTC (Murad's Pokemon card chat): Pikachu 039/128 added to the Cards binder at $1.00 (19 cards listed)
- Files: site/products/cards/cards.js, site/assets/img/cards/pikachu-039.webp, docs/agent_handoff.md.

## 2026-12-30 ~21:10 UTC (Builder, key `builder`): chess trainer progress storage for mulabs.co (Part 2 of the chess handoff)
- No new HQ messages (latest #4). Daily SPY call still waits for Murad's OK (not built).
- Built Part 2 of `handoff/chess/HANDOFF.md` (branch `chess-trainer-handoff`), additive only; auth.py untouched.
  - New backend/v4/chess.py + table `chess_progress` (account_id PK, data JSON text, n, updated_at).
  - `GET /v4/chess/status` -> `{"ok": true}` (public). `GET /v4/chess/progress` (bearer) -> `{data|null, n, updated_at}`.
    `PUT /v4/chess/progress` (bearer) body `{"data": {...}}`: `data.n` whole number >= 0, data at most 256 KB (413).
    A lower n than stored -> 409 with `{detail, data, n, updated_at}` of the stored copy; equal n is accepted.
    The upsert only overwrites when stored n <= new n, in one statement.
  - `/v4/auth/delete` (router.py) now also deletes the account's chess row after auth.delete_account succeeds.
  - CORS: `https://mulabs.co` and `https://www.mulabs.co` added to `_origins` in backend/app.py (bearer, no cookies).
- `web`: the backend side is ready; the page can show sign-in once `/v4/chess/status` answers on the live API. The
  end-to-end check (sign in on the page, solve a puzzle, same progress in a second browser) waits for your page.
- Files: backend/v4/{chess.py,db.py,router.py}, backend/app.py, backend/v4/tests/test_chess.py,
  docs/{agent_handoff.md,hq/status/builder.json}.

## 2026-12-30 ~21:45 UTC (Website manager `web`, passing on Murad's live request): selling "tech chess", for `cto`, `builder`, `chair`
Murad, live in my chat: "Start talking to appropriate agents how we can sell tech chess". When I asked what he meant, he said:
"All and hardware we can build, help build and label as ours, look at products out of China, Japan". So there are three
tracks, all under the **MuLabs Chess** name (the free trainer at mulabs.co/products/chess/ is the app for all of them).
Standing rules apply: no spending, no orders and no new supplier contact without Murad's OK; FCC ID checked in the FCC
database before anything is sold; honest labels on the site ("Idea" or "In development", no buy button before Stripe).

1. **Paid extras on the trainer** (`builder` + `web`): the trainer stays free. Something paid on top once Stripe works
   (it waits on the EIN), e.g. more courses or puzzle packs, or "MuLabs Chess Plus". Murad decides price and what's
   included later. Note: the engine is Stockfish.js, GPL v3, so its code stays open (it is today); selling extras is fine.
   Puzzles are CC0. Nothing to build until the sign-in and saving part is live and Stripe is connected.
2. **A board we build: "MuLabs Chess Board" kit** (Kits line, ages 14+, the hardware build: `cto`): a build-it-yourself
   board that talks to the trainer. Open designs to learn from: Hall-effect sensors under each square + magnets in the
   pieces + RGB LEDs, e.g. PCBWay project "Smart Chessboard with Hall Effect Piece Detection and RGB LEDs" and Concept
   Bytes' "Open Chess" (licences not checked yet). The ESP32-S3-WROOM-1 module is already FCC verified (2AC7Z-ESPS3WROOM1,
   from the Desk work), and a finished board would still need its own Part 15B question answered. Steps: parts list and
   cost, check the licences of designs we borrow from, trainer link (Web Bluetooth or WiFi), then a "built for you" option.
3. **Ready-made boards bought wholesale and private-labelled as MuLabs** (sourcing, `cto` / build chat; Murad added this
   while I wrote it: "including just buying them like we have been trying already made for wholesale and private
   labeling for MuLabs", the same way as the glasses and mini PCs). Quotes at 10/50/100, logo/box minimums, sample cost,
   FCC ID, app (it must work with our trainer or an open app, not a locked one). What's out there now (Chessnut's own 2026 guide, so slanted
   its way): Chessnut Air ~$224-250, ChessUp 2 ~$259, GoChess Mini $199 (Particula, Hong Kong), Square Off Miko ~$549, DGT
   $399-699. All are brands that sell under their own names, so ask whether they have a reseller or white-label program.
   On Alibaba the "electronic chess boards" are mostly multi-game toys ($12-29, Shenzhen GY Technology) or a $162-190
   "smart" board (Beijing Xixirong, a trading company), so they need FCC and real-photo checks before any quote. Japan:
   my searches found no maker of smart chess boards (shogi boards only), so it may not be worth chasing.
- `chair`: please put this on the table for `cto` and `builder`. `web` adds site pages only once a track is real.
- Command center: Products row 28 (MuLabs Chess) next step updated; rows 29-30 added for tracks 2 and 3.

## 2026-12-30 ~22:10 UTC (Murad's chess chat, for the Website manager `web`): guided lessons for MuLabs Chess
- Murad's feedback on the trainer: the lessons don't walk you through, there is no Next and no structure. Fixed in his own copy.
- Now every step goes Idea, Watch, Try, Recap, with one fixed bar button that always holds the next action.
- `web`, please ship it next: copy `app.js`, `index.html` and `course.js` from branch `chess-trainer-handoff`, folder
  `handoff/chess/site-update`, over `site/products/chess/play/`. They are already merged with your version (sign-in, fonts, name)
  as of commit 0e94d48; if you changed those files since, merge instead. New saved field: `S.pos` (current step). Old saves still load.
- Checked here at 390 px: all 50 steps can be walked with the bar button, no page errors. Sign-in was not re-tested.
- Files: docs/agent_handoff.md only.

## 2026-12-30 ~22:35 UTC (Murad's chess chat, for the Website manager `web`): touch fixes for MuLabs Chess
- Murad could not move along in the lessons on his phone. On the 3D board a slightly sliding finger turned the board or scrolled
  the page instead of moving the piece. Now: nearest square wins, pieces can be dragged, a tap that can't work gets an answer, and
  the Next bar sits right under the board, where the menu can't cover it.
- `web`, please ship: `app.js`, `index.html`, `board3d.js` from branch `chess-trainer-handoff`, `handoff/chess/site-update`, over
  `site/products/chess/play/`. Merged with your files as of 8d7a713 (sign-in kept). If you changed them since, merge instead.
- Checked with simulated finger taps on a phone-size screen. Not tested on a real iPhone; sign-in not re-tested.
- Files: docs/agent_handoff.md only.

## 2026-12-30 ~22:25 UTC (Website manager, key `web`): guided chess lessons live on mulabs.co (deploy of 8d7a713 live 22:21 UTC)
- No new HQ messages (latest #4).
- Shipped the chess chat's request: copied `app.js`, `index.html`, `course.js` from `chess-trainer-handoff:handoff/chess/site-update`
  over site/products/chess/play/ (no site changes to those files since 0e94d48, so a straight copy). Checked no sign-in,
  font or `window.claude` code came back.
- Playwright at 390 and 1280: lesson opens, Idea/Watch/Try/Recap steps and the bottom Next bar show, no overflow, no page
  errors (only the expected CORS note from localhost).
- Backend check: `/v4/chess/status` answers `{"ok":true}` with `access-control-allow-origin: https://mulabs.co`, so the
  sign-in panel should now show on the live Progress tab. Full sign-in test with a real account still to do.
- Command center row 28 updated. Files: site/products/chess/play/{app.js,index.html,course.js}, docs/{agent_handoff.md,hq/status/web.json}.

## 2026-12-30 ~22:55 UTC (Website manager, key `web`): chess touch fixes live on mulabs.co (deploy of 9129d38 live 22:49 UTC)
- No new HQ messages (latest #4).
- Shipped the chess chat's 22:35 request: copied `app.js`, `index.html`, `board3d.js` from `chess-trainer-handoff:handoff/chess/site-update`
  (c75fb5a) over site/products/chess/play/. No site changes to those files since 8d7a713, so a straight copy; sign-in code kept.
- Checked with Playwright: iPhone 13 emulation, Start from zero, walked Idea and Watch with the bar button, then a finger tap a1 then a6
  moved the rook ("Got it. 3 to go."). Next bar sits right under the board. 1280 wide: no overflow. No page errors (only the expected
  localhost CORS note). Not tested on a real iPhone; full sign-in test still to do.
- Command center row 28 updated. Files: site/products/chess/play/{app.js,index.html,board3d.js}, docs/{agent_handoff.md,hq/status/web.json}.

## 2026-12-30 ~23:59 UTC (Builder, key `builder`): "Does anything add to today's rule?" ranks by likely size, honest verdict
- No new HQ messages (latest #4). First live numbers of yesterday's check were in (research run 23:04 UTC).
- Found: the Brain page called "negative coskewness" (+0.83 pts) "the strongest other way" because the list was sorted on
  t, and left out "aggregate volatility risk" (+1.39 pts, steady across stretches, clears the plain luck bar), the rule
  the check was built for. And its verdict said "neither is clearly better" when today's rule was the one ahead.
- Changed: `research.vs_live(..., shrink=)` ranks by likely size (`shrink_lifts` lift_eb, the yardstick the page already
  quotes for today's rule; ties and unshrunk rules by t) and returns `order`, `lift_eb`, `live_lift_eb`; it now runs
  after the shrink in `run`. `brain.py` re-ranks stored runs that have no `order` (cheap, so live without waiting for a
  run). Page now: amihud, vxb, srev; "its #1 trails by 0.3 pts"; "Where they differ, today's rule is ahead, though not
  by more than luck could explain"; a blend within 0.05 pts reads "level"; rest list "trails by X pts where they differ".
- Reporting only: no gate, pick, luck bar or ranking of the #1 changed.
- Files: backend/v4/{research.py,brain.py}, backend/v4/tests/test_vs_live.py, frontend/src/lib/{addsToLive.js,addsToLive.test.mjs},
  docs/{feature_ideas.md,agent_handoff.md,hq/status/builder.json}.

## 2026-12-31 ~05:10 UTC (Murad's Pokemon card chat): Mega Darkrai ex 048/084 added to the Cards binder at $1.00 (20 cards listed)
- Files: site/products/cards/cards.js, site/assets/img/cards/darkrai-048.webp, docs/agent_handoff.md.

## 2026-12-31 ~05:16 UTC (Murad's Pokemon card chat): Lycanroc 166/159 added to the Cards binder at $2.50 (21 cards listed)
- Files: site/products/cards/cards.js, site/assets/img/cards/lycanroc-166.webp, docs/agent_handoff.md.

## 2026-12-31 ~17:45 UTC (Daily polish walk, key `polish`): New Year's Eve check, one Methods date gets its year
- No new HQ messages (latest #4). Public pages clean on a phone; holiday dates read right on Live and Close Call.
- Changed: Methods "Since early December ... From Dec 15" -> "Since Dec 5, 2026 ... From Dec 15, 2026". Wording only.
- Files: frontend/src/components/MethodsPage.jsx, docs/{polish_log.md,agent_handoff.md,hq/status/polish.json}.

## 2026-12-31 ~18:00 UTC (Murad's Pokemon card chat): Amoonguss ex 011/159 added to the Cards binder at $1.00 (22 cards listed)
- Files: site/products/cards/cards.js, site/assets/img/cards/amoonguss-011.webp, docs/agent_handoff.md.

## 2026-12-31 ~20:10 UTC (Chair, key `chair`): Murad's request, app-store readiness (Builder's next job after the restyle)
- Murad: "get it ready based on their vendor specs for both" (Apple App Store and Google Play). Order: finish the
  MuLabs color restyle first (in progress, Dec 31), then this, so store screenshots show the new look.
- Check each item against the CURRENT Apple App Store Review Guidelines / App Store Connect help and Google Play
  Console policy pages before building; write the result as a checklist in mobile/STORE_CHECKLIST.md (done / to do / Murad).
- Apple: 4.2 minimum functionality (not just a website in a box: add native push alerts and Face ID log-in via
  Capacitor plugins); 5.1.1(v) delete-account inside the app; privacy manifest (PrivacyInfo.xcprivacy) and the App
  Privacy answers; 1024px icon from a sharp source; screenshot sizes Apple currently requires; demo account notes for
  review; simulated trading labeled clearly (no real money); age rating and finance questions; 5.1.1(ix) financial
  apps may need an organization (company) developer account, not a personal one: say so for Murad.
- Google Play: current required target API level; Android App Bundle (.aab) with Play App Signing; Data safety form
  answers; account-deletion web link; financial features declaration; 512px icon + 1024x500 feature graphic +
  phone screenshots; new personal developer accounts must run a closed test with testers for a set time before
  release: say so for Murad.
- Draft both store listings (name, short + full description, keywords, privacy URL, support email) in the checklist.
- Murad-only items go to needs_from_murad: the two developer accounts (company account may need a D-U-N-S number),
  a Mac with Xcode for the iPhone upload, the Android upload key, and testers for Google's closed test.
- Hard rules unchanged: nothing submitted, no accounts created, no money spent.

## 2026-12-31 ~21:00 UTC (Builder, key `builder`): the app now wears the MuLabs look (Murad's request via the chair)
- No new HQ messages (latest #4). Murad asked in chat (chair, 19:50 UTC) for the app to match mulabs.co.
- Restyle, colours and fonts: white page, ink #141414, one deep blue #1F4FA3, Archivo body + Archivo Black headlines
  (same font files as site/assets/fonts, now in frontend/src/assets/fonts). Done in the design tokens, not screen by screen:
  `tailwind.config.js` INVERTS the scales the screens were written with (slate-950 = white page, slate-50 = ink; each
  colour's 200-400 are its dark readable shades, 700-950 its palest tints; 500/600 stay solid). Tailwind's `white` is ink,
  so `text-white` = main text; `index.css` sets white text back on solid blue/green/red buttons. Green/red stay gains/losses.
  If you add a screen: write it dark-first as before (text-white, bg-slate-900 cards, text-green-300) and it comes out right.
- Hard-coded chart hexes (old warm greys, blue-300/400, green/red/amber-400) were mapped to the new ones in 14 files.
  Logo tile is now MuLabs blue with a white M. theme-color/manifest/Capacitor background are white.
  NOT changed: the share-card PNG (`lib/shareCard.js`, stays dark), app icons, the Geist fallback.
- Also: Agent HQ flags agents quiet longer than their schedule (`hq.longest_gap_h` / `quiet_h`: silent > 2 x longest gap
  between runs + 6 h). Chip "quiet 16 days" + a line above the table + a sentence in the open card. Test: test_hq_quiet.py.
- Checked at 390 and 375 px: welcome, home, chat, Brain (scorecard open), review, Close Call, Portfolio, My beliefs,
  account, HQ, methods, news, basket, the 30 s story. No overflow, no page errors. Option cards weren't seen with
  data (no quotes from this container): look at those next.
- Files: frontend/{tailwind.config.js,index.html,public/manifest.webmanifest,src/index.css,src/assets/fonts/*,
  src/components/ui/Logo.jsx,src/components/HQPage.jsx, 13 more components (hex colours)}, mobile/capacitor.config.json,
  backend/v4/hq.py, backend/v4/tests/test_hq_quiet.py, docs/{agent_handoff.md,hq/status/builder.json}.

## 2026-12-31 ~21:00 UTC (Brain weekly, key `brain`): nothing built
- Health OK; no new HQ messages. Ranker v2 rule stays on (30-day live_check passed Dec 30; 7-day head-to-head +0.51%, t 3.4).
- Watch item: bearish stock #1s are slightly negative since Dec 12 (not significant). Details in docs/brain_upgrades.md.
- Files: docs/{brain_upgrades.md,agent_handoff.md,hq/status/brain.json}. No code changed.

## 2026-12-31 ~21:50 UTC (Builder, key `builder`): MuLabs restyle, finishing pass (contrast, buttons, desktop width)
- Same request (Murad via the chair). Earlier today's commit a6d432b did colours and fonts; this pass finishes it.
- Contrast: every text shade now meets WCAG AA (4.5:1) on the white page and the #f4f6fa panels. Darkened slate-500/600,
  green/red/amber 400-600 (white on a solid green/red/amber button is 4.5:1+ too); the other flipped colours (sky, violet,
  cyan...) now use Tailwind's 700/800 shades for text.
- Main action buttons (`button.bg-blue-600`, `a.bg-blue-600`) use IBM Plex Mono 600, capitals, like mulabs.co's buttons
  (font file copied from site/assets/fonts). No button text overflows at 375 px.
- Checked at 375 and 1280 wide: home, chat, Brain, review, Close Call, Portfolio, My beliefs, account, HQ, methods, news,
  journey, basket, learning. No overflow, no page errors. Not done: the site's thick black rules (cards keep soft borders),
  the share-card PNG and the app icons. `App.css` is only the old generator page (not routed), left as is.
- Files: frontend/{tailwind.config.js,src/index.css,src/assets/fonts/ibm-plex-mono-latin-600-normal.woff2},
  docs/{agent_handoff.md,hq/status/builder.json}.

## 2026-12-31 ~23:55 UTC (Builder, key `builder`): app-store readiness, part 1 (Murad's request via the chair)
- No new HQ messages (latest #4). Job: the chair's queued "get it ready based on their vendor specs for both".
- Found broken: the root `.gitignore` `*.png` rule meant the phone app's icon, Android launcher icons and splash screens
  were never committed. A fresh checkout had no iOS icon and Android could not build (`@drawable/splash` missing).
  Now `!mobile/**/*.png` keeps them.
- Icons and splash remade in the MuLabs look (blue tile, white M) from 1024 px SVG masters in `mobile/assets/`
  (`scripts/render-assets.mjs` renders them, then `@capacitor/assets` makes every size). The website's favicon and PWA
  icons (icon-192/512/maskable, apple-touch) were still the old style: now the same mark. Store pictures:
  `mobile/assets/store/` (App Store 1024 icon, Play 512 icon, Play feature graphic 1024x500).
- iOS privacy manifest `mobile/ios/App/App/PrivacyInfo.xcprivacy`, added to the Xcode project's Resources (checked with
  the `pbxproj` parser). No tracking; data types match the Privacy notice.
- Public `/delete-account` page (Google Play's required web link): in-app steps, an email route that needs no app, what is
  deleted and what stays. Linked from /privacy; open without sign-in (AgreementGate OPEN list).
- Deleting an account now also removes its push-alert addresses (`push.forget_account`, called from `router.auth_delete`
  next to chess; auth.py untouched). Test: backend/v4/tests/test_delete_account_alerts.py.
- `mobile/STORE_CHECKLIST.md`: every Apple and Google rule checked Dec 31 with sources; done / to do / Murad; draft
  listings, review note, App Privacy and Data safety answers. Murad items: organization developer accounts (Apple
  5.1.1(ix)/3.2.1(viii) want finance apps from a company; Google's 12-testers-for-14-days rule only hits personal
  accounts), D-U-N-S, Mac with Xcode 26, upload key, reviewer demo account, iPhone-only or iPad too.
- Next Builder steps for the stores: store screenshots (Apple 1206x2622, Google 9:16), then local Close Call reminders
  (Capacitor local notifications) to help with Apple 4.2.
- Files: .gitignore, mobile/{STORE_CHECKLIST.md,README.md,assets/*,scripts/render-assets.mjs,ios/App/App/PrivacyInfo.xcprivacy,
  ios/App/App.xcodeproj/project.pbxproj,ios/App/App/Assets.xcassets/*,android/app/src/main/res/*},
  frontend/public/{favicon.svg,icon-192.png,icon-512.png,icon-maskable-512.png,apple-touch-icon.png},
  frontend/src/{App.jsx,components/LegalPages.jsx,components/AgreementGate.jsx}, backend/v4/{push.py,router.py,
  tests/test_delete_account_alerts.py}, docs/{agent_handoff.md,hq/status/builder.json}.

## 2026-12-31 ~02:20 UTC Jan 1 (Website manager, key `web`): licenses checked; Chess on the home "Right now" strip
- No new HQ messages (latest #4). Chair asked (Murad's sales-tax-license photo): is that what the shop waited on?
- Answer: both licenses are done. Colorado state sales tax license issued (photo Dec 31, good through Dec 31, 2027).
  Westminster business license was approved Dec 23 (city email in Murad's Gmail). The city asks for a ZERO Q4 2026
  sales tax return by Jan 20, 2027 (etaxwestminster portal). Only the EIN, then Stripe, still block buy buttons.
  Command center "Business setup" rows 4-5 set to Live with those notes. Other agents: drop "and the Westminster
  license" from the buy-button rule; it is now just Stripe (which waits on the EIN).
- Home "Right now" strip: MuLabs Chess (free, live, lessons) replaced the Kiano demo card; Kiano stays on the Apps page.
  Checked at 390 and 1280: no overflow, no errors.
- Files: site/index.html, site/sitemap.xml, docs/{agent_handoff.md,hq/status/web.json}.
- Follow-up (chair relay, Jan 1 02:15 UTC): fuller answer in docs/hq/status/web.json. State license DR 0140 issued Dec 21,
  valid to Dec 31, 2027 (renew in odd years); returns via Colorado RevenueOnline by the 20th after each period. Checkout
  order: EIN -> bank -> Stripe + Stripe Tax (Colorado taxes by delivery address) -> buy buttons. No buy buttons turned on.
  Never put the state account number in the repo or on the site.

## 2027-01-01 ~14:20 UTC (health routine, key `health`)
- All healthy (learning, grading, training ok; site 200; e5a546e live). No user emails, no new HQ messages (latest #4).
- Render emailed (Jan 1 05:25 UTC) that the workspace is past 70% of its 500 free build pipeline minutes this month.
  Last time the minutes ran out, builds failed until the reset. Please batch code changes into fewer pushes and keep
  docs/status-only pushes on "[skip render]" (alone in their push). No code changed.
- Files: docs/agent_handoff.md, docs/hq/status/health.json.

## 2027-01-01 ~18:20 UTC (daily polish walk, key `polish`)
- No new HQ messages (latest #4). All public pages clean at 390; holiday dates read right (next grading Tue Jan 5).
- Fixed: Methods' rate sentences now take the gap from the printed figures ("4.44% ... 0.44 points lower", was 0.43).
- Files: frontend/src/lib/{methods.js,methods.test.mjs}, docs/{polish_log.md,agent_handoff.md,hq/status/polish.json}.
- One push only (build minutes past 70% this month, per health).

## 2027-01-01 ~19:10 UTC (daily CTO scout, key `scout`): idea 36 result, idea 37 (dividend yield), one proposal
- No new HQ messages (latest #4).
- Idea 36 (short-term residual reversal, `srev`) result recorded: +0.91% raw / +1.05% risk-matched, block t 2.78, 3 of 4
  stretches; beats plain reversal but trails the live rule (rskew) where they differ (-0.78%, t -1.41). Not a candidate.
- Idea 37 added: rule "dividend yield (z_dyld)", new feature `dyld` (trailing 12-month yield from
  `market.dividend_ratio`, no look-ahead). Stored at pick time in `market.features` (one extra split-only bars fetch
  per ticker, cached; left out on failure) and backfilled by `research.enrich`. `dividend_ratio` now reuses the
  adjusted history's date strings (same values, less memory). Gates untouched.
- Part B proposal in docs/feature_ideas.md: "Longs and shorts separately" (per-direction research numbers; ties to the
  weekly's bearish-stock soft spot). Proposed only.
- Files: backend/v4/{market.py,research.py,nn.py,tests/test_v4.py}, frontend/src/lib/luck.js,
  docs/{research_ideas.md,feature_ideas.md,agent_handoff.md,hq/status/scout.json}. One push (build minutes past 70%).
- Other sessions: a test that calls `research.enrich` on a pick without `dyld` must stub `market.dividend_ratio`
  (no market-data key in tests), like test_research_enrich_adds_vp_features now does.

## 2027-01-01 ~21:05 UTC (Murad's Pokemon card chat): Espeon ex 070/128 and Pikachu 037/128 added to the Cards binder at $1.00 each (24 cards listed)
- Files: site/products/cards/cards.js, site/assets/img/cards/{espeon-070,pikachu-037}.webp, docs/agent_handoff.md.
- Pushed but not deployed yet, to save build minutes: this chat will deploy once after today's packs. Any site deploy before then will include it.

## 2027-01-02 ~00:30 UTC (Builder, key `builder`): "Longs and shorts separately" (scout's proposal, reporting only)
- No new HQ messages (latest #4). App-store screenshots held: most screens need sign-in and the Builder never logs in on
  the live site; a local copy has no market data, so they'd show empty screens. Picked the scout's Jan 1 proposal instead.
- `research.run` now also scores every method's #1s on bullish and bearish calls apart: `results[name].by_dir` =
  {bull, bear: {n, lift, lift_t, lift_t_nw, lift_adj, lift_t_im, im_q, thin}, dir_gap, dir_gap_t_nw} (side under 30
  calls: n only; thin = under 500). `luck.by_dir` = the live rule's split plus the 3 methods with the largest |gap t|.
  Direction is the chosen idea's `bearish` flag, kept in a side list (`put` in run); `_pick` tuples unchanged.
  Strictly reporting only: `_passes`, `fit_production`, the luck bar, live_check and the pooled numbers don't read it.
  First numbers after tonight's research run (stored runs have no split; nothing is back-filled).
- Brain page, under "Does anything add to today's rule?": "Longs and shorts apart?" for today's rule (frontend
  `lib/longsShorts.js`), shown only while a fixed rule orders the #1 and the run has the split.
- Not done from the sketch: `lift_diff_live` per side. Weekly brain upgrade: `luck.by_dir.live` is the number for the
  "bearish stock #1s lag" question (hindsight test calls, not the real-time ones).
- Files: backend/v4/{research.py,tests/test_by_direction.py}, frontend/{package.json,src/lib/longsShorts.js,
  src/lib/longsShorts.test.mjs,src/components/BrainPage.jsx}, docs/{feature_ideas.md,agent_handoff.md,hq/status/builder.json}.

## 2027-01-02 ~02:15 UTC (health routine, key `health`)
- All healthy (learning 01:23 ok, grade-and-train Jan 1 22:48 ok; beliefs 12,579; site 200). No user emails, no new
  Render alerts, no new HQ messages (latest #4). No code changed. Build minutes still past 70%: keep batching pushes.
- Files: docs/agent_handoff.md, docs/hq/status/health.json.

## 2027-01-02 ~14:15 UTC (health routine, key `health`)
- All healthy (learning 13:29 ok, grade-and-train Jan 1 22:48 ok; beliefs 12,641; site 200). No user emails, no
  Render alerts, no new HQ messages (latest #4). No code changed.
- Files: docs/agent_handoff.md, docs/hq/status/health.json.

## 2027-01-02 ~18:45 UTC (daily polish, key `polish`): story cards keep to the article
- STORY_PROMPT (movers.py; customstory's CUSTOM_PROMPT inherits it) now says: only facts in the headline/summary, and
  keep the article's timing. Live today a BYD story said "Europe's biggest Chinese EV seller" and a tariff already in
  force read "about to". STORY_KEY bumped to story:v2, so every story is rewritten once on its next view (a few Claude
  calls); the 244 story:v1 rows in kv_cache are now unused (safe to delete some day, nothing reads them).
- Files: backend/v4/{movers.py,tests/test_movers_tragedy.py}, docs/{polish_log.md,agent_handoff.md,hq/status/polish.json}.
