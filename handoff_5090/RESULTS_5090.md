# RTX 5090 results (12/14 evening -> 12/15 11:00)

Running PLAN_5090.md (b6d04e2, then 7c006c8 at 21:05: course re-mapped to **Qualify1214**, SHIFT condition, deadline 13:00).
Interim — updated every ~2 h. Everything before 21:05 was selected on the OLD course Qualify1213 (second table).

## Current recommendation
<!-- REC -->
- Interim (21:20): no verdict on the NEW course yet — the 91 baseline and the candidates are being re-evaluated on Qualify1214
  (select.sh 7c006c8). On the OLD course Qualify1213 the only passing checkpoint was **204@150M** (symmetric, plan a_brake 5.0);
  the team's 132@101M is being evaluated on Qualify1214 next to it.
<!-- /REC -->

## Qualify1214 (current course): all checkpoints vs 91 (select.sh, seed 41; cell = finished/32 and paired median 5-lap delta vs 91 in s, negative = faster)
<!-- TABLE14 -->
| checkpoint | gate | worst d (s) |  | UNSEEN % |
|---|---|---|---|
| 91_250M (base) | - | - |  | 91.5 |
<!-- /TABLE14 -->

## Qualify1213 (old course, before the 21:00 re-map), same format
<!-- TABLE -->
| checkpoint | gate | worst d (s) | L05_b53 | L05_b46 | S05r42 | S05r44 | S06r42 | S06r44 | S06r42_b46 | LOWG | GRID | FRESH | UNSEEN % |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 91_250M (base) | - | - | 32/32 76.84s | 32/32 76.85s | 32/32 77.27s | 32/32 76.25s | 32/32 76.00s | 32/32 75.06s | 32/32 76.03s | 11/32 96.56s | 32/32 76.54s | 32/32 72.86s | 91.5 |
| 204_150M | PASS | -1.73 | 32/32 -2.28 | 32/32 -2.33 | 32/32 -1.78 | 32/32 -1.81 | 32/32 -1.96 | 32/32 -1.90 | 32/32 -2.14 | 30/32 -1.73 | 32/32 -2.33 | 32/32 -1.68 | 96.0 |
| 202_150M | fail | -2.35 | 32/32 -2.99 | 32/32 -2.95 | 32/32 -2.90 | 32/32 -2.71 | 32/32 -3.19 | 32/32 -2.85 | 32/32 -3.18 | 17/32 -2.35 | 32/32 -2.99 | 32/32 -2.69 | 87.5 |
| 201_150M | fail | -2.19 | 32/32 -2.86 | 32/32 -2.79 | 32/32 -2.68 | 32/32 -2.53 | 32/32 -2.84 | 32/32 -2.60 | 32/32 -2.85 | 13/32 -2.19 | 32/32 -2.83 | 32/32 -1.96 | 78.1 |
| 201_101M | fail | -2.14 | 32/32 -2.50 | 32/32 -2.49 | 32/32 -2.23 | 32/32 -2.15 | 32/32 -2.33 | 32/32 -2.14 | 32/32 -2.35 | 26/32 -2.48 | 32/32 -2.45 | 32/32 -1.64 | 85.3 |
| 202_101M | fail | -1.90 | 32/32 -2.26 | 32/32 -2.18 | 32/32 -2.20 | 32/32 -2.13 | 32/32 -2.54 | 32/32 -2.34 | 32/32 -2.46 | 23/32 -1.90 | 32/32 -2.23 | 32/32 -2.31 | 82.1 |
| 203_101M | fail | -1.76 | 32/32 -2.48 | 32/32 -2.41 | 32/32 -2.45 | 32/32 -2.30 | 32/32 -2.80 | 32/32 -2.45 | 32/32 -2.73 | 3/32 -1.76 | 32/32 -2.49 | 32/32 -1.45 | 79.5 |
| 201_50M | fail | -1.66 | 32/32 -2.03 | 32/32 -1.98 | 32/32 -1.80 | 32/32 -1.69 | 32/32 -1.75 | 32/32 -1.66 | 32/32 -1.83 | 18/32 -2.44 | 32/32 -1.99 | 32/32 -1.18 | 83.5 |
| s202_a3 | fail | -1.58 | 32/32 -2.26 | 32/32 -2.19 | 32/32 -2.15 | 32/32 -2.08 | 32/32 -2.46 | 32/32 -2.26 | 32/32 -2.43 | 17/32 -1.58 | 32/32 -2.26 | 32/32 -2.15 | 83.9 |
| 203_50M | fail | -1.30 | 32/32 -1.95 | 32/32 -1.93 | 32/32 -1.65 | 32/32 -1.69 | 32/32 -1.88 | 32/32 -1.78 | 32/32 -1.89 | 25/32 -1.30 | 32/32 -2.00 | 30/32 -1.11 | 91.1 |
| 203_150M | fail | -0.78 | 32/32 -2.35 | 32/32 -2.34 | 32/32 -2.25 | 32/32 -2.09 | 32/32 -2.64 | 32/32 -2.34 | 32/32 -2.64 | 24/32 -0.78 | 32/32 -2.33 | 32/32 -1.76 | 81.2 |
| 209_50M | fail | -0.78 | 32/32 -1.14 | 32/32 -1.08 | 32/32 -1.00 | 32/32 -0.86 | 32/32 -1.33 | 32/32 -1.10 | 32/32 -1.25 | 3/32 -0.78 | 32/32 -1.08 | 13/32 -0.78 | None |
| 204_50M | fail | -0.51 | 32/32 -0.60 | 32/32 -0.54 | 32/32 -0.58 | 32/32 -0.55 | 32/32 -0.73 | 32/32 -0.61 | 32/32 -0.70 | 20/32 -0.51 | 32/32 -0.56 | 32/32 -0.56 | 85.7 |
| 207_101M | fail | -0.29 | 32/32 -1.73 | 32/32 -1.65 | 32/32 -1.60 | 32/32 -1.59 | 32/32 -1.88 | 32/32 -1.79 | 32/32 -1.88 | 13/32 -0.29 | 32/32 -1.78 | 32/32 -1.26 | 84.8 |
| 202_50M | fail | -0.13 | 32/32 -1.04 | 32/32 -1.03 | 32/32 -0.99 | 32/32 -0.96 | 32/32 -1.28 | 32/32 -1.20 | 32/32 -1.30 | 9/32 -0.13 | 32/32 -1.06 | 32/32 -0.98 | 86.6 |
| 207_50M | fail | -0.04 | 32/32 -0.71 | 32/32 -0.71 | 32/32 -0.78 | 32/32 -0.71 | 32/32 -0.94 | 32/32 -0.88 | 32/32 -0.94 | 24/32 -0.04 | 32/32 -0.65 | 32/32 -0.73 | 90.6 |
| 204_101M | fail | +0.56 | 32/32 -0.74 | 32/32 -0.66 | 32/32 -0.53 | 32/32 -0.53 | 32/32 -0.86 | 32/32 -0.86 | 32/32 -0.88 | 24/32 +0.56 | 32/32 -0.74 | 32/32 -0.94 | 84.4 |
<!-- /TABLE -->

## Runs (all continue from 91@250M unless noted; 16384 envs, 1.5e8 steps, loadx_brake U[0.4, 1.0], Qualify1213 x40 unless noted)
| IDX | physics | plan a_brake | seed | other |
|---|---|---|---|---|
| 201 | L-only (`sim_override_1214_brake`) | 5.5 | 2 | |
| 202 | symmetric (`..._brake_sym`) | 5.5 | 2 | |
| 203 | L-only (`..._brake_p50`) | 5.0 | 2 | |
| 204 | symmetric (`..._brake_sym_p50`) | 5.0 | 2 | |
| 207 | L-only | 5.0 | 2 | Qualify1213 x20 (`TRAIN=qspec13x20`) |
| 209 / 210 | L-only | 5.5 | 2 | anchor `bc_ref=start`, bc 1.0 / 4.0 |
| 211 | symmetric | 5.0 | 3 | second seed of 204 |
| 212 | symmetric | 5.0 | 4 | continues 204@150M for 1e8 |
| s201_a3 / s202_a3 / s212_a4 | soups (weight averages) of 201 / 202 / both | 5.5 | - | `soup.py` |
(205 / 206 / 208 queued then dropped, see the log; 298 / 299 = smoke tests.)

## Setup
- venv `~/venv/f1-5090`: Python 3.11, torch 2.11.0+cu128, numpy 1.26.4, scipy 1.13.1 (plan versions), RTX 5090 (12, 0), 32 CPU threads.
- Smoke test 299 (3M, old loadx 0.8): passed (940 tracks, 7 eval sets, history 240, 11.1 GB peak). Baseline line for 91:
  `eval 92.8% 106.4s | worst 92.8% 117.2s | short 87.5% 23.4s | qualify 66.7% 28.7s | style 93.8% 28.4s | race 96.7% 28.8s | race_worst 100.0% 34.9s`
  vs the 5060 Ti: worst 118.5 s, short 90.6 %, qualify 100 %, style 96.4 %. Lap times match within 1.3 s per run; the
  completion differences are 1-3 episodes on small sets (qualify = 6 episodes) — GPU float differences flip borderline
  episodes. The CPU selection (select.sh 91) is the binding check, see below.
- Push permission on roal22377-sys/Autonomous-Driving-2026: yes.
- select.sh 91 (CPU, ~5 min + UNSEEN): L05_b53 32/32 76.84 s, S05r44 32/32 76.25 s (5060 Ti: 76.8 / 76.2, 32/32), LOWG 11/32
  (5060 Ti 10/32), FRESH 32/32 72.86 s, UNSEEN ALL 91.5 % -> the setup is equivalent.

## Decision log
- 19:22 start 201 (L-only, plan 5.5, seed 2) and 202 (symmetric, plan 5.5, seed 2) with loadx_brake U[0.4, 1.0] (b6d04e2), 16384 envs each.
  watch_carlogs.sh started (CARNEXT = ~/Research/ad_carnext). select.sh 91 baseline started.
- 19:30 GPU: each run reserves 12.0 GB (peak 11.1 GB allocated) -> 2 runs = 25.1 GB of 32.6 GB; a third 16384-env run does
  not fit. Two runs together give 104 k steps/s each (one alone ~215 k) -> the GPU is saturated with two, so 203 / 204 wait for a
  slot (queue_5090.sh starts the next queued run when one ends; ~30 min per 150M run incl. evals). select.sh pollers started for
  201 202 (plan 5.5) and 203 204 (PLAN=50), TH=2 (same thread count as the 91 baseline).
- 19:40 201@50M: faster than 91 in every condition (worst paired median -1.66 s, L05 -2.03 s), LOWG 18/32 vs 11, FRESH 32/32
  -1.18 s, but UNSEEN 83.5 % vs 91.5 % (16 failed courses vs 10; the 6 new ones are style tracks Ksty/Qsty/Rsty) -> fails the
  gate. 50M after the plan change 4.5 -> 5.5 (the preview observation changed); wait for 101M / 150M before judging the recipe.
- 19:43 202@50M (symmetric): -0.96..-1.30 s in the 9 car conditions (half of 201's gain), LOWG 9/32 (< 91's 11), UNSEEN 86.6 %
  -> fails. At 50M L-only (201) beats symmetric (202) in pace (-2.0 vs -1.0 s) and LOWG (18 vs 9). Both lose UNSEEN with plan 5.5.
- 19:51 201@101M: -2.14..-2.50 s in all 9 car conditions, LOWG 26/32 (91: 11), FRESH -1.64 s, UNSEEN 85.3 % (13 failed courses)
  -> still fails only on UNSEEN. Note: UNSEEN 2-lap time is only 0.33 s faster than 91 (28.94 vs 29.27 s) while Qualify1213 is
  2.5 s faster per 5 laps -> the gain is course-specific (Qualify1213 x40); generalisation is the open problem.
  Diagnostic started: 201@101M on UNSEEN without braking understeer (loadx 1.0), to separate "late braking + understeer" from
  "plan 5.5 / course overfit". (car branch note: c1e8954 says the Qualify1202 wall variants never moved — not used by our selection.)
- 19:55 Diagnostic: 201@101M UNSEEN without braking understeer = 89.7 % (vs 85.3 % with L05) -> about half of the UNSEEN loss is
  late braking + understeer on unknown corners, the rest is course generalisation (q1202 family 75 % in both; 91: 85 %).
  202@101M: -1.90..-2.54 s, LOWG 23/32, UNSEEN 82.1 % (down from 86.6 % at 50M) -> fails.
  Prepared data/qspec13x20 (symlinks; Qualify1213 x20 instead of x40, real family 364 tracks) for a generalisation test
  (PLAN section 6 allows x20 / x80).
- 19:58 queued 205 = 201's recipe (L-only, plan 5.5, seed 2) with TRAIN=qspec13x20 (Qualify1213 x20): paired test of whether a
  smaller Qualify share recovers UNSEEN without losing the Qualify1213 pace.
- 20:01 201@150M: fastest so far (-2.53..-2.86 s in the car conditions) but LOWG 13/32 (from 26 at 101M) and UNSEEN 78.1 %
  (85.3 % at 101M) -> more training on the x40 line overfits Qualify1213 (same pattern as run 131). Keep comparing all
  checkpoints; 205 (x20) tests the share directly.
- 20:03 202@150M: -2.71..-3.19 s, LOWG 17/32, FRESH -2.69 s, UNSEEN 87.5 % -> closest so far, fails UNSEEN by 4 points.
  UNSEEN moves +-4 points between checkpoints of one run (202: 86.6 / 82.1 / 87.5; 201: 83.5 / 85.3 / 78.1) -> treat a single
  pass with suspicion; finalists get the fresh-seed check (SEL_SEED=51). Queued 206 = 202's recipe (symmetric, plan 5.5, seed 2)
  with x20, paired with 202.
- 20:19 203@50M (L-only, plan 5.0): UNSEEN 91.1 % (204/224, one trial short of 91's 205), pace -1.65..-2.00 s (= 201@50M),
  LOWG 25/32, but FRESH 30/32 (2 crashes, laps 3 and 5) -> fails FRESH by 2. 204@50M (symmetric, plan 5.0): only -0.5..-0.7 s,
  UNSEEN 85.7 %, LOWG 20/32.
  Decision: plan 5.0 recovers UNSEEN for the L-only physics at the same pace (91.1 vs 83.5 % at 50M); no gain for symmetric.
  205 / 206 (plan 5.5 x20) were removed from the queue before starting. New queue: 207 = 203's recipe with x20 (paired with
  203), 208 = 203's recipe seed 3.
- 20:25 203@101M: UNSEEN 79.5 %, LOWG 3/32 (from 91.1 % / 25 at 50M), pace -2.30..-2.80 s -> plan 5.0 alone does not fix it.
  Pattern over 8 checkpoints: UNSEEN and LOWG swing widely from one checkpoint to the next (LOWG 25 -> 3, UNSEEN 91 -> 80) while
  the pace improves steadily -> the policy oscillates in the tails during the continued PPO. Remedy to test without training:
  weight averaging of checkpoints from the same start (model soup; pi averaged, phi frozen and identical — checked in soup.py).
  Built s202_a3 = mean(202@50/101/150M), s201_a3 = mean(201@50/101/150M), s212_a4 = mean(201@101/150M + 202@101/150M), all plan 5.5;
  select.sh on them (PLAN 55).
- 20:35 Diagnostic: 91 itself with plan 5.5 / 5.0 preview on UNSEEN = 91.5 % / 90.6 % (= its own 91.5 %) -> the plan value is not
  what costs UNSEEN; the drift of the continued policy is. Added an optional anchor to train_rma_gpu.py: `bc_ref=start` = BC
  toward the frozen start policy (91, obs + z) instead of the old 39w60 IL actor (default unchanged; smoke-tested as 298).
  Queued 209 / 210 = 201's recipe + anchor bc 1.0 / 4.0 (paired with 201). 208 (seed 3 of 203) stopped after 30 s to free the slot.
  Soups (s202_a3: UNSEEN 83.9 %) do not help.
- 20:38 **204@150M PASSES** (symmetric, plan 5.0, seed 2): all 10 conditions 32/32 (LOWG 30/32 vs 11), UNSEEN 96.0 % (215/224),
  paired median -1.78..-2.33 s in the car conditions (worst = LOWG -1.73 s, n 11), FRESH -1.68 s. Its 50M / 101M checkpoints
  were weak (-0.5 s, UNSEEN 85 %), so this may be partly luck -> fresh-seed check (SEL_SEED 51) started; queued 211 = same recipe
  seed 3 and 212 = continue 204@150M for 1e8 (seed 4) ahead of 210. 203@150M: UNSEEN 81.2 %, LOWG 24 -> fails.
- 20:50 Real-entry replays (closed loop from the car's hairpin entries, L-only 0.5): 91 = 1941 min speed 1.59 m/s, 0/26 wall;
  2045 1.72 m/s, 0/25. 204@150M = 1941 1.57 m/s, 0/26; 2045 1.67 m/s, **1/25 wall** -> about equal, one extra contact to watch.
- 21:00 207@50M / 101M (L-only, plan 5.0, Qualify x20): UNSEEN 90.6 % / 84.8 %, pace only -0.04 / -0.29 s worst -> the smaller
  share does not stop the drift either (and costs pace). Fresh-seed (51) re-run of 91: 32/32, 76.83 s L05 (= seed 41).
  Bug found in my use of select.sh: after the first checkpoint it cd's into src/f1tenth, so later RELATIVE checkpoint paths
  were taken for run names and never evaluated (204 fresh-seed check, soups s212 / s201) -> re-launched with absolute paths.
- 21:05 **Team update 7c006c8: course re-mapped to Qualify1214**, SHIFT condition, deadline 13:00 (interim 10:00), team best
  132@101M. Actions: stopped all selection pollers; old-course results moved to `sel5090_q13/` (+ `_s51`), UNSEEN files reused
  (style tracks, independent of the qualifying course); stopped 211 (it trained on qspec13b); 212 (continue 204@150M, 1e8,
  seed 4) started on qspec14b (new run_recipe default); queued 213 = continue 132@101M on qspec14b (L-only, plan 5.5,
  loadx U[0.4, 1.0], 1e8, seed 5). select.sh 91 re-run on Qualify1214. New single poller `poll_5090.sh` evaluates every
  checkpoint of 212 / 213 / 209 and the old candidates (132@101M, 204@150M, 202@150M, 201@101M, 203@50M) on Qualify1214;
  UNSEEN first, and a checkpoint whose UNSEEN is already below 91's skips the 5-lap conditions (it fails the gate anyway;
  saves CPU, which is now the bottleneck: 2 trainings make ~12 checkpoints / h, one selection takes ~8-10 min of all cores).
