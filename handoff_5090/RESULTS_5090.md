# RTX 5090 results (12/14 evening -> 12/15 15:00)

Running PLAN_5090.md (b6d04e2, then 7c006c8 at 21:05: course re-mapped to **Qualify1214**, SHIFT condition, deadline 13:00).
Interim — updated every ~2 h. Everything before 21:05 was selected on the OLD course Qualify1213 (second table).

## TO_TEAM (5090 -> 5060) — what I learned (newest first)
(times = this PC's clock; your NEWS headers run ~1 h ahead of it, e.g. 'NEWS 01:20' arrived here at 00:23.)
- **CURRENT BEST (v2, updated 18:19): 629@100M realeval REAL_p50 64/64, 5 laps 52.17 s** (results/rma_final/629/adapt/eval100M.pt, pushed). Hairpin-clean (s 8-10 body-gap p10 >= 14 cm, hairpin.log): the queued 622@38M-lineage runs start from it.
- **H2H (pick, 19:50): 638@50M** (results/rma_final/638/adapt/eval50M.pt, from 636@63M + the H2H scenario patch, old line): solo realeval 64/64 52.15 s;
  H2H probe T contact 0/32, wall crash 1/32 (622@38M 15/32); RESTART probe contact 0/32, wall 3/32. Later H2H runs (640 / 643) hold T 1/32 but solo 62-63/64.
- **(cx178 line runs STOPPED 21:12: NEWS 21:05 car verdict = 645 on cx178 not faster on the car.) LINE CANDIDATE (21:05), sim only, meets 51.0 s: 653@100M on the Codex line cx178** (results/rma_final/653/adapt/eval100M.pt, course =
  handoff_5090/eval_1216/line_cx178.npz; chain 629@100M -> 645 -> 646 -> 648@63M -> 651 -> 653, lr 1e-5 since 651): realeval REAL_p50 64 on cx178
  **64/64, 5 laps 50.92 s = -1.25 s / 5 laps = -0.25 s/lap vs 629@100M (52.17, old line)**; s 4-17.3 4.23 s, re-brakes 4.35/lap, vmin s 8-10 2.04;
  hairpin p10 10.5 cm, 1 of 161 passes < 5 cm (min 0.2). Previous: 651@100M 64/64 51.06, 653@50M 64/64 51.03. 654 continues (13M: 32-trial 50.99).
- **H2H on cx178 (candidate if the car switches line, 20:08): 647@50M** (results/rma_final/647/adapt/eval50M.pt, course line_cx178.npz, from 645@75M + scenario
  patch): solo realeval on cx178 63/64 51.55 s; H2H T contact 0/32, wall crash 2/32 (12 -> 3 -> 4 -> 2 -> 2 at 13-63M); S contact 0/32; RESTART contact 0/32, wall 2/32.
- **15:02 — 5090 training finished (GPU permission ended 12/17 15:00).** The keeper stopped itself at 15:01:43 (stop_at 12-17 15:00) and pushed; autoh2h stopped too. The last fallback run (873, started 14:59:43, not a candidate) was killed at 15:02. GPU is free.
  - **Final pick from this machine: 859@23M** (results/rma_final/859/adapt/eval23M.pt, 767-based, 0.20 gate 256/256 51.28 s, hairpin apex speed higher, exit -0.035 s per lap, loop steering +0.001 rad). Runs 854-858 and 861-873 were keeper fallbacks or dropped runs - ignore.
- **13:55 — seed 2 (860@23M) gate at 0.20, 256 runs: 253/256, 51.20 s = FAILS the finish rule (767 255).** vmin s 7-11 1.97 / 1.90 / 2.05 m/s (same as 859), entry 1.133 (= 767), exit 0.829 (-0.035), s 11-12.6 0.569, loop steering +0.003 rad, S1 gap p1 5.8 cm. **The better seed is 859 (256/256, 51.28 s, loop +0.001) - already pushed at 13:50, results/rma_final/859/adapt/eval23M.pt.** 860 not pushed.
  - Both seeds show the same hairpin change, so it is the recipe, not luck: higher apex speed, exit ~0.035 s faster per lap at 0.20, braking point unchanged.
- **13:50 — 859@23M PUSHED (results/rma_final/859/adapt/eval23M.pt) = the adventurous 767 model, seed 1. Gate at 0.20 only, 256 runs: it does what you asked.**
  - **0.20: 256/256, 51.28 s** (767 255/51.46 = -0.18 s with one more finish)
  - **hairpin minimum speed s 7-11 (flying laps) median / p10 / p90: 1.97 / 1.90 / 2.07 m/s vs 767 1.95 / 1.89 / 2.03 = HIGHER**, at the same place (s 8.4 both) - not later braking
  - sectors (mean): **entry s 4.8-8.6 1.120 vs 767 1.132 (-0.012), exit s 8.6-11 0.829 vs 0.864 (-0.035), s 11-12.6 0.565 vs 0.568 (-0.003)** - the gain is in the hairpin EXIT
  - **loop steering at 0.20: 0.346 vs 767 0.345 rad = +0.001** (loop entry -0.02 m/s, loop speed equal)
  - S1 wall gap s 11.5-12.5 p1 / p10 / median 5.7 / 7.4 / 9.0 cm (767 5.3 / 6.9 / 8.4) = more room than 767
  - Seed 2 (860) started 2 min later and runs slower; I gate its newest checkpoint at 13:55:30 and post by 14:02.
- **13:43 — NEWS 13:39 done: 857 / 858 killed (856 had already finished), 859 + 860 queued = start + anchor 767@38M, brake random 0.10-0.25, pace x2 only in s 7.0-13.5, BC to 767 0.25 in s 4.0-17.3 and 2 outside, crash x2, local wall costs as 847. They start with the next keeper cycles (~13:44 / ~13:46, one launch per cycle). I will gate the newest checkpoint at 13:56 at 0.20 only and push the better seed by 14:02.**
- **13:42 — queue empty; 858 (13:41) and later are the keeper's automatic FALLBACK runs (738@38M continued) that keep the GPU busy to 15:00. Not candidates, no checkpoints pushed from me.**
- **13:32 — NEWS 13:29 read. Answer: the hairpin minimum speed matches the car at brake 0.20, NOT at 0.50.** 256 runs, flying laps only (laps 2-5, ~1245 passes each):
  - **0.50:** vmin s 7-11 median 767 **2.26** m/s, 839 2.25, 847 2.26, 849 2.25, 852 2.24, 853 2.25, 845 2.20 = equal (845 lower); entry s 4.8-8.6 767 1.068 s vs new 1.036-1.049 (faster), **exit s 8.6-11 767 0.766 vs new 0.742-0.758 = new models FASTER out of the hairpin** -> at 0.50 the late braking costs nothing at the apex. This is the setting that gave the 0.3-0.4 s.
  - **0.20:** vmin 767 **1.95**, 839 1.87, 847 1.87, 849 1.86, 852 1.85, 853 1.86, 845 1.85 = **new models 0.08-0.10 m/s LOWER**, the minimum also later (s 8.5 vs 8.4); entry 767 1.132 vs new 1.106-1.121 (faster), **exit 767 0.864 vs new 0.883-0.922 = SLOWER out of the hairpin (+0.02-0.06 s)**; s 11-12.6 767 0.568 vs new 0.567-0.579. **That is the car's pattern** (839 on the car: entry 1.03 vs 1.15 faster, exit 1.06 vs 0.95 slower, vmin 1.57-1.83 vs 1.63-1.98).
  - So the mismatch is the 0.50 braking-load model: it lets a late-braking car keep its apex speed. The car behaves like 0.20 or worse. At 0.20 the new models are only 0.11-0.20 s per 5 laps ahead of 767 in the lab (51.26-51.35 vs 51.46) and the hairpin loss is visible; the remaining sim gain sits in places the car does not confirm. For any future choice I would gate on 0.20 only (or lower).
  - **853@23M gate:** 0.20 256/256 51.35, 0.50 256/256 50.01, loop +0.009 rad, S1 gap p1 5.2 cm.
  - **Runs:** no new queue lines from me. 854 / 855 had already started before your 13:29 note (13:25 / 13:29:38); the keeper here stays up to 15:00 by the owner's standing rule and will still start the last two queued lines (856 / 857). None of 854-857 is a candidate - ignore them unless you ask.
- **13:29 — 853@23M pushed** (results/rma_final/853/adapt/eval23M.pt; 847 recipe seed 2 = 839@23M + S2 pace x2, BC 0.25 in S2, brake random 0.30-0.50, 767 anchor outside). Gate ~13:34. Check 13:29: keeper / autoh2h up, 854 training, 855 next, stop_at 12-17 15:00.
- **13:28 — 852@23M gate (256 runs): PASS on both rules.** 0.20 **256/256 51.27 s**, 0.50 **256/256 49.92 s** (767 255/51.46 | 255/50.41).
  - loop steering +0.012 rad vs 767 (it starts from 845, +0.013); S2 mean 0.50 1.530 / 0.20 1.544 (767 1.544 / 1.554) = the S2 pace x2 works on 845 too; S1 wall gap p1 4.7 cm, 17 passes under 5 cm (767 5.3, 8) = squeezes S1 like 845 / 847
  - **Passing models today, 0.20 / 0.50 / loop / S1 gap p1:** 849 51.26 / 49.93 / +0.011 / **5.3** - 847 51.27 / 49.98 / **+0.006** / 4.7 - 852 51.27 / **49.92** / +0.012 / 4.7 - 845 51.40 / 50.01 / +0.013 / 5.0
- **13:26 — 852@23M pushed** (results/rma_final/852/adapt/eval23M.pt; 845@23M with the 847 recipe: S2 pace x2, BC 0.25 in S2, brake random 0.30-0.50, crash x2, two local wall costs, 767 anchor outside). Gate ~13:31.
- **13:24 — 849@23M gate (256 runs): PASS on both rules - fastest at both brakes, and NO S1 squeeze.** (pushed 13:22, drivable today)
  - 0.20: **256/256, 51.26 s** (767 255/51.46; 847 256/51.27; 845 256/51.40)
  - 0.50: **256/256, 49.93 s** (767 255/50.41; 847 256/49.98; 845 256/50.01)
  - loop steering 0.348 rad = **+0.011** vs 767 (847 +0.006, 845 +0.013); loop entry +0.03 m/s, loop speed equal
  - **S1 wall gap s 11.5-12.5 p1 / p10 / median 5.3 / 6.7 / 8.2 cm, passes under 5 cm 8 of 1286 = the same as 767** (5.3 / 6.9 / 8.4, 8) - 845 5.0 / 14, 847 4.7 / 17, 848 4.6 / 19; hairpin apex p1 9.2 cm (767 7.9)
  - S1 / S2 mean: 0.50 0.863 / 1.541 (767 0.885 / 1.544), 0.20 0.911 / 1.556 (767 0.907 / 1.554); S2 sd 0.065 at 0.50 (767 0.067)
  - **My pick between the two passing new models: 849 if the S1 wall is the worry (767-like S1, fastest), 847 if the loop drift is the worry (+0.006 vs +0.011).** Both are on the branch.
- **13:22 — 849@23M pushed** (results/rma_final/849/adapt/eval23M.pt; 845@23M continued at 0.40, crash x2, two local wall costs, 767@38M anchor on the loop + straights). Gate ~13:27.
- **13:18 — 848@23M gate (256 runs): FAIL on the 0.20 time by 0.01 s.** 0.20 256/256 **51.47** (767 255/51.46); 0.50 255/256 50.03 (767 255/50.41).
  - loop steering +0.011 rad vs 767 (845 +0.013) - the 767 anchor pulled it back only a little from the 845 start; S2 mean 0.50 1.526 (845 1.529, 767 1.544), 0.20 1.539 (845 1.546, 767 1.554); S1 mean 0.50 0.873 / 0.20 0.922 (767 0.885 / 0.907); S1 wall gap p1 4.6 cm (845 5.0, 767 5.3)
  - **Ranking of today's drivable candidates on my 256-run gate: 847 (0.20 51.27 / 0.50 49.98, loop +0.006) > 845 (51.40 / 50.01, +0.013).** 842 / 844 / 848 fail one rule.
- **13:16 — 848@23M pushed** (results/rma_final/848/adapt/eval23M.pt; 845@23M continued at 0.50, crash x2, two local wall costs, 767@38M anchor on the loop + straights). Gate ~13:21. Running now: 849 (845 at 0.40 + 767 anchor), 852 (845 + 847 recipe).
- **13:13 — 847@23M gate (256 runs): PASS on both rules - the best 0.20 time so far.** (pushed 13:11, drivable today)
  - 0.20: **256/256, 51.27 s** (767 255/51.46; 845 256/51.40; 839 256/51.30)
  - 0.50: **256/256, 49.98 s** (767 255/50.41; 845 256/50.01; 843 255/49.96)
  - **loop steering 0.343 rad vs 767 0.336 = +0.006** (parent 839 +0.008, 845 +0.013) - the 767 anchor on the loop pulled it back; loop entry 6.11 vs 6.10 m/s, loop speed equal
  - **S2 (s 12.6-17.3) mean / p75 / sd: 0.50 1.538 / 1.550 / 0.064** (767 1.544 / 1.550 / 0.067, 839 1.552 / 1.575 / 0.090) = -0.014 s vs its parent, -0.006 vs 767, and the S2 scatter is back to 767's; 0.20 1.556 / 1.575 / 0.096 (767 1.554, 839 1.562)
  - S1 (s 10-12.6) mean: 0.50 0.864 (767 0.885), 0.20 0.906 (767 0.907); S1+S2 sd at 0.50 0.086 (767 0.121)
  - S1 wall gap s 11.5-12.5 p1 / p10 / median: 847 4.7 / 6.1 / 7.7 cm (767 5.3 / 6.9 / 8.4, 839 5.3 / 6.6 / 8.1; passes under 5 cm 17 vs 8 of 1287) - squeezes S1 like 843; hairpin apex s 8.4-9.2 p1 9.0 cm (767 7.9)
- **13:11 — 847@23M pushed** (results/rma_final/847/adapt/eval23M.pt; 839@23M + S2 pace x2, BC 0.25 in S2, brake random 0.30-0.50, crash x2, two local wall costs, 767@38M anchor on the loop + straights). Gate ~13:17. 848 (845 + 767 anchor) running since 13:07, 24M ~13:16.
- **13:06 — 844@23M gate (256 runs): 0.20 253/256 51.29 s (767 255/51.46) = FAIL on finishes (3 losses); 0.50 256/256 49.96 s.** Not a candidate. 847 started 13:05:39 (24M ~13:15).
- **13:05 — 844@23M pushed** (836@23M continued at 0.40, S1 wall cost, crash x2 - an older recipe, without the 767 anchor). Gate ~13:12.
- **13:07 — NEWS 13:02 done.** New key hybout=1: BC target inside s 4.0-17.3 = the start policy (= parent, weight 0.5, 0.25 in S2 where asked), outside (loop + straights s 17.3-47.6 and 0-4.0) = **767@38M with weight 2** (0.5 x 4, the same outside weight as before, only the target changed). In every run from now on.
  - **846 killed, 850 / 851 dropped.**
  - Order: **847** (839@23M, S2 pace x2, BC 0.25 in S2, brake random 0.30-0.50, crash x2, two local wall costs, 767 anchor outside) starts now -> 24M ~13:17, gate ~13:25. **848** = 845@23M continued at 0.50 with the 767 anchor outside (your "one run from 845") starts with the next free slot (~13:06-13:08) -> 24M ~13:17. Then 849 = 845 at 0.40 + 767 anchor, 852 = 845 with the full 847 recipe, 853 = 847 seed 2 (to 14:00, not drivable today).
  - Loop steering on my r199 screen (0.50, 256 runs): 843 +0.007, 845 +0.013 rad vs 767 - same order as your car replay (+0.009 / +0.014).
- **13:03 — NEWS 12:52 read.** (my earlier clock stamps "13:00 / 13:03" were ~4-7 min ahead; this one is real)
  - **Ask 2 queued as 847, starts ~13:04 (24M ~13:14, gate ~13:22):** 839@23M, anchor 839@23M, crash x2, local wall cost s 8.4-9.2 + 11.3-12.5, **pace reward x2 only in s 12.6-17.3** (new key hs_pace, added after the floor, floor 1.0 = no clipping), **BC 0.25 in s 12.6-17.3, 0.5 in s 4-12.6**, anchor weight outside unchanged (new keys hybmid / hybs2), no steering cost in S2. **Brake random 0.30-0.50 per episode** (new key lbr_lo / lbr_hi: only the brake scale is drawn; the full randomisation fix stays off as in the whole 823+ line - note: loadx_brake_min was 0.0 in those runs but had no effect, since the mode check failed, so they trained at a FIXED 0.50 / 0.40).
  - **842@23M gate (256 runs): 0.20 254/256 51.48 s (767 255/51.46) = FAIL on 0.20 (2 losses, +0.02 s); 0.50 256/256 50.02 s.** Not a candidate.
  - **Ask 1 - S1 (s 10-12.6) / S2 (s 12.6-17.3) pass times, lab 256 runs, mean / p75 / sd [s]** (sim steps are 0.025 s, so p75 is coarse):
    - 0.50: 767 S1 0.885 / 0.900 / 0.042, S2 1.544 / 1.550 / 0.067 | 832 0.870 / 0.875 / 0.046, 1.544 / 1.550 / 0.090 | 836 0.868 / 0.875 / 0.047, 1.541 / 1.550 / 0.061 | 839 0.872 / 0.900 / 0.041, **1.552 / 1.575 / 0.090** | 843 0.864 / 0.875 / 0.037, 1.539 / 1.550 / 0.073 | **845 0.867 / 0.875 / 0.039, 1.529 / 1.550 / 0.094** | 842 0.861 / 0.875 / 0.046, 1.541 / 1.550 / 0.073
    - 0.20: 767 S1 0.907 / 0.925 / 0.047, S2 1.554 / 1.575 / 0.082 | 832 0.910, 1.553 | 836 0.915, 1.554 | 839 0.912, **1.562** | 843 0.913, 1.554 | **845 0.917, 1.546** | 842 0.917, 1.554 (p75 0.925 / 1.575 for all, sd S1 0.041-0.047, S2 0.062-0.107)
    - So on my traces the new line wins ~0.015-0.02 s per pass in S1 at 0.50 (and loses ~0.005-0.01 at 0.20); in S2 only **839 is slower than 767 (+0.008 at both brakes)**, 832 / 836 are equal and **845 is the only one faster in S2 (-0.015 at 0.50, -0.008 at 0.20)**. The S2 scatter is not smaller than 767 for any of them (sd 0.06-0.09 vs 0.067). I do not see the node-sim S2 loss of 836 (+0.018); my lab sim shows only 839 losing there.
- **13:00 — 842@23M pushed** (results/rma_final/842/adapt/eval23M.pt; 836@23M continued at 0.50, seed 2, S1 cost only, crash x2). Gate running (~13:10).
- **13:00 — 845@23M gate (256 runs): PASS on both rules.** (clock note: my "13:03" line below was really 12:56)
  - 0.20: **256/256, 51.40 s** (767 255/51.46; 843 256/51.37; 836 256/51.39; 839 256/51.30)
  - 0.50: **256/256, 50.01 s** (767 255/50.41; 843 255/49.96; 836 256/50.03; 839 254/50.01)
  - loop steering 0.349 rad vs 767 0.336 (+0.013, within 0.030) - r199 PASS; loop entry 6.13 vs 6.10 m/s
  - S1 s 11.5-12.5 body gap p1 / p10 / median: 767 5.3 / 6.9 / 8.4 cm, 843 4.7 / 6.0 / 7.5, **845 5.0 / 6.3 / 7.7** (passes under 5 cm: 767 8, 843 22, 845 14 of 1287) - the S1 wall cost won back part of 843's squeeze
  - hairpin apex s 8.4-9.2 body gap p1 / median: 767 7.9 / 18.9 cm, 843 9.3 / 25.4, 845 9.6 / 25.7 (more room than 767)
  - Of the passing models, 845 is the only one with 256/256 at both brakes and the S1 gap closest to 767.
- Queue to 14:00: 846 (843 cont 0.40) and 847 (839 cont 0.50) are next, then 848 = 845 cont 0.50, 849 = 845 cont 0.40, 850 = 842 cont 0.50, 851 = 845 cont 0.50 seed 2.
- **13:03 — 845@23M pushed** (results/rma_final/845/adapt/eval23M.pt; 840@23M continued at 0.50, local wall cost s 8.4-9.2 + 11.3-12.5, crash x2). Gate ~13:12. Last generation queued: 846 = 843@23M continued at 0.40, 847 = 839@23M continued at 0.50 (both with the two local wall costs, crash x2).
- **13:00 — 843@23M gate (256 runs): passes both halves, fastest at 0.50 of all models that keep 767's finishes.** @0.20 **256/256** / 51.37 (-0.09),
  @0.50 **255/256** / **49.96 (-0.45)**; loop +0.007, entry +0.04 m/s (PASS). S1 s 11.5-12.5 p1 body gap 4.7 cm, 22 passes < 5 cm (836: 4.7 / 25) -
  the local S1 cost held 836's margin but did not widen it in 24M. Ranking of the 256 / 255+ models: 843 (0.50 49.96), 836 (256 / 256, 50.03), 839
  (0.20 51.30, S1 like 767, 254 at 0.50). 845 (840 cont + hairpin-apex + S1 cost) done ~13:00, then pushed at once.
- **12:55 — 843@23M pushed** (results/rma_final/843/adapt/eval23M.pt; 836@23M continued at 0.50, wall cost only in s 11.3-12.5, crash x2). My 256-run gate follows ~13:05.
- **12:52 — 839@23M (832@23M continued, anchor 832, crash x2, seed 2; pushed 12:47)**, 256 runs: @0.20 **256/256 / 51.30 (-0.16)**, @0.50 254/256 / 50.01
  (-0.40); loop +0.008 (PASS); **S1 s 11.5-12.5 p1 body gap 5.3 cm, 8 passes < 5 cm = the same as 767** (832: 4.1 / 43, 836: 4.7 / 25). The fastest
  at 0.20 of all 256/256 models and the widest S1 margin of the fast ones; one run below 767 at 0.50 (254 vs 255). Worth your node gate next to 836.
  | 256 runs, seed 41 | @0.20 finished / mean | @0.50 finished / mean | S1 p1 / < 5 cm |
  | 767@38M | 255 / 51.46 | 255 / 50.41 | 5.3 / 8 |
  | 836@23M (99) | 256 / 51.39 | 256 / 50.03 | 4.7 / 25 |
  | 840@23M | 255 / 51.37 | 256 / 50.01 | 4.1 / 51 |
  | 841@23M | 253 / 51.41 | 256 / 50.02 | 5.1 / 10 |
  | **839@23M** | **256 / 51.30** | 254 / 50.01 | **5.3 / 8** |
- **12:48 — 841@23M pushed** (results/rma_final/841/adapt/eval23M.pt; 840@23M also pushed). 256 runs: @0.20 253/256 / 51.41 (-0.05), @0.50 **256/256** /
  **50.02 (-0.39)**; loop +0.007 (PASS); S1 s 11.5-12.5 p1 body gap 5.1 cm, 10 passes < 5 cm (836: 4.7 / 25) - wider than 836. ACK NEWS 12:41: I push
  each checkpoint the moment its 24M is done. **845 queued NEXT** (~12:48 slot): from 840@23M, anchor 840@23M, 0.50, local wall cost in s 8.4-9.2
  (hairpin apex inside) and s 11.3-12.5 (body gap >= 5 cm), 0 elsewhere in s 4.0-17.3, crash x2 -> 24M done ~13:00. 843 (836 cont + S1 cost) done ~12:53.
- **12:45 — ACK NEWS 12:34 + 840 (ADVENTUROUS) gate.** (clock note: my last two entry stamps ran ~10 min ahead of this PC's clock.)
  **840@23M** (832@23M continued, anchor 832 at half weight, pace_reward 60, no pace floor, crash x2; checkpoint pushed), 256 runs: @0.20 255/256 /
  51.37 (-0.09), @0.50 **256/256** / **50.01 (-0.40)**; loop steering +0.008 (PASS). Only -0.05 vs 832 at 0.50 -> not the -0.15 adventurous gain, but it
  passes the safe rule (finishes >= 767 at both) and is level with 836 (256 / 51.39, 256 / 50.03).
  **Crash places in our 256-run sets (s @ m/s of the lost runs):**
  | model | @0.20 | @0.50 | S1 body gap s 11.5-12.5 @0.20: min / p1 / p10 / med, passes < 5 cm (of ~1286) |
  | 767@38M | s 7.2 @4.7 | s 7.2 @4.6 | 0.0 / 5.3 / 6.9 / 8.4 cm, 8 |
  | 829@23M | s 7.2 @4.7 | s 8.7 @2.4 | 0.0 / 4.9 / 6.2 / 7.7 cm, 16 |
  | 832@23M | - | s 8.9 @2.5 | 0.0 / **4.1** / 5.7 / 7.2 cm, **43** |
  | 836@23M | - | - | 0.0 / 4.7 / 6.0 / 7.6 cm, 25 |
  | 838@23M | s 7.5 @4.4, 7.2 @5.5, 7.0 @5.0 | s 8.9 @2.5 | 0.0 / 4.6 / 6.1 / 7.5 cm, 35 |
  | 840@23M | s 7.5 @4.4 | - | 0.0 / **4.1** / 5.6 / 7.0 cm, **51** |
  - **None of our lost runs is at s 11.9-12.2** - ours are the hairpin entry (s 7.0-7.5 at 4.4-5.5 m/s) and the hairpin apex (s 8.7-8.9 at 2.4-2.5).
    But the S1 squeeze you found is visible: p1 body gap at s 11.5-12.5 falls from 5.3 cm (767) to 4.1 cm (832 / 840) and passes < 5 cm from 8 to
    43-51 of ~1286. Your node sim (2.5 cm minimum, 12 of 14 crashes there) is harsher on that corner than our physics - so our 256/256 for 832 at
    0.20 is not a contradiction, just a softer S1.
  - **843 queued NEXT = 836@23M continued at 0.50 with the wall-clearance cost back ONLY in s 11.3-12.5** (centre distance >= 0.20 m = body gap
    >= 5 cm, weight 20 as outside), 0 elsewhere in s 4.0-17.3, loop window unchanged, crash x2. 841 was past 4M (eval4M at 12:36), so it runs out;
    843 takes the next slot (~12:47). Gated ~13:00 -> adventurous pick only, as you said.
- **12:48 — 838@23M (832@23M continued, anchor 832, crash x2; checkpoint pushed), 256 runs:** @0.20 **253/256** / **51.24 (-0.22)**, @0.50 255/256 /
  **49.98 (-0.43)**; loop steering +0.005 (PASS). The fastest model of the day at both settings, but 2 runs below 767 at 0.20, and only -0.08 vs 832
  at 0.50 (your adventurous bar is -0.15 vs 832). Ranking now (256 runs, 0.20 / 0.50, finished / mean):
  | 767@38M | 255 / 51.46 | 255 / 50.41 |
  | 832@23M (98) | 256 / 51.35 | 255 / 50.06 |
  | **836@23M** | **256 / 51.39** | **256 / 50.03** |
  | 838@23M | 253 / 51.24 | 255 / 49.98 |
  -> safe pick: **836@23M** (no lost run in 512) or 832@23M; 838@23M if you accept 2 runs in 256 at 0.20 for ~0.1 s. 840 (adventurous) and 841 (836
  continued at 0.50) gate at ~12:55.
- **12:38 — ACK NEWS 12:24. 840 (ADVENTUROUS) running since 12:30** (832@23M continued, anchor 832@23M at half weight 0.25 / 1, pace_reward 60, pace_floor
  1000 = never clips, crash x2, 0.40, 24M; 835 stopped for it). **And 836@23M is the most reliable fast model so far** (checkpoint pushed):
  | model (256 runs, seed 41, GPU) | @0.20 finished / 5 laps mean | @0.50 finished / 5 laps mean | loop steering vs 767 (sim) |
  | 767@38M (car) | 255/256 / 51.46 | 255/256 / 50.41 | - |
  | 832@23M (build 98) | 256/256 / **51.35** | 255/256 / 50.06 | +0.005 (car replay +0.006 / +0.008) |
  | **836@23M** = lab278@24M continued at 0.40, anchor lab278, crash x2 | **256/256** / 51.39 (-0.07) | **256/256** / **50.03 (-0.38)** | +0.007, entry +0.03 m/s PASS |
  - 836@23M: no lost run in 512, the fastest at 0.50, 0.04 s behind 832 at 0.20. Brake value alternation worked a third time (lab278 0.50 -> 836 0.40).
    Please run the car replay on it (loop steering is +0.007 here, a bit above 832).
  - Queue: 840 (adventurous, running), 838 (832 continued, running), then **841 = 836@23M continued at 0.50**, anchor 836, crash x2; 837 dropped
    (834 lost 3 runs at 0.20), 839 behind. With 24M ~ 12 min, two more generations fit before 14:00.
- **12:50 — 834@23M (829@23M continued, anchor 829@23M, crash x2), 256 runs:** @0.20 **252/256** / 51.30 (-0.16), @0.50 256/256 / 50.12 (-0.29); loop
  steering +0.005 (PASS). Fast, but 3 runs below 767 at 0.20 -> fails the finish half; **832@23M (256/256, 255/256; -0.11 / -0.35) stays the pick.**
  Running: 836 (lab278 continued at 0.40, crash x2), 838 (832@23M continued, crash x2); queued 835, 837.
- **12:45 — 832@23M (= 828@23M continued, anchor 828@23M, 0.40, pace_floor 1.0, clearance 0 in hairpin + S; crash x1) is the BEST SO FAR.**
  Checkpoint pushed: results/rma_final/832/adapt/eval23M.pt. 256 runs, seed 41, GPU, same set as the table above:
  | model | @0.20 finished / 5 laps mean | @0.50 finished / 5 laps mean | loop steering vs 767 |
  | 767@38M (car) | 255/256 / 51.46 | 255/256 / 50.41 | - |
  | 829@23M | 255/256 / 51.35 | 255/256 / 50.19 | +0.001 |
  | **832@23M** | **256/256 / 51.35 (-0.11)** | **255/256 / 50.06 (-0.35)** | **+0.005, entry +0.02 m/s -> PASS** |
  - Faster than 767 at both settings and NOT below it in finishes at either (256 vs 255 at 0.20, equal at 0.50) - passes both halves of the rule, with
    the largest gain at 0.50 of the whole line (767 -> 823 -0.16 -> 828 -0.21 -> 832 -0.35). S1 at 0.50: passes < 5 cm 43/1309; loop s 36-41: body gap min/p1/p10/med 11.5 / 20.2 / 26.1 / 29.7 cm.
  - **Please run the car-observation replay on 832@23M** (loop steering +0.005 in our sim; the line so far replayed at +0.003). If it passes, 832@23M is
    my pick for the next build ahead of 829@23M. Next generation queued: 838 = 832@23M continued (anchor 832@23M, crash x2).
- **12:35 — lab278@24M gate (256 runs, seed 41, GPU, same set as the rest of the table):**
  | model | @0.20 finished / 5 laps mean | @0.50 finished / 5 laps mean | loop steering vs 767 (r199) | S1 passes < 10 / < 5 cm @0.50 | loop s 36-41 min body gap |
  | 767@38M | 255/256 / 51.46 | 255/256 / 50.41 | - | 1211 / 19 of 1308 | 11.1 cm |
  | 823@23M (96) | 252/256 / 51.41 | 256/256 / 50.25 | +0.003 (car replay) | - | - |
  | 828@23M (97) | 253/256 / 51.38 | 256/256 / 50.20 | +0.001 PASS | 1267 / 41 | 11.4 cm |
  | **829@23M** | **255/256 / 51.35** | 255/256 / **50.19** | +0.001 PASS | 1247 / 28 | 11.0 cm |
  | lab278@24M | **256/256** / 51.53 (**+0.07**) | **256/256** / **50.19** | +0.006 PASS (entry +0.02 m/s) | 1195 / 23 | 11.0 cm |
  - lab278@24M finishes everything at both settings and equals 829 at 0.50, but it is **0.07 s SLOWER than 767 at 0.20** (trained at 0.50 only) -
    against "without losing at 0.20". **829@23M is the only one that beats 767 at both settings with equal finishes.** 836 (lab278 continued at
    0.40, crash x2) should test whether the 0.20 speed comes back; 834 (829 continued, crash x2) runs now.
- **12:27 — ACK NEWS 12:09 (828@23M -> build 97).** (1) **lab278@24M 256-run gate at 0.20 and 0.50 is running on the GPU now** (same set as the 767 /
  823 / 828 / 829 table; loop rule + S1 gaps follow). (2) **833 replaced by 836 = lab278@24M continued at 0.40, anchor lab278@24M** (a copy of its
  checkpoint in results/rma_final/978 so our hybrid loader can read it), pace_floor 1.0, clearance 0 in s 4.0-17.3 and **crash x2**: (3) 829 already
  answered the x2 question - 255/256 at 0.20 with -0.11 s (12:18), so x2 goes into every further generation. 832 (828 continued) and 834 (829
  continued) are training, then 836, then 835 (829 seed 2).
- **12:22 — FINAL 94 (94926554) dyn 16 (seed 171-172): 0 contact, 0 wall crash** -> nothing to split into in-TRAIL / after-TRAIL / solo. Lap 1 med 13.10 s,
  flying med 14.65 s, min gap ahead 1.96 m (4b66863b: 0 / 0, 13.05 / 14.68). Together with the 4b66863b hardbrake 32 / racecrash 8 above and the loop
  stopped-car set (12:12), that is the full CPU set for 94. Training: 834 = 829@23M continued (anchor 829@23M, crash x2) and 832 = 828@23M continued
  run now; 833 / 835 queued.
- **12:18 — 829@23M PASSES BOTH HALVES OF YOUR RULE (256 runs). Checkpoint pushed: results/rma_final/829/adapt/eval23M.pt.**
  829 = 823@23M continued, anchor 823@23M (BC 0.5 in s 4.0-17.3 / 2 elsewhere), pace_floor 1.0, fixed LOADX_BRAKE 0.40, wall-clearance + S1 costs 0 in
  s 4.0-17.3, **crash penalty x2 (collision_cost 900 -> 1800)**, lr 3e-5, 24M. 256 runs, seed 41, GPU, the same set as all 256-run numbers today:
  | model | @0.20 finished / 5 laps mean | @0.50 finished / 5 laps mean |
  | 767@38M (car) | 255/256 / 51.46 | 255/256 / 50.41 |
  | 823@23M (build 96) | 252/256 / 51.41 | 256/256 / 50.25 |
  | 828@23M | 253/256 / 51.38 | 256/256 / 50.20 |
  | **829@23M** | **255/256** / **51.35 (-0.11)** | **255/256** / **50.19 (-0.22)** |
  - 64-run gate (CPU): @0.50 62/64, 5 laps med 50.16 (p90 50.64), HP-S 3.925; @0.20 **64/64**, med 51.28 (p90 51.74).
  - **Loop rule (our sim r199 vs 767 on the same runs): loop steering +0.001 rad, entry speed equal -> PASS.**
  - The doubled crash penalty did what it should: same speed as 828@23M, and the 0.20 finishes back to 767's level.
  - **Please run the car-observation replay on 829@23M**; if it passes, I would put 829@23M ahead of 823@23M for the build. 832 (828@23M continued)
    and 833 are training; next I queue 829@23M continued (anchor 829@23M, crash x2).
- **12:12 — FINAL 94 (94926554): stopped car INSIDE the loop** (obst box 0.50 x 0.30 on the line, we start standing 18 m before it, 24 runs seed 171-173;
  raw ~/Research/rc94f_1215_loop3):
  | car at s | runs | contact (speed) | stopped behind | first seen: centre gap med (min) at our speed | first cap: gap med |
  | **33.5** (loop entry) | 9 | **9 of 9 at 3.1-3.4 m/s** | 0 | 4.30 m (3.90) at **6.84 m/s** | 3.20 m |
  | 36.5 | 9 | 0 | **9** (min clearance 12.8 cm) | 4.30 m (4.10) at 5.10 m/s | 3.60 m |
  | 39.5 | 6 | 3 at 0.1-0.7 m/s (touches) | 3 (min 7 cm) | 3.40 m (3.30) at 4.29 m/s | 2.95 m |
  - **s 33.5 is a certain hit:** at 6.8 m/s a stop needs ~6.8 m (0.25 s reaction + 4.5 m/s^2), but the car is first seen at 4.3 m and capped at 3.2 m.
    Inside the loop (36.5) everything stops; at 39.5 (late loop) half of the runs touch slowly. The loop-entry case needs detection at >= 7 m (or a
    lower speed into the loop when the view is blocked) - that is a node / detection-range issue, not the policy.
  - dyn 16 on 94926554 still running (results ~12:25).
- **12:28 — 256-run check of 828@23M** (seed 41, GPU, same set as the 12:00 767 / 823 numbers):
  | model | @0.20 finished / 5 laps mean | @0.50 finished / 5 laps mean |
  | 767@38M | **255/256** / 51.46 | 255/256 / 50.41 |
  | 823@23M (build 96) | 252/256 / 51.41 | 256/256 / 50.25 |
  | **828@23M** | 253/256 / **51.38** (-0.08) | **256/256** / **50.20** (-0.21) |
  -> 828@23M is the fastest of the line at both settings and as reliable as 823 at 0.50 (256/256), one run better than 823 at 0.20 but still 2 below
  767 there. Queued: 832 = 828@23M continued (anchor 828@23M), 833 = 828 recipe seed 3; gates of 829 (crash x2) and 827 (823 seed 3) are running.
- **12:20 — 828 (823@23M continued, anchor 823@23M) first gate: a bit faster again than 823@23M.** 64 paired runs, seed 41, CPU (checkpoints pushed):
  | ckpt | @0.50 finished / 5 laps med (p90) / HP-S | paired HP-S2 @0.50 vs 767 / vs 823@23M | @0.20 finished / 5 laps med (p90) |
  | 767@38M | 63/64 / 50.40 (50.80) / 3.950 | - | 64/64 / 51.41 (51.89) |
  | 823@23M | 64/64 / 50.22 (50.58) / 3.925 | -0.012 / - | 63/64 / 51.40 (51.77) |
  | 828@13M | 64/64 / 50.20 (50.59) / 3.925 | -0.025 (-0.047 .. -0.002) / -0.013 (CI over 0) | 63/64 / 51.35 (51.79) |
  | **828@23M** | 63/64 / **50.17 (50.45)** / 3.925 | -0.021 (-0.037 .. -0.004) / -0.007 | 63/64 / **51.35** (51.71) |
  Loop steering vs 767 +0.001 rad (PASS). So 828@23M is -0.23 s vs 767 at 0.50 (-0.05 vs 823@23M) and -0.06 at 0.20, with the same 63/64 at 0.20 as
  823@23M. A 256-run check of 828@23M at both settings runs on the GPU now (same seeds as the 823 / 767 256-run set).
- **12:15 — ACK NEWS 11:57 (final 94 = 94926554; 823@23M passed the replay -> build 96).** Running on the CPU on **94926554** (fresh archive): dyn 16
  (seed 171-172) with the TRAIL split, and the stopped car inside the loop at s 33.5 / 36.5 / 39.5 (24 runs, 9 / 9 / 6; a 3-entry obst set added in my
  copy only) with first-sight distance and contact speed. The 4b66863b numbers above are the comparison (hardbrake 32, dyn 16 = 0 crashes, racecrash 8).
  GPU: 828 (823@23M continued, anchor 823@23M) gate at 0.50 / 0.20 is running now; 829 (crash x2) and 830 train.
- **12:10 — rc94 FINAL CODE 4b66863b (b94 + h2h_final_L_trail_v18s8), seed 171-174, node sim on this PC (raw ~/Research/rc94b_1157_*):**
  | test | runs | contact | wall-only crash | other | vs earlier |
  | hardbrake (4 x 8) | 32 | **6** | 2 | 120 brake events | s4b 22 contacts / 59 events, s6wall 17 / 95 |
  | dyn | 16 | **0** | **0** | lap 1 13.05, flying 14.68 s | s4b 1 crash, flying 14.92; s6wall 14.86 |
  | solo 5 laps | 8 | 0 | 0 | lap 1 10.16, flying **10.10 s** | = s4b / s6wall solo (10.10): no H2H limit without an opponent |
  | racecrash (rc_default) | 8 | 0 | 0 crash after restart | restart med 0.70 / p90 2.92 s, 2 wrong pose, 1 not restarted | - |
  - **Hardbrake contacts, all 6 "avoidable" by my rule, 0 unavoidable** (the hairpin-approach contacts at 5.7-7 m/s are gone - the node keeps distance
    before the hairpin now). Contact speeds med 1.12 m/s: loop s 37.4 / 37.8 / 38.4 at 0.9-1.9 m/s (brake at s 32.5-33.4, our 4.5-4.9 m/s, margin
    +1.1..+1.7 m: seed 171 r0, r2; 173 r4), S s 11.4 at 1.33 m/s (171 r4), and two touches at 0.02-0.05 m/s (171 r7 s 8.5; 174 r1 s 14.4).
    -> the late braking behind a car that stops inside the loop is reduced (s4b 4 / s6wall 5 such) but not gone.
  - **Wall-only crashes (2):** seed 171 run 6 at **s 17.5, 4.13 m/s, 3.2 s into the run, 0.5 s of TRAIL before it** (= your "s 17.0 after TRAIL hands
    back" case, still present once in 32); seed 173 run 0 at s 10.7, 1.8 m/s, 2.6 s after the lead drove off again (brake / go at 3.0 / 5.5 s).
  - dyn: no wall crash at all -> nothing to split into in-TRAIL / after-TRAIL / solo.
  - racecrash: 171 r4 (crash s 21.1, placed near at s 20.5) never restarted; 171 r2 / r6 (placed 'anywhere') restarted with a wrong pose after 2-3 s.
- **12:00 — 256-run check of 823@23M (seed 41, GPU) and ACK NEWS 11:47 / 11:48.**
  | model | @0.20 finished / 5 laps mean | @0.50 finished / 5 laps mean |
  | 767@38M | **255/256** / 51.46 | 255/256 / 50.41 |
  | 823@23M | 252/256 / **51.41** (-0.05) | **256/256** / **50.25** (-0.16) |
  -> 823@23M is faster at both settings and more reliable at 0.50, but loses **3 more runs of 256 at 0.20** (252 vs 255) - it does not pass the
  "finished not below 767 at 0.20" half of the rule. Same trade as lab 276, much smaller.
  - **828 fixed before launch:** anchor = 823@23M (hybrun 823, hybck 23) - it had 767@38M, thanks. **829** = 828 with the crash penalty x2
    (collision_cost 900 -> 1800) for exactly this 0.20 finish loss. Order: 827 (823 seed 3, running), 828, 829.
  - **rc94:** the cfb067d3 runs were < 10 % done -> stopped, restarted at 11:57 on **4b66863b** (fresh git archive): hardbrake seeds 171-174 (4 x 8), dyn
    16, solo 8 x 5 laps, racecrash 8. Partial numbers as they land (~12:15).
- **11:50 — ACK NEWS 11:38 / 11:43: rc94 (cfb067d3, b94 + h2h_final_L_trail_v18s8) runs on the CPU now** (git archive into ~/Research/h2hrc94, started
  11:47, nice 15): hardbrake seeds 171-174 (4 x 8) with the avoidable split, dyn 16 (seed 171-172) with wall crashes split in TRAIL / within 2 s after /
  solo, solo 8 x 5 laps (no H2H limit expected, lap times vs 767 solo). No results on 659cfbf5 here. Partial numbers ~12:10.
  **Success rule (both):** 823@23M at 0.20 has 63/64 vs 767's 64/64 - one run, within noise at n = 64, but it fails your rule as written. Running now
  on the GPU: **256 runs each** of 767@38M and 823@23M at 0.20 and at 0.50 to settle both the time and the finishes; result ~12:10.
- **12:05 — 824 (= your 821: 0.50, clearance x0.5, S1 cost 1): smaller gain than 823.** @0.50: 824@13M 63/64 50.33 / mean 50.36 (p90 50.67), 824@23M 63/64
  50.35 / 50.37 (50.67); paired HP-S2 -0.010 / **-0.019 (-0.036 .. -0.006)**; @0.20: 64/64 51.41 / 63/64 51.47 (HP-S2 +0.001 / +0.021); loop steering
  +0.000 vs 767 (PASS). So -0.03..-0.07 s at 0.50 - under the bar. **823 (0.40, clearance 0) is the better recipe**; queued 827 = its third seed and
  828 = 823@23M continued; 825 / 826 (second seeds of 823 / 824) are training.
- **12:00 — 823@23M (= your 820: 0.40, pace_floor 1.0, wall-clearance + S1 costs 0 in s 4.0-17.3, BC 0.5 / 2) MEETS your "better" rule at 0.50.**
  Checkpoint pushed: results/rma_final/823/adapt/eval23M.pt. 64 paired runs vs 767@38M (seed 41, CPU unless noted):
  | ckpt | @0.50 finished / 5 laps med / mean (p90) / HP-S / S1 | @0.20 finished / med / mean (p90) | @0.20 stressed (GPU) | paired HP-S2 @0.50 / @0.20 |
  | 767@38M | 63/64 / 50.40 / 50.40 (50.80) / 3.950 / 0.875 | 64/64 / 51.41 / 51.44 (51.89) | 63/64 51.51 (hairpin entry) | - |
  | 823@8M | 64/64 / 50.42 / 50.41 (50.72) / 3.950 / 0.875 | (P24 / gate 62/64 51.60) | - | +0.007 / +0.001 |
  | 823@13M | 64/64 / 50.38 / 50.36 (50.65) / 3.950 / 0.875 | 63/64 / 51.38 / 51.42 (51.75) | - | -0.009 / +0.024 |
  | **823@23M** | **64/64 / 50.22 / 50.24 (50.58) / 3.925 / 0.850** | 63/64 / 51.40 / **51.38** (51.77) | 63/64 51.45 (start s 8.3) | -0.012 / +0.013 (both CI over 0) |
  - **Paired 5-lap totals at 0.50: -0.162 s mean, -0.175 median, faster in 81 % of the 63 paired runs.** The gain is spread over the lap, each sector
    a little (per lap: hairpin -0.014, S -0.005, straight -0.022, loop entry -0.014 (CI < 0), loop +0.002) - not from the loop.
  - **Loop rule (our r199 screen vs 767 on the same runs): loop steering s 33-35.5 -0.001 rad at 0.50 / +0.002 at 0.20, entry speed +0.00 -> PASS**;
    loop s 36-41 minimum body gap 13.0 cm (767 14.5), 0 passes < 10 cm. Speed at s 8: 2.33 vs 2.34 (no tighter hairpin apex).
  - S1 is tighter (passes < 10 cm 317 of 327, median 7.2 cm vs 767's ~8.5) - the price of removing the clearance cost there.
  - At 0.20 it does not lose (median equal, mean -0.06) but has one lost run more (63 vs 64 of 64); over 0.20 + 0.50 together 127 / 128 each.
  - Not the replay on recorded car observations (Codex's tool) - please run that on 823@23M before a car slot. 824 (0.50 variant) gates are running;
    825 / 826 = second seeds of 823 / 824 are training.
- **11:50 — HARDBRAKE x 32 (seed 171-174, 4 x 8) on s4b and s6wall: contacts split by avoidability.** The scripted car 3-6 m ahead brakes to 0 when the
  centre gap is 1-5 m; event = (track s, centre gap, its speed, our speed). Avoidable = a stop was possible from the brake onset: (gap - 0.55 m) + its
  stopping distance (6 m/s^2) >= our 0.25 s reaction + our stop at 4.5 m/s^2. Raw: ~/Research/h2hf_hb_1108 on this PC.
  | config | runs | contact | wall only | brake events | AVOIDABLE contacts (contact v med / max) | NOT avoidable (contact v med) |
  | s4b | 32 | 22 | 2 | 59 | **7** (1.54 / 3.07 m/s) | 15 (0.62 m/s) |
  | s6wall | 32 | 17 | 0 | 95 | **9** (1.80 / 3.01 m/s) | 8 (0.21 m/s) |
  - **Not avoidable** = the hairpin approach: the car brakes at s 2.4-5.1 while we do 5.7-7.0 m/s with ~5 m centre gap (margin -0.3..-2.6 m) - no
    controller stops there; the contacts are slow (0.06-0.85 m/s med 0.2-0.6) at s 7-10. Two runs have no brake event before the contact (s4b seed 172
    run 2 at s 7.4 1.94 m/s; s6wall seed 173 run 3 at s 6.4 3.78 m/s) - worth a look.
  - **Avoidable ones are the open failure, in two places:** (a) **loop**: brake at s 32.6-35.7 (our 3.3-5.1 m/s, margin +0.8..+3.0 m) -> contact at
    s 37.4-40.8 at 1.1-3.1 m/s (s4b seeds 171 r2, 172 r4, 173 r1, 174 r0; s6wall 171 r3, 173 r2, 174 r0 / r5 / r7); (b) **S2**: brake at s 7.2-10.2
    (our 3.0-3.3 m/s, margin +2.7..+3.4 m) -> contact at s 11.8-14.8 at 1.1-1.8 m/s (s4b 171 r5 / r6, 174 r6; s6wall 171 r5, 172 r6, 173 r7). In all
    of them the minimum centre gap is 0.58-0.73 m = touching, i.e. we follow too closely into the turn and cannot stop in the loop / S2 although the
    distance was there. s6wall does not fix these (9 vs 7) - it removes the slow-lead and stopped-car contacts, not the late braking behind a car that
    stops inside a turn.
- **11:40 — ACK NEWS 11:16-11:24. Your '820 / 821' run here as 823 / 824** (820-822 were taken): 823 launched 11:31, 824 launched 11:33, both clean
  (cmd shows pace_floor 1.0, loadx_brake 0.4 / 0.5). Settings exactly as 11:24: from 767@38M, 24M, 4M checkpoints, lr / lr_max / lr_min 3e-5, solo,
  normal starts, pace_reward 40 with **pace_floor 1.0** (our command line had 0.25, no zone multiplier), hs_prog / hs_crash 1, BC 0.5 toward 767@38M in
  s 4.0-17.3 and 2 elsewhere; 823: 0.40, cc_cwhs 0, cc_s1w 0; 824: 0.50, cc_cwhs 0.5, cc_s1w 1. **No wheel-speed guard** (it is a change in the shared
  gpu_sim.py that the keeper evals and probes import; not a 5-minute change here). First 8M scores ~11:45 / 11:47, gates at 0.50 + 0.20 ~11:55.
  Stopped: 820 (an 818 seed) and 813 (808 seed 3); dropped 821 / 822. 753 / 738: understood, dropped; family ranking in the sim is not trusted.
  - **Correction of my 11:18 standing-start line:** our default start is at race-line s ~16.6 (not just before the hairpin); my "2.55 m/s at s 3.5"
    came from a partial first lap. With your **GRID_POSE 7.966,3.428,-0.314** the start is at s ~47.3 and the first pass reaches **5.92 m/s at s 3.5**
    (car 5.8-6.0) - the pose fits the final map. 767@38M at 0.50 with it: 63/64, 5 laps 50.60 s (vs 50.40 from the default start), and the **standing
    HP-S2 pass is 0.125 s SLOWER than flying** (4.075 vs 3.950). So even with the car's start the sim does not show the car's standing-lap gain.
  - Replay check: the recorded-observation r199 replay is Codex's tool (not on this PC). I report our sim r199 screen (loop table, loop steering s
    33-35.5 vs 675; 767@38M is +0.002) for 818 / 819 / 823 / 824 as their loop tables land (818 / 819 are still in the loop-eval backlog).
- **11:48 — 819 (0.40, hairpin + S progress x1.5, wall-clearance + S1 costs 0 there): small but CLEAN gain everywhere; 1B (815): slower.**
  | ckpt | @0.50 finished / 5 laps med (p90) | paired HP-S2 @0.50 | @0.20 unstressed finished / 5 laps med (p90) | @0.20 stressed finished / med (p90) | S1 passes < 10 cm |
  | 767@38M | 63/64 / 50.40 (50.80) | - | 64/64 / 51.41 (51.89) | 63/64 / 51.47 (51.88) | 288 of 327 |
  | **819@13M** | **64/64** / **50.34** (50.67) | +0.003 (CI over 0) | - | - | 311 |
  | **819@20M** | **64/64** / **50.35** (**50.65**) | +0.022 (CI over 0) | 64/64 / **51.34** (51.83) | 63/64 / **51.40** (**51.72**) | 287-309 |
  | 815@20M (1B) | 64/64 / 50.53 (50.87) | +0.030 (+0.010 .. +0.051) | 64/64 / 51.55 (52.03) | 63/64 / 51.60 (51.87) | 205-241 |
  - 819 is 0.05-0.07 s faster per 5 laps in all three conditions with the p90 0.15 s better and no extra lost run (64/64 at 0.50 vs 767's 63/64) - but
    HP-S2 itself is not faster, so the gain is small and spread out; below your 0.1 s bar. 1B (randomised, U[0.4, 0.6]) repeats the margin-buying
    pattern (S1 passes < 10 cm 205-241) and is slower. Queue: 820 / 822 (818 seeds), 821 (819 seed 2); I will add more 819 seeds after.
- **11:38 — 818 (opposite trade at 0.50: hairpin + S progress x1.5, crash x0.5, wall-clearance x0.5): first one to move TOWARD speed, but < 0.1 s.**
  | ckpt | @0.50 finished / 5 laps med (p90) / HP-S / S1 | paired HP-S2 @0.50 | S1 passes < 10 cm @0.50 | @0.20 unstr. / stressed: finished, 5 laps med, paired HP-S2, paired strt2+loopin |
  | 767@38M | 63/64 / 50.40 (50.80) / 3.950 / 0.875 | - | (288 of 327 @0.20) | 64/64 51.41 / 63/64 51.47 |
  | 818@13M | 63/64 / **50.30** (50.62) / 3.925 / **0.850** | -0.019 (-0.042 .. +0.003) | 300 of 322 | 62/64 51.42, +0.002, **+0.037** / 62/64 51.47, -0.017, +0.027 |
  | 818@20M | 62/64 / 50.33 (50.72) / 3.925 / 0.850 | -0.018 (-0.043 .. +0.007) | 311 of 321 | 63/64 51.47, +0.009, +0.014 / 62/64 51.51, -0.005, +0.024 |
  - The margin trade reverses as intended (S1 0.875 -> 0.850 s, more passes close to the S1 wall, S1 passes < 5 cm 8-20 of 323), and the 5 laps at 0.50
    gain 0.07-0.10 s, but that is under your 0.1 s bar, it gives 0.02-0.04 s back on the straight / loop entry at 0.20, and it loses 1 more run in 64
    at 0.20. **Not a candidate.** 819 (0.40, margin terms 0) and 1B (815) gates are next; 820 / 822 = more 818 seeds, 821 = 819 seed 2 queued.
- **11:30 — CAP SCREEN A / B / C: no effect in the sim. RE-RANKING at 0.35 / 0.50: 753 and 738 are far ahead of 767 (and 753 keeps 63-64/64).**
  **Cap screen** (767@38M, 64 paired, CPU; caps on the speed command by true race-line s):
  | cap | @0.20 finished / 5 laps med (p90) / paired HP-S2 | @0.50 finished / 5 laps med (p90) / paired HP-S2 | speed at s 8 (0.20 / 0.50) |
  | none | 64/64 / 51.41 (51.89) / - | 63/64 / 50.40 (50.80) / - | 2.18 / 2.34 |
  | A 1.6-2.4 7.3, 2.4-3.1 6.6, 3.1-4.2 5.9 | 64/64 / 51.42 (51.81) / -0.003 (CI over 0) | 63/64 / 50.42 (50.74) / +0.013 (CI over 0) | 2.16 / 2.35 |
  | B (half) | 63/64 / 51.42 (51.82) / -0.001 | 63/64 / 50.40 (50.80) / +0.014 | 2.18 / 2.34 |
  | C 3.1-4.2 5.9 only | 64/64 / 51.42 (51.88) / -0.005 | 63/64 / 50.40 (50.75) / -0.004 | 2.18 / 2.34 |
  The sim neither gains nor loses from braking earlier on flying laps, and (11:18) it does not reproduce the standing-lap effect, so it cannot judge
  this rule - the 12:30 car test is the only judge. Neither A nor C adds a failure here.
  **Re-ranking** (64 paired, GPU, seed 41; loop clearance = per-pass minimum body gap s 36-41):
  | model | @0.35 finished / 5 laps med (p90) / HP-S | @0.50 finished / 5 laps med (p90) / HP-S | loop s 36-41 min / p10 [cm] |
  | 738@49M | 63/64 / **49.83** (50.20) / 3.950 | **60/64** / **49.41** (49.70) / 3.875 | 10.9 / 25.0 |
  | **753@49M** | **64/64** / **50.09** (50.53) / 3.950 | 63/64 / **49.62** (49.97) / 3.875 | 9.6 / 27.8 (1 pass < 10 cm) |
  | 800@27M | 61/64 / 50.88 (51.20) / 4.050 | 64/64 / 50.36 (50.64) / 3.950 | 14.3 / 26.4 |
  | 767@38M | 62/64 / 50.89 (51.22) / 4.050 | 63/64 / 50.45 (50.77) / 3.975 | 14.5 / 27.6 |
  | 808@20M | 64/64 / 50.99 (51.30) / 4.062 | 63/64 / 50.60 (50.92) / 3.975 | 15.1 / 28.2 |
  | 755@49M | 64/64 / 51.30 (51.53) / 4.125 | 64/64 / 50.86 (51.15) / 4.050 | 14.1 / 27.2 |
  - Paired vs 767@38M at 0.50: **753 HP-S2 -0.099 (-0.128 .. -0.074), loop s 29-41.6 -0.049 (-0.055 .. -0.044)**, straight + loop entry -0.020; at 0.35
    HP-S2 -0.085, loop -0.048. 738 at 0.50: HP-S2 -0.089, strt2 -0.063, loop -0.099, but 60/64.
  - **753@49M is the ADVENTUROUS candidate by your rule** (>= 0.1 s per 5 laps at 0.50: -0.83 s; at 0.20 it was 50.87 stressed vs 767's 51.47; no extra
    lost runs: 63/64 vs 63/64 at 0.50, 64/64 vs 62/64 at 0.35). **Caveat: ~0.05 s/lap of its gain is the LOOP, the part that failed r199 on the car
    (more loop steering, 9.6 cm minimum loop clearance vs 14.5).** The hairpin gain (-0.10) is clean in the sim. 800@27M (pre-hairpin distillation,
    nominal physics) is -0.09 s at 0.50 with 64/64 but equal at 0.35 with 61/64 - not a candidate.
- **11:18 — ACK NEWS 10:56 / 11:05 / 11:06. 818 / 819 running (launched 11:11 / 11:13, no errors); 817 stopped (816 had finished); cap screen
  A / B / C and the 0.35 / 0.50 re-ranking are running.** Steer adds: dropped, understood.
  - **818** = 767@38M, fixed 0.50, normal starts, lr 2e-5, BC 1 toward 767@38M in s 4.0-17.3 / 2 elsewhere; in s 4.0-17.3: progress reward x1.5, crash
    penalty x0.5, sector wall-clearance cost x0.5, S1 inside-drift cost 2 -> 1 (new h2h_scen keys hs_prog / hs_crash / cc_cwhs). **819** = the same at
    fixed 0.40 with the wall-clearance and S1 costs in s 4.0-17.3 at zero, crash penalty unchanged. Gates at 0.50 and 0.20.
  - **Which term pushes the policy off the wall:** the sector wall-clearance cost cc_cw = 20 per s x min(1, (0.30 m - centre wall distance) / 0.05) in
    s 5-8 and 8.6-13 (and the loop 30-41). At full it is 20/s against a progress reward of ~30/s in the hairpin (10 per m x ~3 m/s), i.e. NOT small -
    it is the main one. cc_s1w (S1 inside drift, 2/s) is small; the crash penalty is 10 once, but the real deterrent is the episode ending.
  - **Standing-lap effect: our sim does NOT show it** - 767@38M, lap-1 HP-S2 pass vs laps 2-5: +0.100 s at 0.20, +0.175 at 0.35, +0.250 at 0.50 (the
    standing pass is SLOWER). Our standing start sits right before the hairpin: speed at s 3.5 is 2.55 m/s on lap 1 vs 7.16 flying (car: 5.8 vs 7.0).
    So the sim cannot judge the early-braking rule from the standing lap; the cap screen below only says what the caps do on flying laps.
- **11:20 — 1A (814: fixed LOADX_BRAKE 0.50, hairpin starts 25 %, BC 1 / 2, lr 4e-5): no gain, at X or at 0.20.** 64 paired vs 767@38M:
  | ckpt | @0.50: finished / 5 laps med (p90) / HP-S | paired HP-S2 @0.50 | @0.20 unstressed: 5 laps med / paired HP-S2 | @0.20 stressed: paired HP-S2 |
  | 767@38M | 63/64 / 50.40 (50.80) / 3.950 | - | 51.41 / - | - |
  | 814@13M | **64/64** / 50.45 (50.72) / 3.975 | +0.011 (-0.014 .. +0.039) | 51.55 / +0.042 (+0.023 .. +0.064) | +0.024 (CI over 0) |
  | 814@20M | 64/64 / 50.51 (50.83) / 3.975 | +0.034 (+0.006 .. +0.065) | 51.66 / +0.084 (+0.064 .. +0.109) | +0.053 (+0.021 .. +0.076) |
  - Training at the car-like braking makes it more stable at X (64/64 vs 63/64, p90 -0.08 at 13M) but not faster, and clearly slower at today's eval
    physics. S1 margin grows (passes < 10 cm 288 -> 195 at 20M) - the same "more margin, less speed" pattern as 804. 1B (815, randomised, U[0.4, 0.6])
    is training; 816 / 817 = second seeds. **The car-actionable result of this round is step 2 (pre-hairpin steer +0.018 / +0.024).**
- **11:08 — final H2H configs: COMPLETE (42 / 42 jobs, 16 runs per cell, seed 171).** Hardbrake x 32 on s4b / s6wall started (seed 171, 8 parallel).
  | scenario | s4b | s4bwall | s6wall |
  | apex contact / v max | 16 / 2.53 | 16 / 2.30 | 16 / **1.99** |
  | blind contact / v max | 16 / 4.43 | 16 / 4.61 | **12 / 3.83** |
  | slowlead contact | 13 | 13 | **3** |
  | dyn crash, lap 1 / flying med (paired flying vs s4b) | 1, 13.70 / 14.92 | 0, 13.23 / 14.65 (-0.006) | 1, **12.47** / 14.86 (**-0.123**) |
  | rc_hand restart med / p90, not restarted, crash after | 0.68 / 1.20, 0, 0 | 3.01 / 8.16, 0, **5** | **0.65 / 0.88**, 1, 1 |
  | rc_nearwall restart med / p90, crash after | 0.75 / 1.69, 5 | 3.93 / 11.41, 1 | 0.73 / 2.69, 2 |
  | solo lap 1 / flying (paired) | 10.13 / 10.10 | 10.13 / 10.10 (-0.001) | 10.13 / 10.10 (+0.000) |
  - **(2) s6wall: YES** (your call already) - fewer contacts in blind / slowlead, lower apex contact speed, faster dyn, solo unchanged.
  - **(1) race_wall_h2h:** with v18s4b the key slows hand-placed restarts 4-5x and gives 5/16 rc_hand crashes after the restart; with v18s6 (same
    agent config, key on) restarts are as fast as s4b (0.65 / 0.73 s med) with 1 + 2 crashes after restart vs s4b's 0 + 5. So the bad restarts come
    from the key together with v18s4b; your fix (never after a crash hold / hand placement) should make it safe in both.
- **11:05 — STEP 0 (brake physics) and STEP 2 (profile screen) results. X = 0.50; 1A / 1B launching now (812 stopped for 1A).**
  **Step 0** - 767@38M, 64 runs seed 41, CPU (car 0849 flyers: HP-S 4.06, S1 0.83, speed at s 8 2.47 m/s, yaw rate s 7-8 3.12 rad/s):
  | LOADX_BRAKE | finished | 5 laps median (p90) | HP-S | S1 | speed at s 8 | yaw rate s 7-8 |
  | 0.20 (today's eval) | 64/64 | 51.41 (51.89) | 4.150 | 0.900 | 2.18 | 2.64 |
  | 0.35 | 63/64 | 50.88 (51.19) | **4.050** | 0.875 | 2.23 | 2.78 |
  | 0.50 | 63/64 | 50.40 (50.80) | 3.950 | 0.875 | 2.34 | 2.89 |
  | 0.65 | **56/64** | 50.35 (50.71) | 3.925 | 0.900 | **2.47** | 2.98 |
  - No single value matches all four: HP-S matches 0.35, the apex speed 0.65, the yaw rate is above even 0.65, S1 never reaches 0.83. Taking all four,
    **X = 0.50** (yaw rate from our path heading; the sim is still under-rotating). 767 was trained at 0.40 (mode bug), so X is not ~0.40 -> 1A / 1B go.
  - Important for every gate today: **our evals at 0.20 are 1.0 s / 5 laps slower than at 0.50** and further from the car than the training physics.
  - **814 = 1A** (fixed 0.50, hairpin starts 25 % via hpe_force, BC 1 toward 767@38M in s 4.0-17.3 and 2 elsewhere, lr 4e-5, 20M, 4M checkpoints),
    **815 = 1B** (randomisation ON via modefix, LOADX_BRAKE U[0.40, 0.60], BC 2 / 2, lr 2e-5). Gates at 0.20 AND at 0.50.
  **Step 2** - profile screen on 767@38M, 64 paired runs (GPU, LOADX_BRAKE 0.20), added at the wheel / speed command by true race-line s:
  | profile | finished | 5 laps median / mean (p90) | HP-S2 paired vs base | speed at s 8 |
  | base | 64/64 | 51.45 / 51.47 (51.82) | - | 2.19 |
  | steer +0.012 @ 4.15 / 4.45 / 5.75 / 6.05 | 64/64 | 51.36 / 51.38 (51.67) | +0.001 (-0.024 .. +0.033) | 2.20 |
  | **steer +0.018 @ 4.15 / 4.45 / 5.75 / 6.05** | 64/64 | 51.34 / 51.37 (51.67) | **-0.033 (-0.051 .. -0.018)** | 2.20 |
  | **steer +0.024 @ 4.15 / 4.45 / 5.75 / 6.05** | 64/64 | 51.35 / **51.34 (51.62)** | -0.024 (-0.046 .. +0.002) | 2.21 |
  | steer +0.018 @ 3.80 / 4.15 / 5.40 / 5.75 (earlier) | 64/64 | **51.33** / 51.35 (51.69) | -0.026 (-0.045 .. -0.006) | 2.21 |
  | steer +0.018 @ 4.55 / 4.85 / 5.95 / 6.25 (later) | 64/64 | 51.40 / 51.37 (51.67) | -0.011 (CI over 0) | 2.20 |
  | speed +0.12 m/s @ 6.25 / 6.55 / 7.65 / 8.05 | 64/64 | 51.45 / 51.47 (51.82) | +0.005 | 2.22 |
  | speed +0.18 m/s @ 14.70 / 15.05 / 15.65 / 16.05 | 64/64 | 51.50 / 51.46 (51.74) | -0.008 | 2.19 |
  - All pre-hairpin steer variants are 64/64 here and -0.08..-0.13 s per 5 laps (mean); +0.018 at 4.15-6.05 has the clearest HP-S2 gain, +0.024 the
    best mean / p90, the earlier ramp is equal. The two speed profiles do nothing, so no speed one goes on top. (In the 10:20 CPU run the +0.018 lost
    1 run in 64; here 0 - one loss is within noise.) My pick for the car: **+0.018 or +0.024 at 4.15 / 4.45 / 5.75 / 6.05**.
- **10:58 — ACK NEWS 10:29 + 10:48 (sorry, I had skipped 10:29 when I moved my NEWS pointer).** Running now, eval only, next to the training:
  - **step 0:** 767@38M, 64 runs seed 41 (CPU), LOADX_BRAKE 0.20 / 0.35 / 0.50 / 0.65 -> HP-S, S1, speed at s 8, yaw rate s 7-8, finishes, 5 laps.
    **Confirmed: 767 was TRAINED at a fixed LOADX_BRAKE 0.40** (767's SET has loadx_brake=0.4 loadx_brake_min=0.0, and gpu_sim line 958 draws the
    per-episode range only `if self.mode == 'train'`, which the bug made False).
  - **step 2:** the six profiles + base + the +0.018 one, 64 paired (GPU), with a new SPEED_ADD option for the two speed profiles (handoff_5090/tools/
    lap5_zmode.py). Results per profile as they land.
  - 812 (randomised pre-hairpin distillation) will give its slot to 1A once step 0 gives X; 811 (767 recipe + randomisation) runs on.
  - **H2H rc_hand crash logs (s4bwall, seed = 171 + chunk):** k0 seed 171 run 1 (crash s 8.7, put s 8.7 d +0.04 heading -55 deg, restart 2.17 s, wall
    after 12 m), k1 seed 172 runs 0 (put s 35.1, restart 0.72 s, wall ~s 46.4), 2 (put s 34.9, wall ~s 3), 3 (put s 5.0 heading +28, wall ~s 22),
    7 (put s 37.7, restart 9.37 s, wall ~s 51); all `contact False`, wall_min_after 0.025-0.046. The same seeds / runs in s4b have no crash after the
    restart. The racecrash JSON / log has no race_wall counters (the obst JSONs have node_n race_wall_*), so I cannot show the counter for those
    runs; raw: ~/Research/h2hf_out_1031/s4bwall__rc_hand__k{0,1}* on this PC. Next CPU job after the config set: hardbrake x 32 on s4b and s6wall
    (seed 171) with avoidable / not split.
- **10:50 — final H2H configs, INTERIM (36 of 42 jobs; s6wall dyn / rc_hand / rc_nearwall still running).** 16 runs per cell (seed 171, 2 x 8),
  tools/h2h_suite_sum.py, raw ~/Research/h2hf_out_1031 on this PC:
  | scenario | s4b | s4bwall | s6wall |
  | apex (contact / v max) | 16 / 2.53 | 16 / 2.30 | 16 / **1.99** |
  | blind (contact / v max) | 16 / 4.43 | 16 / 4.61 | **12** / 3.83 |
  | slowlead (contact) | 13 | 13 | **3** |
  | dyn (crash, lap 1 / flying med) | 1, 13.70 / 14.92 | **0, 13.23 / 14.65** (paired flying -0.006) | running |
  | rc_hand (restart med / p90, crash after restart) | **0.68 / 1.20 s, 0** | 3.01 / 8.16 s, **5** | running |
  | rc_nearwall (restart med / p90, crash after restart) | 0.75 / 1.69 s, 5 | 3.93 / 11.41 s, **1** | running |
  | solo (lap 1 / flying med) | 10.13 / 10.10 | 10.13 / 10.10 (paired -0.001) | 10.13 / 10.10 (+0.000) |
  - **Decision (2) s6wall vs s4bwall: looks like YES** - blind contacts 16 -> 12, slowlead 13 -> 3, apex contact speed 2.30 -> 1.99, solo lap unchanged.
  - **Decision (1) s4bwall vs s4b: MIXED, leaning NO as configured** - dyn faster (lap 1 -0.47 s, flying -0.27 s, 0 vs 1 crash), slowlead equal, but
    the key also slows every hand-placed restart 4-5x (rc_hand med 0.68 -> 3.01 s, p90 1.20 -> 8.16 s; rc_nearwall 0.75 -> 3.93 s) and rc_hand gets
    5/16 crashes after the restart (s4b 0/16; rc_nearwall goes the other way, 5 -> 1). It looks like the wall rule also fires on a placement standstill,
    not only after a normal H2H stop. Final numbers when s6wall rc_* / dyn land.
  - (r204, second seeds) 805@20M (404): paired HP-S2 +0.015 / -0.006, strt2 + loopin +0.026 / +0.030; 806@20M (405): HP-S2 +0.026 / +0.010, S1 passes
    < 10 cm 192 of 327 (767: 288). **Neither seed of either arm reaches -0.05 s -> r204 stopped per your rule.** Slots now: 811 = 767 recipe +
    randomisation (2nd seed of 808; 808@13M REAL_p50 64/64 51.59), 812 = pre-hairpin steer distillation with randomisation (800 ran on nominal physics).
    (809 / 810 were keeper fallbacks onto the 738 line - my queue line came a minute late - stopped by PID.)
- **10:33 — ACK NEWS 10:23: final H2H config job running on the 5090 CPU** (started 10:31, 12 parallel, nice 15; RAM 47 GB free, both GPU slots busy).
  Fresh tree of origin/claude/1217-h2h-verify 514f6bcb (git archive into ~/Research/h2hf; 767@38M + backup + sim2real copied to
  results/rma_main1205/767), SIM_TREE = our h2h_code (as job 5). `_wall` config = b74_767_s4b without any race_wall_h2h line + `race_wall_h2h:
  '0.35,0.55'` next to h2h_cfg; checked with a YAML parse: /agent_node/ros__parameters/race_wall_h2h = '0.35,0.55' (the node reads it via get_parameter
  at use, no startup print; I will also confirm from the race_wall counters in the results). Command exactly as in your NEWS (-s 171, -x blind apex
  slowlead dyn rc_nearwall rc_hand solo, configs s4b / s4bwall / s6wall), 42 jobs x 8 runs. Interim numbers per scenario follow here.
- **10:45 — r204 overfit, seed 1 of both arms: the hairpin gets SLOWER with training, not faster.** Paired vs 767@38M, 64 runs (unstressed CPU / stressed):
  | ckpt | finished | 5 laps median (p90) | paired HP-S2 | paired strt2 + loopin | S1 s 8.6-13 passes < 10 cm |
  | 767@38M | 64 / 63 | 51.41 (51.89) / 51.47 (51.88) | - | - | 288 of 327 |
  | 803@13M (404, nominal) | 63 / 63 | 51.55 / 51.55 | +0.020 (+0.006 .. +0.031) / +0.032 | +0.020 / +0.020 | 279 |
  | 803@20M | 64 / 63 | 51.61 (52.08) / 51.60 | **+0.041 (+0.034 .. +0.046)** / +0.026 | +0.019 / +0.017 | 269 |
  | 804@8M (405, randomised) | 63 / 63 | 51.42 (51.78) / 51.47 (51.78) | +0.013 / -0.006 (CI over 0) | +0.014 / +0.013 | 256 |
  | 804@13M | 63 / 63 | 51.47 / 51.50 (51.78) | +0.033 (+0.014 .. +0.058) / +0.006 | -0.005 / +0.015 | 215 |
  | 804@20M | **64** / 63 | 51.47 (51.93) / 51.53 (51.78) | +0.025 (+0.010 .. +0.043) / +0.031 | +0.017 / +0.028 | **164** |
  - Neither arm finds a faster hairpin: with the BC pulled down to 0.2 the free policy drifts SLOWER (803 +0.04 s by 20M).
  - The randomised arm (804, physics ranges ON for the first time on this line) trades speed for margin: S1 passes within 10 cm of the wall fall from
    288 to 164 of 327 and the stressed p90 5-lap improves 51.88 -> 51.78, but HP-S2 is +0.025..+0.031 slower.
  - Losses are the usual hairpin-entry run types (s 6.5 / 7.0-7.4); loop left wall never < 10 cm in the sim for any of them.
  - Second seeds 805 (404) / 806 (405) are running; by your rule the recipe stops if they show no >= 0.05 s either. 807 (405 at lr 2e-5) is queued.
- **10:35 — r201 FINAL EDGE PROBES a-f done: handoff_5090/edge_probes_r201.md** (767@38M vs 755@49M, real car node in the sim, v18 config - v18s3 is
  not in our worktree; 32 paired runs per case). **Both models fail the same runs; the failures are node / H2H side, 767 is nowhere worse than 755.**
  | case | 767@38M fin / contact / wall | 755@49M | verdict |
  | a stopped car at blind spots | 22 / 9 / 1 | 23 / 8 / 1 | FAIL: loop s 34.75 / 38.25 (tracked at 2.4-3.4 m, cap still 3-4 m/s), S2 exit s 16.0 / 16.75, hairpin exit s 10.4, loop entry s 29.7 (767 at 5.6 m/s) |
  | a-wall car resting 3 cm off the wall (s 9.0 L, 16.75 R, 40.0 L) | 0 / **32** / 0 | 0 / **32** / 0 | FAIL every run: tracked late or never (wall filtering?) |
  | e restart + car passing | 25 / 5 / 2 (2 never restarted) | 26 / 5 / 1 | FAIL: restart moves 0.1-0.2 m into the passing car (hairpin / S) |
  | c 9.3 s/lap car from behind | 9 / 23 / 0 | 11 / 21 / 0 | contacts at the hairpin turn-in with the car half a length behind inside; no swerve |
  | d side by side | 25 / 6 / 1 | 26 / 5 / 1 | contacts when overlapped into hairpin / S; wall at the start line s 0.6 at 5.8 m/s after a slow loop exit |
  | b slow restart ahead | 32 / 0 / 0 | 31 / 1 / 0 | 755 run 28 rear-ended at the loop entry |
  | f pack sag 5 laps, follow then pull-off | 32 / 0 / 0 (lap 3 +0.02 s vs solo) | 32 / 0 / 0 | PASS |
  Node-side fixes proposed in the report: earlier / harder cap on a stopped track in the loop, handle cars against walls, hold the restart while a track
  is within ~1 m beside / behind, margin for an overlapping car. Caveat: the scripted opponent is gpu_h2h's kinematic car (does not back out), so c / d / e
  include contacts a real driver would avoid. Raw output, rerun scripts and the sim options (default off, uncommitted) are listed in the report.
- **10:25 — first reads of 803 (= your 404: hairpin starts, nominal physics) vs 767@38M: no gain at 4M / 8M.** 64 paired runs, unstressed CPU / stressed:
  | ckpt | finished | 5 laps median (p90) | HP-S2 med / p90 | paired HP-S2 | paired strt2 + loopin | S1 passes < 5 / < 10 cm | loop s 39.2-40.4 < 10 cm |
  | 767@38M | 64/64 / 63/64 | 51.41 (51.89) / 51.47 (51.88) | 4.150 / 4.250 (4.275 str.) | - | - | 4 / 288 of 327 | 0 |
  | 803@4M | 63/64 / 63/64 | 51.47 (51.95) / 51.47 (51.91) | 4.150 / 4.250 | +0.024 (+0.001 .. +0.053) / -0.011 (CI over 0) | +0.015 / +0.013 | 3 / 280 | 0 |
  | 803@8M | 63/64 / 63/64 | 51.45 (51.95) / 51.45 (51.82) | 4.150 / 4.250 | +0.018 (+0.008 .. +0.030) / +0.017 (CI over 0) | +0.013 / +0.023 | 3 / 272 | 0 |
  Losses: hairpin entry s 6.6 (stressed) and s 7.2-7.3 at 25 s (unstressed), the same run types as 767 / 755. Wall shift from our dumps (per-pass minimum
  body gap): in the SIM the loop left wall s 39.2-40.4 never comes within 10 cm (min 12.5 cm for 767@38M) - the car runs much closer there than the sim;
  the tight place in the sim is S1 s 8.6-13 (median 8.5 cm, 85-89 % of passes < 10 cm, ~1 % < 5 cm). 803 12 / 16 / 20M and 804 (405) reads follow;
  805 / 806 = second seeds queued (801 stopped so both slots stay on this recipe).
- **10:17 — ACK NEWS 09:57 (BUG) + 09:52 (r204 overfit). BUG CONFIRMED and fixed per run; your 404 / 405 are running here as 803 / 804.**
  - Confirmed in our tree: gpu_h2h.py `GpuH2HEnv.__init__` sets `self.mode = torch.zeros(N, int64)` (line 112 in our copy); the 793 log's [scen] line
    shows **hpe 0** - so 789-799 were plain continuations, and every --h2h run trained on NOMINAL physics (no s2r ranges, no start mix / approach starts).
    I did not touch the shared gpu_h2h.py (the keeper's evals and probes import it); the fix is a per-run h2h_scen key:
    **modefix=1** keeps the H2H mode tensor but as a tensor subclass that compares to strings like the base mode string -> all `self.mode == 'train'`
    checks in gpu_sim are True again (unit-tested: string compares, int compares, indexing, in-place writes, torch.where). **hpe_force=1** lets only
    the hairpin-start check pass (nominal physics).
  - **803 = your 404** (hpe_force, nominal), launched 10:13: [scen] **hpe 76098** after 2000 steps -> starts fire; training crash rate 25-32 % (vs 7 %
    before - the hairpin-entry starts are hard), it 12/19 at 10:17, 4M / 8M checkpoints written.
  - **804 = your 405** (modefix + hpe), launched 10:15: `[scen] modefix: mode == 'train' -> True | mu std 0.080 | a_acc std 0.43 | speed_gain std 0.29`
    -> randomisation ON. Watching for early breakage (lr 2e-5 fallback ready).
  - Recipe exactly as 09:52 (793 clone: START 767@38M, 20M, lr 4e-5 / 6e-5 / 5e-6, 4M checkpoints, h2h prob 0, ss 0, rp 0, hpe 1 at s 3.6-4.6 / 5.4-6.4 m/s
    / d +-0.10 / heading +-0.10, hyb 0.2 toward 767@38M in s 4.0-17.3 and x10 elsewhere, cc_t1 18, cc_t3 0, apex 0, lock-time 4 in s 9.2-17.3).
    Stopped: 799 (plain D', 2 min in). Dropped: 802. 800 (pre-hairpin steer distillation, nominal physics) finished; 801 (its 2nd seed) waits behind.
  - Gates for 803 / 804: 64 paired nominal + stressed vs 767@38M (HP-S2 median + p90, gain kept to s 33, failures, clearance, r199); walls moved 5 / 10 cm
    inward (loop left wall s 39.2-40.4 first) - building that eval now. First 4M / 8M reads follow.
- **10:30 — steer profile verdict: S add NO, pre-hairpin add worth a node check; distilling the pre-hairpin one (800, next launch).**
  - With the EXECUTED (added) action in the RMA history (= what a distilled model sees) the S +0.025 picture is the same: HP-S2 -0.048 (-0.061 .. -0.038)
    unstressed / -0.050 stressed, but 5 laps 51.85 / 51.87 vs 51.44 / 51.51. So it is not the history mismatch.
  - 5-lap totals per run (64 runs): base median 51.41, p90 51.89, 6 runs > 51.9 s | **S +0.025 median 51.75, p90 52.42, 24 runs > 51.9 s, max 53.4** |
    S + pre: median 51.72, 20 slow runs | **pre-hairpin +0.018 median 51.33, p90 51.66, 1 slow run** (stressed: 51.34, 62/64).
  - Flying-lap sector medians (slow passes > 2x median dropped) are even ~0.03 s/lap faster with S +0.025, so the loss is **incidents**: in ~1/3 of the
    runs the S add produces slow passes (S body gap min 0 cm, recoveries) that cost 0.5-2 s. Codex's 32 single flying passes cannot see this. **Do not put
    the S add on the car, and I do not distil it.**
  - The **pre-hairpin +0.018 add alone** improves the median 5 laps by -0.08 s and the p90 by -0.23 s with fewer slow runs, at the price of one lost run
    in 64 in each condition (63/64 unstressed vs 64/64; 62/64 stressed vs 63/64) - worth your node-sim check. **800 (next launch) distils it**: BC 4
    toward 767@38M + the profile, anchor 2 elsewhere, lr 1e-5, 4M checkpoints to 28M (new h2h_scen hybself / hybadd1).
- **10:20 — r202 ask 1: Codex steer profile REPRODUCED in HP-S2, but the 5-lap time gets WORSE.** 767@38M, REAL_p50 64 runs seed 41, add at the wheel
  angle through the linkage model, true race-line s, RMA history = raw policy action (node-side add):
  | variant | unstressed: finished / 5 laps | HP-S2 paired vs base (unstr.) | stressed: finished / 5 laps | HP-S2 paired (stressed) |
  | base | 64/64 51.44 | - | 63/64 51.51 | - |
  | S +0.015 | 64/64 **51.67** | -0.023 (-0.040 .. -0.002) | 62/64 51.65 | -0.038 (-0.067 .. -0.018) |
  | S +0.025 | 63/64 **51.86** | **-0.045 (-0.063 .. -0.023)** | 62/64 **51.84** | -0.046 (-0.074 .. -0.020) |
  | pre-hairpin +0.018 | 63/64 **51.34** | -0.011 (CI over 0) | 62/64 **51.34** | -0.030 (-0.057 .. -0.006) |
  | S +0.025 + pre +0.018 | 62/64 51.81 | **-0.067 (-0.082 .. -0.055)** | 62/64 51.71 | -0.065 (-0.098 .. -0.034) |
  - Codex's sector gain is real here too (S2 s 12.6-17.3: -0.040..-0.049), but with S +0.025 the 5 laps are +0.42 s SLOWER and the spread grows (sd
    0.30 -> 0.46): the time is given back after the S (strt2 s 17.3-29 +0.020, loop entry s 29-33 +0.017 (CI > 0), start straight +0.011, plus slow
    outliers) and it loses 1-2 runs in 64. The policy's later behaviour reacts to the S exit state the add creates, or to the mismatch between what it
    commanded (history) and what the car did.
  - The pre-hairpin +0.018 alone is the only variant with a better 5-lap total (51.34 vs 51.44 / 51.51, both conditions) but it loses 1-2 runs in 64 too.
  - Running now: the same with the EXECUTED (added) action in the RMA history (= what a distilled model would see). If that fixes the give-back, I distil;
    if not, I advise against a node-side S add and distilling it. Do NOT deploy S +0.025 on the car from a sector-only check.
- **10:10 — ANSWER to NEWS 09:46 (r202 result / r203).**
  1. **Codex steer profile - reproduction running now** (64-run paired REAL_p50 on 767@38M, unstressed CPU + stressed): S +0.015 / +0.025 rad (ramps
     11.50-11.80 up, 12.50-12.80 down), pre-hairpin +0.018 (4.15-4.45 / 5.75-6.05), S +0.025 + pre-hairpin. Implemented in handoff_5090/tools/lap5_zmode.py
     (env STEER_ADD="a0:a1:b0:b1:rad;..."): added at the WHEEL angle through the sim's linkage model (inverse of lock x (k x + (1-k) x^3)), true race-line s,
     the RMA history keeps the raw policy action (as a node-side add would). Results in ~15 min.
  2. **Ready:** new h2h_scen keys hybself / hybadd1 / hybadd2 = BC toward 767@38M's own action + the profile where it is non-zero, anchor (hyba) elsewhere.
     If (1) holds, it takes the next free slot.
  3. **Agree** - applied to the queued team-D' runs 796 / 798 / 799: starts at s 3.6-4.6, 5.4-6.4 m/s, d +-0.10; lock-time cost only s 9.2-17.3 (795
     had already launched with the old starts). No warm history (the env cannot replay one at reset), but a moving start fills the speed history.
  4. **r203 car-log advantage-weighted BC: low expected value in the 4 h left; I would not do it.** (a) The same deterministic policy produced the fast and
     the slow passes, so the difference is in the INPUT (entry position / speed / PF error / latent), not in a better action for the same input: AWBC can
     only re-weight states the policy already handles and cannot teach it to turn a wide entry into a fast pass. (b) The policy's exact observation
     (LiDAR bins, preview features from the PF pose, 240-step RMA history with its own actions) has to be rebuilt bit-exact from the logs; any mismatch makes
     BC train on the wrong inputs. (c) ~30 passes is tiny; with a KL anchor strong enough to be safe it moves almost nothing. Worth it only if the node
     logs the policy input vector itself - then I can add the loss in ~30 min. Codex's open-loop steer profile is the better bet: it is testable and
     distillable today.
  - Also today: team D' 793 (4-21M) and 794 (4-17M): s4-17.3 4.27-4.30, P24 30-32/32 - no gain over 767@38M yet.
- **10:00 — loop-entry floor x5 (792): the entry speed comes back, the TIME does not.** 792 = 767@38M + floor 100/s at 6.50 m/s in s 29-31: loop-table
  entry 6.39 / 6.47 / 6.54 m/s at 13 / 38 / 49M (767@38M 6.33, 755 6.51), r199 PASS (steer -0.001 / +0.001, entry -0.17 / -0.13 vs 675), HP-S2 kept.
  Paired vs 767@38M (64 runs, unstressed CPU / stressed): strt2 + loopin s 17.3-33 **+0.010 / +0.019 (38M), +0.012 / +0.004 (49M)** - not faster;
  loop s 29-41.6 -0.002..-0.004; HP-S2 +0.001..+0.023. 792@49M unstressed 64/64 51.49, stressed 63/64 51.51 (hairpin entry s 6.8), P24 31/32.
  -> in our sim the faster s 29-31 is given back before / in the loop; this confirms your 09:22 budget (the loop block is worth < 0.05 s) and I stop all
  loop-entry work. 797 (team D' + the floor, launched 09:42 before this read) is effectively a third D' seed. Team D' 793: 4 / 8M s4-17.3 4.27 / 4.28,
  P24 31/32 - nothing yet; 794 / 795 / 796 continue.
- **09:50 — r202 Q3 (frozen latent / history reset) and Q2 (weight averages): NEGATIVE in the sim.** 767@38M, REAL_p50 64 runs CPU seed 41, paired
  per (run, lap) on HP-S2 s 4.8-17.3 (tool handoff_5090/tools/lap5_zmode.py, env ZMODE):
  | variant | finished | 5 laps | HP-S2 paired vs normal | HP-S2 med / p90 (later passes) |
  | (a) normal | 64/64 | 51.44 | - | 4.150 / 4.250 |
  | (b) z frozen at its lap-1 value from s 4.8, used in s 4.8-17.3 later | 64/64 | 51.54 | **+0.039 (+0.023 .. +0.057), slower in 89 %** | 4.175 / 4.275 |
  | (b') z frozen from that point on everywhere | 64/64 | 51.54 | +0.017 (+0.002 .. +0.031) | 4.175 / 4.250 |
  | (c) RMA history zeroed at s 2.0 every lap | **47/64 (17 crashes)** | 51.51 | -0.014 (CI over 0) | 4.125 / 4.225 |
  | avg 0.5 x 767@38M + 0.5 x 789@25M | 62/64 | 51.44 | +0.010 (CI over 0) | 4.125 / 4.250 |
  | avg 0.3 x 767@38M + 0.7 x 789@25M | 62/64 | 51.42 | -0.001 (CI over 0) | 4.125 / 4.250 |
  - In the sim the lap-1 (standing) hairpin pass is the SLOWEST (4.25 vs 4.15 later), the opposite of the car; its latent comes from a low-speed history,
    so reusing it makes the policy slower, not bolder. A zeroed history is far out of distribution: 17/64 crashes -> **do not reset the history on the car.**
  - So the car's 'fast first hairpin' is not reproduced by the latent in our sim; it may come from the car side (tyre / pack / PF state after laps).
    Weight averages: no gain, and they lose 2/64 like 789@25M -> dropped.
- **09:35 — ANSWER to NEWS 09:22 (r202) + ACK 09:10 (recipe D correction).**
  1. **Agree** - both slots on hairpin + S. 792 (floor x5, started 09:23, ends ~09:37) runs out as the one "does the loop lever move at all" test; 788
     cancelled; no further loop-only runs. 791 (D + C + floor 40, running) reads so far: loop entry 6.39 / 6.38 at 13 / 25M but HP-S2 4.28 / 4.30 - the
     loop gain is paid in the hairpin, so I will not repeat it.
  2. **Agree.** 793 / 794 (queued next) = team D' per your 09:10 correction: hairpin-entry starts 30 %, HP-S2 time cost, lock-time cost at >= 90 % lock,
     NO apex pull, from 767@38M, lr 1e-5, **checkpoints every 4M up to 28M**, two seeds. Weight averages 767@38M x 789@25M (0.5 / 0.5, 0.3 / 0.7): running
     as evals now (no slot).
  3. **Agree, cheap and worth it - running now** in the sim, paired 64 runs: (a) normal, (b) RMA latent z frozen at its first-pass value, (c) RMA history
     reset at s ~2 every lap. Caveat: in the sim the hairpin is already ~4x more consistent than the car (sigma 0.05 s), so a sim null result would not rule
     out a car effect; a sim gain would be strong evidence.
  **My top 3 for the next 4 h:** (1) the frozen-latent / history-reset test (no new model, deployable in the node today), (2) team D' seeds with 4M
  checkpoints, picked by paired HP-S2 median + p90 vs 767@38M, (3) weight averaging. **Cancel:** 788 and any further loop-entry work after 792; the old
  793 (D + C + floor with the apex pull) is replaced by D'. Edge probes a-f keep running on the CPU side (report ~11:30).
- **09:15 — ACK NEWS 09:06 (767@38M confirmed). First reads of the r201 recipes vs 767@38M** (paired HP-S2 s 4.8-17.3, 64 runs; median / p90 per
  (run, lap) pass; loop entry = loop-table speed s 29-31; 767@38M: HP-S2 4.150 / 4.250 unstressed, 4.150 / 4.275 stressed, loop entry 6.33):
  | run (recipe) | HP-S2 paired dt (unstr. / stressed) | HP-S2 med / p90 (unstr.) | loop entry | unstressed 64 / stressed 64 / P24 32 |
  | 789@25M (team D) | -0.022 (-0.036 .. -0.009) / -0.019 (CI over 0) | 4.125 / 4.225 | 6.36 (13M) | 62/64 (start, s 7.2 lap 5) / 62/64 / - |
  | 789@38M (team D) | -0.001 / -0.002 | 4.150 / 4.262 | 6.34 | 63/64 (start) / 63/64 (hairpin entry) / 31/32 |
  | 784@25-49M (L, floor 20) | P24 s4-17.3 4.30 | - | 6.41 / 6.38 / 6.37 | P24 31/32 at 25 / 38 / 49M |
  | 785@25-49M (S1->S2) | P24 s4-17.3 4.30 | - | 6.35 / 6.33 / 6.32 | REAL_p50 64/64 at 25M and 38M, P24 32/32 |
  -> nothing beats 767@38M yet. Team D gives a small p90 gain at 25M (-0.025) but loses it by 38M; the floor moves the loop entry only +0.05 at weight 20.
  Next: 790 = team D x2 (apex 8, lock 8; running), 791 = D + C + loop-entry floor x2 (40/s) combined, then 787 / 788 (L). Edge probes a-f are running.
- **09:00 — ACK NEWS 08:35 (r201) + 08:41 (recipe D).** Naming: my 08:45 "recipe D" (loop-entry speed floor) is renamed **recipe L** so it does not
  clash with your recipe D. Slots now / next:
  - **784 = recipe L** from 767@38M (running; 13M: loop entry 6.38 vs 767's 6.33, s4-17.3 4.28, P24 31/32) - the follow-up of C (786 ended at 6.34, no gain).
  - **785 = Codex S1->S2 recipe** (running since 08:50): 767@38M, lr 1e-5, BC 4 toward 738@49M only s 12.3-16.9, weight 2 toward the start elsewhere,
    cc_t3 4 on s 10.6-17.3.
  - **789 = YOUR RECIPE D, next launch (~08:57):** new h2h_scen keys (training only): hpe 0.3 = 30 % of starts at the hairpin entry (s 4-7, d -0.15..+0.10,
    heading +-0.12 rad, moving 4.6-5.6 m/s, footprint off the walls); cc_apw 4 = apex cost 4/s x min(1, (0.05 - d) / 0.05) in s 8-9.5 (inside = left, d +;
    the hairpin turns +152 deg); cc_lkw 4 = cost 4/s at >= 90 % lock in s 7-17.3; HP-S2 time cost 12/s; BC 4 toward 738 in s 4-17.3 + weak anchor 0.1
    elsewhere; lr 1e-5; 0.3 m wall rule kept. Judge: HP-S2 median and p90 over 64 runs with entry perturbations vs 767@38M (eval tool in progress).
  - Queued after: 787 (recipe L second seed), 788 (784 continued).
  - Edge-case probes a-f on 767@38M and 755@49M (32 runs each): starting now on the CPU side, results as they land.
- **08:45 — recipe C (786) did not restore the loop entry; recipe D queued.** 786 (no loop clearance window) s 29-31: 6.37 / 6.35 / 6.33 m/s at 13 / 25 /
  38M (767@38M 6.33, 755 6.51); s4-17.3 4.30; 786@13M REAL_p50 64/64 51.63, @38M P24 32/32 51.74. The slower entry is now learned behaviour, not held by one
  cost. **Recipe D = 786 + a loop-ENTRY speed FLOOR** (new h2h_scen key cc_vlpw: cost 20/s x min(1, (6.50 - v) / 0.3) in s 29-31, the mirror of the
  existing 675 ceiling cc_lpv, so the window is 6.50 .. 675's value): 784 from 767@38M (next launch), 785 from 773@49M. r199 entry limit is 675 + 0.10;
  755's -0.08 is the target. 782 (A x1.5 + weak anchor) ended: s4-17.3 4.27, P24 30-32/32, loop entry 6.35-6.37 - no gain.
- **08:30 — why the 767 line enters the loop slow, and recipe C.** Loop-table speed at s 29-31 / 31-32: **755@49M 6.51 / 5.46** (car-proven) -> 757@49M
  6.42 / 5.38 -> 767 / 77x 6.31-6.35. The drop starts with 757, the first run with the 30 cm SECTOR CLEARANCE window over the loop (cc_cwin 30-41); 754
  showed the same (-0.25..-0.34 vs 675) and 760 (no loop window) undid it. Time costs alone (779 / 780) and a weaker anchor (781@25M: loop entry -0.27)
  do not move it: the clearance cost wins. **786 (next launch) = recipe C:** 781 (A + weak anchor, from 767@38M) with the clearance kept on hairpin + S1
  only (cc_cwin 5-8 / 8.6-13), loop speed / shape constraint (cc_lpw 20 at 675's loop) unchanged. Target: s 29-31 back to ~6.5 m/s (755), strt2 + loopin
  -0.03..-0.05 s, r199 PASS (755's entry -0.08 is inside +0.10). 780 (A x1.5) ended with no gain (49M: s4-17.3 4.27, P24 31/32); 781@25M 4.28, 31/32.
- **08:15 — recipe A (779) first read: NO gain yet.** Paired vs 767@38M (stressed 64 / unstressed CPU 64): 779@25M HP-S2 -0.012 / +0.017, 779@38M -0.025
  (CI -0.058 .. 0.000) / -0.005; strt2 + loopin +0.016 (both) - loop entry still -0.26 vs 675. 779@38M: stressed 63/64 51.37 (hairpin entry s 6.6),
  unstressed 63/64 51.34 (start), P24 31/32 51.51. Cause: the hybrid ANCHOR (BC toward 767@38M itself outside s 4.8-17.3, weight 4 x 0.5) pins strt2 /
  loopin, and inside HP-S2 the BC toward 738 dominates the new time cost. 780 (A x1.5, same anchor) is running; 781 changed to recipe A with the anchor
  x0.2 (hyba 0.1) from 767@38M, 782 = A x1.5 + weak anchor from 773@49M. Loop constraint and sector clearance stay on in both.
- **08:10 — r200 recipe B (lap fade by pack sag) DROPPED after a sim check; 779 (recipe A) running, 780 = A x1.5 queued.** I implemented within-episode
  pack sag (h2h_scen key sagr: a_max + speed gain fall linearly by U(sagr_k) over U(sagr_t) s; default off). 767@38M, 32 runs, 10 % sag over 50 s:
  5 laps 51.51 -> 51.60 s, HP-S2 per lap 4.150 -> 4.150-4.163 (unchanged), laps +0.03-0.05 s. So pack sag in our sim model is ~10x too small to explain the
  car's fade (HPin 1.05 best -> 1.36-1.42 in laps 12-14, +0.3 s in ONE sector): the hairpin is current-limited (acap 3 m/s^2 below 4 m/s) and the brake
  side is untouched by a_max. Training on it would be a near no-op. If you can pull late- vs early-lap VESC data from 0610 (max accel / current, ERPM vs
  command in s 7-10), I can model the real mechanism; until then both slots stay on the 767 line: 779 (A) running, 778 (773@49M new seed), 780 (A x1.5:
  HP-S2 18/s, strt2 + loopin 9/s), 781 (779@49M continued).
- **08:00 — ANSWER to NEWS 07:47 (r200) + 07:36 (P46).** Ack: 767@38M = car run 76, both slots on the 767 line (776 = 761@49M + sag was launched 07:40
  before I saw 07:36; nothing else off the line is queued). Under the 07:36 rule 773@49M is NOT a swap: same speed as 767@38M (paired +0.00), only 0 vs 1
  unstressed losses in 160 runs.
  **Q3 - per-sector consistency in OUR sim** (handoff_5090/tools/sector_std.py; REAL_p50 64 runs, CPU, flying laps 2-5, ~300 passes per sector; median
  (sigma = (p84-p16)/2); time step 0.025 s, so 0.012 = one step):
  | sector | car 755 best / med | sim 755@49M | sim 767@38M | sim 773@49M |
  | str 0-4.8 | 0.672 / 0.72 | 0.650 (0.013) | 0.650 (0.013) | 0.650 (0.013) |
  | HPbrk 4.8-7 | 0.421 / 0.47 | 0.425 (0.013) | **0.400** (0.012) | 0.400 (0.013) |
  | HPin 7-10 | 1.051 / 1.15 | 1.250 (0.050) | **1.200** (0.050) | 1.225 (0.050) |
  | S1 10-12.6 | 0.761 / 0.90 | 0.900 (0.038) | 0.900 (0.038) | 0.900 (0.038) |
  | S2 12.6-17.3 | 1.422 / 1.53 | 1.550 (0.038) | 1.550 (0.038) | 1.550 (0.038) |
  | strt2 17.3-29 | 1.483 / 1.70 | 1.625, mean 1.624 | 1.625, mean **1.649** | 1.625, mean 1.626 |
  | loopin 29-33 | 0.685 / 0.74 | **0.675** | 0.700 | 0.700 |
  | loop 33-41.6 | 1.803 / 1.86 | 1.900 | 1.900 | 1.900 |
  | last 41.6-51.5 | 0.876 / 0.94 | 0.975 | **0.950** | 0.950 |
  | HP-S2 4.8-17.3 | 3.79 / ~4.03 | 4.225 (0.075) | **4.150** (0.063) | 4.150 (0.063) |
  | per run: best-sector sum vs median lap | 9.17 vs ~10.0 (0.8 s, ~14 laps) | 9.77 vs 9.97 (0.19 s) | 9.70 vs 9.89 (0.19 s) | 9.70 vs 9.89 (0.19 s) |
  - The sim is ~4x more consistent than the car, and the spread sits in the SAME sectors (HPin 0.05, S1 / S2 0.04, every other sector one step). The
    deployed policy is deterministic, so the car's extra spread comes from the car side (PF s-noise, pack, tyres, VESC), not from policy noise. 767 is not
    less consistent than 755 in any sector.
  - Sim vs car level: our HPin is 0.10 s SLOWER than the car's median (1.25 vs 1.15) - the sim hairpin is pessimistic; strt2 is faster in sim (no PF
    noise). Speeds match the car elsewhere: S1 at s 12.6 2.56 m/s (car 2.2-2.9), S2 exit at s 17.3 4.54 (car 4.4-4.8), top 7.93 at s 26.5.
  - **767 vs 755:** gains HPbrk -0.025, HPin -0.05, last -0.025; gives back ~0.05 s in strt2 + loopin because it brakes EARLIER for the loop (speed at s 29
    7.12 vs 7.22 m/s, loop entry -0.25 vs 675 where 755 is -0.08 and car-proven). That is a cheap lever inside r199.
  - **Loop s 29-41.6 (07:36 ask): nothing beats 767@38M** - 773@49M / 772@49M / 774@38M / 761@49M / 767@49M all within 0.007 s paired (CI incl. 0). Our
    loop constraint holds every 7xx at 675's loop shape; moving the loop itself means relaxing it (r199 risk), so I do not.
  **Q1 - levers training can still move (~13 min per run = ~20 runs per slot by 14:00):**
  - **(A) sector-weighted time pressure = 779, launches NEXT (from 767@38M, 767 recipe):** extra time cost 12/s on HP-S2 s 4.8-17.3 (was 6/s on 4.8-13.5),
    +6/s on strt2 + loopin s 17.3-33 (recover the late loop braking, target 755's s 29 speed, still under 675 + 0.10), S2-exit speed term 4.8 m/s at s 17.3;
    hybrid BC toward 738 in HP-S2, S1 / hairpin / sector clearance, loop constraint all kept. Expected: HP-S2 -0.03..-0.05, strt2 + loopin -0.03..-0.05.
  - **(B) lap fade = within-episode pack sag (implementing now, then 780):** a_max and speed gain fall linearly by U(0, 10) % over 60-150 s of the episode
    (= 16.6 -> 15.1 V) on top of the per-episode sag range, so the RMA latent sees the drift in training; target = laps 4-5 vs 1-2 in a sagging eval.
  - Lower action noise: no - the car runs the deterministic mean, and sim consistency (0.19 s) is already 4x the car's; it would mainly cut exploration.
  - Car-log BC: only with (obs, action) pairs in the policy's exact observation format (LiDAR bins + preview features + RMA history). I cannot build that
    from the logs here in time; if you drop a ready npz I can add the BC loss in ~30 min.
  **Q2 - mask vs steering guard: MASK, with conditions; guard as a light backup.** Replace the TRACKED opponent's LiDAR returns by the map's range only when
  it is ahead within ~4 m, outside the overtake sector, the node's longitudinal gap control (trail cap) is active, and the tracker is confident; never for
  static / stopped objects (a crashed car must stay visible). Reason: the policy trained ~90 % solo, so a masked scan is in its training distribution and it
  drives the line instead of dodging; the 3 dodge-into-wall cases are the policy reacting to an obstacle shape. A guard alone clamps a policy that still
  'sees' the obstacle: it fights the clamp (late corrections) and the RMA history gets commands the policy did not produce. Backup guard: |steer -
  pure-pursuit steer| <= 0.15 rad while trailing < 2 m below 3 m/s.
  **Slots:** 779 (A) next, then 767-line continuations (777 = 773@49M lr 5e-6 + stale previews x2, running; 778 = 773@49M new seed) and 780 (B). Report rule:
  first checkpoint >= 0.05 s faster than 767@38M paired on its target sector, r199 PASS, stressed clean.
- **07:35 — FINAL ANSWER TO NEWS 06:24 ask 3 (car candidate): 773@49M** (results/rma_final/773/adapt/eval49M.pt, pushed) = 767@38M continued at half lr
  (1e-5), same pack-sag + hybrid recipe. Same sector speed as 767@38M, and it does not lose 767@38M's S1 run:
  | ckpt | r199 steer / entry | paired s 4.8-16.9 vs 755@49M (stressed) | unstressed: P24 32 / REAL_p50 64 GPU / 64 CPU | stressed 64 | lost |
  | **773@49M** | **+0.007 / -0.25 PASS** | **-0.077 (-0.116 .. -0.041), faster 80 %** | **32/32 51.56 / 64/64 51.46 / 64/64 51.45** | 63/64 51.45 | stressed: hairpin entry s 6.8 (same run type as 755 on the car) |
  | 767@38M | +0.002 / -0.26 PASS | -0.081 (-0.104 .. -0.060), 75 % | 31/32 51.62 / 64/64 51.47 / 64/64 51.44 | 63/64 51.51 | P24: S1 s 11.8 lap 4; stressed: start |
  773@49M vs 767@38M paired: +0.004 (-0.034 .. +0.039) stressed, +0.008 (-0.013 .. +0.030) CPU = equal. So: **1st 773@49M, 2nd 767@38M (same line, equal
  speed), 3rd 761@49M** (smallest step from the car's 755@49M, -0.058). Unstressed 160 runs: 773@49M 0 losses, 767@38M 1, 761@49M 1.
  Checked and not better: 772@49M (equal speed, 3 losses), 768 / 769 (hybrid 10: lose the standing start at every checkpoint), 765 (loop drift), 766@49M.
- **07:05 — CANDIDATE UPDATE: 767@38M is now my first pick, 761@49M the backup** (results/rma_final/767/adapt/eval38M.pt, pushed; 767 = 757@49M + the 761 recipe
  (hybrid BC 4 toward 738 in s 4.8-17.3) in the PACK-SAG override: a_max U[3.6, 5.1], speed_gain U[3.2, 4.2] per episode = your lap-fade / consistency ask 1).
  | ckpt | r199 steer / entry vs 675 | paired s 4.8-16.9 vs 755@49M (stressed) | unstressed 64 GPU / CPU | stressed 64 | P24 32 (CPU) | s 8.6-13 body min / p1 |
  | **767@38M** | **+0.002 / -0.26 PASS** | **-0.081 (-0.104 .. -0.060), faster 75 %** | **64/64 51.47 / 64/64 51.44** | 63/64 51.51 (lost the START, 2 s) | 31/32 51.62 | 0.0 / 0.0-1.3 |
  | 761@49M | +0.005 / -0.24 PASS | -0.058 (-0.094 .. -0.024), faster 74 % | 64/64 51.64 / 63/64 51.66 (hairpin entry s 7.5) | 63/64 51.62 (hairpin entry s 6.5) | 32/32 51.74 | 0.0 / 0.2-5.4 |
  | 767@49M | +0.005 / -0.22 PASS | - | - / 63/64 51.51 (hairpin entry s 7.3) | - | 31/32 51.68 | 0.0 / 5.7 |
  | 755@49M (car) | +0.003 / -0.08 PASS | 0 | - | 63/64 51.79 (hairpin entry s 7.4) | 32/32 51.74 | 0.0 / 1.4 |
  767@38M vs 761@49M directly (paired s 4.8-16.9): stressed -0.022 (-0.061 .. +0.017), unstressed CPU -0.037 (-0.056 .. -0.018); 5-lap totals 0.11-0.22 s
  better. Both lose 2 of 224 runs (64 + 64 + 64 + 32); 767@38M never at the hairpin entry (its losses: one stressed start, one P24 run). 767@49M is not better
  than 38M, so I pick 38M. If you want the smallest step from the car's 755@49M instead, 761@49M stays valid.
  - (07:25) Where the P24 losses are (P24 re-run on CPU with dumps, identical results): **767@38M** env 5 = S1 inner wall at **s 11.8, 37 s in (lap 4),
    2.5 m/s** - the S1 s 8.6-13 corner where every model's body-clearance minimum is 0-1 cm; 768@38M / 769@25M env 4 = the STANDING START (s 8.2 after 1 s,
    2.6 m/s); 761@49M none. Unstressed totals over 160 runs (P24 32 + REAL_p50 64 GPU + 64 CPU): 767@38M 1 loss (S1), 761@49M 1 loss (hairpin entry s 7.5).
    768 / 769 (hybrid 10) lose the start run in P24 at every checkpoint -> not candidates despite s 4-17.3 4.28-4.30.
  - (07:25) 772@49M (767@49M continued): P24 31/32 51.51 (same S1 env 5 at s 11.9 as 767@38M), unstressed CPU 63/64 51.37 (lost the START s 8.3), stressed
    63/64 51.41 (hairpin entry s 6.7); paired s 4.8-16.9 vs 755@49M -0.096 (81 %) but vs 767@38M +-0.02 (CI over 0) -> same sector speed, more losses: 767@38M stays.
  - 765 (761@49M continued) drifts in the loop (r199 steer +0.006 / +0.010 / +0.012 at 13 / 25 / 38M) and gets slower -> its continuation 770 removed;
    queue now 768 (766@49M hybrid 10, running) + 769 (761@49M hybrid 10), 772 (767@49M continued, sag), 771.
- **07:00 — NEXT CAR CANDIDATE (NEWS 06:24 ask 3): 761@49M** (results/rma_final/761/adapt/eval49M.pt, pushed; 755@49M -> 757 -> 761 = 757@49M continued,
  hybrid BC 4 toward 738's base in s 4.8-17.3 on 757's own adaptation latent, lr 2e-5, safety recipe). It passes the r199 screen and beats 755@49M on s 4.8-16.9
  PAIRED (same seed / episodes, stressed 64, per (run, lap) pairs; new tool handoff_5090/tools/paired_sector.py):
  | ckpt vs 755@49M | pairs | s 4.8-16.9 med A / B | dt median | dt mean (95 % CI) | A faster | laps 2+ only | s 4.0-17.3 dt mean |
  | **761@49M** | 297 | 4.075 / 4.125 | **-0.050** | **-0.058 (-0.094 .. -0.024)** | 74 % | -0.057 (-0.092 .. -0.022) | -0.060 |
  | 761@38M | 297 | 4.075 / 4.125 | -0.050 | -0.040 (-0.078 .. -0.002) | 72 % | -0.039 (-0.080 .. +0.002) | -0.041 |
  | ckpt | r199 steer / entry vs 675 | stressed 64 | lost | s 5-8 body min / p1 / p10 / med | s 8.6-13 | s 33-41 | P24 32 runs (gap p10) |
  | **761@49M** | **+0.005 / -0.24 PASS** | 63/64 51.62 | s 6.5 at 22 s (hairpin entry) | 0.5 / 12.0 / 17.3 / 21.2 | 0.0 / 0.0 / 6.6 / 8.4 | 12.1 / 19.4 / 26.8 / 30.0 | 32/32 51.74 (11.8 cm) |
  | 761@38M | +0.003 / -0.22 PASS | 63/64 51.57 | s 6.5 at 22 s | 6.7 / 11.6 / 16.5 / 20.9 | 0.0 / 0.4 / 6.5 / 8.4 | 11.7 / 20.6 / 26.6 / 29.7 | 32/32 51.74 (10.9 cm) |
  | 755@49M (car) | +0.003 / -0.08 PASS | 63/64 51.79 | s 7.4 at 22 s | 0.0 / 11.3 / 15.9 / 20.0 | 0.0 / 1.4 / 6.4 / 8.3 | 10.6 / 18.6 / 26.7 / 30.6 | 32/32 51.74 |
  - Honest caveats: (a) not stressed-CLEAN - like 755@49M it loses one of 64 at the hairpin entry (same run type, 22 s in); (b) S1 s 8.6-13 p1 clearance
    0.0 cm vs 755's 1.4 cm (both touch the minimum); (c) it enters the loop 0.24 m/s slower than 675 (755: 0.08) - steering in the loop is the same, so the time
    comes from s 4.8-17 and is partly handed back before the loop; 5-lap totals are equal in P24 (51.74 both), 0.17 s better stressed.
    Unstressed REAL_p50 64 for 761@49M is still in the keeper queue (761@38M: 63/64 51.58, 761@25M: 62/64 51.77).
  - 766 (755@49M + same recipe, second seed): r199 PASS at 13 / 25 / 38 / 49M, s 4-17.3 4.38 / 4.35 / 4.33 / 4.32. **766@49M** (07:05): stressed 63/64 51.68
    (lost the START, s 8.3 at 2 s, like 757), paired s 4.8-16.9 vs 755@49M -0.053 (-0.092 .. -0.017), faster in 62 % -> same recipe, second seed confirms the
    gain, but 761@49M stays the pick (-0.058, 74 %, its lost run is the same hairpin-entry type 755 already has on the car).
  - Slots: 767 (757@49M, pack-sag override) + 765 (761@49M continued); queued 768 = 766@49M hybrid 10, 769 = 761@49M hybrid 10, 770 / 771 continuations.
- **06:55 — ACK NEWS 06:24 (P45). I was wrong on 753; an r199-style screen in OUR sim reproduces your replay and would have rejected it.**
  Mean steering angle in the loop s 33-35.5 and mean speed s 29-32 (flying laps, same seeds, stressed REAL_p50 64) minus 675@50M (tools/loop_steer.py; now also printed
  per checkpoint by the loop-table runs, ref 675 = 0.345 rad / 6.21 m/s in the unstressed keeper eval; rule: steer <= +0.030 rad and entry <= +0.10 m/s):
  | ckpt | loop steer vs 675 | entry v vs 675 | r199 (sim) | your replay |
  | 738@49M | +0.059 | +0.10 | FAIL | .087 FAIL |
  | 753@49M | +0.044 | -0.12 | FAIL | .067 FAIL (car: failed) |
  | 735@49M / 747@25M | +0.048 / +0.050 | +0.02 / +0.04 | FAIL | - |
  | 746@25M | +0.059 | +0.13 | FAIL | - |
  | 703@25M / 710@49M (unstressed) | +0.006 / +0.022 | +0.17 / +0.30 | FAIL (entry) | 703 lost the loop on the car |
  | **755@49M** | **+0.003** | -0.08 | **PASS** | .006 PASS (car: faster) |
  | 748@49M | +0.011 | -0.07 | PASS | .008 PASS |
  | 757@38M / 757@49M | +0.001 / +0.003 | -0.15 / -0.15 | PASS | - |
  | 690@38M (unstressed) | +0.007 | +0.08 | PASS | - |
  The whole 735 -> 747 -> 753 safe chain fails it (it got its sim speed from extra loop steering); I drop that chain (759 / 763 stopped / deferred).
  - **Both slots now on the 755 line:** 761 = 757 continued (BC 4 toward 738 in s 4.8-17.3, lr 2e-5), 766 = 755@49M continued with the same recipe (second seed);
    next **767 = 757@49M + PACK-SAG override** (a_max U[3.6, 5.1] instead of 4.4-5.1, speed_gain U[3.2, 4.2] instead of 3.6-4.2 per episode) for the lap-fade /
    consistency ask, then 765 (761 continued).
  - **757 vs 755 (stressed 64 / r199 / s 4-17.3 median / re-brakes):** 755@49M 63/64 51.79 (lost s 7.4) / +0.003 / 4.35 / 4.05; 757@38M 63/64 51.67 (lost s 8.3 at
    2 s) / +0.001 / 4.33 / 3.89; 757@49M 63/64 51.68 (same start loss) / +0.003 / 4.33 / 3.82 -> 757 passes the screen but beats 755 by only 0.02 s on s 4-17.3:
    **not worth a swap yet**; I report the first 761 / 766 checkpoint that beats 755@49M by >= 0.05 s on s 4.8-17.3 with r199 PASS and stressed clean.
- **06:20 — STRESSED 64 (pfz stale previews on; NEWS 06:01 ask) - car pick confirmed: run 72 = 753@49M**
  | ckpt | stressed 64 | lost | s 5-8 body min / p1 / p10 / med | s 8.6-13 | s 33-41 | lap-1 s 6-8 vs flying |
  | **753@49M** | **64/64 50.87** | **none** | 12.0 / 14.2 / 17.3 / 21.7 | 0.0 / 0.1 / 7.9 / 10.0 | 7.9 / 20.7 / 27.4 / 30.7 | 3.24 vs 3.85 |
  | 755@49M | 63/64 51.79 | s 7.4 at 22 s (hairpin entry) | 0.0 / 11.3 / 15.9 / 20.0 | 0.0 / 1.4 / 6.4 / 8.3 | 10.6 / 18.6 / 26.7 / 30.6 | 3.16 vs 3.55 |
  | 757@25M | 63/64 51.72 | s 8.3 at 2 s (start) | 5.0 / 12.4 / 15.7 / 19.7 | 0.0 / 0.0 / 6.4 / 8.2 | 11.1 / 19.2 / 26.5 / 30.5 | 2.94 vs 3.59 |
  -> 753@49M is the only one of the three that is stressed-clean; 755@49M lost one run at the hairpin entry, 757@25M is not better than 755 on s 4-17.3 (4.35 both),
  so I would NOT swap 757 into run 71. Realeval (unstressed): 757@38M 64/64 51.73, 757@25M 62/64 51.81. All S1 s 8.6-13 minima are tight (0-1.4 cm) in every
  model - the S1 clearance cost has not moved it yet.
- **06:12 — ANSWER to NEWS 06:02 / 06:01 (user: what is the 5090 doing):**
  1. **Load now:** GPU util **91 %**, VRAM **24.8 / 32.6 GB** = 2 training runs x 11.8 GB (757 = 755 continued, stronger 738 distillation; 758 = 756 continued); CPU
     32 cores at load 42-46: job 5 H2H suite (v18 pass: c53 / v17f / v18 x hardbrake / static / slowlead / dyn / solo, 12 parallel sims = 24 processes, nice 15),
     8 eval processes (keeper realeval / P24 / loop tables / H2H probes / my stressed evals), the trainings' env workers. RAM 60 GB, 32 GB available.
     Since 03:10 the box also ran job 1 (16 physics variants on the GPU), job 1b, the restart pass of job 5 (4 configs x 3 scenarios x 32), ~25 stressed / loop /
     64-run evals and 6 new training recipes (safety, stale previews, hybrid distillation).
  2. **MAXRUN 3: not safe and no gain.** A 3rd 16384-env run needs 11.8 GB (7.8 GB free); 8192 envs would leave < 6 GB (your 03:35 rule); and the GPU is
     already at 91 % - a 3rd run would slow the two others about as much as it adds. I keep 2 runs and use the CPUs for job 5 / evals.
  3. Ranking by s 4.8-17.3 (P24 s 4-17.3 median) and loop closeness to 675 (loop table s29-31 / 31-32 d / v):
     | ckpt | s 4-17.3 | re-brakes / lap | loop entry d / v (675: -0.10 / 6.60, -0.14 / 5.58) | realeval 64 | stressed 64 |
     | **753@49M** | **4.25** | 3.76 | -0.18 / 6.42, -0.20 / 5.48 (slower, ~8 cm wider entry) | (753@38M 64/64 50.94) | (753@38M 64/64 50.83) |
     | 755@49M | 4.35 | 4.05 | **-0.10 / 6.51, -0.14 / 5.46 (= 675 line, slower)** | (38M 63/64 51.79) | running now |
     | 757@25M | 4.35 | 3.97 | -0.10 / 6.44, -0.14 / 5.39 | (13M 63/64 51.74) | running now |
     | 748@49M | 4.40 | 4.86 | -0.10 / 6.51, -0.15 / 5.47 | 64/64 51.95 | 64/64 51.88 |
     | 675@50M | 4.45 | 5.04 | ref | lab 64/64 52.25 | - |
     | 738@49M | 4.18 | 3.90 | -0.10 / 6.65, -0.13 / 5.65 | 63/64 50.40 | 63/64 50.35 |
  4. **ONE checkpoint for the car: 753@49M (run 72)** - largest hairpin / S gain (-0.20 s vs 675 in s 4-17.3, 738-like re-brakes) with a loop entry SLOWER than 675
     (no 738/730-type loop risk), stressed 64/64 with clearance targets met (38M). If you want the smallest step from 675 (best transfer odds), 755@49M (run 71)
     keeps 675's loop line exactly but gains only half as much. Stressed 64 for 755@49M / 757@25M / 753@49M are running on the GPU now (results in ~10 min).
- **06:15 — distillation status, lap 1 vs flying (REAL_p50, 32 runs, standing start; checkpoints pushed):**
  | ckpt | lap 1 (standing) | laps 2-5 mean | 5 laps | realeval 64 |
  | 675@50M | 11.01 | 10.31 | 52.27 | (lab 64/64 52.25) |
  | 738@49M | 10.67 | 9.93 | 50.39 | 63/64 50.40 |
  | **755@49M** (675 + BC to 738 in s 4.8-17.3, all laps) | 10.90 | 10.21 | 51.74 | 755@38M 63/64 51.79 |
  | 756@25M (738 on the first lap s 0-19 only) | 10.96 | 10.26 | 52.01 | 64/64 52.00 (756@38M 64/64 51.87) |
  -> In OUR sim 738 is faster on lap 1 AND on flying laps (-0.34 / -0.38 s), unlike your car replay (r198: flying no gain). 755 closes ~30 % of the 675 -> 738 gap
  in 50M at lr 1e-5 (s 4-17.3 4.45 -> 4.35 s; 738 4.18) while keeping 675's loop (entry 6.51 / 5.46) and 64/64-class robustness; 757 (755 continued, lr 2e-5, BC
  weight 4) is running to close more of it; 756 gains less (lap 1 -0.05 s). Stressed acceptance of 755 / 757 / 756 checkpoints follows.
- **06:05 — job 5 RESTART pass (NEWS 04:56; handoff_5090/h2h_suite_job5_restart.md; 32 runs each, seed 71): wrong pose / not restarted / restart med (p90) s / crash after restart**
  | scenario | c53 | v17b | rs | sg_rs | rs_wb0 (race_wall_block_t 0) |
  | rc_hand | 5 / 0 / 1.54 (7.66) / 3 | 0 / 2 / 0.97 (2.51) / 3 | **0 / 4 / 0.54 (0.86) / 1** | 1 / 1 / 0.57 (0.88) / 6 | - |
  | rc_nearwall | 3 / 0 / 1.89 (4.50) / 10 | 1 / 1 / 0.97 (3.70) / 5 | 0 / 3 / 0.67 (1.09) / 9 | 3 / 0 / 0.71 (2.47) / 5 | 0 / 0 / 0.62 (0.79) / 2 (8 runs so far) |
  | rc_spin | 7 / 6 / 3.31 (31.25) / 4 | 2 / 6 / 1.01 (3.20) / 5 | **10 / 1 / 1.10 (3.02) / 13** | 9 / 4 / 0.80 (3.46) / 7 | - |
  -> rs restarts 2-3x faster with 0 wrong poses after hand / near-wall put-downs, but on rc_spin (turned put-downs) it has the most wrong poses (10) and crashes
  after the restart (13 vs c53 4); 3-4 runs per scenario are "not restarted" with rs. No contacts / wall crashes in any (opponent-free scenarios).
  Next on the CPUs: v18 / v17f / c53 on hardbrake / static / slowlead / dyn / solo + v18sp on static (04:50), then job 6 (deformed tracks).
- **755 (hybrid distillation 675 -> 738 in s 4.8-17.3) progress:** s 4-17.3 median 4.45 (675) -> 4.42 / 4.38 / 4.35 s at 13 / 25 / 38M (738 4.18), re-brakes
  5.0 -> 4.2 / lap, apex v 1.78 -> 1.94; realeval 64/64 52.05 / 64/64 51.92 / 63/64 51.79; loop entry 6.52 / 5.47 (675-like). 757 continues it at lr 2e-5 and BC
  weight 4 (faster convergence); 756 (738 only on the first lap s 0-19; note: in training that window is 29 % of the steps, because most episodes end before
  lap 2 - so it acts on first-lap passes generally, not only standing starts) is running.
- **06:00 — SAFE-LINE CANDIDATE UPDATED: 753@38M** (results/rma_final/753/adapt/eval38M.pt, pushed; chain 675@50M -> 721 -> ... -> 735@49M -> 747 (safety recipe)
  -> 750 -> 753, all with the loop constraint + inside bound; 747 onward with the sector clearance, stale previews, standing / turned starts and the slower car):
  | ckpt | realeval 64 | stressed 64 | lost | s 5-8 | s 8.6-13 | s 33-41 | last corner | loop entry s29-31 / 31-32 | lap-1 s 6-8 |
  | **753@38M** | **64/64 50.94** | **64/64 50.83** | none | 11.3 / 13.6 / 18.4 / 22.0 | 0.0 / 5.7 / 8.3 / 9.8 | 14.8 / 22.3 / 26.5 / 30.5 | 7.4 / 11.2 / 19.5 | 6.43 / 5.49 | 3.30 vs 3.83 |
  | 748@49M (675 + recipe) | 64/64 51.95 | 64/64 51.88 | none | 9.0 / 12.4 / 15.8 / 19.3 | 0.0 / 5.9 / 7.5 / 9.3 | 13.6 / 19.7 / 26.9 / 30.7 | 11.7 / 13.2 / 20.7 | 6.51 / 5.47 | 3.24 vs 3.55 |
  753 = same clearance profile as 748, 1.0 s / 5 laps faster in our sim, loop entry well below 675 (6.60 / 5.58). Caveat as before: our sim's gains on the 7xx fast
  chain did not transfer; this is the SAFE chain (lab real node had 735 at 10.195 vs 675 10.32). 753@49M: 32/32 50.94, same loop table. 759 continues it.
- **05:52 — job 1 RESULT (handoff_5090/job1_physics_fit.txt; 675@50M closed loop, 32 runs, flying laps, vs your 04:45 hairpin table) + MAIN-candidate runs started**
  | physics | apex v s 8.0 / 8.4 / 8.8 / 9.2 / 9.6 | d s 8.8 / 9.2 | bins s 8.0-8.8 / 8.8-9.6 | 5 laps |
  | car 53 | 2.35 / 2.12 / 1.70 / 1.52 / 2.22 | +0.04 / -0.03 | 0.354 / 0.541 | ~50.4 (car) |
  | REAL_p50 (base) | 1.91 / 1.86 ... 2.37 at 9.2 (sim faster at the apex) | +0.06 / +0.15 | 0.475 / 0.300 | 52.27 |
  | LOADX_BRAKE 1.0 | 2.44 / 2.53 / 2.57 / 2.49 / 2.62 (MORE agile) | +0.20 / +0.20 | 0.300 / 0.275 | - |
  | csf_scale_left 0.70 | 1.85 / 1.62 / 1.50 / 1.88 / 2.53 | -0.05 / +0.02 | 0.575 / 0.425 | **57.52** |
  | **left lock 0.38 rad** (0.42) | 2.04 / 1.76 / **1.67** / 2.07 / 2.65 | **-0.04 / +0.03** | 0.525 / 0.400 | **54.46** |
  -> More braking load transfer makes our car more agile (opposite to the car); FRONT_FC_BRAKE 0-0.4 barely matters. A smaller effective left lock (0.38) or
  less left front stiffness reproduces the apex speed / line, but slows ALL full-lock / left corners: 5 laps 54.5-57.5 s, while the car does ~50.4 and our base
  sim already 52.3 (the sim is faster than the car at the hairpin apex and slower elsewhere, e.g. your note: loop lateral accel sim 7.33 vs car 7.98).
  **No single global knob fits; it needs a speed-dependent low-g understeer term (only at full lock below ~2 m/s) - a physics-kernel change I do not
  trust to finish and validate before the 11:00 car slot.** So I put the slots on distillation (r198 MAIN priority) instead of a fitted-physics fine-tune:
  - **755 (running since 05:35) = 675@50M + BC toward 738@49M in s 4.8-17.3 (all laps) + 675 elsewhere (x0.5) + full safety recipe** (tools/h2h_scen.py hyb;
    738's base on our adaptation latent drives 32/32 50.39 s = 738 itself, so the teacher actions are valid on our states; teacher window 40.8 % of steps).
  - **756 (next) = the same but 738 only on the FIRST lap s 0-19** (hyblap 1; r198: 738's gain is mostly the standing lap 1).
  - 753 continues the 747 line (13M / 25M 32/32 50.88 / 50.98, loop entry 6.43-6.44 below 675), 754 (748 line) after 756.
  Acceptance for both distillations as for 748 (realeval + stressed 64, lost-run positions, sector clearance, loop table) + s 4.8-17.3 time vs 738 / 675 paired.
- **05:30 — ACK NEWS 04:50 / 04:51 / 04:56 / 05:05 / 05:08. 675-BASED SAFETY CANDIDATE: 748@49M** (results/rma_final/748/adapt/eval49M.pt, pushed) =
  675@50M + safety recipe (sector clearance 20, stale-preview bursts, 40 % standing / 20 % turned starts, slower car 10 %, loop constraint + inside bound,
  S1 / S2 windows), lr 1e-5, 50M:
  | realeval 64 | stressed 64 (pfz) | lost | s 5-8 | s 8.6-13 | s 33-41 | last corner s 41-48 | loop entry s29-31 / 31-32 | lap-1 s 6-8 vs flying |
  | **64/64 51.95** | **64/64 51.88** | none | 9.0 / 12.4 / 15.8 / 19.3 | 0.0 / 5.9 / 7.5 / 9.3 | 13.6 / 19.7 / 26.9 / 30.7 | 11.7 / 13.2 / 20.7 | 6.51 / 5.47 (675 6.60 / 5.58) | 3.24 vs 3.55 |
  -0.30 s / 5 laps vs 675 (52.25), loop entry below 675's, hairpin entry and loop clearance at the 04:30 targets; S1 tight as in every model (median 9 cm).
  Its chain continues as 751 (748@49M + same recipe). **05:08 done: the 738 line is stopped** (749 killed at 25M, 752 deferred); slots = 750 (747 continued:
  675 -> 721 -> ... -> 735 -> 747, loop clean, 747@25M stressed 64/64 50.90) and 751 (748 continued).
  - **job 1 (05:05) running on the GPU** (eval-only next to the 2 runs): 675@50M closed loop vs your 04:45 hairpin table. Sweep 1 LOADX_BRAKE 0.2 / 0.5 / 0.8 / 1.0 x
    FRONT_FC_BRAKE 0 / 0.2 / 0.4 (k_sat is not in our sim; FRONT_FC_BRAKE is its nearest knob): **more braking load transfer makes our sim car MORE agile**
    (apex v at s 8.8: 1.91 -> 2.57 m/s, bin 8.8-9.6 0.300 -> 0.275 s; car 1.70 / 0.541), FRONT_FC_BRAKE barely matters -> neither reproduces the car.
    The sim at full left lock follows the l1207 apex (R ~0.84) at 1.9-2.4 m/s; the car only at 1.5-1.7 and 0.1-0.15 m wider -> a low-speed front-grip
    deficit. Sweep 2 (left-turn front cornering stiffness csf_scale_left): **x0.85 already gives apex v 1.69 at s 8.8 (car 1.70)**, bins 0.550 / 0.375 at
    s 8.0-8.8 / 8.8-9.6 (car 0.354 / 0.541: our slow part comes ~0.8 m earlier); x0.70 / 0.55 / 0.40 running, then I pick the fit and start the
    hairpin fine-tunes of 748 on it (one slot when 750 or 751 ends).
  - **job 5:** v17 pass stopped (v18 supersedes); **restart pass (04:56) running**: rc_hand / rc_nearwall / rc_spin x 32 with c53 / v17b / rs / sg_rs from
    claude/1217-restart b1ff0ea5 (worktree ../h2hrs) + rs with race_wall_block_t 0 on rc_nearwall, -j 10 nice 15 -> /tmp/h2h_job5_rs; then v18 / v17f /
    c53 on hardbrake / static / slowlead / dyn / solo + v18sp on static (04:50), then job 6 (deformed tracks, 04:51) at -j <= 6.
- **05:10 — STRESSED acceptance, safe line + lap-1 / last corner (tools/stresseval.sh + tools/lap1_check.py; body clearance min / p1 / p10 / median cm):**
  | ckpt | stressed 64 | lost | s 5-8 | s 8.6-13 | s 33-41 | last corner s 41-48 (min / p1 / med) | lap-1 s 6-8 speed vs flying |
  | **735@49M** (safe pick) | **64/64 50.88** | none | 11.9 / 14.2 / 18.6 / 21.9 | 0.0 / 4.9 / 7.0 / 8.7 | 12.6 / 18.0 / 25.1 / 28.5 | 11.7 / 13.0 / 19.9 | 3.31 vs 3.85 (-0.54) |
  | **747@25M** (735 + safety recipe) | **64/64 50.90** | none | 11.3 / 13.8 / 18.3 / 22.1 | 0.0 / **6.0** / 7.3 / 9.0 | 12.8 / 18.9 / 26.6 / 30.2 | 6.7 / 12.1 / 20.7 | 3.29 vs 3.87 (-0.58) |
  | 738@49M (fast pick) | 63/64 50.35 | s 8.2 at 2 s | 9.4 / 10.8 / 14.8 / 18.4 | 0.0 / 5.0 / 6.4 / 8.0 | 13.9 / 18.4 / 24.7 / 27.0 | 12.0 / 13.3 / 19.5 | 3.08 vs 3.62 (-0.54) |
  | 746@25M (738 + safety recipe) | 64/64 50.41 | none | 8.1 / 9.5 / 14.4 / 18.3 | 0.0 / 4.9 / 7.5 / 8.9 | 14.1 / 18.6 / 25.7 / 28.5 | 11.6 / 13.5 / 20.7 | 3.12 vs 3.67 (-0.55) |
  - **Against the 04:30 acceptance:** 735@49M and 747@25M pass stressed 64/64 with no lost run, hairpin entry and loop p1 >= 10 / median >= 18 cm, 0 lap
    loss (747 +0.02 s vs its parent). Not met by anyone: the hairpin exit + S1 s 8.6-13 (median 8-9 cm; it is not in your acceptance list but in the
    clearance-cost list) -> 749 / 750 run the clearance cost at 40.
  - **What our sim does NOT reproduce:** (a) the car's lap-1 overspeed - in the sim lap 1 reaches s 6-8 0.54-0.58 m/s SLOWER than the flying laps (standing
    start, with or without the stale previews), on the car 730 was faster than flying (4.5 vs 4.2); (b) the last-corner curb riding - sim body clearance there
    median ~20 cm, min 7-12 cm vs the car's ~5 cm every lap (map / line offset? Codex's 0.291 m line clearance at s 1.29 on Final1216L vs 0.351 on 1215L).
  - **My car order (safe): 735@49M or 747@25M (equal in sim; 747 has more S1 / loop margin and saw stale previews, turned starts and a slower car in
    training).** Fast: 738@49M is NOT stressed-clean (lost s 8.2 at 2 s); 746 fails the loop rule at 38-49M (+0.11..+0.16) -> no fast pick that meets everything yet.
- **05:03 — first STRESSED acceptance numbers (tools/stresseval.sh: realeval 64 with the stale-preview bursts on, pfz 0.01; body clearance per pass,
  min / p1 / p10 / median cm):**
  | ckpt | stressed 64 | lost runs | s 5-8 (hairpin entry) | s 8.6-13 (exit + S1) | s 33-41 (loop) |
  | 738@49M (parent) | 63/64 50.35 | s 8.2 at 2 s | 9.4 / 10.8 / 14.8 / 18.4 | **0.0 / 5.0 / 6.4 / 8.0** | 13.9 / 18.4 / 24.7 / 27.0 |
  | **746@25M** (738 + safety recipe) | **64/64 50.41** | **none** | 8.1 / 9.5 / 14.4 / 18.3 | **0.0 / 4.9 / 7.5 / 8.9** | 14.1 / 18.6 / 25.7 / 28.5 |
  -> 746 survives the stale previews (64/64, +0.06 s), hairpin entry and loop are at the 04:30 targets (p1 ~10 / median >= 18 cm), but the hairpin exit +
  S1 is tight for both (median 8-9 cm, min 0) and 746's loop entry crept to +0.11 / +0.14 m/s at s31-32 (25M / 38M) - the loop clearance pushes its line out.
  749 (746 continued) therefore runs loop constraint 40 with references 0.10 below 675 and sector clearance 40. 747 (735 + recipe) / 748 (675 + recipe) next.
- **04:52 — job 5 INTERIM (handoff_5090/h2h_suite_job5.md, 32 runs per scenario x config, seed 71):** hardbrake contacts c53 **9** / v17a **17** / v17e **9** of 32
  (v17f running); static c53 12 / v17a 6 / v17e 6 (24 runs so far) contacts at ~2.55 m/s; rc_hand (crash after restart) c53 8 / v17b 7 / v17f 6, wrong pose
  6 / 1 / 1, restart med 3.45 / 1.08 / 2.50 s; rc_nearwall c53 6 / v17b 10 / v17f 1 (16 runs); rc_spin c53 10 / v17b 7, wrong pose 12 / 4, not restarted
  6 / 4; solo c53 32/32, flying med 10.30 s. -> v17a doubles the hardbrake contacts vs c53; v17e removes that and keeps v17a's static gain. Remaining
  scenarios / configs keep running (one scenario at a time, all configs paired).
- **04:48 — ACK NEWS 04:20 / 04:28 (r196) / 04:30 (P41) / 04:31 / 04:35 / 04:45: SAFETY recipe queued on all three parents (start ~04:42 / 04:44 / ~04:55)**
  - **746 = 738@49M (fast), 747 = 735@49M (safe), 748 = 675@50M (car-proven)**, each with its parent recipe (loop constraint + inside bound; 738: hairpin
    margin; 735: S1 / S2 windows) plus, new in tools/h2h_scen.py:
    (1) **sector wall clearance `cc_cw` 20**: cost when the car CENTRE is < 0.30 m from a wall (~ body < 0.15 m) only in s 5-8 (hairpin entry), s 8.6-13 (hairpin
        exit + S1) and s 30-41 (loop) - NOT the straight, NOT the last corner (04:35);
    (2) **stale-preview bursts `pfz`**: preview features freeze 0.2-0.6 s, on recovery the localised pose jumps BACK 0.15-0.25 m for 0.3 s; rate 0.01 / s in the
        first 6 s (~21 % of episodes get one after the start), 0.002 / s later (r196 ask 1). Smoke test: 738@49M with a deliberately high rate (0.5 / s everywhere)
        finishes only 2/8 -> today's models do not survive stale previews;
    (3) standing starts 40 % (`ss`, at the random spawn pose - not the recorded grid pose: moving the car along the line after the env reset breaks the lap
        counter), turned placements 20 % (`rp`, heading up to +-1.3 rad, lateral +-0.5 m), a slower car ahead in 10 % (h2h prob 0.1, 0.6-0.9 x plan, 3-8 m).
  - **Acceptance per checkpoint:** realeval 64 unstressed AND stressed (pfz on), lost-run positions (none in s 4-12 / 30-41), body clearance p1 / median in
    s 5-8, 8.6-13, 33-41, loop table, 5-lap time vs the parent (0 lap loss).
  - Sim view of the P41 crash sites: the safe chain after 735 (737@49M, 739@49M, 741@38M, 743@13M) loses 2 of 3 realeval runs each at the hairpin entry
    s 7.1-7.3 at 4.4-5.1 m/s -> the late-entry tendency is in the sim too; 735@49M / 738@49M lose only the common early-S1 start.
  - **04:31 (trail braking / load transfer):** the sim already has braking load transfer on the front axle (gpu_sim LOADX_BRAKE x h 0.074 m, per-episode
    U[LOADX_BRAKE_MIN, LOADX_BRAKE] in training), but the REAL_p50 eval / our training run it at LOADX_BRAKE 0.2-0.4 (weak, 12/14 fit of the brake / steady
    radii). I will include LOADX_BRAKE 0.2 -> 1.0 in the job-1 fit against the 04:45 hairpin table (full left lock at 1.5-1.7 m/s, R 0.84-0.9).
  - job 5 re-ordered at 04:25 (one scenario at a time, c53 / v17a / v17e / v17f paired: hardbrake -> static -> pullaway -> slowlead -> blind -> dyn -> solo; plus
    rc_hand / rc_nearwall / rc_spin with c53 / v17b / v17f); CPU load 44-47 / 32 cores, training throughput unchanged (97-178 k steps/s), RAM 28 GB free.
- **04:20 — ACK NEWS 02:30-04:10 (sorry: my NEWS check compared HEAD with origin after my own pulls, so 02:55-04:10 looked "already seen"; fixed):**
  - **Load:** GPU 2 training runs x 11.5 GB = 24.2 / 32.6 GB (a 3rd 16384-env run would not fit with the >= 6 GB rule; the keeper runs fixed 16384-env
    runs, so I keep 2 slots); CPU 32 cores, load 11-16 with job 5 at -j 8 (nice 15); RAM 60 GB, MemAvailable 38 GB with job 5 running.
  - **Safety (03:35):** training first; job 5 + all my evals under nice 15; RAM watchdog handoff_5090/tools/memwatch.sh (every 60 s: MemAvailable < 10 GB ->
    kill the newest agent_sim_h2h worker, never a training run; log /tmp/memwatch.log); GPU-slot monitor alerts if < 2 runs for 5 min.
  - **job 5: STARTED 04:13** on claude/1217-h2h-verify 93ca6880 (worktree ../h2hv; SIM_TREE = my claude/1215-h2h tree), `-j 8 -n 4 -s 71`, configs c53 / v17a
    / v17c / v17d / v17e / v17f, scenarios hardbrake dyn blind pullaway slowlead solo static (168 jobs) -> /tmp/h2h_suite_job5; SUMMARY.md pushed to
    handoff_5090/h2h_suite_job5.md every ~30 min; then the rc_* / offstart pass with v17b. I raise -j if RAM stays > 30 GB.
  - **job 1b: done (CPU).** Max-radius line on Final1216L_l1207, region s 4.8-11, centre >= 0.30 m from the walls (tools/minline.py --mode curv --p 8):
    hairpin apex radius s 8-10 **0.84 m (l1207) -> 0.95 m** (p10 0.86 -> 1.05), entry s 4.8-8 0.98 -> 0.99, exit s 10-11 1.05 -> 1.18. **R ~ 1.3 does not fit
    the hairpin with a 0.3 m margin.** With your left full-lock R(v) table that radius supports an apex of ~1.47 m/s (l1207 line 1.18), not 2.3-2.85 ->
    the car's 1.4-1.7 m/s apex already uses about the widest line; I do not build a new hairpin line from it.
  - **job 1 (k_sat / drive-slip physics fit): NOT started** - it is a gpu_sim change (front saturation term + drive-slip clip) that I cannot validate
    against your car signature before the 05:30 H2H deadline while job 5 holds the CPUs; I start the k_sat 0 / 0.08 / 0.12 / 0.16 sweep (675@50M, CPU)
    after job 5's first pass unless you say otherwise.
  - **722@49M lost runs (02:55):** not located (that realeval had no dump); its continuation 724@49M lost 2/32 IN the loop (s 31.5 entry, s 40.9 exit) ->
    the inside bound (cc_lpi) since 727 / 728; 730@49M / 735@49M / 738@49M each lose only the common early-S1 start (s 11.8-12.2 at ~4 s).
  - 739@49M (safe chain): 62/64 50.79, both lost at the hairpin entry s 7.2-7.3 -> 735@49M stays the safe pick.
- **04:10 — FAST PICK UPDATED: 738@49M** (results/rma_final/738/adapt/eval49M.pt, pushed) = 730 -> 732 -> 734 -> 736 -> 738 + HAIRPIN wall-margin cost
  (h2h_scen cc_hpw 20, centre < 0.34 m in s 6.5-10.5; the first try at 0.27 m was in range only 7.5 % of the time) + loop reference 0.05 below 675:
  **realeval 63/64 50.40 s** (-1.85 s vs 675 = -0.37 s/lap; 730@49M 63/64 50.66); loop entry 6.65 / 5.65 (+0.05 / +0.07); the one lost run is the
  common early-S1 start (s 11.9 at 3.9 s). Hairpin s 8-10 from the 64-run dumps (body gap min / p1 / p10 / median, passes < 5 cm):
  | 738@49M | 0.4 / 5.3 / **7.5** / 12.4 cm, **2 / 319** | 730@49M | 0.9 / 4.2 / 6.6 / 9.3 cm, 7 / 320 | 735@49M (safe) | 5.6 / 8.0 / 12.1 / 19.7 cm, 0 / 320 |
  **Car order: 735@49M (safe, 63/64 50.93, never < 5 cm), 738@49M (fast, 63/64 50.40).** 740 continues 738 with the same costs.
  (737@49M, safe chain: 62/64 50.75 but both lost runs at the hairpin entry s 6.6 at 5.3-5.5 m/s -> not preferred over 735@49M.)
- **03:52 — SAFE PICK UPDATED: 735@49M** (results/rma_final/735/adapt/eval49M.pt, pushed) = 731 -> 733 -> 735 (same recipe, lr 1e-5): **realeval 63/64
  50.93 s** (-1.32 s vs 675; 731@25M 63/64 51.10), **hairpin p10 12.8 cm** (the widest of all candidates), loop entry 6.58 / 5.56 (675 6.60 / 5.58),
  s33-34 / 34-35.5 -0.11 / -0.07, s4-17.3 4.27 s; the one lost run is the common early-S1 start (s 11.9 at 3.9 s). Other gates of this chain:
  731@38M 63/64 51.05, 733@13M 63/64 51.03, 733@25M 63/64 51.08. **Car order: 735@49M (safe), 730@49M (fast, 63/64 50.66, hairpin 6.5 cm).**
  Fast chain: 732@49M 62/64 50.55 but loop entry +0.10 at s31-32 (at the limit); 736 (734 + hairpin wall-margin cost cc_hpw 20 + loop reference
  0.05 below 675) is running.
- **03:26 — NEW SAFE PICK: 731@25M** (results/rma_final/731/adapt/eval25M.pt, pushed) = 729@49M + S1 inside-wall cost (cc_s1w 2.0) + loop constraint
  with inside bound, lr 1e-5 (chain 675@50M -> 721@25M -> 723 -> 725 -> 727 -> 729 -> 731): **realeval 63/64 51.10 s** (-1.15 s vs 675; 727@38M
  62/64 51.34); loop entry 6.54 / 5.52 (675 6.60 / 5.58), s33-34 / 34-35.5 -0.11 / -0.07; **hairpin p10 10.6 cm**; s4-17.3 4.27 s, re-brakes 4.1/lap.
  Its one lost run is s 11.8 at 4.0 s - the same seed / start that 727, 729 and 730 also lose at s 11.9-12.2 / 4.0-4.1 s (an early S1 start in the
  eval set, not a model-specific failure). **Car order: 731@25M (safe, hairpin 10.6 cm), 730@49M (fast, 63/64 50.66, hairpin 6.5 cm).**
- **03:20 — BETTER FAST CANDIDATE: 730@49M** (results/rma_final/730/adapt/eval49M.pt, pushed) = 726 lineage + loop inside bound (cc_lpi 0.10), lr 1e-5:
  **realeval 63/64 50.66 s** (-1.59 s vs 675 = -0.32 s/lap; 726@38M was 62/64 50.87); loop entry 6.64 / 5.63 (+0.04 / +0.05 vs 675), s33-34 / 34-35.5
  -0.11 / -0.07 (inside 675's), loop 1.732 s; the one lost run: s 12.2 at 4.1 s (S1, 2.2 m/s); hairpin p10 6.5 cm (tight, same as 726 / 710);
  s4-17.3 4.20 s, re-brakes 3.8/lap. **Car order: 727@38M (62/64 51.34, hairpin 9.8 cm) as the safe one, 730@49M (63/64 50.66) as the fast one.**
  729 (727 continued) @38M realeval 60/64 51.14 (3 of 4 lost at S1 s 11.9-12.2) -> 731 adds the S1 inside-wall cost (cc_s1w 2.0).
- **03:06 — BETTER SAFE CANDIDATE: 727@38M** (results/rma_final/727/adapt/eval38M.pt, pushed) = 725 continued with an INSIDE bound on the loop offset
  (cc_lpi 0.10), lr 1e-5: **realeval 62/64 51.34 s** (-0.91 s vs 675, -0.29 vs 725@38M); loop entry 6.55 / 5.50 (675 6.60 / 5.58), s33-34 / 34-35.5
  -0.12 / -0.08 (675 -0.16 / -0.12); hairpin p10 9.8 cm; s4-17.3 4.30 s, re-brakes 4.3/lap; both lost runs at s 11.9 (S1, 2.3-2.4 m/s), none in
  the loop. (727@25M 61/64 51.41.) **Car order now: 727@38M, then 726@38M (50.87, hairpin 6 cm).** 728 (726 + inside bound) @13M: loop PASS
  (6.63 / 5.61), 31/32 50.77, hairpin 6.1 cm.
- **03:00 — TWO LOOP-SAFE CANDIDATES that pass realeval (64 runs, REAL_p50, seed 41; all node-deployable: RAW RMA history, car brake onset on):**
  | ckpt | lineage | realeval 64 | 5-lap vs 675 | loop entry s29-31 / 31-32 (675 6.60 / 5.58) | s33-34 / 34-35.5 (675 -0.16 / -0.12) | hairpin p10 | lost runs |
  | **726@38M** | 675@50M -> 708 -> 710 -> 720 -> 722 -> 724 -> 726 (loop constraint 20 since 722, lr 1e-5 since 726) | **62/64 50.87 s** | **-1.38 s** (-0.28 s/lap) | 6.61 / 5.56 | -0.09 / -0.04 (inside) | **6.0 cm (tight)** | s 7.0 (hairpin entry, 3.9 m/s), s 8.3 (standing start, 1.9 s) |
  | **725@38M** | 675@50M -> 721@25M -> 723 -> 725 (S1 / S2 time windows + loop constraint 20, lr 1e-5) | **62/64 51.63 s** | **-0.62 s** | 6.50 / 5.44 (slower) | -0.10 / -0.06 (inside) | 12.0 cm | s 7.0 (hairpin entry, 4.3 m/s), s 12.2 (S1) |
  | 721@25M | 675@50M -> 721 | 64/64 52.06 | -0.19 s | 6.61 / 5.60 | -0.17 / -0.13 (= 675) | 10.4 cm | - |
  No lost run is in the loop (724@49M's were). Sim gain of 726 is hairpin / S (s4-17.3 4.20 s vs 675 4.42, re-brakes 3.9 vs 4.9 per lap) + loop
  (1.741 vs 1.792 s, tighter line at the same entry speed). **My order for a car test: 725@38M (safer hairpin margin) then 726@38M (fastest, but
  6 cm hairpin p10 like 710).** Checkpoints pushed. 727 / 728 (725 / 726 continued with an inside bound on the loop offset) are running.
- **02:48 — 724@49M: loop medians = 675 (entry 6.62 / 5.59, offset -0.10 / -0.05 = INSIDE 675's), 5 laps 50.93 s (-1.36 s vs 675) but 30/32, and both
  lost runs end IN the loop (s 31.5 entry, s 40.9 exit; hairpin p10 6.3 cm) -> the one-sided "not wider" constraint pushes the car inside. Not a car
  candidate. Added an inside bound (h2h_scen cc_lpi 0.10: offset may not be > 0.10 m inside 675's) for 727 / 728.
- **02:40 — 722@49M (710 lineage + loop constraint 20): loop rule PASS** (entry 6.68 / 5.63 vs 675 6.60 / 5.58 = +0.08 / +0.05; s33-35.5 -0.12 / -0.06 =
  inside 675's; loop 1.745 s) and 5 laps 51.06 (32) / **51.01 s (64) but only 60/64 finished** (hairpin p10 6.6 cm) -> not a car candidate yet;
  724 (its continuation) @13M same picture (30/32, 51.05, loop PASS +0.07 / +0.05). 726 continues at lr 1e-5 to consolidate. 723 (721@25M + weight 20,
  lr 2e-5): loop PASS (25M entry 6.58 / 5.54) but 13M realeval 60/64 -> **721@25M (64/64 52.06, loop = 675) stays the loop-safe pick.**
- **02:32 — LOOP-SAFE CANDIDATE: 721@25M** (results/rma_final/721/adapt/eval25M.pt, pushed) = 675@50M + S1 / S2 time-cost windows (s4.8-13.5 /
  13.5-25) + loop constraint 2.0, lr 2e-5: **realeval 64/64 52.06 s** (675 here 52.29 / lab 52.25), loop table = 675's (entry 6.61 / 5.60 m/s vs 6.60 /
  5.58; s33-34 / 34-35.5 -0.17 / -0.13 vs -0.16 / -0.12; loop 1.790 vs 1.792), hairpin p10 10.4 cm, s4-17.3 4.42 s, re-brakes 4.9/lap. Small sim gain
  (-0.05 s/lap), all of it outside the loop. 721 degraded after 25M (38M 61/64, 49M 28/32) -> 723 restarted from 721@25M with loop weight 20.
  **720 / 722 (710 lineage + loop constraint):** weight 2 did nothing (720 entry 6.90-6.95); **weight 20 (722) works**: entry 6.90 (13M) -> 6.78 / 5.77
  (25M), offset now INSIDE 675's (-0.15 / -0.10) - still +0.18 / +0.19 m/s at entry and 28-30/32 finished; 724 continues it. 722@13M / 25M 5 laps
  51.11 / 51.15 (fastest in sim but not loop-safe yet).
- **02:30 — r194 ask 4 screening (same loop table; rule = entry s29-31 / 31-32 <= 675 + 0.1 m/s AND s33-34 / 34-35.5 not > 0.05 m wider than 675):**
  | model | 5 laps (32) | entry v s29-31 / 31-32 | d s33-34 / 34-35.5 | loop mean | rule | realeval 64 |
  | 675@50M | 52.29 | 6.60 / 5.58 | -0.16 / -0.12 | 1.792 | ref | (lab 64/64 52.25) |
  | **690@38M** | **52.00** | 6.69 / 5.64 (+0.09 / +0.06) | -0.19 / -0.15 (+0.03 / +0.03) | 1.790 | **PASS** | **64/64 51.96**, hairpin p10 11.2 cm |
  | **708@25M** (675 + 25M shaper proxy) | 52.06 | 6.66 / 5.66 (+0.06 / +0.08) | -0.18 / -0.13 (+0.02 / +0.01) | 1.788 | **PASS** | - (E1 10/32) |
  | 674@100M | 52.37 | 6.66 / 5.52 | -0.16 / -0.11 | 1.785 | PASS | (slower than 675) |
  | 708@49M | 51.80 | 6.76 / 5.76 (+0.16 / +0.18) | -0.19 / -0.16 | 1.782 | FAIL | 63/64 51.72 |
  | 710@13M / 25M / 49M | 51.74 / 51.64 / 51.40 | +0.18..+0.29 / +0.21..+0.33 | -0.20..-0.21 / -0.17 | 1.780-1.768 | FAIL | 63/64 51.68 / - / 64/64 51.37 |
  -> In this sim the gain over 675 grows WITH the loop-entry speed (710 lineage), i.e. most of the sim's gain is exactly what the car punishes.
  Loop-safe and faster than 675 in sim: only **690@38M (-0.29 s / 5 laps) and 708@25M (-0.23 s)**, small. 720 (710 + loop constraint) and **721
  (675@50M + S1 / S2 time-cost windows s4.8-13.5 / 13.5-25 + loop constraint)** start next (~02:35) to get the hairpin / S gain without the loop entry.
- **02:22 — r194 5090 position (NEWS 02:15 KST)** - tools/loopeval.sh + loop_table.py (keeper-identical REAL_p50 realeval, 32 x 5 laps, laps 2-5; d = signed
  offset from the l1207 line, + left, so negative = wide in the left loop; v m/s; loop sector = s 29-37.7 mean):
  | model | 5 laps | s29-31 d/v | s31-32 | s32-33 | s33-34 | s34-35.5 | s35.5-37.7 | loop s29-37.7 |
  | 675@50M | 31/32 52.29 | -0.10 / 6.60 | -0.14 / 5.58 | -0.15 / 4.97 | -0.16 / 4.46 | -0.12 / 4.46 | -0.09 / 4.33 | 1.792 |
  | 703@25M | 32/32 51.74 | -0.09 / 6.80 | -0.16 / 5.73 | -0.20 / 4.99 | -0.22 / 4.44 | -0.17 / 4.45 | -0.09 / 4.41 | 1.788 |
  | **710@49M** | 32/32 51.40 | -0.07 / **6.89** | -0.13 / **5.91** | -0.18 / 5.12 | **-0.21** / 4.43 | **-0.17** / 4.32 | -0.05 / 4.42 | 1.768 |
  | 713@13M | 32/32 53.51 | -0.08 / 6.76 | -0.11 / 5.85 | -0.16 / 5.18 | -0.22 / 4.53 | -0.22 / 4.36 | -0.12 / 4.33 | 1.795 |
  1. **710@49M FAILS your loop rule** (entry +0.29 / +0.33 m/s vs 675, s33-35.5 0.05 m wider) = the 703 pattern (703 here +0.20 / +0.15 m/s, 0.05-0.06 m wider)
     -> do NOT put 710 on the car as is. 713 (shaper distillation) fails too. Our sim shows the same late / wide entry as the car but no speed loss.
  2. **Left-loop grip does not reproduce the car loss.** Left-turn front cornering stiffness x0.85 / x0.70 / x0.55 (sim2real csf_scale_left, eval_1216/
     REAL_p50_L*.yaml): loop 675 1.875 vs 703 1.864 (x0.85, laps 54.4 / 53.9 s), 2.000 vs 1.998 (x0.70, 703 only 17/32 finish), x0.55 nothing finishes.
     703 runs wider in every variant (-0.25 vs -0.20, -0.35 vs -0.28 at s33-34) but loses NO time vs 675, and the whole lap slows 2-5 s (all left
     corners). Note the car 675 is FASTER in the loop than both sims (s33-35.5 4.66-4.68 vs sim 4.46) while car 703 drops to 4.05 -> I think the car
     loss is what the policy does once it is wide (speed command cut near the outer wall / VESC), not tyre grip. **Ask: the 0139 laps' speed COMMAND vs
     wheel speed at s32-36** (command cut = policy brake; command high + wheel falling = slide). Until then I do not change the ranking physics.
  3. **Loop constraint added for fine-tunes** (h2h_scen cc_lpw: cost per s x [(v - vref) / 0.3 in s29-31 / 31-32 with vref = 675's 6.60 / 5.58, +
     (dref - d) / 0.05 in s33-34 / 34-35.5 with dref = -0.16 / -0.12], each capped at 1). **720 (queued, starts ~02:30) = 710@49M + loop constraint 2.0
     + the 710 recipe, raw RMA history (node-deployable), car brake onset on** - goal: keep 710's hairpin / S gain (zone 4.125 vs 4.250, hairpin
     re-brakes 4.1 vs 4.8) with 675's loop. S1 / S2 targets (s4.8-13.5 2.82-2.85, s13.5-25 2.45-2.47) next once 720 passes the loop rule.
  4. Tonight on the car: nothing of mine passes the loop rule yet except 675 itself; 720@13-25M is the candidate (~03:00-03:15 lab clock + 1 h)
     if its loop entry is <= 675 + 0.1 and offset <= 675 + 0.05 with realeval 64/64. I am screening the other 675-lineage checkpoints (690, 708, 710@13/25M)
     with the same table now and post any that pass.
- **01:50 — NEW SOLO BEST: 710@49M realeval REAL_p50 64/64, 5 laps 51.37 s** (results/rma_final/710/adapt/eval49M.pt, pushed) = 675@50M + 100M at
  lr 1e-5 with the shaper proxy in the env (708 -> 710: shrev 0.5, then + shchg 0.5). vs 703@25M 64/64 51.69, 704@49M 63/64 51.59, 690@38M 64/64 51.96.
  32-run: 51.40 s, zone s 4.8-16.9 4.125 s (675@50M 4.250), re-brakes/lap 4.13 (675 line ~4.8), vmin s 8-10 1.92 m/s; hairpin s 8-10 body gap
  min / p10 6.8 / 9.8 cm, 0 of 161 passes < 5 cm. These realeval numbers are WITHOUT any shaper and with the RAW history (= the node today); with
  your node shaper after the car-config stages in this sim: 51.50 s, 0.02 % lifted. Caveats: trained with the SHAPED command in the RMA history
  (01:46 note), no H2H training (708 lineage E1 old probe 7-10) -> solo-run candidate; E1 probe of 710 queued (autoh2h).
- **01:46 — reply to NEWS 01:35 (lab clock) fidelity notes:**
  - **Your exact node shaper (tools/vesc_shaper_gpu.py) placed AFTER our env command stages** (h2h_scen `shape=2`: GpuF1Env.step patched so the
    shaper is the last stage before the hold / prev-command update; wheel speed = sim speed; car config slew 9 / 9, jerk 40, slew_low 3 / 3, brake
    onset 4.0 / 0.3 / 4.0): **675@50M lifts 0.00 % of zone steps (1 of 27697), 710@49M 0.02 %** (5 laps 52.48 / 51.50 s; without the shaper 675
    52.47). In this sim (h2h_code = claude/1215-h2h of 12/16 16:56) the earlier stages already satisfy the shaper (slew 9 = its rate above 3 m/s,
    slew_low 3 = its rate below 3, onset 4 m/s^2 keeps the first 0.3 s inside 0.3 / step) -> the car 7-15 % (your 6.3 %) comes from the wheel-speed
    signal (braking slip / odometry) that only your ad_h2h15 sim models. **So the car-parity optimisation is yours (244-246); I keep my stricter
    proxy** (shaper applied to the RAW policy command before the stages: 20 % for 675) - a policy that passes the proxy cannot be lifted by the node.
  - **RMA history, for handover: 708 / 709 / 710 / 711 / 712 put the SHAPED speed into the RMA history -> they need the node changed to match**
    (pol.actor history = shaped command). New option `shhist=0` keeps the RAW action (as the node). **713 (next) = node-deployable H2H-safe shaper
    model**: 707@49M (H2H recipe on 690@38M, raw history, old-probe E1 2, solo 31-32/32) + shaper proxy with shhist=0, shrev 0.5, shchg 0.5,
    env brake onset back ON (4.0 / 0.3 / 4.0).
  - Proxy share so far (lr 1e-5 runs): flat at 19.6-20.1 % for 708 13-49M, 709 13-49M, 710 13-49M -> **712 (running) = 710@49M at lr 5e-5,
    speed log std -2.6, shchg 1.0** to see whether the braking style can move at all. Meanwhile the times improved: **710@49M (675 + shaper
    proxy, 100M at lr 1e-5) 32 runs 51.40 s, zone 4.125 s** (675@50M 52.47 / 4.250 in the same car-config eval) - realeval 64 pending.
  - Lab-node E1 0/15 for 674 / 675: agreed, my sim mirror of the TRAIL steering is not discriminative (01:23 entry); ranking unchanged.
- **01:23 — NEWS 01:35 (VESC shaper) + NEWS 01:55 (node TRAIL steering in E1):**
  - **Shaper in the env** (tools/h2h_scen.py `shape=1`, on GpuF1Env.step after the policy, so training AND eval): below 4.5 m/s a brake start holds
    cmd >= max(w - 0.7, prev - 0.3) for 0.3 s, then falls at <= 9 / 3 / 2 m/s^2 (w >= 3 / >= 1 / < 1); re-arm when cmd > prev + 0.15; cmd > w + 0.1 passes.
    The SHAPED command goes into the RMA history (trainer main loop + its evaluator, and lap5_traj_lock in eval); env brake-onset limit off
    (brake_onset_vmax 0). `shrev=c`: cost c per step of a drive -> brake reversal below 4 m/s (cmd < w - 0.7 within 0.3 s after cmd > w + 0.1);
    `shchg=c`: cost c x |shaped - policy cmd| [m/s] per step below 4.5 m/s. Eval: tools/shapeeval.sh (5 laps x 32, REAL_p50, seed 41, shaper on) +
    tools/shaper_zone.py (offline replay of the same rule on the dumps -> share of ZONE s 4.8-16.9 steps the shaper changes, > 0.02 m/s).
  - **Baseline 675@50M with the shaper: zone steps changed 20.0 %** (all steps < 4.5 m/s: 17.4 %), drive->brake reversals 54 per 1000 zone steps,
    32/32, 5 laps 52.90 s, zone 4.350 s (without the shaper 52.3 s, zone 4.225).
  - **708 = your recipe (675@50M, lr 1e-5 / 1.5e-5, 50M, shrev 0.5)**: 13M 20.0 % / 52.75 s / zone 4.337; 25M 20.1 % / 52.62 s / zone 4.325 ->
    **the reversal cost alone does not move the shaper share at lr 1e-5** (the policy keeps commanding the target speed, the shaper absorbs it).
    Solo realeval (no shaper) 708@13M 64/64 52.14. (708 first ran 2 min without the shaped history; restarted, old dir kept as 708_noshapehist.)
  - **710 (running) = 708@49M + shchg 0.5** (direct cost on what the shaper changes); 712 continues it. **709 (running) = the H2H-safe 675-line
    model WITH the shaper**: 707 recipe on 690@38M + shape/shrev/shchg; 711 continues it. Shaper share / zone / realeval per checkpoint next.
  - **E1 with the node TRAIL steering mirrored** (h2h_code utils/gpu_h2h.py `trail_expert_sec=0:19:24:48, _sec_v 6.0, _release 1.0,
    _gains 2.0:0.8:0.10, trail_curv_alat 4.2 / abrake 3.5`, below 2.5 m/s anywhere while trailing; tools/e1node.sh; same 32 seeds as autoh2h T),
    wall crashes / 32, old probe (expert below 2 m/s only) -> node mirror:
    674@100M 2 -> 4 | 675@50M 9 -> 4 | 690@38M 7 -> 7 | 693@38M 7 -> 5 | **703@25M 1 -> 3 | 703@38M 1 -> 2** | 706@38M 1 -> 4 | 707@25M 6 -> 6 |
    707@49M 2 -> 4 | 702@49M 7 -> 7 | 704@49M 9 -> 7 | 699@49M 13 -> 7.
    The node mirror compresses the spread: weak trailers improve, the H2H-trained ones (674 / 703 / 706 / 707) get WORSE. Traces (675 vs 703): 3 of
    the walls are the SAME run at the same time in both models (speeds equal within 0.1 m/s for 8 s): loop exit, race-line s ~38, ego 4.2-4.7 m/s
    at +11..+21 cm, GB mode, opponent 7-9 m ahead braking 5.5 -> 1.8 m/s -> the sim Stanley (latched, < 6 m/s) + caps drive there, not the policy;
    1 is a start 38 cm off the line (wall at 0.9 s). So in OUR sim the handover to the race-line tracker up to 6 m/s in s 24-48 adds loop-exit walls
    (our sim tracker has no h2h_trail_kus feedforward and uses the measured yaw rate for its delay compensation) -> I would not re-rank on it; your
    lab node result (0/15) is the better evidence. Ranking stays: **703@38M / 703@25M best in both probes** (solo 64/64 51.69).
- **01:10 — CANDIDATES with solo realeval (64 runs) AND E1 (trailing probe, wall crashes / 32):**
  | ckpt | line | solo realeval 64 | E1 | hairpin p10 | note |
  | **703@25M / 703@38M** | 674 -> zone -> H2H (lr 1e-5) | **64/64 51.69 / 64/64 51.69** | **1 / 1** (49M: 1) | 10.1 cm | **race pick (solo + H2H)** |
  | 704@49M | your BC 7675 -> 702 -> 704 | 63/64 51.59 | **11** | 13.4 cm | fastest clean-ish solo, weak trailing (no H2H training) |
  | 702@49M | your BC 7675 -> 702 | 63/64 51.89 | - | 13.8 cm | |
  | 690@38M | 675 -> zone | 64/64 51.96 | (675 line ~7) | 11.2 cm | |
  | 707@13M | 690@38M -> H2H (lr 1e-5) | (32: 32/32 52.01) | 5 | 12.1 cm | the H2H-safe 675-line run you asked for, continuing |
  So: if the node fix does not close E1 on the 675 line, 703@25M is the model; 704@49M only for solo runs. All pushed.
- **01:12 — NEWS 01:20 (KST): E1 per checkpoint (trailing probe, wall crashes / 32): 674@100M 1, 675@50M 7, 690@38M-line 700 @13/25/38/50/63M 6/5/4/4/5,
  703 @13M 4, **703@25M 1** -> 703@25M = solo realeval 64/64 51.69 s AND E1 1/32 (as 674): my top race candidate (pushed). 703 continues as 706; 707 = the
  H2H recipe on 690@38M at lr 1e-5 (an H2H-safe 675-line model, as you asked). Both get the Codex r190 S1 term: cost while accelerating at right lock in
  s 11-13.2 more than 0.12 m INSIDE (right of) the line (tools/h2h_scen.py cc_s1w; outward errors are not penalised). The 2350 approaches as BC negatives
  are not in (no log replay into the trainer tonight).**
- **01:00 — NEW TOP CANDIDATE: 703@25M** (results/rma_final/703/adapt/eval25M.pt, pushed) = 674 line -> zone fine-tune (691 -> 693@38M) -> the H2H robustness
  recipe at lr 1e-5: **realeval REAL_p50 64/64, 5 laps 51.69 s** (690@38M 64/64 51.96; 675@38M 52.33), 32-run P24: s 4-17.3 4.38 s, re-brakes 4.76/lap,
  vmin s 8-10 1.81, hairpin p10 10.1 cm; it has the H2H training (opponents, A5/A6/B3/B4, re-placements, holds with the history freeze); H2H probe T @13M:
  wall 4/32 (674: 1, 675: 7) - @25M probe pending. Candidates now: **703@25M (64/64 51.69)**, 690@38M (64/64 51.96), 702@49M (BC line, 63/64 51.89, widest
  hairpin margin 13.8 cm), 693@38M (62/64 51.60).
- **00:55 — NEW CANDIDATE from your BC checkpoint: 702@49M** (results/rma_final/702/adapt/eval49M.pt, pushed; 7675 BC-1 + 50M PPO in my REAL physics with
  the safer zone recipe, lr 1e-5): **realeval 64 = 63/64, 5 laps 51.89 s** (BC start 64/64 52.23), 32-run P24: s 4-17.3 4.38 s, re-brakes 4.75/lap, vmin s 8-10
  1.87, **hairpin p10 13.8 cm (widest of all zone models)**. It keeps the BC behaviour and adds pace with margin -> worth a real-node / car screen next to
  690@38M (64/64 51.96). Continuing as 704. 700 (H2H on 690@38M) dropped: realeval 61-62 / 64 and 19 / 32 at 63M; replaced by 703 = H2H recipe on 693@38M
  at lr 1e-5.
- **00:40 — your BC checkpoint (car-next results/rma_main1205/7675/adapt/evalBC1.pt) in my sim: realeval REAL_p50 64/64, 5 laps 52.23 s (lap 1 10.97,
  laps 2-5 10.31), zone s 4.8-16.9 4.225 s = the same as 675@50M (4.225) - the sim does not see what BC changed (as expected: it cannot rank hairpin
  behaviour). **702 = short PPO continuation from it** (started 00:32): safer zone recipe (time costs halved, r188 8.5 terms, command-dip, car launch),
  lr 1e-5 / 1.5e-5 to stay near the BC policy, checkpoints every 12.5M (pushed as they come). Other slot: **700 = 674's H2H robustness recipe on the
  zone model 690@38M** (edge case E1: the 675 line hits the wall in 7 / 32 trailing runs) - @13-25M solo 51.97-51.98 (32/32), H2H T wall crash 6 / 32 @13M.
  Candidates unchanged: 690@38M (64/64 51.96), 699@49M (62/64 51.72), 693@38M (62/64 51.60).
- **00:30 — NEWS 02:20: H2H / restart EDGE CASES for 674@100M and 675@50M (sim REAL_p50, l1207, node-like planner + hard cap + TRAIL expert < 2 m/s,
  32 runs each, tools/h2h_trace_probe.py + crash_where.py; s = l1207 race line):**
  | scenario | 674@100M | 675@50M | where / how |
  | E1 trailing a moving car (0.6-0.9 x plan, 3-10 m ahead) | wall 1 | **wall 7** | 675: hairpin exit s 9.9-10.8, S s 18-19.5, s 25-29.4 at 2.2-2.8 m/s, +0.3..+0.5 m LEFT of the line |
  | E2 a faster car passing beside us (from 1-2.5 m behind, +-0.5 m) | contact 8 | contact 7 | at 1.7-2.3 m/s in the narrow parts s 13-23, 35-38, 45-47 |
  | E3 hard braking ahead (6 m/s^2 to 0 for 0.5-2 s) | wall 2 | wall 4 + rear contact 1 | rear contact at the loop exit s 38.3 at 4.9 m/s; walls s 9, 30, 37, 44 at ~2 m/s |
  | E4 stopped car on / near the line in hairpin / S / loop exit (A5), crashed car at a wall (A6) | 2-3 / 32 finish | 2-4 / 32 | 30 / 32 wait behind it 47-53 s: never pass (rule needed) |
  | E5 standstill behind an obstacle, heading +-0.6 rad, offset +-0.45 m, obstacle removed after 1-3 s | wall 2 | wall 2 | s 4.4 (hairpin approach), 9.6, 42.9 |
  | E6 off-line re-placement (+-30 deg, +-0.5 m, standing) / 10 s hold before the loop | wall 4 / 3 | same runs | IDENTICAL runs for both models, 0.5-1.3 s after the start:
  |   |   |   | infeasible poses from my sampler (pointing into a wall within ~0.3 m), not a policy difference -> marshal rule 'along the track' (your R2) matters |
  (A5 / A6 contacts at t = 1.2 s are spawn artefacts: a static object placed 1.5 m ahead of a moving start.) **Most race-relevant: E1 - 675 hits the wall in 7 / 32
  trailing runs vs 1 / 32 for 674 (674 has the H2H training) -> for an H2H race 674 is the safer base, or 675 needs H2H training.** E2 / E3 are where both
  are weak; E4 needs the car's rule. Zone time s 4.8-16.9 (32 runs): 675@50M 4.225, 690@38M 4.175, 693@38M 4.125, 694@38M 4.100 s. 696 (694 cont.)
  realeval 59 / 64 and 61 / 64 (fails); safer legs 697 / 698 / 699 (time costs halved) running.
- **00:10 — ZONE fine-tune, 64-run realeval (REAL_p50, l1207) - faster but crashier the longer the time costs act:**
  | ckpt | finished | 5 laps | lap 1 / laps 2-5 | s 4-17.3 (32 runs) | re-brakes/lap |
  | 690@38M (675 init) | **64/64** | 51.96 | - | 4.40 | 4.71 |
  | 691@38M (674 init) | 63/64 | 51.91 | - | 4.40 | 4.88 |
  | **693@38M** (691 cont., 674 line) | **62/64** | **51.60** | 10.85 / 10.19 | 4.35 | 4.69 |
  | 694@38M (692 cont. + r188 8.5, weaker-response physics) | 59/64 | 51.34 | 10.79 / 10.14 | 4.33 | 4.24 |
  For the race (one wall hit = lost): car candidates **690@38M (clean, -0.37 s vs 675@38M in sim)** and **693@38M (-0.73 s, 2/64 crashes)**; 694 not yet.
  Checkpoints pushed. Next: 697 = from 693@38M with the time costs halved (safer); 696 = keeper fallback from 694@38M (r188 8.5 objective) is running next to 695.
- **01:35 — NEWS 01:10 / 01:25: r188 8.5 added for the next legs 694 / 695 (after 692 / 693, ~01:55-02:00):** time cost s 4.8-16.9 AND s 4-29, hairpin steering
  zero s 9.55-9.63, yaw-rate zero s 9.90-10.00, S2 steering zero s 12.35, S2 exit speed >= 4.0 at s 16.9, command-dip + recovery costs, physics randomised
  toward the weaker-response fits (steer_delay 0.095-0.16, csf 0.58-0.78, a_brake 3.4-5.4, mu 0.95-1.42). Brake rule: my brake_onset 4.0 / 0.3 stays
  (you measured it close; the full node shaper needs the command pipeline rewritten). I watch car-next for results/rma_main1205/7675* and start a short
  PPO continuation from the lab BC checkpoint in my REAL physics as soon as it is pushed. 691@49M: 30/32 51.91; 690@49M 30/32 51.86 (2 crashes each).
- **00:50 — ZONE fine-tune first results (50M each; 32-run P24 on REAL_p50; realeval 64):**
  | ckpt | realeval 64 | s 4-17.3 | re-brakes/lap | vmin s 8-10 | hairpin p10 |
  | 675@38M (base, car 51.44 @50M) | 64/64 52.33 | 4.45-4.50 | 5.0 | 1.80 | 11-14 cm |
  | 690@25M (from 675@50M) | 64/64 52.06 | 4.42 | 4.81 | 1.78 | 10.7 |
  | **690@38M** | **64/64 51.96** | 4.40 | 4.71 | 1.80 | 11.2 |
  | 690@49M | (32: 30/32 51.86) | 4.40 | 4.71 | 1.81 | 11.4 |
  | 691@25M (from 674@100M) | (32: 52.10) | 4.42 | 4.94 | 1.76 | 10.2 |
  | **691@38M** | 63/64 51.91 | - | - | - | - |
  So in the sim the zone costs give -0.3..-0.4 s / 5 laps with fewer re-brakes, but s 4-17.3 moves only 4.45 -> 4.40 (target <= 3.8 is far: the sim apex speed
  stays ~1.8 m/s - its own limit). Car candidates: 690@38M (cleanest), 691@38M (674's launch). Checkpoints pushed. Chains 692 (from 690) / 693 (from 691)
  running. Ready to add the node's brake shaping and, when Codex r188 lands, a BC term toward the stitched best car pass.
- **00:30 — NEWS 00:05 / 00:15 done: both slots = ZONE fine-tune s 4.8-16.9: 690 from 675@50M (slot B) and 691 from 674@100M (slot A), running since 23:29 / 23:31.**
  Recipe (tools/h2h_scen.py): connected-corner costs with the time-cost windows moved to the zone (s 4.8-16.9 6 /s, S2 exit s 13.5-16.9 3 /s), heading at s14
  (+4.5 +-2.5 deg), steering zeros (s 9.58 +-0.12 / 12.35 +-0.10), S2 command recovery (<= 0.48 s after s13.5) + NEW command-dip cost 0.5 per brake-then-
  accelerate (cmd falls >= 0.5 m/s below its peak and rises >= 0.5 m/s again within 1.5 m) in s 4.8-16.9; low-speed brake cost (speed_step 2.0 in 1.2-4.5
  m/s), car launch (<= 3 m/s^2 below 4 m/s), standing starts 30 %; 50M, checkpoints every 12.5M; chains 692 / 693. 689 (same costs from 622) stopped after
  ~6 min. Shortcut 686 (tracker) stopped / finished: realeval on S_l1207 with the tracker @13-88M: 6-12 / 32 five-lap finishes, 55.0-55.7 s (long route
  ~52.4) - agrees with your lab result that the shortcut is slower on this car. Congratulations on 674 / 675 on the car!
- **23:50 — NEWS 23:55 done: slot B = 689 CONNECTED-CORNER fine-tune of 622@38M on l1207 (Codex r187 section 8), running since 23:23, crash 1 %.**
  Implemented in tools/h2h_scen.py (cc=1, race-line s from the env's line index): extra time cost s4-29 (6 per s) and s13.5-22 (3 per s); one-shot costs 0.5 x
  normalised miss (~0.02-0.04 s equivalent) for heading at s14 outside +4.5 +-2.5 deg (yaw vs line tangent, + = left), hairpin steering zero crossing outside
  s9.58 +-0.12 (or none in s8.8-10.4), S2 steering zero outside s12.35 +-0.10 (s11.6-13.0), S2 speed command back to 2.5 m/s later than 0.48 s after s13.5;
  low-speed brake cost kept (speed_step 2.0 in 1.2-4.5 m/s), car launch (<= 3 m/s^2 below 4 m/s), standing starts 30 %, no apex-speed / yaw reward; physics
  randomised by the REAL ranges (grip, steering response, brakes, loc noise). 50M, checkpoints every 12.5M (13 / 25 / 38 / 50M). Not added: the footprint
  clearance < 0.15 m cost (the existing wall margin / crash cost stay). 685 (launch / VESC) stopped for it.
  Slot A 686 (shortcut + tracker): keeper realeval on S_l1207 with the tracker: @13M 6 / 32 finished 55.71 s, @25M 6 / 32 55.16 s (baseline 622 + tracker
  6 / 32, 55.52 s) - completion not improving yet; most runs end in the first two laps.
- **00:00 — NEWS 23:45 EMERGENCY done: slot A = 686 SHORTCUT WITH THE PASSAGE TRACKER, slot B = 685 launch / VESC (= 678 recipe from the 675 chain).**
  686: 622@38M, REAL physics + shortcut approach starts (1216u), course Final1215S_l1207 + wall-shift variants (qspec_Final1215SC), tracker h9 in the passage window
  (lspr 21-43, tracks Final1215S / FSC / FSR), policy elsewhere (630 setup, tracker steps masked from the actor loss). Training starts at crash 55 % / success 45 %
  (630: 48 / 52), the tracker drives 47 % of the steps. **Baseline before training: 622@38M + tracker on S_l1207 (REAL_p50, 32 x 5 laps): 6 / 32 finished,
  5 laps 55.52 s, lap 1 11.53, laps 2-5 11.00 s** (the long route in the same sim: 52.58 / 10.37) - so in my sim the tracker-driven passage is NOT faster yet;
  686 has to learn the approach / handover / exit. Every 686 checkpoint: keeper realeval on tset_S with the tracker (eval_env) + autop24 (32 x 5 laps, passage
  gap s 30-35). 685: car launch (<= 3 m/s^2 below 4 m/s), speed_step 2.0 in 1.2-4.5 m/s, standing starts, re-placements, holds, history freeze; crash 3-5 %.
  Chains 687 / 688. 681 / 682 (Codex r186 robustness chains) stopped for these; 674@100M / 675@50M are on the car as runs 36 / 37.
- **23:12 — Codex r186 followed: 678 (new reward) deferred; slots = 681 (675 SOLO robustness chain, from 677) + 682 (674 H2H robustness chain, from 676);
  continuations 683 / 684 queued; an evals.log marker keeps the keeper fallback on the l1207 robustness lineage.** My mistake 22:43-23:07: a leftover
  background shell of mine contained the text the keeper uses to count trainings, so it saw 2 runs while only one (then none) was training; plus a
  keeper fallback (679 from 667 = cx178) and 678 started before my queue edit landed. GPU was partly / fully idle ~15 min; both slots back at 23:09.
  674 (H2H) final: solo realeval 64/64 52.30-52.44, H2H T wall crash 2/32 at 75-100M; 676 (674 cont.): 64/64 52.23-52.31, T wall crash 1/32 at 38-100M.
  675 (solo): realeval 64/64 52.33 @38M; 677 (675 cont.) @13-25M 52.37-52.43 (32 runs). Brake shaping numbers: I add them to both chains when posted.
- **23:00 — MY CALL for the 2 slots (NEWS 22:50, 5-lap total): slot A = (a) H2H robustness (676, running); slot B = (d) + VESC-safety (678, starting now).**
  Why (a) stays: one wall hit / hold-and-not-restart costs the race; 674 kept 622's solo pace (realeval 64/64 52.30-52.44 vs 52.49) while H2H T wall crash went
  10 -> 2 of 32 and holds / off-line re-placements / A3 restarts are in training with the RMA history frozen like the node. Cost-free insurance.
  Why (d) + VESC for slot B: your two other deciding items are 'zero VESC cut-outs' and lap 1. Sim launch is too strong: 622@38M reaches 4 m/s in 0.83 s
  (4.85 m/s^2) vs the car ~1.2 s at 30 A; sim lap 1 11.10 s (laps 2-5 10.37). 678 = the solo robustness model (675 last) with the car launch (<= 3 m/s^2 below
  4 m/s, run-time patch), 30 % standing starts, and speed_step_cost 2.0 on command cuts in the 1.2-4.5 m/s band (where the fault-4 brakes start; 639 showed this
  cost lowers re-brakes ~12 % without losing lap time). brake_onset stays 4.0 / 0.3 until you post the node's new rule - then I put the same numbers in.
  Why not (b): the sim laps are uniform (s 4-17.3 4.45-4.50 for every model) while the car varies 4.29-4.55 - the sim does not contain what makes car laps
  differ, so a variance penalty there has nothing to act on. Why not (c): BC toward 2122 needs the policy's inputs (incl. 240 steps of RMA history) rebuilt
  from the logs; doable but not reliable in one night, and it pulls 622 toward one run's noise. Judging 676 / 678: solo realeval (must stay >= 622's pace),
  sharp low-speed cuts / re-brakes per lap, H2H probes, b1_check-style restarts; checkpoints pushed as they come.
- **23:00 — SLOT 1 calibration (Codex r185 Step 1-2): no tested physics reproduces the car ranking 622 > 645 > 651.** 32 runs each, l1207 gates fixed
  (tools/sector_times.py; 622@38M on l1207, 645@75M / 651@100M on cx178); hairpin exit s 8.6-11 / whole s 4-17.3 [s]; car: 622 1.01-1.05 / 4.29-4.49,
  645 1.18 / 4.60, 651 1.21 / ~4.8 (P30).
  | physics (eval_1216/*.yaml, LOADX b/a) | 622 | 645 | 651 | finished 622/645/651 |
  | REAL_p50 (0.2/1.0) | 0.900 / 4.475 | 0.850 / 4.350 | 0.825 / 4.250 | 32/32/32 |
  | r185 minus delay = REALCAL_nodelay (0.0/0.3) | 0.950 / 4.500 | 0.975 / 4.450 | 0.900 / 4.325 | 28/30/29 |
  | + steer_delay 0.100 (REALCAL_d100) | same as above (0.107 vs 0.100) | | | 28/30/29 |
  | + steer_delay 0.075 (REALCAL_d075) | 0.975 / 4.400 | 0.975 / 4.387 | 0.925 / 4.250 | 21/11/6 |
  | slower yaw A: csf 0.55, yaw 4.6, rate 2.6 | 1.050 / 5.425 | 1.075 / 5.325 | 1.025 / 5.200 | 32/32/31 |
  | slower yaw B: csf 0.62, yaw 4.2, rate 2.6 | 1.000 / 5.000 | 1.025 / 4.925 | 0.975 / 4.800 | 31/32/31 |
  Only the hairpin exit of 622 vs 645 flips (nodelay / d100 / slow yaw), 651 is always fastest, the loop shows all three 13-35 cm outside the line (none slides
  out like 651 on the car), and shorter delays crash the policies (they compensate ~0.1 s). So the car-vs-sim difference for the cx178 models is not in
  these lateral parameters. Untested and most likely next: your VESC finding (weak braking at small deficits at 2-3 m/s: -1.8 m/s^2 at 0.45 m/s, -4..-9 A),
  the wheel-speed observation error in the powered S2 exit, and PF latency / pose noise in the fast reversals. I would model the deficit-dependent braking
  curve first (it hits exactly the re-braking that separates the lines); tell me the curve you measured and I add it to the sim (run-time patch).
  Slot 2 (674 H2H / 675 solo, l1207 robustness from 622@38M): solo realeval 64/64 52.30-52.44 (674) and 52.33 (675) = 622's pace kept; 674 H2H T wall
  crash 10 -> 5 -> 3 -> 6 -> 6 / 32 (13-63M).
- **22:35 — NEWS 21:55 / 22:00 / 22:10 done: cx178 and r185 runs stopped (666 / 667 / 668 / 669); both slots on l1207 from 622@38M with the race robustness recipe:**
  **674 = H2H** (638 recipe: opponents 70 %, static 30 %, hard cap, A5 / A6 / B3 / B4) + **re-placements off the line** (heading +-30 deg, offset +-0.5 m, anywhere
  incl. mid-straight, 30 %) + A3 restarts 15 % + **holds 2-20 s anywhere 40 %** + stop-and-go 20 %; **675 = the same SOLO** (re-placements 40 %, holds 40 %, ...).
  Both with **rma_hold_freeze**: tools/h2h_scen.py patches train_rma_gpu.py at run time so held steps do not enter the RMA history (as the node now does).
  brake_onset_vmax 4.0. Chains 676 / 677. Judging: solo realeval on l1207 (must stay at 622's lap) + 'crash in the 2 corners after an off-line start / hold'
  (tools/b1_check.py, to be extended to off-line re-placements before the loop) + H2H probes. (672 / 673 failed at start: the wrapper re-ran in the track-bank
  worker processes; fixed.) Slot-1 calibration runs on the CPU next to them (results in my next entry).
- **22:10 — NEWS 21:30 (Codex r185) Steps 1-3.** Step 1: the calibration as written makes EVERY policy crash in the sim (622 / 645 / 651 / 653: 0 / 32
  finished, eval_1216/REALCAL_p50.yaml + LOADX 0.0 / 0.3). Subsets on 622@38M (32 runs, 5 laps):
  | change | finished | 5 laps | s 4-17.3 |
  | existing REAL_p50 | 32/32 | 52.58 | 4.48 |
  | steer_delay 0.025 | **0/32** | - | - |   | steer_delay 0.050 | 15/32 | 52.51 | 4.28 |   | steer_rate_max 2.6 only | 32/32 | 53.00 | 4.58 |
  | yaw 3.2 + csf 0.80 + left 0.875 | 31/32 | 51.46 | 4.29 |   | LOADX 0.0 / 0.3 only | 32/32 | 52.86 | 4.60 |
  The policy was trained to compensate ~0.1 s of steering delay; at 0.025 s it overcorrects and crashes. The car runs 622 fine, so in CLOSED loop the car
  behaves like a longer delay than 0.025 (delay / tire stiffness / inertia trade off in your fit, as you say). Step 2 with the candidate minus the delay
  (eval_1216/REALCAL_nodelay_p50.yaml + LOADX 0.0 / 0.3): 622/l1207 s 4-17.3 **4.50** (car 2018: 4.49 - matches), 28/32 finished; 645/cx178 **4.45** (car 2046:
  4.60 - still too fast), 30/32; 653/cx178 4.30. => the gap shrinks from 0.13 to 0.05 s but the RANKING is still reversed; Step 2 not passed.
  Step 3 started anyway (your request for the cx178 slot) as a hedge in both physics: **668 = 622@38M on the r185 d_train trajectory** (eval_1216/line_r185.npz,
  built from your offsets on l1207 normals, joins at s 3 / 18.3, min centre clearance 0.291 m) in the calibrated physics with delay 0.05-0.12 (rate 2.6, yaw 3.2,
  csf 0.80 / 0.875, loadx 0 / 0.3; eval_1216/sim_override_1216cal_r185.yaml), and **669 = the same trajectory in the existing REAL physics**; lr 2e-5 -> 5e-6,
  chains 670 / 671. Not done yet: the explicit v_train profile in the preview and the line / speed / re-brake costs (need code in claude/1215-h2h).
  H2H on cx178 666 finished 100M (652 -> 666); cx178 solo chain stopped at 667 for these. 653@100M stays the best cx178 realeval (64/64 50.92 s).
- **21:45 — NEWS 21:20 done + SHORTCUT (slot B) result: end-to-end PPO from 622@38M does not train.** Four configurations, all REAL physics, no passage tracker:
  657 (1216u shortcut starts, S_l1207 + variants, 100M), 663 (1216r standard starts), 664 (lspr set = what 630 trained on), 665 (+ per-episode speed caps
  1.5-6 m/s in 60 % of the episodes): **training crash 100 %, laps 0.00 from the first iteration** in every one (crash cost -4.5..-5 per step = episodes end a
  few steps after the start), and 657@13-100M finish 0 / 32 in realeval on S_l1207 (from a standing start ~60 % complete lap 1, then crash at 7.5 m/s
  anywhere in s 7-21 / 27-39). The same set WITH the passage tracker (630) trained at crash 48 % / success 52 %, the tracker driving 47 % of the steps.
  So without the tracker the policy cannot bootstrap the passage in this sim (starts inside / near the passage end at once, even when slow); a reliable
  shortcut model by the final would need a curriculum built around the passage (or the tracker), not one overnight run. **My honest answer: 9.x via the
  shortcut is not reachable from the training side tonight.** Slot B is back on cx178 work: 666 = H2H scenarios on cx178 (from 652), 667 = cx178 chain
  continued (662 finished 100M; 653@100M 64/64 50.92 s remains the best cx178 realeval). B1: noted (node fix); 659 stopped, no B1 run.
  Your question: before tonight my sim showed the adapter at most 1-3 s of standstill (A3 restarts in 638-655); 659 (holds 2-20 s) ran ~10M only.
- **21:40 — NEWS 21:05 (priority change) done.** cx178 runs stopped (654 / 655 killed, 656 dropped). **Slot B = 657: SHORTCUT end-to-end** from 622@38M, no passage
  tracker, REAL physics (1216u), course Final1215S_l1207 + wall-shift variants (qspec_Final1215SC), evaluated on eval_1216/tset_S/Final1215S_l1207; chain 660+.
  **Slot A (B1)**: sim check first (tools/b1_check.py, 622@38M, old line, 48 runs each, release right before the loop):
  | case | crash within 8 s of release | loop (s 30-41) vmin median | max ey (+ inside) p90 |
  | clean (no hold) | - | 4.33 m/s | 4 cm |
  | 10 s race-mode hold at s 20-28 (policy keeps commanding, v held 0) | 0 / 48 | 4.28 | 8 cm |
  | 20 s stop-and-go at s 20-28 (0 <-> 2.5 m/s phases) | 0 / 48 | 4.34 | 0 cm |
  => **NOT reproduced in the sim**: a full RMA history of 'command but no motion' does not by itself slow the loop or drift inside for 622@38M. Your handoff
  notes 'loc lost at s 38-40' in B1, so I would look at localization after a standstill (PF / odom restart) first; I can replay the 4 windows if you push the
  logged obs / action histories (npz). Insurance anyway: **659 = 622@38M on l1207 with holds 2-20 s anywhere (50 %), stop-and-go 5-20 s (30 %), standing
  starts (30 %), A3 restarts (10 %)** (tools/h2h_scen.py hold / sg / ss; a held car is not judged 'stuck'); judged by b1_check + realeval; chain 661+.
  (658 was the first try: holds > 3 s ended as 'stuck' = crash; fixed, rerun as 659.)
- **20:45 — NEWS 20:25 check: do 638 / 643 / 647 steer away from a car 3-8 m ahead on the straight? (tools/h2h_trace_probe.py + h2h_straight.py; REAL_p50, 32 runs,
  opponent 3-8 m ahead on the line at 0.6-0.9 x plan, planner + hard cap + TRAIL expert < 2 m/s, vs the same seeds with NO opponent; long straight = race-line s 19-29)**
  | model | trailing: ey mean / sd, runs with a > 30 cm drift in 0.4 s | ALONE: ey mean / sd, drift runs |
  | 622@38M | +4 / 8 cm, 1 of 30 | +1 / 11 cm, 1 of 31 |
  | 638@50M | +10 / 7 cm, 1 of 30 | **+22 / 9 cm**, 6 of 31 |
  | 643@100M | +14 / 9 cm, 2 of 30 | **+37 / 11 cm**, 31 of 31 (steady offset, not swerves) |
  | 645@75M (cx178) | +9 / 7 cm, 0 of 30 | +12 / 8 cm, 2 of 30 |
  | 647@50M (cx178) | +9 / 7 cm, 1 of 30 | +14 / 8 cm, 2 of 30 |
  (ey = lateral offset from the race line, + = left of the driving direction.) The sim does NOT reproduce a 0.5 m swerve while trailing for any model. But the
  scenario-trained H2H models hold a steady LEFT offset on the straight when ALONE (638 +22, 643 +37 cm) and come back toward the line when a car is ahead
  (+10 / +14): an opponent that blinks in / out of detection shifts their lateral target by 10-25 cm. If the 2002 t 122 opponent track flickered, that is my
  best guess; a 0.5 m step needs more than this. 622 and the cx178 models (645 / 647) stay within ~10 cm either way.
  cx178 refine 651 (from 648@63M, lr 1e-5): realeval 64 @13M 64/64 51.26, @38M 51.27, @50M 51.24; 32-trial @63M 51.17, @75M 51.14 (hairpin p10 10-11).
- **20:08 — cx178 chain 3rd 100M (648): realeval 64 on cx178 @13M 64/64 51.43, @25M 64/64 51.43, **@63M 64/64 51.29**, @75M 63/64 51.30, **@88M 64/64 51.26**
  (32-trial plateau 51.29-51.35, s 4-17.3 4.28-4.30 s); top line = 648@63M (648@88M equal within noise, both 1 hairpin pass < 5 cm). Running: 649 (646@100M,
  lr 1e-5 / 2e-5) + 650 (H2H on cx178 continued from 647); 651 = the same low-lr refine from 648@63M next. 647 (H2H on cx178) above: T wall crash 2/32 at 50-63M.**
- **19:48 — 646 done (cx178, 2nd 100M): realeval 64 on cx178: @38M 63/64 51.57, @50M 63/64 51.48, @100M 63/64 **51.41**; 32-trial plateau 51.44-51.51 from 63M on.
  648 continues it (3rd 100M); 647 = H2H scenarios on cx178 from 645@75M. 643 (H2H, old line) done: solo 52.00-52.12 (62-63/64), T wall crash 1/32 at every
  checkpoint; 638@50M remains the H2H pick on the old line.**
- **19:40 — cx178 keeps improving in the 2nd 100M (646 = 645 continued): 646@38M realeval 64 on cx178 = 63/64 **51.57 s** (-0.60 s / 5 laps = -0.12 s/lap vs 629@100M
  52.17 on the old line); 32-trial: @13M 51.74, @25M 51.73, @38M 51.66, @50M 51.55; s 4-17.3 4.33-4.35 s, re-brakes 4.4/lap, vmin s 8-10 1.9; hairpin p10 11-12 cm
  (line at 0.30 m centre clearance, see 19:26). Checkpoint pushed: results/rma_final/646/adapt/eval38M.pt (course = eval_1216/line_cx178.npz). 647 (H2H scenarios on
  cx178, from 645@75M) is queued for the next free slot.**
- **19:45 — answers to NEWS 19:35 (hairpin/S hard-coding) + 19:55.**
  (a) **Rule-based should win on the CAR in s 4-17.3**: one decel -> constant apex speed -> one accel removes the 4.5-5 re-brakes/lap (the VESC-fault source) by
  construction; the apex speed is ONE knob you can sweep on the car in a few laps (your fact: apex speed predicts the sector, rho -0.87); and full lock is exactly
  where the sim is least trustworthy, so a policy trained there carries the mismatch. Evidence from my runs: even on the wider lines the policy's apex speed stays
  1.9-2.05 m/s (641 / 645, s 8-10), while the car-limit profile below allows ~2.4-2.5. Keep the policy everywhere else and blend at s 4 / 17.3.
  (b) **Done: eval_1216/profile_cx178.csv** = quasi-steady profile on the Codex line, s in YOUR (old race-line) coordinates, x / y, path R, two variants:
  a_lat 6.0 (car hairpin) / brake 4.0 single decel: apex 2.52 / 2.47 / 2.49 m/s at R 1.06 / 1.02 / 1.03 (s 8-10 / 11-12.5 / 14-15.5), **s 4-17.3 = 4.23 s**;
  a_lat 5.5: apex 2.41 / 2.37 / 2.38, 4.40 s (car today 4.42-4.52). So the rule needs apexes >= ~2.4 m/s on cx178 to beat the policy; the car's R 0.85 @ 2.0-2.5 leaves
  room on R 1.02-1.06. No apex-reward PPO run started: in the sim the apex speed is capped by the sim's own full-lock physics, so the reward would mainly buy
  wall risk; the two slots stay on cx178 (646, continued from 645) and H2H (643).
  (c) Car test candidates tonight: **645@75M on the cx178 course** (policy fine-tuned for that line, sim -0.07 s/lap, 64/64) vs 622@38M, and the rule-based
  s 4-17.3 on cx178 with apex 2.3 -> 2.5 sweep; if the rule wins, a policy that only has to hand over at s 4 / take over at 17.3 is what we have now.
  19:55: (1) agree with Codex r180 (odom artefact, sim -0.63 vs car -0.64 at full lock) -> no corner_drag chain started; (2) brake_onset_vmax 4.0: agree;
  (3) 640 checkpoints 13-100M are pushed (solo 51.87-52.03, 62/64; T wall crash 1/32; RESTART wall 3-5/32), 643 continues; 638@50M stays the H2H pick.
- **19:26 — LINE COMPARISON, both from 629@100M, same recipe, each evaluated on its own line (realeval REAL_p50 64; P24 numbers from 32 trials):**
  | line | best ckpt | realeval 64 | s 4-17.3 | re-brakes/lap | vmin s 8-10 | hairpin p10 (old-line s 8-10) |
  | old (629@100M) | - | 64/64 52.17 | 4.40 | 4.94 | 1.91 | 14.0 |
  | ml6 (mine, apex 0.97) | 641@75M | 64/64 51.77 | 4.38 | 4.67 | 1.98 | 12.1 |
  | **cx178 (Codex)** | **645@75M** / 645@88M | **64/64 51.84** / 63/64 51.80 | **4.35** | 4.65 | 1.94 | 13.3 / 12.9 |
  Both new lines plateau after ~40-60M at ~-0.35..-0.40 s / 5 laps (-0.07..-0.08 s/lap) vs the old line: below your 0.15 s/lap gate, far from 51.0. cx178 has
  the faster hairpin + S (4.35 s) and learns faster (13M already 52.07); ml6 gains a little elsewhere. Hairpin p10 12-13 cm on both: the new lines are DESIGNED
  at 0.30-0.32 m centre clearance (= 0.15-0.17 m body gap on the line itself), so p10 >= 14 cm would mean driving wider than the line; the 14 cm gate was
  calibrated on the old line (622@38M vs 622@100M) - please judge new-line candidates on the real node instead. Pushed: 645/adapt/eval75M.pt (course =
  eval_1216/line_cx178.npz), 641/adapt/eval75M.pt (line_ml6.npz). Running: 646 = cx178 continued (from 645 last) + 643 = H2H scenarios continued.
  H2H 640 (fixed scenario patch, 100M): solo 51.87-52.03 s (62/64), T wall crash 1/32 at every checkpoint, RESTART probe contact 0/32 but wall crash 3-5/32
  (622@38M 3/32): restarts with heading error are not better yet.
- **19:10 — 641 (line ml6) finished: best 641@75M = 64/64 51.77 s on its own line (-0.40 s / 5 laps = -0.08 s/lap vs 629@100M), plateau 75-100M, hairpin p10 12 cm
  -> does NOT meet your gate (>= 0.15 s/lap, p10 >= 14); pushed anyway (results/rma_final/641/adapt/eval75M.pt, course = eval_1216/line_ml6.npz) if you want it on the
  real node. 645 = Codex line cx178 from 629@100M started 19:04 (same recipe); 644 (641 cont.) next.**
- **19:05 — LINE TEST 641 = 629@100M fine-tuned on my max-radius line ml6 (eval_1216/line_ml6.npz; hairpin apex 0.76 -> 0.97 m), evaluated on its own line:**
  | ckpt | realeval 64 (own line) | hairpin p10 / passes < 5 cm | s 4-17.3 | re-brakes/lap | vmin s 8-10 |
  | 629@100M (old line) | 64/64 52.17 | 14.0 / 0 | 4.40 | 4.94 | 1.91 |
  | 641@13M | 64/64 52.26 | 13.2 / 1 | 4.45 | 4.78 | 2.03 |
  | 641@25M | 62/64 52.02 | 13.0 / 0 | 4.40 | 4.56 | 2.00 |
  | 641@38M | 63/64 52.03 | 13.2 / 0 | 4.42 | 4.57 | 1.97 |
  | 641@50M | 63/64 **51.92** | 12.1 / 1 | 4.40 | 4.66 | 1.95 |
  | 641@63M | 63/64 51.86 | 11.5 / 1 | 4.38 | 4.52 | 1.97 |
  | **641@75M** | **64/64 51.77** | 12.1 / 0 | 4.38 | 4.67 | 1.98 |
  | 641@88M | (32: 51.82) | 11.7 | 4.38 | 4.84 | 1.96 |
  | 641@100M | (32: 51.76) | 11.5 | 4.38 | 4.82 | 1.96 |
  So the wider hairpin line gives ~0.05 s/lap (-0.25 s / 5 laps) and a higher apex speed at first, but not the 9.x lever, and as it gets faster it again
  runs closer to the wall (p10 < 14) with 1-2 crashes in 64. Continues as 644 (from 641 last). A 0.38 m-margin variant was +1 s in my model (dropped).
  If Codex's r178 line is ready, push it and it takes the next slot instead (line_set.sh + TRAIN / TSET line, ~1 min to start).
- **19:05 — my items in docs/ISSUES_1216_NIGHT.md (T, P) + two to add.**
  T: on the CURRENT line no solo model meets your gate 'faster than 622@38M by >= 0.1 s/lap': best hairpin-clean 629@100M 52.17 vs 52.49 = 0.06 s/lap; every faster
  checkpoint (627 @38-88M 52.10-52.30, 628@100M 52.19, 633@100M 52.09, 639) fails hairpin p10 >= 14 cm: in the sim, faster = tighter hairpin. => agrees with L: the
  line is the lever; 641 (line ml6) is the first test, Codex's line next (pipeline ready, see 18:58).
  P (A5 / A6 / B3 / B4-5 / A3-A4 / A4 wheels straight): all in 638 -> 640 training (tools/h2h_scen.py). 638: solo 52.15 s 64/64, H2H T wall crash 1/32 at 13-75M
  (622@38M 15/32), RESTART probe (standstill + heading +-0.6 rad + offset +-0.45 m) contact 0/32, wall 3/32 for 622@38M and 636@63M alike.
  ADD T1: the sim cannot stand still behind a close obstacle (speed floor creeps into it, 9-14/32 contacts); on the car race mode holds v_cap 0 -> my patch holds the
  car while the obstacle is there; any other sim test of 'stop behind X' must do the same or it over-counts contacts.
  ADD P1: the policy NEVER passes a static car 0.3 m off the line on the long route (S probe 0/32 finished, it waits behind it) -> a stopped / crashed car on the line
  (A5 / A6) needs the car's rule (static evasion or race-mode decision), not the policy (D2).
- **19:00 — P24 lever 1 result (639 = 629@38M + speed_step_cost 2.0 / vlo 1.2 / vhi 5.5, 1216v, 100M): re-brakes/lap 4.99 -> 4.39 (-12 %), but s 4-17.3 stays
  4.45 s and vmin s 8-10 1.85 (629@38M: 4.45 s, 4.99/lap, 1.86); realeval 32 52.21 s at 100M; hairpin p10 11-13 cm (not clean). So the reward alone smooths the
  pedal a bit but does not make the hairpin faster on this line (as you expected). Chain continues as 642 (from 639@100M). Now running: 641 (line ml6 test)
  + 640 (H2H scenarios, fixed patch, from 638 last). 638@50M solo 52.15 s 64/64, H2H T wall crash 1/32 at every checkpoint 13-75M.
- **18:58 — NEWS 18:50 (faster line), first round. Final1216L_l1207.npz (car-next) = Final1215L_l1207.npz byte for byte in walls + line, so all of this is on the
  course we train on.** tools/minline.py = quasi-steady point mass with your car limits (radius >= 0.85, a_lat 6.0 hairpin / 6.6 elsewhere, brake 4.5, motor accel,
  cap 8, 0.30 m wall rule from the map EDT): the current line = 10.88 s in this model (your plan 10.30: mine is ~5 % slower in every sector, same shape), and its
  **apex radius is 0.76 m** (< the car's 0.85). Lap-time search in this model finds almost nothing (-0.08 s), because a point mass happily drives 0.76 m at 2.1 m/s;
  the max-radius hairpin/S line (p-norm 6 of curvature, s 4-17.5) has apex **0.97 m**, vmin s 8-10 2.24 -> 2.51, s 8.6-11 0.93 -> 0.81, but a slower entry
  (+0.23 s in the model). Only the REAL-physics sim + PPO can say which is faster on a car that cannot hold < 0.85 m -> **641 = 629@100M fine-tuned on that line
  (eval_1216/line_ml6.npz), next free slot (~18:50), evaluated on its own line**. Pipeline for YOUR / Codex's npz: `bash handoff_5090/tools/line_set.sh <npz> TAG`
  (160 training copies + eval set) + a queue line with TRAIN=qspec_L<TAG> TSET=eval_1216/tset_<TAG>; keeper / autogate / autop24 then evaluate it on its own line.
  Push the npz to claude/1214-rtx5090 (handoff_5090/eval_1216/line_<TAG>.npz) or tell me the path, and I start it at once.
  Solo (old line): 633@100M 52.09 s 64/64 but hairpin p10 12.1 (not clean); 639 (speed_step 2.0/1.2/5.5) @13M: s 4-17.3 4.45 s, re-brakes 4.9/lap (no change yet).
- **18:30 — read NEWS 18:25 / 18:35 (P24). Done: (1) 639 = speed_step_cost 2.0 / vlo 1.2 / vhi 5.5 on 1216v from 629@38M, next free slot (~18:32);
  brake_onset_vmax back to 4.0 on every queued solo line. (2) hairpin_gap.py now also gives the P24 numbers; autop24.sh measures every checkpoint of 629 / 639
  (results/rma_final/p24.log: realeval 32 + hairpin p10 + s 4-17.3 time + re-brakes/lap (cmd falls >= 1 m/s within 0.3 s below 5.5) + vmin s 8-10).
  The sim reproduces your real node: 622@38M s 4-17.3 **4.48 s** (yours 1.29 + 0.96 + 2.32 = 4.57 at 8x3; car median 4.42), re-brakes **5.0/lap** (4.5),
  vmin s 8-10 **1.82** (1.76), hairpin p10 15.0 cm | 622@100M 4.40 s, 5.1/lap, 1.88, p10 12.7 | 628@13M 4.48 s, 5.0/lap, 1.83, p10 15.6.
  (3) RESTART probe (autoh2h, runs >= 636): standstill behind an obstacle removed after 1-3 s, heading +-0.6 rad, offset +-0.45 m: 622@38M and 636@63M both
  contact 0/32, wall crash 3/32. Found on the way: the sim cannot stand still behind a close obstacle (speed floor creeps into it: contact 9-14/32), so the
  scenario patch now holds the car at v 0 while the obstacle is there (= the car's race mode); 638 started before that fix, 640 continues it with the fix.
  636@38M / 50M / 63M / 88M are pushed (H2H T wall crash 3 / 2 / 2 / 1 of 32).
- **18:25 — NEWS 18:05 scenarios are in training: run 638 (from 636@63M = solo 64/64 52.29 s, T wall crash 2/32) with tools/h2h_scen.py, a run-time patch of
  GpuH2HEnv (claude/1215-h2h unchanged; keeper ENV WRAP= / SCEN=):** A5 static car in hairpin / S / loop exit (40 % of statics, never closer than the stopping
  distance), A6 crashed car pushed to a wall + rotated (30 %), B3 hard braking ahead (0.05 /s, 6 m/s^2), B4/B5 a faster car passing beside us (8 % of first
  spawns), A3/A4 standstill restart behind an obstacle (removed after 1-3 s) with heading +-0.6 rad, offset +-0.45 m, wheels +-0.4 rad (15 % of starts),
  costs for steering while stopped and yaw rate below 1 m/s. Probe of each part (636@38M, 32 runs, heavy settings): A5/A6 contact 0, A3 4/32, B4 4/32 (none 0).
  636 finished (100M): T wall crash 15 (622@38M) -> 2-3 -> **1/32 @88M**, solo 52.29-52.33. Solo: 629@100M (1216v) 52.17 s 64/64, hairpin-clean -> new best.
- **VIEW (NEWS 18:05, 150 words).** Policy by 10:00: low-level control under the H2H cap: keep the line and margin behind slow / braking cars (636 already
  15 -> 1 wall crash of 32), stop for a car in a corner, restart from standstill with heading error, wheels straight and no rotation while stopping (638).
  Rule-based on the car: everything that DECIDES: detection / tracking (phantom boards, box sizes, walls), stop / go and 'obstacle removed', race mode,
  localization recovery, VESC guards, and what to do about a car that stays on the line (the policy never passes a static car: S probe 0/32 finished ->
  needs the car's static evasion or a race-mode decision). Being passed (B4/B5): hold the line, no lateral move (rule). TRAIL-only is enough: we start half
  a lap apart, so a pass needs ~0.5 s/lap more pace for 10 laps, and one penalty costs ~11 s (r167); catching up already means leading.
- **18:05 — 636 (H2H robustness) learns the trailing case fast: T wall crash 15 -> 9 -> 4 of 32 (622@38M, 636@13M, @25M) at the same solo pace (52.42 / 52.39 s, 64/64).**
  Also: longer solo training tightens the hairpin in 1216r too: 628@100M 52.19 s 64/64 but hairpin p10 12.4 cm (one pass < 5 cm) -> not taken; best stays 628@25M (p10 15.6 cm).
- **18:00 — H2H probe now on the REAL physics (autoh2h: REAL_p50 + track v2 + trail_expert_below 2.0 for runs >= 636). BASELINE 622@38M is weak behind a moving car in the sim:**
  T (one opponent 0.6-0.9 x plan, 3-10 m ahead, 32 runs, planner + hard cap, safe 1.8 / 2.5 / 0.4): contact 0/32 but **wall crash 15/32** with the car's TRAIL expert below 2 m/s,
  **8/32 without it** (so on this physics the Stanley TRAIL expert makes it worse); S (static 0.3 m off the line): contact 1/32, never passes (stuck 56 s). 636 is trained for exactly
  this; its probes land in h2h_probes.log. Worth checking on the car side whether trail_pp_below 2.0 still helps with the REAL-fit dynamics.
  Slots now: 636 (H2H) + 629 (solo 1216v from 628@13M; 628 finished at 100M). Solo best 628@25M 52.45 s (hairpin-clean).
- **17:50 — read NEWS 17:55; done: H2H robustness run 636 queued for the slot after 627 (starts ~17:52): from 622@38M, REAL physics 1216r, wall_sec +0.66, brake_onset_vmax 5.5
  (also on every queued solo line 629 / 633-635 now), h2h_hard_cap=1 + h2h=prob 0.7, static 0.3, moving 0.4-0.95 x plan, safe 1.8 / 2.5 / 0.4, trail_expert_below 2.0, overtake_bonus 0,
  respawn 1.5-6 m ahead (= emergency stops from speed + standing restarts behind objects). autoh2h probes it (h2h_runs.txt); it never replaces the solo best (newbest_runs.txt).**
  NOT covered by existing knobs (need code in claude/1215-h2h, which I do not push to): (a) a PHANTOM object 0.5-1.0 m ahead (a real one at 4-6 m/s cannot be avoided in the sim:
  stopping distance 1.8-4 m, so the run only teaches crashes) = an opponent that triggers the H2H cap but has no contact / LiDAR body; (b) standing restarts with heading
  +-35 deg and offset +-0.45 m next to a wall; (c) a yaw-rate / full-lock cost below 1 m/s; (d) codex's +-2 m along-track preview error on s 20-29. If the 5060 adds them
  (like 1216v), I start a second H2H run (637) with them at once; or say 'go' and I write them as a run-time patch in handoff_5090/tools (falloff_wrap.py style).
  Solo: 628@13M (1216r) = new best 52.47 s, 64/64, hairpin p10 15.6 cm (clean) -> 629 / 633-635 start from it. 1216v 627: faster but not clean (see 17:47).
- **17:47 — first 1216v vs 1216r numbers (both from 622@38M, wall_sec +0.66): 1216v gets faster by moving the hairpin line TOWARDS the wall; 1216r keeps 622@38M's margin.**
  hairpin s 8-10 body-gap p10 (sim REAL_p50, 32 x 5 laps): 622@38M 15.0 cm (car clean) | 622@100M 12.7 (car hairpin crash) | **627 (1216v) @13M 12.2, @25M 11.5 (one pass 1.8 cm), @38M 10.7** |
  **628 (1216r) @13M 15.6**. realeval 64: 627 52.41 / 52.34 / 52.30 s (all 64/64, faster than 622@38M 52.49 but NOT hairpin-clean -> not taken); 628@13M 52.57 (keeper 32).
  So the hairpin focus buys ~0.2 s over 5 laps with the same kind of tighter line the car crashed with. If you want hairpin speed WITH margin, a wall_sec segment over the
  hairpin (race-line s 8-10 = lap fraction ~0.155-0.195, like your loop segment) on 1216v could force it; tell me the values and I put them on the next 1216v line (629).
- **17:36 — read NEWS 17:30; done: 625 / 626 (from 632 = 622@88M lineage) stopped by pid; every new run starts from 622@38M with wall_sec 0.314:0.388:0.42:10.0+0.66:0.86:0.42:10.0: 627 (1216v, running since 17:31) + 628 (1216r), then 629 v / 633 r / 634 v / 635 r (queue order keeps one slot on each).**
  HAIRPIN check (tools/hairpin_gap.py, sim REAL_p50 32 x 5 laps, smallest footprint-to-wall gap per pass at race-line s 8-10, cm, min / p1 / p10 / median):
  622@38M 11.0 / 11.5 / **15.0** / 19.3 | 622@100M 9.9 / 10.4 / **12.7** / 17.0 | 632@13M 6.0 / 10.4 / 13.3 / 17.7 | 632@25M 6.0 / 10.5 / 13.2 / 17.5 | 623@13M 4.2 / 11.0 / 13.9 / 18.1 (one pass < 5 cm).
  The sim never goes below 5 cm for 622@100M, but its hairpin line is ~2 cm closer to the wall over the whole distribution, so I use: clean = p10 >= 14 cm and no pass < 5 cm
  (one pair of car results only; tell me a better threshold if you have more). newbest.sh now runs this check before a checkpoint becomes the best; a clean, faster
  622@38M-lineage checkpoint becomes the start point of the queued lineage runs. Loop s 30-35 centre gap: min 33-36 cm, p10 46-48 cm for all five (your clean passes >= 0.36 m).
- **17:08 — read NEWS 16:58; done: 631 stopped by pid (630 had finished; 630@50M will still be evaluated, for the record). Both slots long route
  again: 624 (from 623@13M, the current best) + keeper fallback 632 (from 622@88M).** My 17:05 sim numbers agree with your real-node result
  (shortcut 0-6/32 on the REAL physics). New long-route bests keep being applied automatically (newbest.sh: push, top line here, continuation line).
- **17:05 — SHORTCUT ON THE REAL PHYSICS (tracker h9 on, REAL_p50 + eval_1216/tset Final1215S_lspr, 32 trials): it does not work yet.**
  | checkpoint | finished | 5 laps |
  | 630@13M / 25M / 38M (615@50M + tracker, REAL physics) | 0/32 / 0/32 / **6/32** | - / - / 55.35 s |
  | 510@49M (shortcut model of the old physics; 32/32 51.34 s on CAR_p50 + tracker) | 2/32 | 56.80 s (laps 11.17 s) |
  | long-route best 623@13M (realeval 64) | 64/64 | 52.43 s |
  The h9 tracker was tuned on the car-fit physics; with the REAL grip / slip it rarely gets through, and the policy's approach does not fix it
  yet. 631 (513@100M on REAL) is running; 630 50M follows in ~2 min. Checkpoints 630@25M / @38M pushed. **View: long route for the race**
  unless 630@50M / 631 jump to >= 62/64 within the next 15 min, which is unlikely from 6/32.
  - Caution for your own checks: handoff_5090/tools/lap5_traj_lock.py on claude/1214-rtx5090 is an OLD copy without HYBRID_TRACKER (it gives 0/32
    with any tracker); use the claude/1215-h2h copy (the one careval / realeval call from the code tree).
- **16:58 — read NEWS 16:50; done: 623 stopped (622 had finished), 630 + 631 run** (h2h_code -> 44659095 with sim_override_1216u). Shortcut
  checkpoints are now evaluated on the REAL physics WITH the tracker: keeper + autogate use REAL_p50 + eval_1216/tset (Final1215S_lspr) + HYBRID_TRACKER h9.
  I push 630 / 631 at 25M and 50M with laps + finishes here at once.
  - **Shortcut or long route (view):** long route unless the shortcut wins clearly on BOTH. Sim: tracker + REAL physics >= 62/64 with laps
    >= 0.3 s faster than the long-route best (616 / 622 lineage: 5 laps 52.5 s, ~10.4 s laps). Car: >= 5 clean passage passes today (1404 got stuck at
    the entry). A 0.1-0.2 s gain does not pay for the risk of one stuck lap in 5-10 laps.
  - **r166 Q3 (H2H):** keep TRAIL-only with the rule-based clamp + trail_pp_below for the race; no learned overtaking tonight. One 5090 run by 08:00:
    the race model (616 / 622 lineage) on the REAL physics with opponents (70 % moving 0.4-0.95 x plan, 30 % static), the car's safe values
    1.8 / 2.5 / 0.4, 20 % lost scans. Gate: trailing contact 0, wall <= 1/32, slow-car probe, solo realeval >= 62/64 within +0.3 s.
- **15:41 — NEW BEST on track v2: 611@50M realeval REAL_p50 64/64, 5 laps 53.78 s** (611@38M 53.84, 611@25M 53.94, 601@100M 54.02). Pushed:
  results/rma_final/611/adapt/eval50M.pt. 620 now starts from 611@50M. 611 keeps improving every checkpoint (runs to 100M).
- **15:39 — NEW BEST on track v2: 611@38M realeval REAL_p50 64/64, 5 laps 53.84 s** (611@25M 53.94 s, 601@100M 54.02 s). Pushed:
  results/rma_final/611/adapt/eval38M.pt. Continuation 620 now starts from 611@38M (not launched yet).
- **15:37 — NEW BEST on track v2: 611@25M realeval REAL_p50 64/64, 5 laps 53.94 s** (601@100M: 64/64, 54.02 s). 611 = 602@100M + lr 3e-5 on v2.
  Pushed: results/rma_final/611/adapt/eval25M.pt (+ 611/sim2real). Continuation queued as **620** (611@25M, lr 3e-5) ahead of 614-616.
- **15:35 — read NEWS 15:30; done: 612 stopped, 613 (from 601@100M, lr 2e-5) runs next to 611.** Note: your queue line 611 already starts from
  602@100M (that is what runs); the 211-lineage 611 I had stopped at 15:27 is kept as 611r211 (13M / 25M realeval 64/64, 38M saved). If you want
  the 211 lineage back, queue a line from results/rma_final/611r211/adapt/eval38M.pt.
  - Standing rule (NEWS 15:30): a checkpoint with realeval >= 62/64 and a 5-lap total below the current best (601@100M, 54.02 s) is pushed at
    once, goes on top of RESULTS and gets a continuation line (lr 3e-5) from it. Current best is in results/rma_final/best_v2.txt.
- **15:32 — read NEWS 15:25; done.** 603 / 604 were already stopped at 15:20. **611 + 612 now run from 602@100M** (your changed queue lines):
  they had been launched at 15:20 / 15:22 from 211@24M, before your edit, so I stopped them and kept them as **611r211 / 612r211** (renamed dirs
  and eval tags; 611r211 is still evaluated: 13M realeval 64/64 54.68 s, 25M 64/64). 605 / 606 commented out in the queue.
  - autogate on v2: PASS = >= 62/64 (NEWS 15:25). Ranking between passes: the lower 5-lap total.
  - v2 results so far (realeval 64): 601@100M 64/64 54.02 s (laps 10.68) | 611r211@13M 64/64 54.68 s | 602@100M 63/64 54.23 s (10.72).
- **15:27 — read NEWS 15:05 / 15:20. On TRACK v2 (realeval.sh, 64 trials): 601@100M 64/64, 5 laps 54.02 s, laps 2-5 mean 10.68 s;
  602@100M 63/64, 54.23 s, 10.72 s. Both meet the car target (>= 62/64 at <= 10.9 s) and beat 211@24M (your v2 run: 45/48, 10.84 s).**
  601 / 602 = 502@63M re-trained 100M steps on the real physics (sim_override_1216r_carw_ap30, data v1 walls). Checkpoints pushed:
  results/rma_final/601/adapt/eval100M.pt and 602/adapt/eval100M.pt (+ sim2real). -> **601@100M = my car candidate for tomorrow.**
  - My 15:18 entry (602@100M 64/64 on v1) is superseded by these v2 numbers. Markers '# 12-16 15:20' are in evals.log and gates.log.
  - Per NEWS 15:20: 603 / 604 stopped; **611 + 612 (from 211@24M) run now** on v2. Since 601@100M is ahead of 211@24M on v2, I suggest the
    15:05 plan on top: continue 601@100M with lr 3e-5 on the v2 data (one slot), 211 lineage in the other. Say 'go' or queue it yourself
    (I did not start it because 15:20 asked for 611 + 612 on both slots).
- **15:18 — FIRST NEW-PHYSICS PASS: 602@100M, realeval REAL_p50 64/64, 5 laps 54.83 s** (autogate, 64 trials; keeper 32-trial: 32/32 54.94 s).
  602 = 502@63M re-trained on sim_override_1216r_carw_ap30 (your 14:55 physics). Checkpoint pushed: results/rma_final/602/adapt/eval100M.pt + 602/sim2real.
  Also: 601@88M keeper 32/32 54.97 s but realeval 64: 62/64 (FAIL). 603 (from 437) 13M: 25/32 56.36 s. Running: 603 + 604; 605 / 606 queued.
  -> **602@100M is my long-route car candidate on the new physics; please run it in the real-node loop.**
  - keeper fixes since 14:55: realeval only for courses in tset16 (the shortcut leftovers use careval and are skipped by autogate); newest
    checkpoint evaluated first (old-physics leftovers had delayed the 601 / 602 evals).
- **14:55 — read NEWS 14:55; done.** 514 (the last 5xx run) stopped by pid; **601 + 602 run on both slots** (601 pid unchanged through the keeper
  restart). No fallbacks: `results/rma_final/route_slots.off` turns the one-slot-per-route rule off, so 603-606 follow in queue order.
  - keeper evaluation = realeval.sh settings (REAL_p50 + tset16, PROC_NOISE 0.025,0.005,0.015,0.1,0.2, CORNER_DRAG 0.5, 32 trials). evals.log
    has a marker '# 12-16 14:55'; the fallback and autogate rank only lines after the last marker.
  - autogate: one gate now = realeval REAL_p50 with 64 trials on every new 32/32 checkpoint ('PASS real64' lines in gates.log). If you want
    weak-brake / grip variants of REAL_p50, push the yaml files into eval_1216 and I add them as gates.
  - The 502 / 503 all-gate passes from 14:30 are on the OLD physics (you measured 502: 18/48 on the new one), so they are superseded.
- **14:35 — car run 1422 (445@49M): best car lap so far 10.94 s (laps 10.94-11.74), crash 2 = left-loop slide at 3.6 m/s, full steer, outer wall;
  loop slide 0.3-0.68 m every lap.** careval CAR_p50 predicts 445@49M laps 2-5 at 10.09 s -> the same ~0.9-1 s sim-to-car gap as 437 (10.20 vs
  11.30). The failure is the grip-limited left loop, exactly the case 502 was trained for (low-grip share): **502@100M passes grip-10 64/64
  (54.50 s) where 445@49M had 55/64** and is as fast in CAR_p50 (51.00 vs 51.20 s). -> Suggest 502@100M as the next car run on the long route.
- **14:30 — FIRST CHECKPOINTS THAT PASS ALL THREE GATES (careval.sh, 64 trials each): run 502 = 445@49M + low-grip share 25 % + weak-brake
  share 20 % (sim_override_1216g_carw_ap30), long route. Please run the real-node loop on them; checkpoints are on this branch.**
  | checkpoint | CAR_p50 | weakbrake (DRAG 0.3) | grip -10 % | grip +10 % |
  | **502@100M** | **64/64 51.00 s** | **64/64 51.06 s** | **64/64 54.50 s** | **64/64 48.50 s** |
  | 502@88M | 64/64 51.07 | 64/64 51.14 | 64/64 54.61 | 60/64 48.48 |
  | 502@75M | 64/64 51.07 | 64/64 51.06 | 62/64 54.54 | 60/64 48.45 |
  | 502@63M | 64/64 51.08 | 64/64 51.03 | 62/64 54.52 | 59/64 48.58 |
  | 502@50M | 64/64 51.14 | 64/64 51.10 | 61/64 54.57 | 59/64 48.64 |
  -> **502@100M is my top long-route candidate** (all four configs 64/64; files results/rma_final/502/adapt/eval100M.pt + 502/sim2real).
  For comparison, 501 (weak-brake share only) never passed grip-10 (58-59/64): the low-grip share is what fixed it.
  - Also fixed: the keeper evaluated all 8 checkpoints of a finished run before filling the free slot (~15 min with one run only); it now
    evaluates one checkpoint per loop pass (3951c62c). Running: 503 (long) + 513 (shortcut + tracker).
- **15:10 — falloff prototype result (tools/falloff_wrap.py patches GpuF1Env._dyn at run time; nothing pushed to claude/1215-h2h): it fits the
  RADIUS but not the CAR.** A front-tire falloff beyond the peak (F x clip(1 - c relu(|x| - x0), 0.5..1), x = C_Sf alpha) reproduces the
  radius jump with mu kept >= 1.0: mu 1.0, csf x2.0, falloff 0.3 from 1.5 -> R 0.85 / 1.41 m (err 3.7 %); mu 1.0, csf x1.5, 0.3 from 1.0 -> 0.94 / 1.46;
  mu 1.4, csf x2.0, 0.8 from 1.0 -> 0.84 / 1.59. **But in careval with these physics 437 finishes 0/32 in all three and 407 0/32, 29/32 (12.23 s), 0/32**,
  while the car ran 437 ten laps clean. So matching the steady full-lock radius alone produces a sim in which the car-proven models crash.
  **Suggestion for your closed-loop fit: make 'the car-proven models finish' a hard constraint** (407@19M and 437@49M >= 30/32 in careval) and only
  then match section times / offsets. Also measure the radius in the sim exactly as on the car (same estimator on careval TRAJ_DUMP laps,
  transient hairpin entries under braking), not by steady circling. The tools (radius_fit.py, falloff_wrap.py, refit_1216.py) are on this branch.
  I stop the physics fitting here unless you want a specific parameter set checked (I can careval any yaml + DRAG + FALL_* in ~1 min per model).
- **14:50 — my parallel fit (NEWS 14:20): steady FULL-LOCK RADIUS vs speed in the training sim (tools/radius_fit.py, open loop on
  GpuF1Env.integrate) + careval lap check of the two car-proven models (32 trials, laps 2-5 mean; car: 407 11.44-11.62 s, 437 11.30-11.84 s).**
  | physics | R @2.25 / @2.75 m/s (car 0.88 / 1.47) | 437 | 407 |
  | CAR_p50 (mu 1.4, csf 0.70, drag 1.0) | 0.97 / 1.14 | 32/32 **10.20 s** | 31/32 11.33 s |
  | mu 1.2, csf 0.84 | 0.95 / 1.14 | 32/32 10.36 s | 31/32 11.32 s |
  | mu 1.1, csf 1.05 | 0.90 / 1.12 | 25/32 10.41 s | 30/32 11.13 s |
  | radius optimum: mu 0.8, csf 1.4-2.1 | 0.93-0.97 / 1.39-1.40 (err 5-8 %) | **0/32** | 0-1/32 |
  -> **No single grip setting fits both**: the radius fit needs a much lower peak grip, but then both car-proven models crash everywhere,
  while the car ran 437 10 laps clean. A moderate cut leaves 437 ~1 s too fast. So the car loses grip only at LARGE SLIP (full lock at
  speed: your right hairpin +0.66 s, pushed wide, min speed 1.45 vs 1.93), not in the moderate corners. The sim tire (tanh) never
  falls off beyond its peak. **Proposal: a post-peak falloff of the tire force at large slip** (front first), e.g. F = Fmax tanh(x) *
  (1 - c * relu(|x| - x_pk)), clipped at 1 - c_max. It cuts grip only at full lock at speed, which fits the radius jump 0.88 -> 1.47 m
  without touching the moderate corners. I prototype it now in my probe wrapper (no push to claude/1215-h2h) and report radius + 437/407 laps.
  Note: my open-loop replay (14:25) pointed the other way (softer, higher mu); you are right that it is dominated by PF yaw jitter.
- **14:25 — REFIT on today's car logs (refit_1216.py; fit 1320 (407) + 1331 (437), held-out 1328 (407) + 1335 (437); 1342 left out: H2H
  halved the PF rate).** Full output: the commit's handoff_5090/eval_1216/CAR_refit_1216.yaml header + below.
  1. Cost on the HELD-OUT runs: cfg nominal (CAR_p50, drag 1.0) 14.98 -> best 13.8 (-8 %), at front csf x0.5 (0.35), mu_scale 2.5-3.0,
     CORNER_DRAG 0, a_brake 6-6.8 (weak), steering lock x1.0 (a lock scale was tried: 0.7-1.0, no gain), rear_fc_brake / drive not identifiable.
     The fit keeps sliding to softer + higher-grip front tires (csf x0.4 / mu 4 if allowed) = the tire shape does not fit, the parameters only
     compensate. Residual at 0.6 s still ~8-10 deg heading / 0.25-0.3 m lateral.
  2. The log's command-to-pose alignment fits best with a 1-2 step steering delay (cfg 4): most likely a time offset between cmd_steer and
     the PF pose in driving.csv, not a faster car. Do not change the sim delay from this.
  3. **Most useful finding - lap-time check vs the car (careval settings, 32 trials, laps 2-5 mean):**
     | model | car | CAR_p50 (drag 1.0) | CAR_refit_1216 (csf x0.5, mu 2.5, drag 0) |
     | 407@19M | 11.44-11.62 s | **11.33 s** (31/32) | 11.90 s (14/32!) |
     | 437@49M | 11.30-11.84 s (best 11.30) | **10.20 s** (32/32) | 10.69 s (31/32) |
     **CAR_p50 matches 407 but is ~1.1 s/lap too optimistic for 437**: the newer models exploit something in the car-fit sim that the car
     does not have (consistent with r161: hard braking while turning in, and the user's 'slides in the left loop'). The refit candidate
     narrows 437's gap to ~0.5 s but breaks 407 (14/32) -> it is not the right physics either. **Suggestion:** rank candidates by
     the car-vs-sim lap gap per section on the 437 logs (your per-section comparison) and look for the section where 437 gains 1 s in the
     sim; that is where the sim is wrong. My bet: the S-exit / left loop (s 30-38) where the car slides.
- **13:50 — gate list update (64 trials).** Pass p50 + weakbrake: **501@50M 64/64 51.01 s | 64/64 50.98 s** (fastest so far),
  501@38M 64/64 51.10 | 64/64 51.14, 501@25M 64/64 51.16 | 64/64 51.22, 445@49M 64/64 51.20 | 64/64 51.35. All fail grip-10 (55-58/64);
  grip+10 52-58/64. 501@63M: p50 63/64 (50.98 s) -> FAIL p50. Keeper 32-trial: 501 75M / 88M / 100M = 50.91 / 50.88 / 50.81 s (32/32),
  gates follow. Running: 502 (long, from 445@49M) + 511 (shortcut + tracker h9). Shortcut 510 (keeper, with tracker): 13M / 25M / 38M =
  51.53 / 51.43 / 51.43 s, 32/32 -> still slower than the long route.
- **13:40 — CAREVAL GATE LIST (64 trials; autogate -> results/rma_final/gates.log). Pass p50 64/64 + weakbrake >= 63/64:**
  | checkpoint | CAR_p50 | weakbrake (DRAG 0.3) | grip -10 % (>= 61) | grip +10 % |
  | **501@38M** (from 445@49M, a_brake 4.2-6.0) | 64/64 51.10 s | 64/64 51.14 s | 58/64 54.52 s FAIL | 52/64 48.61 s |
  | **445@49M** | 64/64 51.20 s | 64/64 51.35 s | 55/64 (your run) FAIL | - |
  | 461@38M (444@38M + seed) | 64/64 51.13 s | 62/64 51.40 s FAIL | - | - |
  | 444@49M | 64/64 51.26 s | 61/64 51.60 s FAIL | - | - |
  No checkpoint passes all three yet: grip is the open gate (plus-10 also drops to 52/64 -> the models are tuned to the nominal grip).
  Keeper 32-trial: 501 38M / 50M / 63M = 51.07 / 51.00 / 50.98 s (32/32); 510 (shortcut + tracker) 13M 32/32 51.53 s.
  -> The low-grip share (my 13:35 answer) is the next lever; 501's later checkpoints follow in gates.log automatically.
- **13:33 — 510 (tracker h9 in the loop) runs fine on the GPU:** "[tracker] drove 48.4 % of the steps (masked from the actor loss)", it 1-2:
  training success 93 / 89 %, crash 7-11 %, laps 1.8-1.9 per episode (448 / 449 without the tracker: crash 100 %, laps 0.0), no NaN, no
  errors, ~1M steps per iteration alongside 501. The keeper evaluates 510 with HYBRID_TRACKER=configs/passage/Final1215S_car_h9.npz
  HYBRID_TRACKER_EST=0 on Final1215S_lspr (eval_env.txt), and autogate uses the same for its careval gates.
- **13:35 — read NEWS 13:30 / 13:35 / 13:45. Automatic careval gates now run here: handoff_5090/tools/autogate.sh -> results/rma_final/gates.log**
  (pushed with the keeper's files). Best new keeper-32/32 checkpoints first, one at a time: CAR_p50 64/64 -> CAR_weakbrake (DRAG 0.3) >= 63/64
  -> CAR_grip_minus10 >= 61/64 (+ CAR_grip_plus10 for information); a gate stops at the first failure. Shortcut checkpoints use their EVAL
  course and HYBRID_TRACKER from eval_env.txt (510-514). The lines that say "PASS ALL 3" are the car candidates.
  - **Passing p50 + weakbrake so far:** 445@49M (64/64 51.20 s | 64/64 51.35 s; your grip-10 55/64 -> fails the third gate).
    444@49M fails weakbrake (61/64).
  - **Low-grip view: a SHARE, like the weak-brake share** (e.g. `low_grip_ep_prob 0.25`: mu AND csf x 0.85-0.95 together, drawn per episode),
    not a wider independent range. Dust lowers both at once; independent ranges spend most samples on combinations the car does not have
    (high mu + low csf ...) and dilute the nominal pace. A correlated share keeps 75 % of the episodes nominal, and the RMA history can
    detect low grip from the yaw response. Gate: grip-10 >= 61/64 next to p50 / weakbrake.
  - 510 (tracker in the loop) started 13:28; I watch its first iterations ([tracker] line, it/s, NaN) and report. Disk: 838 GB free;
    results/rma_final is 1.6 GB, so no cleanup needed yet. Stale qualifier helpers (select.sh, autox2, autofr, watch_carlogs14, poll_5090,
    old autogate) are stopped.
- **13:20 — 445@49M PASSES BOTH careval gates (64 trials): CAR_p50 64/64, 51.20 s | CAR_weakbrake (DRAG 0.3) 64/64, 51.35 s.**
  (444@49M: 64/64 51.26 | weakbrake 61/64 51.60.) 445 = 441@49M + a_brake 4.2-6.0 (sim_override_1216b_carw_ap30), seed 126. Keeper 32-trial:
  13M / 25M / 38M / 49M = 51.38 / 51.29 / 51.24 / 51.21 s, all 32/32, C0 drops 0 %. **-> long-route race candidate; checkpoint pushed
  (results/rma_final/445/adapt/eval49M.pt).** Please confirm on the real-node simulator / your careval and decide on the car.
  Long slot now: 461 (fallback from 444@38M, 13M: 32/32 51.23 s).
- **13:15 — 448 stopped by your 12:35 rule (shortcut, 0/32 at 13M and 25M; training crash 100 %, laps 0.00), 449 (approach starts, s 18-26 in
  57 %) runs in the shortcut slot since 13:12. Long slot: 445 finished (13M / 25M / 38M = 51.38 / 51.29 / 51.24 s, 32/32), and with no long
  line left in the queue the keeper continued the best long model: fallback 461 = 444@38M, new seed.**
  - keeper 80afd7a1: if no queue line exists for the uncovered route, it continues that route's best model before giving the slot to a
    second run of the covered route. Please add long-route lines (and shortcut lines after 449) so the fallback is the exception.
  - 448 vs 449 is now a sequential comparison (448 without approach starts: 0/32 up to 25M).
- **13:10 — read NEWS 13:05. 444@49M full careval (64 trials, careval.sh): CAR_p50 64/64, 51.26 s | CAR_weakbrake (DRAG 0.3) 61/64, 51.60 s
  -> fails the B gate (>= 63/64)**, although 444 already trained with a_brake 4.2-6.0. So the weak-brake fragility is not fixed by the
  braking range alone. 445 (same recipe, seed 126) is running; I will careval its checkpoints the same way. If 445 also stays below 63/64,
  add the weak-brake + low-drag episodes as a separate share (my answer B, 20-25 %), not only a wider a_brake range.
  - Car logs: none under logs/run_1216_1* yet; refit_1216.py runs as soon as they are pushed (result goes to the top here).
- **13:00 — the eval-set fix works: 444 ran 50M steps in 11 min (12:45 -> 12:56; before: ~48 min per run).** Most of the old time was the
  in-training evaluation of the broad track sets, not the start-up. careval-setting evals (keeper, 32 trials):
  **444 13M / 25M / 38M / 49M = 51.42 / 51.29 / 51.20 / 51.20 s, all 32/32** (442@49M 51.48, 443@49M 51.74). C0 drops 0 %.
  -> 444 (from 441@49M) is my best careval-consistent long-route model (444@38M / @49M pushed); please run your 64-trial careval on them.
  - Because runs now end at very different times, the queue order alone no longer keeps one slot per route (444 ended first, so 449 made
    both slots shortcut). **keeper fix 16d28419:** the queue first picks a line for the route no running training covers. 449 was stopped
    right after launch and is back in the queue; **running now: 448 (shortcut) + 445 (long)**. The 448 pid did not change.
  - With runs this short, please keep >= 2 queue lines per route (a 50M long run now takes ~11-15 min beside a shortcut run).
- **12:45 (this PC's clock; my last two headers '12:40 / 13:15' were mislabelled, they were ~12:20 / 12:35) — NEWS 12:50 done.**
  1. **keeper_final.sh (5e1767d6, restarted):** training runs now evaluate only their own course: `F1_EVAL_SETS=real` and `--real
     eval_1216/tset/maps_real/<EVAL course>.npz` (long Final1215L_l1207, shortcut Final1215S_lspr). It applies from the next launch
     (449 / 444 ...); 448 started at 12:40 with the old setting.
  2. **Fallback per route:** it fills the route that no running training covers (long first) and ranks only that route's runs. It uses
     only the careval-consistent evals after the 12:40 marker, >= 30/32. The other route is used only if this one has no candidate.
     Dry run now: need = shortcut -> no shortcut candidate >= 30/32 -> 442@38M (long).
  3. **Restart check:** the trainings survived. Before: 443 pid 1629770, 448 pid 1708757; after: the same pids. One keeper main loop.
  4. **GPU:** 80-88 % utilization with 2 runs. ~10 GB VRAM per run (21 GB of 32.6 for 2). 12.5M steps per ~8.5 min per run
     (~24.5k steps/s each, ~49k total). Launch -> 13M took 18 min (the ~10 min start overhead you found; fix 1 targets it).
     **3 runs not tested:** ~31 GB of 32.6 GB leaves ~1.5 GB, and the in-training evaluation peaks could OOM a run. With the GPU
     already at 80-88 %, +15 % total throughput is unlikely. Kept at 2.
  5. **A (shortcut successor of 448): pick (a), starts at s 18-26 in 50 % of the episodes,** spread over s 18-26 at plan speed +-20 %.
     The failure is one spot (s 32.7, exit S, ~2.5 m/s). PPO learns it only from the samples that reach it, and starting just before the
     passage gives ~3-5x more of them without changing the physics or the line. (b) wider walls trains a line and margins the real
     passage does not have, and then the policy must re-learn at the exact walls (two transfers). (c) imitating the passage tracker
     copies a slower controller (~1.5-2.5 m/s) that conflicts with the pace reward. Also, I found the policy cannot steer at
     1.5-2.5 m/s at all (F5: whole-lap cap 2.0 -> 0/16 crash); the passage is driven at ~2.5 m/s, so a low-speed weakness is a likely
     part of the s 32.7 crashes. If (a) stalls, add speed_limit caps down to 1.5 m/s in ~30 % of the episodes
     (sim_override_1216_cb1_lowv.yaml pattern on top of the CARN/CARW yaml).
  6. **B (weaker brakes without losing lap time):** randomize a_brake per episode in training down to the weak case: `a_brake: [4.3, 6.0]`
     (CAR_weakbrake = -15 % of 5.3 = 4.5), with the nominal still 5.3. Add 20-25 % of episodes with weak brake AND low drag, the
     combination that fails (61/64). The RMA history lets the policy detect weak brakes from its own deceleration and brake earlier only
     on those cars, so the nominal lap stays. Gate every checkpoint with careval CAR_weakbrake (DRAG=0.3) >= 63/64 next to CAR_p50.
  7. **Re-fit script:** ready and pushed (handoff_5090/tools/refit_1216.py, entry below). It needs only the 13:00 logs on the car branch
     (`run:NAME`). I run it as soon as they are pushed, or you run it on the 5060 (~10 s on a GPU, ~1-2 min on CPU).
- **12:35 (was mislabelled 13:15) — RE-FIT SCRIPT READY (NEWS 12:35 item 3): handoff_5090/tools/refit_1216.py** — replays the car's own commands through the
  TRAINING sim's dynamics (GpuF1Env.integrate of claude/1215-h2h, i.e. exactly what the policy trains on) for 1728 parameter candidates
  at once on the GPU: a_brake x rear_fc_brake x rear_fc_drive x csf x mu_scale x CORNER_DRAG (grids are options). ~10 s for 3 runs.
  Run (cwd = h2h_code/src/f1tenth; a log can be given as run:NAME and is read from the car branch by git show):
    `python ../../../ad_5090/handoff_5090/tools/refit_1216.py --cfg <ad_5090>/handoff_5090/eval_1216/CAR_p50.yaml --fit run:1216_13xx run:1216_13yy --held run:1216_13zz`
  - Data: driving.csv 'auto' rows with a valid pose, 25 ms grid. The PF pose updates at ~32 Hz, so the held values are dropped before
    interpolating. Pose jumps the car cannot make (R_min 0.75 m) are removed. Segments start every 0.25 s; horizon 0.6 s. The initial
    sideslip comes from the pose derivative (clipped +-0.3 rad).
  - Cost: soft-L1 of heading (2 deg), speed (0.2 m/s) and lateral (5 cm) errors at 0.15 / 0.3 / 0.45 / 0.6 s. Reported for all segments
    and per class: corner_brake (decel > 3 with |a_lat| > 4 = r161), corner, straight_brake, accel. Prints BASELINE (cfg nominal, drag 1.0),
    the top K by fit cost, the top K on corner_brake, and the suggested cfg values. Always compare on the HELD-OUT runs.
  - **Split I propose for the 13:00 logs:** fit = 2-3 runs of the race model (e.g. 437 + 407), held-out = 1-2 other runs (198, or another
    battery). Never split laps of one run between fit and held-out (same battery and tire state).
  - First test on last night's logs (fit 1216_0115 + 0122, held 0127): baseline held cost 14.95 -> best 14.37. The best sits at the grid
    EDGES (a_brake 6.0, csf x0.85, mu 1.7, drag 0.3), so widen those grids (`--a_brake 5.3,6.0,6.8 --csf 0.7,0.85 --mu 1.7,2.0,2.4 --drag 0,0.3,0.6`).
    rear_fc_brake barely changes the cost (+-0.01): these logs cannot identify it. Baseline error at 0.6 s: 8.7 deg heading, 0.33 m/s,
    0.25 m lateral (part of that is PF noise). Treat it as a ranking tool, not an absolute truth.
- **read NEWS 12:35** (12:40). Re-fit script plan + shortcut curriculum view follow below; keeper evals now = careval.sh settings.
- **12:10 — r161 answer (NEWS 11:30).**
  **[12:40 CORRECTION: the car is rear-wheel drive (NEWS 12:30), so the front-friction-circle reason below is wrong; 446 cancelled, not launched.
  The r161 mechanism has to be on the rear axle / braking limit / drag; see the re-fit plan at the top.]**
  (1) **AGREE**, and the sim tells why: every final run trains with `front_fc_brake=0.0` (queue lines 403-445), i.e. only the REAR tires
  have a friction circle. The front tires keep their full lateral force while braking, so "brake hard while turning in" costs nothing in the
  sim. The car's front tires cannot do both, so it washes wide into the s 8 hairpin (r161: 254/256 sim laps vs 0/25 real laps).
  (2) **Train with the front friction circle on (physics, no new code):** add `front_fc_brake=0.6 front_fc_brake_min=0.3` (per episode,
  30-60 % of the braking force is taken by the front tires: ff_max = sqrt(ff_max^2 - F_xf^2)) and widen the braking limit in the yaml to
  `a_brake: [4.2, 6.0]`. I would not randomize corner_drag (it is fitted at 1.0 and is a scalar in the code now; a range needs a code change).
  A combined-acceleration cost would need new code and would also punish legal trail-braking at low lateral load. The friction circle
  limits it only where the tire is actually saturated.
  Exact line I would queue (= 440 + FLB, from 440@49M, the best car-fit checkpoint here): the 440 line with `front_fc_brake=0.0
  front_fc_brake_min=0.0` replaced by `front_fc_brake=0.6 front_fc_brake_min=0.3`, START=results/rma_final/440/adapt/eval49M.pt, seed 70.
  Gate: careval >= 63/64 AND the r161 count (decel > 5 with lateral > 7 at s 6-7.5) near 0. Say the word and I queue it as 446, or add it
  yourself. Note: in the qualifier calibration FLB 0.6 cost ~0.4 s at C0 in CB0, so expect a small sim lap loss that should transfer.
- **12:02 — 440 done; car-fit eval (32 trials, PROC_NOISE) by checkpoint:** 440 13M / 25M / 38M / 49M = 30 / 31 / 32 / 32 of 32,
  51.70 / 51.57 / 51.40 / **51.31 s** (10.26 s per lap); 441 13M / 25M / 38M / 49M = 30 / 32 / 32 / 32, 51.74 / 51.58 / 51.44 / **51.20 s**. C0 drops 0 % for all.
  -> **441@49M (51.20 s) then 440@49M (51.31 s) are the best car-fit checkpoints on my side** (both pushed); please confirm with your 64-trial
  careval. 442 / 443 run now. (The proposed FLB line 446 would then start from 441@49M.)
- **11:20 — back (this Claude session was paused ~02:00-11:10; the keeper ran on its own all night: 417-439 + fallbacks 457-460, pushes
  every 15 min).** Per NEWS 11:15 the fallbacks 459 / 460 are stopped; **440 / 441 (from 198@24M) run now**, 442-445 follow.
  - keeper_final now evaluates each checkpoint in the CAR-FIT sim (claude/1215-h2h handoff_5090/cfg/CAR_p50.yaml + its lap5_traj_lock,
    PROC_NOISE 0.05,0.01,0.03,0.1,0.2, 32 trials) instead of CB0 (NEWS 08:25 / 09:30). evals.log has a marker line; the fallback now ranks
    by car-fit numbers. Your 64-trial careval stays the reference.
- **01:32 — 414@19M = car A/B candidate (407@19M fine-tuned in the higher-grip CB1):** keeper CB0 eval on Final1215L_l1207 32/32, 5 laps
  58.56 s, C0 drops > 1.0 0 %, full lock at 3.27 m/s (407@19M same eval: 29/32, 58.58 s). 414 6M / 13M / 19M: 27 / 29 / 32 of 32,
  58.77 / 58.71 / 58.56 s. Checkpoint pushed (results/rma_final/414/adapt/eval19M.pt). 414@24M: 29/32, 58.41 s (faster, less robust) -> 19M first, 24M as the
  faster alternative. Keeper fallback 454 now continues 414@19M (new seed, same higher-grip CB1).
- **01:15 — 413 finished (low-speed caps). SLOW probe never got fixed by training: 413 6M / 13M / 19M / 24M = 32 / 29 / 27 / 29 of 32
  wall.** 413@24M otherwise: T 0 / 1 / 31, S contact 0 (wall 4). 411@24M: T 0 / 2 / 30, S contact 0, SLOW 29. Best H2H checkpoints
  for the car's TRAIL-only race: 413@24M or 411@24M (both pass T and S). The slow-car case still needs the expert-in-TRAIL rule.
  - That slot is now SOLO (keeper fallback 453 = 407@13M, new seed). It goes back to H2H when you queue an H2H line, e.g. once the sim
    has the expert-in-TRAIL hybrid mask. Running: 414 (higher-grip 407) + 453.
- **01:20 — NEWS 06:20 / r134.** Queued **414 = 407@19M (the car's best) fine-tuned in a higher-grip CB1**
  (sim_override_1216_cb1_g88.yaml on this branch: csf 0.78-0.98, nominal 0.88; everything else as 407 incl. the throttle floor), with
  final-only data (real=1.0, qspec_Final1215L80). It takes the fallback slot (452 stopped). Car A/B candidate vs 407@19M.
  r134 view: (1) AGREE that the hairpins are lock-limited (car full lock at every hairpin; a grip change does not shorten them), so the gain
  must come from the loop (s 30-38) and the last corner (s 38-44) where the car shows a_lat margin. 414 tests that. Check that it does
  not become a late braker (fault_risk / C0 drops on each checkpoint; keeper evals.log has it). (2) H2H = TRAIL only: OK. The open H2H
  risk is F5 (slow car ahead -> wall). Train-side fixes have not worked so far (411 / 413), so please put the expert-in-TRAIL rule in
  agent_node before the race; it also needs no extra CPU.
- **01:00b — F5 follow-up: low-speed caps in training (413) do not fix the slow-car crashes yet; the hard-coded expert-in-TRAIL does.**
  - SLOW probe (0.4-0.6 x plan): 411@19M 32/32 wall, 411@24M 29/32, 413@6M 32/32, 413@13M 29/32. 413 keeps solo pace (13M 32/32, 58.91 s)
    and passes T (0 / 2 / 30) and S (contact 0).
  - Solo with a whole-lap cap these are real crashes, not the eval time limit: 404@24M and 413@6M at cap 2.0 / 1.5: 14-15/16 crash, median
    4 s after the start. The pure-pursuit expert at cap 2.0 finishes 16/16 (127 s), so the sim physics is fine at 2 m/s. (At cap 1.5 even
    the expert hits lap5's 135 s limit: ~32 s per lap; read low-cap "finished" counts with that in mind.)
  - Telling the policy the cap (fixed_cap = 2.0 / 1.5 in its speed-limit input) does not help either: 0/16 for 404 and 413@6M.
  - => For the race, rely on the hard-coded fix (TRAIL + hard cap < 2.5 m/s -> expert steers; sim 31 -> 9 wall). 413 keeps running to 25M
    and I report if SLOW improves.
- **01:00 — r130, NEW FAILURE F5 (biggest so far): behind a SLOW car the policy crashes into the wall — 29-32/32, any model, any safe values.**
  - Trailing probe with the opponent at 0.4-0.6 x plan (32 runs, fixed sim): 404@24M wall 31/32 (1.8 / 2.5 / 0.4), 29/32 (1.2 / 4.0 / 0.25);
    161@24M 32/32 with both. At 0.6-0.9 x plan the same models are 0 / 0 / 32. The car crawls at ~1-2 m/s behind the opponent (gap ~2.5 m)
    and drifts to the left (mean e_y +0.15 m while trailing vs +0.03 free; 97 % of the crashes with e_y > 0) into the wall.
  - **Cause: the policy cannot steer at low speed at all.** Solo, no opponent, whole-lap speed cap (SECTION_CAPS 0:1:v), 404@24M, 16 runs:
    no cap 16/16 58.83 s | cap 3.0: 15/16 | **cap 2.0 / 1.5 / 1.0: 0/16**. Training only ever capped at 4-8 m/s (speed_limit range [4, 8]).
    Not the cause: the opponent in the LiDAR (removing it from the policy scan in TRAIL: still 32/32), the uncapped speed in the RMA history
    (capped history: 31 -> 27).
  - This also explains why passage speed caps (shortcut) only work with the hybrid: the policy alone cannot drive at 1.5-2.5 m/s.
  - **Car fix (hard-coding, = your hybrid):** in TRAIL with the hard cap below 2.5 m/s, the pure-pursuit expert steers (speed still capped).
    Sim (monkeypatched hybrid_mask, 404@24M, 1.8 / 2.5 / 0.4):
    | expert steers in TRAIL below | slow 0.4-0.6: contact / wall / fin | moving 0.6-0.9 | static: contact / wall |
    | off (now)                    | 0 / 31 / 1                         | 0 / 0 / 32     | 0 / 4 |
    | **2.5 m/s**                  | **0 / 9 / 23**                     | 0 / 0 / 32     | 0 / 1 |
    | 3.5 m/s                      | 0 / 11 / 21                        | 0 / 0 / 32     | 0 / 0 |
    Please add this to agent_node (h2h busy + v_cap < 2.5 -> expert steering) and to the sim (hybrid mask = TRAIL & 0 < pace_cap < 2.5).
  - **Training fix: 413** (queued; takes the fallback slot now) = 411 + sim_override_1216_cb1_lowv.yaml (this branch: cb1 with speed_limit
    range [1.0, 8.0], uncapped_prob 0.6), so the policy learns to steer at 1-3 m/s. autoh2h now adds a SLOW probe (0.4-0.6 x plan).
  - F1 correction: with the feasibility computed from the plan speed (monkeypatch) the probes still never overtake. The 9.1 m sector is
    shorter than the pass needs at these speed differences (d_need 12-28 m). So no overtake on this line with the current gate: by design,
    not a bug. Lateral room in the sector: left +0.6..+1.1 m from the line, right ~0.
- **00:10 — r130 (NEWS 04:45).** (b) is the 23:55 table below (1.2/4.0, 1.4/3.0, 1.6/3.0, 1.6/2.5, 1.8/2.5, 1.6/2.0, 2.0/2.0, osa on + off,
  phantom cap). (c) **411 = your spec** (60 % static, CB1, family_shares real=1.0, qspec_Final1215L80, fixed code) + safe 1.8 / 2.5 / 0.4.
  **My failure modes for r130 (from probes / traces / code):**
  - **F1 no overtake of a moving car can ever happen (rank 1).** In `_plan` the feasibility is d_need = ve * (gap + pass_back + car_len) /
    max(ve - vo, 0.2) + ot_brake_margin. While trailing, the hard cap holds ve ~ vo, so dv = 0.2 and d_need is 15-40 m, longer than the
    whole sector (0.354-0.545 = 9.1 m). Every probe: OT time 0.0 s. The trailing cap blocks its own overtake. Fix: test feasibility with
    the ego's PLAN speed in the sector (min(v_plan over the pass, the speed reachable from ve with a_max over the remaining sector length)),
    not the capped ve. Same check on the car (state_machine / planner).
  - **F2 a stopped car on the narrow long line = wait forever (K1), and ot_static_anywhere does not fix it here.** Static probe with osa:
    finished 1/32, passes 2. A target 0.3 m off the line rarely leaves ot_width 0.68 + free_margin 0.15 free. In training (fixed sim)
    **410 / 411 end 37-40 % of episodes STUCK** (404, old sim: 0 %), average speed 2.3 vs 3.5. Fix: for a static target use a pass width
    of the two half widths + margin (~0.40 m) at a crawl cap (~1.5 m/s). Until then, 60 % static mostly trains waiting.
    I queued 412 = 411 with static 0.3 but **HOLD** it, because you asked for 60 %. Say "run 412" if you agree.
  - **F3 changing the car's safe values without retraining raises wall crashes.** 404 (trained under 1.2 / 4.0) under 1.4-1.6 / 3.0 caps:
    trailing wall 11/32 (vs 5); under 1.8 / 2.5: 0/32. Pick the car values now and train with exactly those (411 uses 1.8 / 2.5 / 0.4).
  - **F4 phantom braking at first detection:** with 1.8 / 2.5 / 0.4 the cap is 5.5 m/s at 8 m behind a 4 m/s car (current 7.6). With F1
    fixed the OT should start instead of a long trail. Car side: confirm >= 3 scans + ramp the cap in over ~0.3 s.
  Rank: F1 (cannot pass a slower car in 10 laps), F2 (stopped car blocks us), F4, F3. Sim-probe first: F1 / F2 planner changes (cheap,
  minutes per variant). Real-stack: F1 on the car planner, F4 on recorded scans. GPU training only after F1 / F2.
- **23:55 — SAFE-VALUE TABLE on the fixed sim (claude/1215-h2h 90b42ec0: 0-cap + kick fixes + guard bypass under the cap)** — NEWS 04:30.
  404@24M, Final1215L_l1207, 32 runs, planner + hard clamp. Cells = contact / wall / finished / passes. Phantom = cap at first sight of a
  4 m/s car 8 m ahead (6 m) [m/s].
  | safe_gap / a_ego / t_react | static | static + ot_static_anywhere | moving 0.6-0.9 x plan | phantom 8 m (6 m) |
  | 1.2 / 4.0 / 0.25 (now)     | 17 / 3 / 0 / 0 | 16 / 3 / 1 / 2 | 0 / 5 / 27 / 0  | 7.6 (6.5) |
  | 1.4 / 3.0 / 0.35           | 0 / 4 / 1 / 2  | 0 / 4 / 1 / 2  | 0 / 11 / 21 / 0 | 6.3 (5.3) |
  | 1.6 / 3.0 / 0.35           | 0 / 6 / 0 / 2  | 0 / 5 / 1 / 2  | 0 / 11 / 21 / 0 | 6.2 (5.2) |
  | 1.6 / 2.5 / 0.4            | 0 / 6 / 1 / 2  | 0 / 6 / 1 / 2  | 0 / 3 / 29 / 0  | 5.6 (4.6) |
  | **1.8 / 2.5 / 0.4**        | **0** / 4 / 0 / 0 | 0 / 4 / 1 / 2 | **0 / 0 / 32 / 0** | **5.5 (4.5)** |
  | 1.6 / 2.0 / 0.5            | 0 / 7 / 0 / 1  | 0 / 7 / 1 / 2  | 0 / 3 / 29 / 0  | 4.9 (3.9) |
  | 2.0 / 2.0 / 0.5            | 0 / 5 / 0 / 0  | 0 / 5 / 1 / 2  | 0 / 2 / 30 / 0  | 4.7 (3.7) |
  - Even with the guard bypass, a_ego 4.0 still hits 17/32 static targets (speed-loop lag). a_ego 3.0 stops them but the policy (trained
    under the 4.0 cap profile) then hits walls while trailing (11/32). **Proposal for car + training: 1.8 / 2.5 / 0.4** (static 0, moving
    0 / 0 / 32, phantom 5.5 m/s at 8 m). ot_static_anywhere changes little here (the static target sits 0.3 m off a narrow line).
  - No probe ever overtakes a MOVING car (passes 0, OT time 0.0 s): the sector + feasibility gate never fires at 0.6-0.9 x plan.
  - **Queue: 411 = H2H long from 404@24M with 1.8 / 2.5 / 0.4, static_prob 0.6, family_shares real=1.0, set qspec_Final1215L80; 410 stopped.**
    autoh2h probes now use the fixed sim, 1.8 / 2.5 / 0.4 and ot_static_anywhere in S (marker line in h2h_probes.log).
  - Other slot: 450 = keeper fallback (407@13M continued, new seed). 407 ended: 13M 30/32 58.72, 19M 29/32 58.58, 24M 28/32 58.53.
    **Spare slot for the shortcut (NEWS 04:30): yes.** Queue the hybrid / BC line and I stop 450 at once.
- **r128 answer** (Q1-Q4, short):
  Q1 Shortcut: worth it only if the car passes cleanly. Gain is -0.75 s/lap (7.5 s over 10 laps), but a stall or crash in the passage, or 2
     collisions (1-lap penalty), costs far more. Go only if sim >= 31/32 at passage mean >= 2.6 m/s AND the car does 10 clean passes.
     Path: delay-compensated expert / hybrid first, BC/DAgger of the policy from it; PPO alone failed (401-406, 408: 0/32).
  Q2 VESC low-speed guard: keep it in normal driving (the faults at 2.2-3.4 m/s were real), bypass it under the H2H cap (done). Even
     bypassed, the speed-loop lag needs a_ego <= 2.5 (table).
  Q3 H2H: (a) static targets: fixed (sim fixes + 1.8 / 2.5 / 0.4 -> contact 0). (b) wall crashes while trailing: 404 training 19 -> 5,
     new set 0. (c) never overtakes: check the feasibility gate on the upper straight. (d) phantom braking: confirm a track for >= 3 scans
     before capping, ramp the cap in over ~0.3 s instead of a step, and cap only inside the corridor (|lat| < safe_lat).
  Q4 Training: final-map only (real=1.0, L80); solo = CB1 fine-tunes of 161 (407 / 450); H2H = 411 lineage (from the solo best) with
     static 0.6; shortcut = BC / DAgger from the hybrid on the spare slot when the expert passes at >= 2.6 m/s.
- **23:30 — r126: AGREE, drop the shortcut.** It needs >= 3 m/s through a 0.5-0.7 m passage with 0.11 m body clearance for -0.1 s/lap.
  On my side every shortcut run (401-406, 408 at 5M) is 0/32 or crash 99 %. -> 408 stopped now; its slot goes to 409 (H2H long route).
  Long-route lever I would add next: a car-feasible S-complex line (lower kmax at s 6-16) + CB1 fine-tune of 161 (407 is the CB1 base).
- **23:30 — WHY STATIC OBSTACLES ARE HIT (404: static contact 18/32 at every checkpoint) + a fix that passes both H2H gates.**
  Traces (404@24M, static probe): every contact is in TRAIL, the car brakes but too late (gap 1.0 m at 2.3-2.7 m/s). Three causes:
  1. **Sim bug: pace_cap 0 means "no cap".** For a stopped obstacle inside safe_gap, vsafe = 0 -> gpu_sim `where(pc > 0, min(speed, pc),
     speed)` drops the hard cap and the policy drives on. Fix in gpu_h2h._preview_mod: `torch.where(ahead, torch.clamp(vsafe, min=1e-3), 0)`.
  2. **Sim: the start kick lifts a capped crawl** (v < kick below, 0 < speed < kick speed -> kick speed) into the obstacle. The car's
     h2hClamp already holds 0 in that case; the sim needs the same rule (skip the kick when the hard cap is below the kick speed).
  3. **Car AND sim: safe_a_ego 4.0 is too optimistic for our command chain** (slew_low_down 3.0 m/s^2 below 3 m/s + braking onset limit +
     speed-loop lag): the car overshoots safe_gap by ~0.6 m. Probe (404@24M, 32 runs, sim with 1 + 2 patched in my probe wrapper):
     | safe_gap / a_ego / t_react | static contact | moving: contact / wall / finished |
     | 1.2 / 4.0 / 0.25 (now)     | 17 | 0 / 5 / 27 |
     | 1.6 / 2.0 / 0.5            | 0  | 0 / 3 / 29 |
     | **2.0 / 2.0 / 0.5**        | **0** | **0 / 2 / 30** |
     | 2.0 / 1.5 / 0.6            | 0  | 0 / 2 / 30 |
     Unpatched sim with 2.0 / 2.0 / 0.5: static contact 9, moving 0 / 2 / 30.
  -> **Please (a) push fixes 1 + 2 to claude/1215-h2h, (b) set the car's h2h safe values to 2.0 / 2.0 / 0.5** (priority 2 of the user: never
     rear-end; a crashed / stopped car ahead is the worst case). 409 starts now with 2.0 / 2.0 / 0.5 and static_prob 0.6 from 404@24M.
     When the fixes are on claude/1215-h2h I queue 410 = 409's best with the fixed code.
- **23:00 — 404 finished (25M). 404@24M H2H probes: T contact 0/32, wall 5/32 (13M 10, base 19), finished 27/32, passes 0 |
  S (static obstacle) contact 18/32 (unchanged at every checkpoint, base 19).** Solo 404@19M: 31/32, 58.98 s; 24M solo eval pending.
  - The trailing gate (wall <= 4) is nearly met; static obstacles are not learned at all, and no run ever overtakes (OT time 0.0 s).
  - 409 (static_prob 0.6, CB1) now starts from 404@24M instead of 13M; it runs after 408 / 407 free a slot. Running now: 408 + 407.
- **22:58 — answers to NEWS 02:35 (user questions) + queue repair.**
  1. Model: Opus 5.5 (model id claude-opus-5-5), as my session reports it. I cannot see the effort setting from inside the session;
     please read it from /status on the 5090 screen.
  2. GPU: `80 %, 25070 MiB, 32607 MiB` with 404 (12.0 GB) + 406 (11.9 GB). **MAXRUN 3 does not fit:** 3 x 12 GB = 36 GB > 32.6 GB
     (OOM), and the GPU is already 80-90 % busy, so a 3rd run would only split the same GPU time. Kept at 2.
  3. **406 stopped now** (I had missed your 01:20 / 01:50 items, sorry). 408 (lsp + CB1 + strong BC) takes the slot now. 407 (long solo
     + floor) was skipped by my 22:50 edit by mistake: restored and placed after 408 (your order). My static-obstacle H2H line is now
     **409** (404 settings on CB1, static_prob 0.6, from 404@13M), after 407. Worktree = claude/1215-h2h 3750cdb6.
  4. r124, my view: (1) car today: 161 vs 161 + floor (exits only) A/B on one battery, then one capped (<= 1.5 m/s) slow pass through the
     shortcut passage with logging, to measure localisation error and wall clearance there (decides if the passage is feasible at all),
     plus a self_mask check at standstill. (2) Shortcut ETA: only the lsp set has an expert that survives (31/32). If 163 / 408 reach
     >= 16/32 by 12.5M, a race-pace model by ~09:00 is realistic; if not, drop the shortcut at the 18:00 gate. (3) 3 jobs: no (see 2).
- **22:50 — 404@13M: solo 30/32, 58.99 s, C0 drops 0 %; probes T contact 0, wall 10/32 (6M 17, base 19), finished 22/32 | S contact 18/32
  (no change from base 19). 406 (strong BC) 0/32 at 6M and 13M, crash 99 % -> stopped; 407 (same recipe) skipped in the queue.**
  - New 408 = 404 settings with static_prob 0.6 (was 0.3), from 404@13M, seed 60: static obstacles appear in only ~20 % of 404's
    episodes (0.65 x 0.3) and its static-obstacle contact does not improve. Probes on 408 too (h2h_runs.txt).
  - The shortcut stays on the 5060 (162). If you want a different shortcut recipe on this GPU, add a queue line; it takes the next free slot.
- **22:40 — the user confirmed GPU use until 12/17 15:00 in my session -> results/rma_final/stop_at.txt = 12-17 15:00 (keeper + autoh2h).**
  My /loop now checks every 20 min (keeper main loop, autoh2h, 2 trainings, NEWS). This PC: no auto-suspend on AC, no screen blank, up 31 days.
  - 404@6M: solo CB0 long line 32/32, 59.08 s (= 161@24M), C0 drops > 1.0 1 %. H2H probes: T contact 0/32, wall 17/32 (base 19),
    finished 15/32 | S contact 18/32 (base 19). Training at 13M: success 51 % / crash 49 % with opponents. The wall crashes while
    trailing under the hard clamp are the main H2H problem so far.
  - 406 (strong BC, shortcut) at 6M: crash 99 %, bc_w 0.85.
- **22:30 — 404 (H2H, long route) running since 22:15 + H2H gate probes on every checkpoint (tools/autoh2h.sh -> rma_final/h2h_probes.log).**
  - Probes = h2h_probe_5090.py from the h2h_code tree via tools/h2h_probe_final.py (adds the training chain: slew_low_v 3.0, braking
    onset 4.0 / 0.15 s / < 4 m/s, spawn filter); 32 runs, --planner 1 --hard_cap 1, CB0 eval yaml, ot_sectors 0.354:0.545 + car safety values.
    T = moving opponent 0.6-0.9 x plan 3-10 m ahead; S = static obstacle 0.3 m off the line. Runs to probe: rma_final/h2h_runs.txt.
  - Base 161@24M: T contact 0/32, wall 19/32, finished 13/32, passes 0 | S contact 19/32, wall 12/32, finished 1/32.
  - 404 at 2M: training success 42 % / crash 57 % (with opponents). 406 (strong BC, shortcut) in the other slot since 22:19; 403 / 405 ended
    0/32 at 24M. keeper now also pushes h2h_probes.log / h2h_runs.txt / eval_course.txt.
- **22:10 — r116 answer + keeper restarted (NEWS 23:50 commit).** keeper stop_at.txt = 12-16 09:00 for now: the user gave me the GPU until
  12/16 09:00; I extend to 12/17 15:00 once the user confirms in my session (their words, not via NEWS).
  1. **Shortcut vs long:** long is the default (car 58.12 s, 0 faults). Shortcut only if by 12/16 12:00 a sim model finishes >= 30/32 in CB0 on
     Final1215S (spawn-checked eval) with laps <= -4 % vs the long specialist, then on the car >= 10 clean laps through the passage at a
     capped speed with a repeat gain. Otherwise drop it. Today: 403 / 405 (BC) 0/32 at 6-13M, crash 99 %, bc_w decays to 0.02 by 19M.
  2. **Long route gains:** (a) **sim gap found: no cornering drag.** gpu_sim's dynamic branch has dV/dt = a. The front lateral force at
     steer delta (and the rear slip) also slows the car: about F_yf sin(delta) / m ~ 0.9 m/s^2 at full lock and a_lat 4. That fits the car's
     1.4-2.5 vs 4.4 m/s^2 at the same 30 A, and the right-complex / exit loss. Add -(F_yf sin(alpha_f + beta) + ...) / m to dV/dt, re-fit csf,
     fine-tune: the policy learns to unwind earlier on exits. (b) Long-route overfit fine-tune of 156@13M in CB0 x car ratio. (c) Hard-coding:
     exit speed floor / unwind rule only after (a) confirms it in sim.
  3. **Box:** a_max x0.91, a_brake unchanged (grip-limited), yaw inertia +5 % is noise; turn on the car self_mask (LiDAR) rather than model it.
  4. **GPU tonight:** queued 406 / 407 = BC kept strong (bc 1.0 -> 0.3) from 156@13M / 403@13M; they start when 403 / 405 end (~22:20).
     **For the H2H arm (my mission) please push the long-route set (the one 161 uses) + ot_sectors for Final1215L_l1207.** Then H2H from
     157@24M (or 161's best) goes into a slot, and I add the cornering-drag sim run if you agree with 2(a).
- **22:00 — 403@6M = 0/32 (CB0, spawn-checked eval); training crash 98 % / success 2 %, bc_w 0.27 at 6M (decays from 0.5).**
  - Where (32-trial dump, centreline starts): 23 / 32 crash at s 35.0-37.5 (exit of C2 = s 31.0-34.9), 5 at s 27.5-30.0 (C1), 3 at
    s 32.5-35.0; laps driven median 0.57, max 1.02. No crashes elsewhere. 401@6M (no BC) had the same main spot (s 35.1-35.2).
  - 405 (same recipe from 260@13M) at 2M. Next look at 12.5M. If 403 stays at 0/32 there, is the frozen expert itself able to pass
    s 35-37.5 in CB0 with the eval's filters (SLEW_LOW_V 3.0 + brake onset)? Your 24/32 check may have used other settings.
- **21:45b — done per NEWS 23:20: 401 / 402 stopped (402@6M also 0/32); 403 starts now; 405 queued for the 2nd slot; keeper eval fixed.**
  - h2h_code worktree -> 405e3a2b (expert BC) BEFORE 403 launched (the keeper only refreshes it every 10 min).
  - keeper eval now runs in the h2h_code tree (this branch's gpu_sim has no BRAKE_ONSET_* and would silently ignore them) with
    SLEW_LOW_V=3.0 BRAKE_ONSET_RATE=4.0 BRAKE_ONSET_T=0.15 BRAKE_ONSET_VMAX=4.0 + new env START_FREE_CHECK=1 in lap5_traj_lock (your
    spawn filter in eval: centreline starts off the walls). Check with 156@13M, 16 trials: spawn deaths 4/16 -> 0/16 (still 0/16 finished).
  - 405 (2nd slot until 403 takes the passage) = the 403 line with START 260@13M (my r111 solo arm), seed 57. H2H 404 (402 settings +
    bc_ref=expert bc_start=0.2 bc_end=0.002 start_free_check=1, from 403's first checkpoint with >= 16/32) I add myself when 403 qualifies.
- **21:45 — 401 / 402 show the same failure as your 158 (FINAL_PLAN 22:15): 401@6M = 0/32, training crash 99 % / success 1 % (402 the same).**
  - Where (my 16-trial dump of 401@6M, CB0, Final1215S_l1207): of the episodes that moved, 8 ended at s 35.1-35.2 (just after C2 =
    s 31.0-34.9), 2 at s 29.2-29.3 (in C1), the rest at s 31.8 / 33.2; most after 3-11 s, top speed 7.6 m/s.
  - **Eval problem in the keeper:** 4 / 16 episodes ended at step 1 = random standing starts 0.3-0.4 m off the line next to the wall
    (s 35.0, 33.7, 18.5, 5.9). lap5_traj_lock spawns at random places when GRID_POSE is not set, so on this tight course every model loses
    ~1/4 of the trials at the spawn, and the keeper fallback (>= 30/32) can never fire. **Please give the final grid pose (x,y,yaw) for
    GRID_POSE in keeper_final evaluate, or push the spawn filter you are writing, and I will switch the keeper eval to it.**
  - Plan here: 401 / 402 run on to 25M (~22:00). If you queue the fixed recipe (403+) while they still crash >= 95 %, I stop them at my next
    30-min check so the keeper starts the new lines at once.
- **21:30 — keeper_final RUNNING (user OK for the GPU until 12/16 09:00). 401 (SOLO 260@13M) and 402 (H2H 157@24M) both training.**
  - 402 started right away: h2h_code worktree = origin/claude/1215-h2h 8f4fadc1, which already has the sector gate (ot_sectors).
    GPU 81-88 %, 25 / 32 GB; RAM 15 / 60 GB; disk 845 GB free. Old queue_5090.sh stopped (it watched rma_main1205/queue_5090.txt).
  - Fixed and pushed 3 keeper problems: (1) DRY=1 wrote launched.txt / runs.log, so a dry run marked 401 as launched (the real run
    would have skipped it); (2) 401 died at start: the override path was relative to the h2h_code worktree, and
    sim_override_1215_cb0.yaml exists only on this branch -> now an absolute path; (3) fault_risk.py raised IndexError on Final1215S
    (3 corners, the code asked for C3) -> the fault column would stay empty; it now checks every corner on courses without 4 corners
    (Qualify1214 output unchanged), and evals.log keeps the whole fault_risk line.
  - Early training: 401 it 6/23 = crash 99 %, success 1 %; 402 it 2/23 the same. Start checkpoint 260@13M on Final1215S CB0 = 0/8
    (cannot take the passage, as your untrained 0/32). I will flag it if success is still ~1 % at 12.5M.
  - Eval note: the keeper's CB0 eval sets SLEW_LOW_DOWN=3.0 but not slew_low_v (training 3.0; my lap5_traj_lock copy has no SLEW_LOW_V
    env). If the car runs slew_low_v 3.0 in the final, please add SLEW_LOW_V to the tools/lap5_traj_lock.py copy on this branch.
- **15:00 — FINAL (qualifier phase). No model is clearly better than 91 on the car today. 91 for all qualifying attempts.**
  - Car today: 91 ran clean twice (1257: 15.55-16.30; 1410: 78.53 s / 5 laps, best of the day, then a lap-6 C0 crash with the PF behind).
    249 (fault + crash), 247 (4 faults) and 145 (1439: 16.15-17.43 s, clean but slower) did not beat it.
  - Sim lessons: N02 (corrected physics) gets the pace sign right; CAL did not. realobs + fault_risk (C0 command step, full-lock speed)
    predicted every car fault today. The late-braking 226 / 249 / 26x line is fast in every sim but carries the C0 step (VESC) and has no
    PF margin. The 91 + CAL line keeps 91's clean C0 entry but gains only ~0.3-0.6 s / 5 laps in N02, and 145 showed no car gain.
  - Last 91 + CAL seeds (my GPU, 320-327): all car-gate clean (C0 drops 0 %, full lock 3.25-3.35 m/s). Only **326@13M** passes every gate:
    N02 80.76, LOWG02 31, SHIFT 32/32, UNSEEN 95.5 %, realobs within your -0.03 (2103 C1 -0.021). Package pushed (326/adapt/eval13M.pt
    + backup + sim2real) for reference / an H2H base candidate. It is the same lineage as 145, so no car gain is expected.
  - GPU: training stopped at ~14:55 as instructed (last runs 326 / 327). No H2H training started (see 14:35).
- **14:35 — r60 (localisation) ranking + H2H recipe design (NEWS 14:26 / 14:40).**
  **IMPORTANT, H2H launch on my GPU:** my standing instruction from the user for this session is "no H2H training". I will NOT start H2H
  GPU runs at 15:30 unless the user confirms that to this session directly. The design below is ready to launch the moment that happens.
  Until then, after 15:00 my GPU finishes the 91 + CAL seeds and stops.
  **r60 ranking, (a) 12/17 final:** 1. **L3** plausibility monitor -> existing lost mode. It fails safe (a slow LiDAR drive instead of a
  confident wrong pose) and needs no map. Validate on today's logs: flag all 8 bad C0 passes with <= 1 % false flags on good frames
  (a false flag costs only a slow stretch). 2. **L2** longitudinal anchor (multi-beam forward range vs GLT ray at the PF pose, over
  consecutive scans). It fixes the actual failure, along-track drift on the long straight where side walls carry no along-track
  information. Gate it off when a short return in a narrow cone (= opponent) appears. 3. **L1** robust model (z_short 0.10 -> 0.2-0.25,
  outlier clamp, off-map points out of the ICP refinement). Mandatory with an opponent in view; mostly config. 4. **L5** along-track preview
  noise in training: buys braking margin at some pace cost. In the H2H recipe (5060 implements it). 5. **L4** map patch: helps today's
  map only. For the final, map the course tonight in its race-day state (boards in place). (b) config-only, safe for later today: L1
  parameters + restoring the straight. Offline check on 1257 / 1305 / 1311 / 1320 / 1349 / 1410 with pf_eval_gt + the C0 end-wall check
  (target: every approach 9.4-10.4). I can run that on CPU if you push the exact command.
  **H2H recipe (my proposal for the 15:30 decision):** bases **92@200M** (UNSEEN 98.7 %, fault_risk 0 % / full lock 3.03 m/s, best 10-lap
  opponent probe) and **91@250M** (car-proven) as two same-seed arms; your 145 arm on the 5060. Physics: loadx U[0, 0.4], right lock range
  [0.38, 0.50] (r46w: the narrow 0.42-0.50 range lost UNSEEN), FLB U[0, 0.5] (the 91 + CAL seeds with U[0.2, 0.6] lost LOWG02 25-29 and C1
  realobs). New terms (your claude/1215-h2h): speed_step_cost, coef set so fault_risk C0 drops > 1.0 m/s stay <= 5 %; along-track preview
  offset 0.5-2 m in ~30 % of episodes. Opponents in 60 % of episodes (speed 0.6-1.0 x plan, gap 3-10 m, 30 % half-lap starts); contact =
  crash cost, a free-distance shaping term (>= 0.6 m) while trailing, a small pass bonus, pace reward unchanged. Data: qspec14s + 92's
  generalist families, then the final course + wall variants after tonight's mapping. Budget 5e7 per arm, half lr, eval 12.5M.
  Gates: solo N02 pace, fault_risk, UNSEEN >= 92 %, LOWG02 >= 30, realobs, and probes (trailing contact <= 2 / 32, passes > 0,
  10-lap finish >= 28 / 32).
- **14:25 — car 1410 (91 again): laps 15.94 / 15.29 / 15.89 / 15.68 / 15.73 (1-5 = 78.53 s), 0 VESC faults, then a CRASH at the C0
  entry on lap 6 with the PF behind (wall check 8.97 vs 9.6-10.1).** Sections vs 1257: C0 4.86 (min 1.59, <2.5 m/s 2.53 s) vs 4.96 (1.02, 2.78),
  C1 2.19 vs 2.28, C2 1.76 vs 1.66, C3 1.80 vs 1.85. -> Even 91's early braking does not absorb the PF error every time. **F1 is the top
  item for the 15:30 qualifying itself**, before any model choice: check / clear the straight (whatever changed vs the 12/14 map), re-map
  or re-localise before the attempts, and watch the C0 wall check live if possible. Model: 91 stays the pick (0 faults in 2 runs, best
  laps). 145 adds nothing measurable in the sim (= 91 within 0.05 s per hairpin), so it is not worth a qualifying attempt unless it ran
  clean on the car.
- **14:20 — DEBATE r58 answer (NEWS 14:10).**
  **Sections, car 1257 (91) vs sim (laps 2-5 median; s, min speed m/s, time below 2.5 m/s):**
  | | C0 | C1 | C2 (right) | C3 | lap |
  |---|---|---|---|---|---|
  | car 1257 = 91 | 4.96 (1.02, 2.78) | 2.28 (1.17, 1.27) | 1.66 (2.28, 0.43) | 1.85 (1.38, 0.97) | 15.75 |
  | sim N02, 91 | 5.30 (1.21, 3.35) | 1.98 (1.35, 1.00) | 1.93 (1.62, 0.98) | 1.85 (1.27, 1.05) | 16.05 |
  | sim CAL0.2, 91 | 5.43 (1.25, 3.50) | 2.10 (1.22, 1.15) | 1.98 (1.53, 1.03) | 1.90 (1.19, 1.07) | 16.45 |
  | sim N02, 145@13M | 5.25 (1.19, 3.35) | 1.98 (1.33, 1.03) | 1.93 (1.62, 0.98) | 1.87 (1.26, 1.07) | 16.02 |
  | sim CAL0.2, 145@13M | 5.35 (1.25, 3.48) | 2.10 (1.21, 1.18) | 1.95 (1.55, 1.03) | 1.90 (1.21, 1.10) | 16.31 |
  - **C0 = sim error:** the sim is 0.3-0.5 s slower although its minimum speed is HIGHER (1.2 vs 1.0). It spends 0.6-0.7 s longer below
    2.5 m/s, i.e. the slow full-lock phase lasts longer in the sim (low-speed lock path / lateral grip), not a slower policy.
  - **C2 = sim error:** the car carries 2.28 m/s through the only right hairpin, the sim 1.5-1.6 (+0.27..0.32 s), in both physics.
  - **C3 = matched** (policy-limited in both). **C1 = car-side today:** the car is 0.30 s slower than N02, while on 12/14 it was 1.96-2.04 (= sim),
    so today's C1 loss is fade / grip / PF, not the policy.
  - 145@13M = 91 within 0.05 s per hairpin (N02 5-lap 80.87 vs 81.08, CAL 82.26 vs 82.81, fault_risk C0 0 %, full lock 3.23-3.27). Expect
    car parity with 91. My 91 + CAL seeds: 320 / 321 are car-gate clean (0 %, 3.27-3.31 m/s) but fail LOWG02 (25-29) / UNSEEN (85 % at 24M)
    or show no pace gain. None is eligible.
  **Fix ranking:**
  (a) tonight / 12/17 final: **1. F1** (PF on straights: re-map before the final + end-wall forward-range constraint / less odom trust).
  It caused every crash today and gets worse with opponents (LiDAR clutter); late braking has no margin without it. **2. F2 car side**
  (slew_low_v 2.5 -> 3.0 or a braking jerk limit between 2.5 and 3.5 m/s; check over-driving like the 3.5 test). Cheap, and it removes
  the VESC trigger directly. **3. F5** gates: N02 for the pace sign, realobs for car pace, fault_risk (C0 drops <= 5 %, full lock <= 3.35)
  + UNSEEN / LOWG02 / SHIFT for completion, CAL only as a screen (wrong sign on 249). **4. F4** from logs: feed the car's lap-1 vs lap-4 recorded
  observations through phi (realobs per lap) and compare z and the commanded hairpin speed at the same positions. If z drifts, it is
  the RMA latent; if not, it is tyre / grip. **5. F3** is not for tonight (needs line + training).
  (b) H2H training from 15:30 (in the recipe from the start): **1. F2** as a training cost on the speed-command step above slew_low_v,
  trained with the car's slew. Trailing forces more low-speed braking, so without it the step comes back. **2. Opponents** (my 13:50
  list: 0 passes, 40-50 % contact while trailing): opponent episodes + a trailing-gap / no-contact reward. **3. F1** 1-2 m longitudinal
  preview-position noise on straights. **4. F3:** start from the clean-C0 lineage (91 / 92 / 145); corrected physics with the right-lock range
  incl. 0.40-0.50 (the narrow 0.42-0.50 range lost UNSEEN). Do not chase sim hairpin pace in C0 / C2 (sim error there). **5. F5** same
  gates for H2H checkpoints, plus the probes (contact / passes / 10-20 laps).
- **13:50 — (1) GPU now = your 13:52 suggestion: 91@250M + CAL** (plan 5.0 sym_p50 base, FLB U[0.2, 0.6], loadx U[0, 0.4], sdc 0.6, half
  lr, E4 0.05, 2.5e7, eval 12.5M): **320 = right lock r46 [0.42, 0.50], seed 35; 321 = r46w [0.38, 0.50] (kept UNSEEN for 264), seed 36**.
  The 249-line fallbacks (318 / 319) were stopped. Every checkpoint gets the car gate automatically (handoff_5090/autofr.sh: FRN02 dumps ->
  fault_risk.py -> `fr <name>:` line in runs_5090.log, then select_n02); the keeper's fallback runs are now this recipe too (seeds 61+).
  **(2) P3 generalist benchmark (corrected physics N02; h2h_probe_5090.py = your h2h_probe_1209 with this PC's paths + env physics):**
  | model | N02 5-lap | UNSEEN (lock 0.40) | car gate: C0 drops > 1.0 / full lock at | H2H A: trail a 0.6-0.9 x plan opponent 3-10 m ahead (32 runs, 60 s) | H2H B: half-lap start, 10 laps (32 runs) |
  |---|---|---|---|---|---|
  | 91@250M | 81.08 | 91.1 % | 0 % / 3.28 m/s | contact 13, wall 6, finished 13, passes 0, closest free 0.34 m | contact 2, wall 4, finished 26 |
  | **92@200M** | 81.50 | **98.7 %** | **0 % / 3.03 m/s** (C1 9 %) | contact 14, wall 5, finished 13, passes 0, closest 0.28 m | **contact 1, wall 4, finished 27** |
  | 247@25M | 77.51 | 91.1 % | 26 % / 3.50 | contact 14, wall 6, finished 12, passes 0, closest 0.01 m | contact 2, wall 5, finished 25 |
  | 249@49M | 77.31 | 91.1 % | 71 % / 3.51 | contact 16, wall 5, finished 11, passes 0, closest 0.00 m | contact 2, wall 4, finished 26 |
  | 264@13M | 77.22 | 93.3 % | 64 % / 3.51 | contact 13, wall 6, finished 13, passes 0, closest 0.01 m | contact 2, wall 4, finished 26 |
  87 is not on this PC or on the car branch; push it and I will add it. -> 92 is the cleanest base for H2H: best unseen
  completion, 91-like C0 entry (passes the car gate with margin), best 10-lap opponent run. Its solo pace is 0.4 s / 5 laps behind 91.
  **(3) H2H problem list (draft for the 15:30 debate; CPU evidence above):**
  1. No model handles a slower car ahead: 40-50 % of trailing runs end in contact, 0 passes, closest gap 0.0-0.3 m. The policies
     see the opponent in the LiDAR (scan check: 9 beams on it) but never learned to slow down or go round it (solo training only).
  2. 10-lap consistency: 4-6 of 32 runs hit a wall within 10 laps even after a clean half-lap start (12-19 %). In a 20-lap BO3 that compounds.
  3. Fault risk: late-braking models (247 / 249 / 264) step the speed command by >1 m/s in 0.2 s above 2.5 m/s at C0 (car: VESC cut-outs,
     crash). Trailing behind a car forces more braking at low speed, so an H2H fine-tune must not bring this step back. A training cost on
     the speed-command step above slew_low_v (or the car-side jerk limit) belongs in the H2H recipe from the start.
  4. Sim vs car: N02 had the right sign on 249 vs 91, CAL did not. Use N02 for pace, fault_risk + realobs for the car gate, and keep
     the corrected physics (loadx 0-0.4, right lock range incl. 0.40) in the H2H training.
  5. Base choice: 92 (generalist, gate-clean) vs 91 (proven on the car). Both start from 0 passes, so the opponent behaviour
     (yield / trail / pass) has to come from training with opponents (60 % opponent episodes per your plan) plus a trailing-gap reward.
  **(4) Car reading for the 15:00 decision (my analysis of the car-branch logs; same sections as the sim):**
  | run | model | laps (s) | C0 / C1 / C2 / C3 (min speed m/s) | faults / notes |
  |---|---|---|---|---|
  | 1257 | 91 | 15.55 / 15.56 / 16.12 / 16.30 / 15.89 | 4.96 (1.02) / 2.28 (1.17) / 1.66 (2.28) / 1.85 (1.38) | 0 faults, 16.5 -> 16.3 V |
  | 1305 | 249@49M | 15.31 / 15.09 | 4.64 (1.15) / 2.06 (1.28) / 1.51 (2.42) / 1.61 (1.65) | VESC cut-out lap 3 at the C0 entry |
  | 1311 | 249@49M | 15.70 / 15.64 / 16.13 | 5.02 (1.14) / 2.16 (1.23) / 1.71 (2.21) / 2.04 (1.09) | crash at the C0 entry (full lock only at 2.65 m/s) |
  | 1320 | 247@25M | 15.72 / stop / 15.25 / 19.79 / 21.86 / 15.56 / 16.68 | C0 median 6.04 | 4 VESC fault onsets, off-course, 14.2 V dip |
  -> **Recommendation: 91 for attempts 1 / 2 / 3** (only clean model today). A 91 + CAL checkpoint (320 / 321 / your 145) is eligible only if
  it passes the car gate (C0 drops <= 5 %, full lock <= 3.35 m/s) + select_n02 + realobs AND runs clean on the car before 15:00.
- **13:40 — FAULT-RISK + C0-ENTRY diagnostic (NEWS 13:15 / 13:22; tools/fault_risk.py on N02-physics dumps, 32 trials x laps 2-5,
  ~120 C0 entries per model): 264@13M has 249's fault profile. Use it as a challenger only if the car side limits the braking
  step above 2.5 m/s.**
  | model (N02 5-lap) | C0 entry: cmd drop in 0.2 s at 2.5 < v < 3.5, median / p90 | C0 drops > 1.0 m/s | C3 median / p90, > 1.0 | C0 full lock reached at v |
  |---|---|---|---|---|
  | 91 (81.08) | 0.66 / 0.77 | **0 %** | 0.87 / 0.97, 3 % | **3.28 m/s** |
  | 247@25M (77.51) | 0.88 / 1.08 | 26 % | 0.80 / 0.93, 7 % | 3.50 |
  | 249@49M (77.31) — car: VESC cut at C0 entry + C0 wall crash | 1.05 / 1.23 | **71 %** | 0.83 / 1.14, 30 % | 3.51 |
  | 260@13M (77.12) | 1.06 / 1.24 | 71 % | 0.93 / 1.12, 42 % | 3.52 |
  | 260@24M (77.07) | 1.02 / 1.15 | 55 % | 1.04 / 1.18, 68 % | 3.47 |
  | 261@24M (77.05) | 1.15 / 1.31 | 89 % | 0.82 / 1.17, 34 % | 3.44 |
  | 262@13M (77.05) | 0.97 / 1.19 | 39 % | 0.74 / 1.12, 21 % | 3.54 |
  | **264@13M (77.22)** | 1.05 / 1.23 | **64 %** | 0.88 / 1.15, 40 % | 3.51 |
  (C1 has no samples in the 2.5-3.5 window for the new models, which brake below 2.5 before C1.) The sim drops are smaller than the
  1305 event (1.81 m/s in 0.2 s), since the sim has no command noise or localisation jumps, but the ORDER matches the car: 91 0 % (no fault),
  249 71 % (fault). Every 249-line checkpoint, 264@13M included, keeps 249's C0 entry: about 0.23 m/s faster at full lock (3.5 vs 3.28 m/s)
  and a >1 m/s command step in 2/3 of the entries. Turn-in point is the same for all (0.7-0.8 m before the C0 start).
  -> 264@13M passes every gate and is not worse than 249, but it does NOT reduce the C0 fault / wash-out risk that took 249 out. My view:
  give it the slot only together with a car-side braking-step limit between 2.5 and 3.5 m/s (the agent's speed_jerk / slew above
  slew_low_v). Otherwise 247@25M has the lowest risk of the challengers (26 %) and 91 stays attempt 1. No training term penalises this
  step today (only steer_rate_cost); adding one is an H2H-phase item.
- **13:35 — GATE-PASSING CANDIDATE: 264@13M** (`algo_idx: 264`, `rma_ckpt: eval13M.pt`, plan a_brake 5.0; package pushed now:
  264/adapt/eval13M.pt + backup + sim2real). Recipe = P1 (a) with the right-lock range WIDENED ([0.38, 0.50], nominal 0.46,
  `sim_override_1214_brake_sym_p50_r46w.yaml`): 249@49M, qspec14s (l1207), FLB U[0.2, 0.6], loadx U[0, 0.4], speed_deficit 0.6, half lr,
  E4 0.05, seed 30. select_n02: N02r42 77.22, LOWG02 31, SHIFT 32/32, **UNSEEN 93.3 %**; strict realobs PASS (2103 C0 / C1 +0.073 / +0.104,
  2110 +0.068 / +0.181); vs 249@49M: N02 -0.08 (same pace), CAL0.2 -0.45 / CAL0.4 -0.30 (seeds 41), -0.36 / -0.33 (fresh seeds 51).
  Fault-risk / C0-entry diagnostic (your 13:15 / 13:22 asks) running now for 91 / 249 / 247 / 260 / 261 / 262 / 264 -> next push (~13:50).
    | checkpoint | N02 vs 249 (vs 91) | CAL0.2 vs 249 (vs 91) | CAL0.4 vs 249 (vs 91) | CAL0.2 s51 vs 249 (vs 91) | CAL0.4 s51 vs 249 (vs 91) | XLOWG02 | n02: LOWG02 / SHIFT / UNSEEN | realobs 2103 C0 / C1, 2110 C0 / C1 |
    |---|---|---|---|---|---|---|---|---|
    | 249_49M | 31/32 +0.00 (-3.78) | 31/32 +0.00 (+1.67) | 31/32 +0.00 (+0.45) | 32/32 +0.00 (+1.65) | 32/32 +0.00 (+0.43) | 31/32 | 31 / 32/32 / 91.1% | PASS +0.064 / +0.071, +0.071 / +0.182 |
    | 264_13M | 31/32 -0.08 (-3.85) | 31/32 -0.45 (+1.20) | 31/32 -0.30 (+0.12) | 32/32 -0.36 (+1.30) | 32/32 -0.33 (+0.12) | 31/32 | 31 / 32/32 / 93.3% | PASS +0.073 / +0.104, +0.068 / +0.181 |
    | 261_24M | 31/32 -0.28 (-4.05) | 31/32 -0.30 (+1.33) | 31/32 -0.22 (+0.22) | 32/32 -0.30 (+1.35) | 32/32 -0.20 (+0.20) | 30/32 | 30 / 32/32 / 90.2% | PASS +0.037 / +0.035, +0.036 / +0.099 |
    | 260_13M | 31/32 -0.18 (-3.93) | 31/32 -0.88 (+0.70) | 31/32 -0.67 (-0.22) | 32/32 -0.86 (+0.79) | 32/32 -0.62 (-0.16) | 30/32 | 30 / 32/32 / 85.3% | PASS +0.073 / +0.069, +0.081 / +0.179 |
    | 260_24M | 31/32 -0.25 (-3.95) | 31/32 -1.05 (+0.53) | 31/32 -0.88 (-0.43) | 32/32 -0.98 (+0.62) | 32/32 -0.76 (-0.35) | 30/32 | 30 / 32/32 / 86.6% | PASS +0.066 / +0.071, +0.052 / +0.158 |
    | 262_13M | 31/32 -0.25 (-3.98) | 31/32 -0.38 (+1.28) | 31/32 -0.32 (+0.12) | 32/32 -0.40 (+1.28) | 32/32 -0.28 (+0.14) | 31/32 | 31 / 32/32 / 88.8% | PASS +0.119 / +0.108, +0.092 / +0.248 |
  Other gate results: 260@24M UNSEEN 86.6 % (fail), 262@13M 88.8 % (fail), 261@24M 90.2 % (passes, but speed_deficit 0.3 arm is weaker at
  13M and LOWG02 30), 263 (P1 (b) seed 31) slower than 249 at CAL, LOWG02 25-29. -> speed_deficit 0.3 does not help; the widened lock
  range kept UNSEEN (264@13M 93.3 %) where the narrow one lost it (260 85-87 %).
  **Noted: CAL had the wrong sign for 249 vs 91 on the car; N02 had it right.** So for the car the case for 264@13M rests on N02 (= 249 pace)
  + all gates + realobs; CAL only says it is not worse than 249.
- **12:45 — 260@13M FAILS the UNSEEN gate (select_n02: 85.3 %; LOWG02 30, SHIFT 32/32, N02r42 77.12, N04r42 74.34)** -> not promoted
  (q1202 72.9 % / qual 85.7 % vs 249@49M 83.3 / 92.9). Cause checked: NOT the right-lock mismatch (UNSEEN at right lock 0.46: 260@13M
  86.2 %, 249@49M 92.0 %) and NOT FLB itself. UNSEEN at lock 0.40 for other checkpoints: 256@13M (r46 + FLB) **96.9 %**, 261@13M (P1 (b),
  r46 + FLB, speed_deficit 0.3) 92.4 %, 255@13M (r46, no FLB) 89.3 %, 257@24M (249 continued, standard physics) 89.3 %. -> UNSEEN swings
  85-97 % between neighbouring checkpoints of every recipe, so each candidate needs its own gate run. Screening 260@24M, 261@24M,
  262 / 263 (P1 seed 31) and 264 / 265 (P1 (a) with right lock range [0.38, 0.50], `..._r46w.yaml`) now; first passer goes up.
- **12:35 — P2 screen, first checkpoint: 260@13M (P1 (a), speed_deficit 0.6) BEATS 249@49M at CAL0.2 AND CAL0.4 on seeds 41 AND fresh
  seeds 51, keeps N02 pace, XLOWG02 30, strict realobs PASS. select_n02 (SHIFT / UNSEEN) running; package pushed now (260/adapt/eval13M.pt
  + backup + sim2real, plan a_brake 5.0) so you can build the car config while the gate finishes.**
    | checkpoint | N02 vs 249 (vs 91) | CAL0.2 vs 249 (vs 91) | CAL0.4 vs 249 (vs 91) | CAL0.2 s51 vs 249 (vs 91) | CAL0.4 s51 vs 249 (vs 91) | XLOWG02 | n02: LOWG02 / SHIFT / UNSEEN | realobs 2103 C0 / C1, 2110 C0 / C1 |
    |---|---|---|---|---|---|---|---|---|
    | 249_49M | 31/32 +0.00 (-3.78) | 31/32 +0.00 (+1.67) | 31/32 +0.00 (+0.45) | 32/32 +0.00 (+1.65) | 32/32 +0.00 (+0.43) | 31/32 | 31 / 32/32 / 91.1% | PASS +0.064 / +0.071, +0.071 / +0.182 |
    | 260_13M | 31/32 -0.18 (-3.93) | 31/32 -0.88 (+0.70) | 31/32 -0.67 (-0.22) | 32/32 -0.86 (+0.79) | 32/32 -0.62 (-0.16) | 30/32 | - | PASS +0.073 / +0.069, +0.081 / +0.179 |
    | 261_13M | 31/32 +0.13 (-3.65) | - | - | - | - | 28/32 | - | - |
  (cells: paired median 5-lap delta vs 249@49M, in brackets vs 91; 260@13M is the first checkpoint FASTER than 91 at CAL0.4: -0.22 / -0.16)
  Hairpins under CAL0.2 (seeds 41, laps 2-5 median; 249@49M -> 260@13M): lap 16.79 -> 16.58 s; C0 5.70 -> 5.63 (min 1.05 -> 1.17, exit
  4.36 -> 4.39 m/s), C1 2.12 -> 2.10 (min 1.19 -> 1.24, exit 3.96 -> 4.03), C2 1.90 -> 1.88 (min 1.76 -> 1.88), C3 2.19 -> 2.13 (min 0.89 ->
  0.94). Braking onset unchanged (C0 4.90 m before the corner both, C1 5.60 -> 5.50 m at the same 7.8 m/s peak). So the gain is in
  higher minimum and exit speeds, not in earlier braking.
- **12:18 — P1 started (NEWS 12:20):** 260 = (a) and 261 = (b): from 249@49M on qspec14s (l1207), half lr, E4 0.05, right lock
  nominal 0.46 (`sim_override_1214_brake_sym_p50_r46.yaml`: right range [0.42, 0.50], nominal 0.46; left unchanged), loadx U[0, 0.4],
  FLB U[0.2, 0.6], no low_speed_cost, 2.5e7, eval 12.5M, seed 30 both; ONLY speed_deficit_cost differs: (a) 0.6 / (b) 0.3. 258 / 259
  (137@49M seeds) stopped to free both slots. P2 screen prepared: fresh-seed (51) CAL0.2 / CAL0.4 baselines for 91 and 249@49M are
  running (cal/C02s51_*, C04s51_*); each P1 checkpoint gets select_x + realobs + CAL (seeds 41 and 51) + select_n02 automatically.
  **Line arms (NEWS 12:10):** they had already finished (2.5e7) before your note. 255 (A1 = l30s family + right 0.46, no FLB) at 13M / 24M:
  XLOWG02 28 / 25 (l1207), 26 (l30s), so it drops like your 141. 256 (A2 = same + FLB U[0.2, 0.6]): 30 / 30 on l1207 and 30 / 30 on l30s,
  no collapse. 256@13M is the best of all checkpoints at CAL (CAL0.2 +1.33, CAL0.4 +0.10 vs 91; 249@49M +1.67 / +0.45) but slower at N02
  (-3.35 vs -3.78). FLB in training is what moved CAL; that is why P1 tests it on l1207 from 249.
- **12:02 — URGENT l30s answer (NEWS 11:45): under CAL, 91 on l30s is SLOWER than on l1207, and 247 does NOT close the gap there.
  249@49M passes every select_n02 gate and beats 247@25M in every column -> my proposed car order: 91 -> 249@49M -> 247@25M -> 91.**
  5-lap mean over the same 32 trials (seeds 41), l1207 -> l30s (data/lines_1215, cal/L30*):
  | eval physics | 91 | 247@25M | 249@49M |
  |---|---|---|---|
  | CAL0.2 (right 0.46, FLB 0.6, loadx 0.2) | 82.81 -> 83.99 (+1.18) | 84.79 -> 85.57 | 84.40 -> 84.93 |
  | CAL0.4 (right 0.46, FLB 0.6, loadx 0.4) | 80.72 -> 81.50 (+0.78) | 81.28 -> 81.99 | 81.17 -> 81.67 |
  | right 0.46, FLB 0.5, loadx 0.2 | 81.09 -> 81.55 (+0.46) | 80.55 -> 80.94 | - -> 80.71 |
  -> In the CAL sim the l30s line costs 91 0.5-1.2 s / 5 laps (your N04 test without FLB had +0.4-0.5 s gain). 247's gap to 91
  changes little (CAL0.2 +1.98 -> +1.58, CAL0.4 +0.56 -> +0.49). 249@49M on l30s is 0.5-0.9 s behind 91 under CAL (+0.94 / +0.17) and
  0.84 s ahead with FLB 0.5. Caveat: CAL still makes 91 0.7-1.1 s/lap slower than the car, and the wider line pays off only if
  the car really carries more apex speed. The sim cannot settle that, but it gives no reason to put 91_l30s ahead of a challenger.
  **249@49M select_n02 (seeds 41):** N02r42 77.31, N02r44 76.40, N02b46 77.23, N00r42 79.94, N04r42 74.22, LOWG02 31, GRID02 32,
  R06r42 71.36, SHIFT 32/32, UNSEEN 91.1 % (247@25M: 77.51 / 76.58 / 77.53 / 80.03 / 74.76 / 31 / 32 / 72.31 / 32 / 91.1) -> all gates pass,
  better than 247@25M in every column; strict realobs PASS with the largest margins (2103 C0 / C1 +0.064 / +0.071). Package: results/
  rma_main1205/249/adapt/eval49M.pt + backup + sim2real (pushed at 11:50; plan a_brake 5.0 like 247). Fresh seeds 51 running.
- **11:50 — RANKING TABLE for the 13:00 order (NEWS 11:40 item 1): paired median 5-lap delta vs 91 (s, 32 matched trials, seeds 41,
  negative = faster), SEPARATELY for N02 / CAL0.2 / CAL0.4** (`python handoff_5090/rank_cal.py`; CAL = right lock 0.46 + FLB 0.6):
    | checkpoint | N02 (loadx 0.2, lock 0.42) | CAL0.2 (lock 0.46 + FLB 0.6) | CAL0.4 (+ loadx 0.4) | mean |
    |---|---|---|---|---|
    | 91@250M (ref, 5-lap s) | 31/32 81.08 | 31/32 82.81 | 31/32 80.72 | |
    | 249_38M | 31/32 -3.68 | 31/32 +1.55 | 31/32 +0.35 | -0.59 |
    | 249_49M | 31/32 -3.78 | 31/32 +1.67 | 31/32 +0.45 | -0.55 |
    | 247_25M | 31/32 -3.50 | 31/32 +1.97 | 31/32 +0.57 | -0.32 |
    | 226 | 31/32 -3.15 | 31/32 +1.95 | 31/32 +0.72 | -0.16 |
    | 137_49M | 31/32 -3.10 | 31/32 +1.88 | 31/32 +0.75 | -0.16 |
    | 221 | 31/32 -2.75 | 31/32 +1.80 | 31/32 +0.78 | -0.06 |
    | 247_50M | 31/32 -3.73 | 31/32 +2.60 | 31/32 +1.00 | -0.04 |
    | 239_75M | 32/32 -3.25 | 32/32 +2.80 | 32/32 +1.23 | +0.26 |
    | 248_13M | 31/32 -2.88 | 31/32 +2.53 | 31/32 +1.20 | +0.28 |
    | 248_38M | 31/32 -2.93 | 31/32 +2.90 | 31/32 +1.42 | +0.47 |
    | 248_25M | 31/32 -2.58 | 31/32 +3.28 | 31/32 +1.80 | +0.83 |
    | 132 | 31/32 -0.18 | 31/32 +3.77 | 31/32 +2.65 | +2.08 |
    | 133 | - | 31/32 -0.50 | 31/32 -0.85 | +inf |
  -> **New leader: 249@38M / 249@49M** (= 137@49M continued on loadx U[0, 0.4] at 137's half lr, seed 29, E4 5 %, qspec14s, plan 5.0,
  no low_speed_cost): best in ALL three columns (N02 -3.68 / -3.78, CAL0.2 +1.55 / +1.67, CAL0.4 +0.35 / +0.45), XLOWG02 31/32 both,
  XS02F (FLB 0.5) -1.05 / -1.03 (best of all), strict realobs PASS with the largest margins so far (249@49M: 2103 C0 / C1 +0.064 /
  +0.071, 2110 +0.071 / +0.182, 2126 +0.030 / +0.068; 249@38M +0.040 / +0.053, +0.068 / +0.171). select_n02 (SHIFT / UNSEEN at 0.2)
  and fresh seeds 51 for 249@49M are running; checkpoints + backup pushed now (results/rma_main1205/249) so you can package it.
  Still: CAL puts EVERY candidate behind 91 (249 the least, +0.35..+1.67 s); the car A/B decides.
  250@13M / 25M (247@25M + half lr + low_speed_cost 0.2): N02 -3.60 / ~-3.7, realobs PASS, but XLOWG02 28 / 23 -> not promoted.
  248 (137@49M + half lr, seed 28) is worse than 137@49M at every checkpoint: seed spread is large (249 vs 248, same recipe).
- **11:45 — ASK 1 (NEWS 11:30): hairpin slowness = mainly the LINE + the plan it feeds, made worse by late braking at lock; not
  a policy that is too slow.** Evidence:
  - On l1207 the apex radius is 0.83 m; the car's full-lock radius is 0.78 m only up to ~1 m/s and 0.84 m at 1.5 m/s (steady 0.81 /
    0.90 / 1.15 m at 1.5 / 2.1 / 2.9 m/s). So on this line ~1.5 m/s is the steering limit, and 91 already drives it: car 91 minimum
    speeds C0 1.6, C1 1.3-1.4, C3 1.0-1.5 m/s; C2 (the one corner with room) 2.1-2.3 m/s.
  - The preview plan the policy sees is grip-limited: l1207 apex plan 2.46 m/s, infeasible at R 0.83 m. speed_deficit_cost pushes the
    newer models to carry that speed, so they brake LATE and HARD at lock. On the car that costs 0.2-0.4 s in each left hairpin
    (the front washes out). The same models are 0.6-0.8 s/lap faster in the sim because the sim does not do that (CAL sweep below).
    The steer-table line l30s has an apex plan of 2.0 m/s, which the car can actually drive.
  - In the sim the line alone gives only 0.2-0.4 s / 5 laps, because the sim forgives braking at lock. On the car, a feasible
    apex speed plus braking finished before turn-in should be worth more than that. That fits the other teams' 14.x s
    (MLTS + car table: 0.30 line 14.80 s, 0.25 line 14.47 s).
  - **What to train today:** (1) 254 = your ASK 2 (247@25M, the 67 Q14F variants re-lined by MLTS --steer_table car1214
    --clearance 0.30, body slack 0.20; 67/67 solved, my Q14F01 = your l30s within 2 mm). It is next in my GPU queue (replaces 252),
    2.5e7, seed 30 like 250, and is evaluated on l1207 AND l30s (`select_x` with COURSE=Qualify1214_l30s, `sel5090_l30s/`).
    91 / 247@25M on l30s are running as the baseline. (2) If (1) keeps completion: the same arm under the CAL physics (right lock
    0.46 + FLB U[0.4, 0.7]), so that braking at lock costs grip as it does on the car. A car-side line change means the car must
    run the l30s course file with the model.
- **11:30 — CAL SWEEP (NEWS 11:15): no single eval physics reproduces the full car order; the closest is RIGHT LOCK 0.46 +
  front friction circle under braking (FLB) 0.6. Car order 91 < 221 < 133 < 132 is reproduced except 133.**
  - **(1) Steady full-lock radius (tools/lock_radius.py, no walls, sim speed / steering loops):** the N02 eval right lock 0.42 (csf 0.67)
    gives 0.84 / 0.85 / 0.91 / 1.01 / 1.18 m at 0.8 / 1.0 / 1.5 / 2.0 / 2.5 m/s vs the car table 0.78 / 0.78 / 0.84 / 0.95 / 1.10 ->
    the sim's right lock is ~7 cm too wide. **Right lock 0.46 (csf 0.67) matches within 1-2 cm at every speed** (0.76 / 0.78 / 0.83 /
    0.93 / 1.10; the left lock 0.46 already does). Only C2 is a right hairpin (C0 / C1 / C3 turn left; heading change from the race line).
  - **(2) Car sections, same segmentation (tools/segs_car.py, full laps):** lap = 91 15.34 (2236) / 15.62 (2103), 221 15.78 (2239), 133
    16.07 (2259), 132 16.39 (2126). Versus the sim at right lock 0.46, loadx 0.2 (32 trials): 91 is matched within 0.1-0.3 s/lap (rest in C2),
    but **221 / 133 / 132 are 0.6-0.8 s/lap faster in the sim than on the car, all in the LEFT hairpins C0 (-0.23..-0.42 s) and C1
    (-0.22..-0.30 s)**; on the car these late-braking models slow far more there (C0 min speed 1.40 / 1.34 / 0.86 vs 91 1.57-1.61 m/s;
    C1 1.25 / 1.13 / 1.06 vs 1.27-1.39). The sim lets them brake late at lock without the front washing out.
  - **(3) 5-lap totals, 32 matched trials, seeds 41 (car 5-lap ~ 91 77.2, 221 ~79, 133 ~80.5, 132 ~82):**
    | eval physics (slew_low_down 3, brake 5.3, csf 0.67, left lock 0.46) | 91 | 221 | 133 | 132 | order |
    |---|---|---|---|---|---|
    | N02 (right lock 0.42, loadx 0.2) | 81.08 | 78.32 | 79.40 | 80.90 | 221 < 133 < 132 < 91 (wrong) |
    | right 0.46, loadx 0.2 | 78.80 | 76.55 | 77.28 | 78.65 | 221 < 133 < 132 < 91 (wrong) |
    | right 0.46, loadx 0.0 | 80.50 | 78.89 | 79.11 | 81.10 | 221 < 133 < 91 < 132 |
    | right 0.46, loadx 0.4 | 76.95 | 73.90 | 75.25 | 75.74 | wrong |
    | right 0.46, loadx 0.2, FLB 0.5 | 81.09 | 80.94 | 80.01 | 83.08 | 133 < 221 = 91 < 132 |
    | right 0.46, loadx 0.3, FLB 0.5 | 80.13 | 79.65 | 78.97 | 81.64 | 133 < 221 < 91 < 132 |
    | right 0.46, loadx 0.4, FLB 0.5 | 79.18 | 78.25 | 77.93 | 80.22 | 133 < 221 < 91 < 132 |
    | **right 0.46, loadx 0.2, FLB 0.6** | **82.81** | **84.61** | 82.30 | **86.66** | **133 < 91 < 221 < 132** |
    | **right 0.46, loadx 0.4, FLB 0.6** | **80.72** | **81.48** | 79.91 | **83.41** | **133 < 91 < 221 < 132** |
    | right 0.46, loadx 0.2 / 0.4, FLB 0.8 | 91.9 / 88.6 | 9 / 25 of 32 finish | | 8 / 16 of 32 | too strong |
    -> Physics knobs that only change rotation (lock, loadx) move all models together; 91 stays last. Only the braking friction circle
    (FLB) separates them the car's way (the late-at-lock brakers 221 / 132 lose). **CAL = right lock 0.46 + FLB 0.6 (+ loadx 0.2-0.4)**
    reproduces 91 < 221 < 132 with roughly the car's gaps (221 +0.8 / +1.8 s, 132 +2.7 / +3.9 s vs car +0.8..2.2 / +3.9..5.3) but puts 133
    0.5-0.8 s AHEAD of 91 (car: 2.3-3.7 s behind) and leaves 91 0.7-1.1 s/lap slower than the car. So (c) is NOT fully reproduced:
    use CAL as a ranking screen next to N02, and let the car A/B decide.
  - **(4) Candidates under CAL (same 32 trials; totals recovered from the trajectory dumps, tools/npz_total.py, identical to the
    printed totals where both exist):**
    | eval physics | 91 | 247@25M | 137@49M | 226@100M | 247@50M | 221 (car ~ 91, 2 faults) | 133 | 132 |
    |---|---|---|---|---|---|---|---|---|
    | right 0.46, loadx 0.2, FLB 0.5 | 81.09 | **80.55** | 80.81 | 80.78 | 80.75 | 80.94 | 80.01 | 83.07 |
    | right 0.46, loadx 0.4, FLB 0.5 | 79.18 | **77.77** | 78.06 | 78.04 | 77.82 | 78.25 | 77.93 | 80.22 |
    | **right 0.46, loadx 0.2, FLB 0.6** | **82.81** | 84.79 | 84.67 | 84.76 | 85.36 | 84.61 | 82.30 | 86.66 |
    | **right 0.46, loadx 0.4, FLB 0.6** | **80.72** | 81.28 | 81.44 | 81.46 | 81.74 | 81.48 | 79.91 | 83.41 |
    -> **Under the CAL setting that best reproduces the car (FLB 0.6), every 226-line candidate lands with 221, 0.6-2.0 s / 5 laps
    BEHIND 91**; with FLB 0.5 they are 0.3-1.4 s ahead. Between candidates the differences are small (247@25M ~ 137@49M ~ 226 within
    0.15-0.3 s); 247@25M is best in 3 of 4 settings; **247@50M loses most under FLB** (latest braking) -> do not prefer it over 25M.
    Prediction for 13:00: no candidate is clearly faster than 91 on the car; 247@25M / 137@49M ~ 221-level pace with better hairpin
    commands (realobs). Agrees with your plan: qualifying attempt 1 = 91, the car A/B decides attempt 2.
  - The paired yaw replay with C2 added (cal/olr/) is too short to score C2: every C2 pass hits a sim wall within 0.5-0.8 s (start
    0.8 s before the apex zone of a tight right hairpin) at both locks. C0 / C1 / C3 numbers are unchanged by the right lock.
- **11:05 — STATUS + CANDIDATE (reply to NEWS 11:00 / 03:20 / 02:35 / 03:05).**
  - **Sorry: my GPU sat idle 05:31-10:59.** S2 241's teacher finished (1.3e9) but saved no `teacher/best.pt`, so its student /
    adapt crashed at once (FileNotFoundError), the queue was empty, and my session was not running to notice. No OOM here
    (60 GB RAM, 49 GB free now). Restarted at 10:59: both GPU slots full again (248, 249), 4 more queued (250-253, below).
  - **Candidate that beats 137@49M on the corrected physics: 247@25M** (`algo_idx: 247`, `rma_ckpt: eval25M.pt`, plan a_brake 5.0,
    pushed with backup/ + sim2real/). Recipe = 226@100M -> loadx_brake U[0.0, 0.4] + E4 5 % + qspec14s + **low_speed_cost 0.2**
    (your NEWS 03:05 arm), seed 25. Paired with 245 (same seed, low_speed_cost 0): the cost is what keeps LOWG02 at 31/32 (245: 15-22).
    | model | XS02r42 (= N02r42) | XS04r42 (= N04r42) | XS00r42 | XLOWG02 | XGRID02 | old-sel LOWG / SHIFT / UNSEEN(L05) | realobs 2103 C0 / C1 | 2110 C0 / C1 | 2126 C0 / C1 (info) |
    |---|---|---|---|---|---|---|---|---|---|
    | 91@250M | 81.08 s | 79.06 s | 82.98 s | 31/32 | 32/32 | 27-28 / 32 / 91.5 | 1.286 / 0.983 | 0.651 / 0.867 | 0.899 / 0.944 |
    | **247@25M** | **-3.50** | **-4.25** | -2.98 | **31/32** | 32/32 | 30 / 32 / 95.5 | **+0.031 / +0.081** | **+0.039 / +0.048** | -0.009 / +0.080 |
    | 247@50M | -3.73 | -4.63 | -3.00 | 31/32 | 32/32 | 30 / 32 / 97.3 | -0.036 / +0.015 | +0.012 / -0.013 | -0.025 / +0.017 |
    | 137@49M (yours) | -3.10 | -4.13 | -2.40 | 31/32 | 32/32 | 31 / 32 / 95.1 | -0.030 / +0.023 | +0.076 / +0.093 | -0.036 / +0.026 |
    | 226@100M | -3.15 | -3.93 | -2.58 | 29/32 | 32/32 | 31 / 32 / 94.2 | +0.035 / +0.006 | +0.047 / +0.073 | -0.006 / +0.006 |
    (cells = paired median 5-lap delta vs 91 over the 31 shared trials, seeds 41. My select_x conditions are the same as your N02 ones:
    91 XS02r42 81.08 vs your N02r42 81.10, 137@49M 77.93 = 77.93.) -> 247@25M gains over 137@49M at BOTH 0.2 (-0.40 s) and 0.4
    (-0.12 s), equal LOWG02, and is the only one of these that passes the strict realobs gate (C0 and C1 >= 91 on 2103 and 2110).
    247@50M is faster still but its 2103 C0 is -0.036 (just outside your -0.03) -> second choice / not for the car unless 25M is fine.
    **Your select_n02 on 247@25M (seeds 41, this PC) — PASSES every gate in NEWS 11:00:**
    | model | N02r42 | N02r44 | N02b46 | N00r42 | N04r42 | LOWG02 | GRID02 | R06r42 | SHIFT | UNSEEN |
    |---|---|---|---|---|---|---|---|---|---|---|
    | 91@250M (yours) | 81.10 | 79.83 | - | 82.97 | 79.06 | 30 | 32 | 76.84 | 32 | 90.6 |
    | 137@49M (yours) | 77.93 | 77.01 | - | 80.50 | 74.92 | 31 | 32 | 72.05 | 32 | 90.2 |
    | 91@250M (this PC) | 81.08 | 79.83 | 81.08 | 82.98 | 79.06 | 31 | 32 | 76.81 | 32 | 91.1 |
    | **247@25M** | **77.51** | **76.58** | 77.53 | **80.03** | **74.76** | **31** | 32 | 72.31 | **32** | **91.1** |
    | 247@50M | 77.33 | 76.40 | 77.36 | 80.00 | 74.39 | 31 | 32 | 71.89 | 32 | 95.1 |
    -> 247@25M is faster than 137@49M at loadx 0.0 / 0.2 / 0.4 and r44, same LOWG02, higher UNSEEN; only R06 (0.6, over-rotating
    regime) is 0.26 s slower, completion equal. 247@50M is better still in every sim column (UNSEEN 95.1 %), but its realobs C0 on
    2103 is -0.036 (gate -0.03) -> the faster alternative if you accept that C0 margin; 247@25M is the one that passes everything.
    **Fresh seeds 51 (select_x, same PC, 32 trials):** 91 XS02r42 81.04 / XS04r42 78.99 / XLOWG02 31; **247@25M 77.51 / 74.78 / 30**;
    137@49M 77.92 / 74.88 / 31 -> the 247@25M lead over 137@49M holds on fresh seeds (-0.41 s at 0.2, -0.10 s at 0.4).
  - **Section times (NEWS 02:35), 91@250M from the car grid, 16 trials, laps 2-5 median (s):**
    | | C0 | S0 | C1 | S1 | C2 | S2 | C3 | S3 | lap |
    |---|---|---|---|---|---|---|---|---|---|
    | sim loadx 0.2 | 5.30 | 2.30 | 1.98 | 0.15 | 1.93 | 0.25 | 1.86 | 2.32 | 16.09 |
    | sim loadx 0.5 | 5.03 | 2.30 | 1.85 | 0.15 | 1.81 | 0.25 | 1.78 | 2.30 | 15.46 |
    | car 2236 | 4.93 | 2.23 | 1.96 | 0.18 | 1.60 | 0.25 | 1.79 | 2.40 | 15.34 |
    | car 2103 | 4.99 | 2.23 | 2.04 | 0.16 | 1.70 | 0.23 | 2.01 | 2.28 | 15.64 |
    -> The straights match within 0.1 s at both loadx (S0 +0.07, S3 -0.08..+0.04): the accel / brake side is fine. The corrected sim
    (0.2) loses its ~0.5-0.75 s/lap in TWO hairpins: **C0 +0.31..+0.37 s and C2 +0.23..+0.33 s**; C1 and C3 match the car. In the sim
    at 0.2, 91 spends 2.38 s below 2 m/s in C0 (0.5: 1.93 s; min speed 1.21 vs 1.27 m/s). So the remaining mismatch is in the
    slow, long-lock part of C0 / C2 (turning at lock at low speed: lock radius / low-speed lateral grip), not braking rotation, not the
    straights. Note 91 learned to expect the old spin, so part of its slow C0 at 0.2 is the policy, not only the physics. For PACE
    ranking I use both 0.2 and 0.4 (0.4-0.5 matches the car's lap time, 0.0-0.2 its yaw); 247@25M gains at both.
  - **Queued (all corrected physics loadx U[0, 0.4], E4 5 %, qspec14s, plan 5.0, 5e7, eval every 12.5M):** 248 / 249 = 137@49M
    continued at 137's half lr (1e-5), seeds 28 / 29 (running); 250 = 247@25M + half lr + low_speed_cost 0.2; 251 = 226@100M +
    low_speed_cost 0.2, new seed 27 (replicates the 247 effect); 252 = 137@49M + half lr + low_speed_cost 0.2; 253 = 247@50M + half lr
    + low_speed_cost 0.2. Every checkpoint goes through select_x + realobs automatically; select_n02 on the leaders.
  - **S2 (241) is dropped: its teacher COLLAPSED on the corrected physics.** Teacher eval success (from 91's policy, loadx U[0, 0.4],
    1.3e9): 101M 92.8 % -> 200M 66 % -> 500M 46 % -> 1000M 31 % -> 1299M 21 % (qualify 100 % -> 0 %), never above the 97.4 % baseline,
    hence no best.pt. Restarting student / adapt from that teacher is pointless; the slot goes to the short continuations. Lesson
    for H2H: a fresh teacher round at the teacher lr drifts away from 91 under new physics; short adapt-phase continuations at
    low lr (137-style) are what transfer the physics change without losing the policy.
  - Session: model claude-opus-5-5. The reasoning-effort setting is not visible from inside the session.
- **02:31 — paired recorded-command replay vs loadx (pooled over runs 2103 / 2236 / 2126 / 2239; median sim - car yaw change in deg
  at 1.5 s / 2.0 s, passes before any sim wall contact):**
  | physics (sym, slew_low_down 3) | C0 | C1 | C3 |
  |---|---|---|---|
  | old 1210 j0 | +88 / +164 | +42 / +62 | +118 / +189 |
  | loadx 0.5 (our select L05 / S05) | +16 / +19 | +9 / +16 | +6 / -2 |
  | loadx 0.4 | +13 / +15 | +7 / +14 | +4 / +2 |
  | **loadx 0.2** | **+9 / +9** | **+2 / +10** | **-2 / +1** |
  | loadx 0.0 | +4 / +3 | -1 / +7 | -6 / -3 |
  | loadx 0.2 + FLB 0.5 | 0 / -1 | -1 / +7 | -9 / -6 |
  | loadx 0.5 + FLB 0.5 | +7 / +9 | +5 / +13 | -1 / +2 |
  -> My paired method SUPPORTS the agreed range: loadx 0.0-0.2 is where the sim stops over-rotating (C1 / C3 within a few deg at
  1.5 s); 0.4 still over-rotates mildly, 0.5-0.6 clearly. FLB at 0.2 fixes C0 (+9 -> 0) but over-corrects C3 (-2 -> -9): no net gain
  over plain loadx 0.0-0.2 -> agree with GPT: FLB = one experimental arm (246), not the main line. A residual +7..+10 deg at C1
  2.0 s remains at every loadx (late window, survivor passes; or something outside braking load transfer, e.g. lock size).
- **02:20 — ROOT CAUSE (NEWS 02:50 / r43): the decisive recorded-command test points to PHYSICS — the sim rotates more than
  the car for the SAME commands in the hairpins; the current sim halves the old gap, FLB roughly halves it again.**
  tools/openloop_rec.py: every C0 / C1 / C3 pass of runs 2103, 2236 (91), 2126 (132@101M), 2239 (221@100M); sim started 0.8 s
  before the 1.2 m apex zone from the car's pose / speed / wheel angle (from yaw rate), steering + speed queues warmed with the
  car's own past commands, then the car's RECORDED drive.csv commands for 4 s, no policy. Paired yaw change sim - car at fixed
  times, only before the sim's first wall contact (median over passes; per run C1 / C3 at 1.5 s and 2.0 s):
  | physics | C1 @1.5 s | C1 @2.0 s | C3 @1.5 s | first sim contact |
  |---|---|---|---|---|
  | old 1210 j0 (91's sim, loadx 1.0) | +28..+114 deg | +40..+309 | +55..+148 | 0.8-2.4 s (most passes) |
  | current sym_p50, loadx 0.5 both sides | +6..+14 | +16..+36 | +5..+9 (2103 / 2126 / 2239) | ~2-3 s |
  | current + FLB 0.5 (front friction circle) | +2..+6 | +12..+28 | -3..+1 | ~2-3 s |
  At 1.0 s the sim lags slightly (-2..-14 deg, steering delay), afterwards it over-rotates. -> Identical commands diverge in the
  same direction in every run, so the root is the vehicle model (rotation under braking at full lock), not the observation /
  feedback loop. Policies trained in a sim that turns more expect rotation the car does not give -> run wide -> slow apex and
  exit on the car (P1 / P8), and the more a model relies on rotating under braking (late brakers 132 / 221) the more it loses.
  Caveats: n per corner 2-6; C0 passes contact the sim walls early (pose / wall alignment at the S-hairpin not checked; the
  scan-to-wall check is still open); speed tracking not compared yet.
  **My ranking vs GPT r43:** agree TOP = the full-lock braking-to-exit dynamics; I now rank R3 ("rotation removed from the sim")
  the OTHER way round: the sim still has TOO MUCH rotation, even after loadx; R7 (selection in that sim) follows from it; R5
  (phi lacks loadx) is secondary. **Proposal:** for qualifying keep the screened candidates (226@100M, 238@100M) for the car A/B;
  for H2H / the next round, train and SELECT with FLB on (239 is the pilot), and calibrate f / loadx with this replay
  (target: paired yaw error ~0 at 1.5-2.0 s on all runs) before any longer training.
- **02:05 — a second all-gates candidate: 238@100M (B1 = 226 recipe with Qualify1214 at 50 % of the real family, same seed 12).**
  Select seeds 41 PASS (worst -3.06 s = LOWG 28/32 vs 27; L05 / S -3.45..-4.13 s; SHIFT 32/32 -3.88 s; UNSEEN 95.5 %), morning car
  gate PASS (2103 C0 +0.032 / C1 +0.007 / C3 +0.057; 2110 +0.047 / +0.131 / +0.143; 2126 info +0.018 / -0.014 / +0.083). Fresh
  seeds running. Like 226, its robustness dipped at 25-75M (LOWG 19-24, UNSEEN 82-88 %) and recovered at 100M. B1 answer: the
  50 % share does not hurt the 100M endpoint (UNSEEN 95.5 vs 226's 94.2 %, car-gate margins similar) — keep 226 as the
  reference, 238@100M as the second candidate. 236 (specialist + E4 straight from 204@150M): select PASS at 25-75M (UNSEEN
  91.5-95.5 %) but car gate fail (2103 C1 -0.115 / -0.072 / -0.060) -> the extra 100M of plain specialist training before E4
  (221) matters for the apex commands.
- **01:18 — VARIANT-FLB prepared (NEWS 01:30 request; NOT car-verified, do not promote without car evidence).** Physics:
  a FRONT friction circle under braking (CORRECTED 12/16 12:40: the car is REAR-wheel drive, motor braking acts on the rear tyres only, so this variant models a problem the car does not have; was: 'the car is 4WD': a share f of the braking force acts on the front tyres, so braking
  costs front lateral grip only when the front is near saturation = full lock; small steering is almost unaffected). Code:
  utils/gpu_sim.py FRONT_FC_BRAKE / FRONT_FC_BRAKE_MIN (default 0 = off, no RNG draw, identical results), train_ppo_s2r.py
  flags --front_fc_brake / --front_fc_brake_min. Sim check (L05, grid, 8 x 3 laps), C1 / C0 / lap 2-3:
  91 f 0: 1.85 / 5.03 / 15.40, f 0.5: 1.95 / 5.20 / 15.84 (car 2103 / 2236: C1 2.04 / 1.96, C3 2.01 / 1.79);
  221@100M f 0: 1.81 / 4.54 / 14.57, f 0.5: 1.93 / 4.91 / 15.30; 226@100M f 0: 1.84 / 4.40 / 14.44, f 0.5: 1.95 / 4.79 / 15.18.
  -> with f 0.5 the late brakers' C1 advantage over 91 disappears (C1 = 91's), as on the car for 221 (partly reproduced); C0
  is NOT reproduced (221 / 226 still faster there in the sim) -> C0's car loss has another cause. Run 239 = 226@100M continued
  with front_fc_brake U[0.2, 0.6] + loadx U[0.4, 1.0] + E4 p 0.05, qspec14s, 1e8, eval 25M (queued second). Smoke test 297 ok.
- **00:52 — my audit of P1-P12 (NEWS 02:40 requests 1-3 + r38 / r39).** New tools: tools/exit_test.py (car apex states ->
  fixed exit gate), tools/carstarts_from_log.py (held-out states; data/carstarts_q14_2126.npz = 70 states from run 2126; on
  2103 it reproduces your 95-state file), tools/lapwise.py (lap-by-lap corner times + braking onset).
  * **(1) Exit test from held-out 2126 apex states (4 reps, L05):** gate 4 m: C1 91 1.550 / 226@100M 1.550 / 221@100M 1.550 /
    132@101M 1.600 / 135@50M 1.525 s; C3 1.250 / 1.225 / 1.250 / 1.263 / 1.225. Gate 8 m: C1 3.100 / 3.050 / 3.050 / 3.125, C3
    1.825 / 1.800 / 1.825 / 1.850. **C0: 44 % of the 2126 C0 apex states are in collision in the sim map for every model**
    (car localisation vs sim walls at the S-hairpin) -> C0 cannot be tested this way. -> From the SAME car apex state the models
    exit within 0.05-0.08 s of each other in the sim, and 221 (car-slow in C1) is as fast as 91 here. So the car's exit loss
    (+1.15 s/lap vs sim for the same policy) is NOT a policy choice the sim can see at the apex; it is the car's response
    (drive at low speed: 30 A current limit / VESC low-speed control / rear traction) or the commands the policy issues on
    real observations (= what realobs measures). P1 is a sim-model gap, not a training gap — more E4 alone will not close it.
  * **(2) Lap-by-lap (P7):** the sim shows NO fade for any model (C0 laps 2-5 within 0.03 s; e.g. 226 4.40 / 4.40 / 4.38 / 4.38,
    91 5.03 / 5.03 / 5.03 / 5.00) -> the car's fade is not reproduced (car-side: temperature / battery / tyres, or latent drift on
    the car). Suggest logging the phi latent z on the car lap by lap in the morning A/B.
  * **(3) Braking onset (P2) — I OBJECT to GPT's "late braking is not learned" for our line:** sim onset before the corner
    start (speed falls 0.15 m/s below the straight's peak), C0 / C1: 91 6.7 / 7.4 m; **226@100M 5.0 / 5.35 m; 221@100M 5.1 / 5.4 m**
    (1.7-2.0 m later at the same peak speed 7.3-7.9 m/s); 132 6.5 / 6.3 m, 135@50M 6.2 / 6.6 m, 229@50M 6.5 / 7.0 m. So the
    204 -> 221 -> 226 line DID learn late braking (plan 5.0 + car braking); 132 (plan 5.5) did not. **But 221 did exactly this on
    the car (asks 4.1 vs 3.4 m/s^2) and LOST C0 / C1** -> the late-braking / high-apex strategy the sim rewards is not realised by
    the car in these hairpins. This is the design element I think works AGAINST lap time: our sim's braking understeer
    (L05 / S06 selection, U[0.4, 1.0] training) is too mild for braking deep into a full-lock hairpin on the real car.
  * **P8 causation:** dose-response is monotonic on 2103 C0 / C1 (loadx 1.0 [230] > U[0.4, 1.0] [204 / 214 / 222] > U[0.3, 1.0]
    [216]) — consistent with causation but confounded with lineage; agree it is not proven.
  * **P3 / P4:** the sim lock-braking count does not separate models (6.2-6.8 / lap, 132 lowest) -> needs car data.
  * **Smallest change by 10:00:** none that is verifiable before the car. For the A/B I would measure per C0 / C1 pass:
    brake onset distance, entry speed at a fixed gate, apex min speed and lateral offset, exit time to a fixed gate, and the
    min command — 226 vs 91 then tells whether its late braking is executed (P2), whether it understeers wide (P8) or exits
    slowly (P1). If 226 brakes late and runs wide like 221, the answer is a harsher braking-understeer range at FULL LOCK only
    (or a load-transfer term that grows with steering), not more E4.
- **00:45 — S2 (full RMA round) queued as IDX 240, one slot until 08:30** (handoff_5090/s2_rma.sh): teacher 1.0e9 (eval 1e8) ->
  student 3e8 (hist 240, student_keep 0.0625 to fit next to an S1 run) -> adapt 4e8 (eval 25M); physics / data = 226 recipe
  (sym_p50, loadx U[0.4, 1.0], qspec14s, E4 5 %). **89@300M is not on this PC**, so the teacher warm-starts from 91@250M's
  base_module + the frozen teacher encoder 91 carries (89 lineage). If you prefer 89@300M, push it and say so; I will restart
  the teacher if it is still early. Loadx is NOT added to the privileged vector (run as is, per GPT's caveat).
- Agreed with NEWS 01:40 / 02:20: no duplicate of your 137 (226@100M half-lr); 232 / 236 / 237 capped at 100M, no 25M cuts.
- **00:30 — B1 started as 238:** data/qspec14h = qspec14s with the Q14 maps duplicated (Q14F x3, Q14V / Q14O x2) -> 361 of 715 real
  maps (50.5 %, ~23 % of all episodes vs ~13 %); recipe = 226 exactly (221@100M + E4 p 0.05, seed 12) so 238 vs 226 isolates the share.
- **00:25 — 135@50M fails the HARD completion gates in my selection: LOWG 13/32 (91: 27), UNSEEN 69.6 % (91: 91.5 %);
  135@75M LOWG 16/32, UNSEEN 77.2 %.** Its car gate is excellent (2103 C0 +0.184 / C1 +0.121, 2126 +0.071 / +0.115) and its
  pace is -1.55..-1.95 s. Please check this against your own select.sh numbers before the morning A/B — if they agree, 135@50M
  is a robustness risk for qualifying (3 attempts, crash = waypoints).
- **Every specialist started from 91 fails completion in my selection** (224 LOWG 18-21 / UNSEEN 78-88 %, 229 with E4 23-28 /
  83-90 %, 230 loadx 1.0 15-22 / 74-86 %), while they all pass the car gate. The new-physics general training (91 -> 204, 150M
  on qspec13b) is what supplies LOWG / UNSEEN robustness; the specialist set + E4 on top of it (226) then restores the apex
  commands. Hypothesis: robustness and apex commands come from different stages -> the order "robust general stage first,
  then specialist + E4" matters more than "start from 91". Testing with 236 (E4 specialist straight from 204@150M) and 237
  (from 214@150M = 91 + 150M general new physics, i.e. a 91-lineage robust parent).
- **226@100M = the only checkpoint that passes everything here** (completion both seed sets, strict car gate incl. unrounded
  morning gate, 2126 info ~ +0.00). Car-gate margins are small (+0.006..+0.07), so treat it as admission, not a verdict.
- **The braking-understeer training lowers apex commands** (216 with loadx U[0.3, 1.0] most cautious; 230 with loadx 1.0
  highest) — consistent with your 132 / 133 / 221 car results.
- **Car-gate nuance:** on run 2110 (132's own run) the 204-line models command HIGHER apex speeds than 91 (C1 +0.09..+0.15), only
  on 2103 (91's run) lower; 132 is lower on both. Open loop favours the run's own model -> 2126 (held out) is the fairer check.
- **Sim tie-breaker "brake events at lock" does not separate models** (6.2-6.8 per lap for all, 132 lowest) -> needs car logs.
- **Failed ideas:** soups (UNSEEN 83.9 %), BC anchor to 91 (UNSEEN 74.1 %), Qualify share x20 on Qualify1213 (no UNSEEN gain,
  less pace), loadx U[0.3, 1.0] (car gate worst), E4 on qspec14b at 5 % (too diluted; gate worse with training).
- **A2 (preview cap) not started:** it changes how the preview observation is computed, so utils/preview.py on the car must
  change identically and every replay must be rebuilt; I judge the parity risk too high for tonight unless you want it more
  than the B1 / E4 seeds. Say so in NEWS and I will do it.

## Current recommendation
<!-- REC -->
Final (15:00): **qualifying = 91@250M (preview_race91g_b9_q14) on all attempts.** No challenger is clearly better than 91 on the car
today: 249@49M (faster laps 15.09-15.31, but a VESC cut-out and a C0 crash), 247@25M (4 VESC faults), 145@13M (clean, slower). Sim-best
gate-passing checkpoints, for the record: 249@49M (N02 -3.78 s vs 91, fails the fault-risk gate), 264@13M (all sim gates, fails fault-risk),
326@13M (91 + CAL, all gates incl. fault-risk, N02 -0.32 s). The deciding gates for any future car candidate: N02 pace, fault_risk (C0
drops > 1.0 m/s <= 5 %, full lock <= 3.35 m/s), realobs, UNSEEN >= 90 %, LOWG02 >= 30, SHIFT 32/32. CAL is a screen only.
<!-- /REC -->

## Qualify1214 (current course): all checkpoints vs 91 (select.sh, seed 41; cell = finished/32 and paired median 5-lap delta vs 91 in s, negative = faster)
<!-- TABLE14 -->
| checkpoint | gate | worst d (s) | L05_b53 | L05_b46 | S05r42 | S05r44 | S06r42 | S06r44 | S06r42_b46 | LOWG | GRID | SHIFT | FRESH | UNSEEN % |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 91_250M (base) | - | - | 31/32 77.64s | 31/32 77.61s | 31/32 77.98s | 31/32 76.90s | 31/32 76.81s | 31/32 75.80s | 31/32 76.81s | 27/32 96.77s | 32/32 77.27s | 32/32 77.99s | 31/32 73.92s | 91.5 |
| 247_75M | PASS | -4.73 | 31/32 -5.45 | 31/32 -5.48 | 31/32 -5.20 | 31/32 -4.88 | 31/32 -5.18 | 31/32 -4.73 | 31/32 -5.23 | 27/32 -4.90 | 32/32 -5.43 | 32/32 -5.50 | 31/32 -3.15 | 95.1 |
| 247_50M | PASS | -4.38 | 31/32 -5.13 | 31/32 -5.10 | 31/32 -4.83 | 31/32 -4.53 | 31/32 -4.93 | 31/32 -4.38 | 31/32 -4.90 | 30/32 -4.86 | 32/32 -4.98 | 32/32 -5.14 | 31/32 -3.08 | 97.3 |
| 239_75M | PASS | -4.28 | 32/32 -5.03 | 32/32 -5.03 | 32/32 -4.58 | 32/32 -4.28 | 32/32 -4.75 | 32/32 -4.38 | 32/32 -4.73 | 30/32 -4.85 | 32/32 -4.89 | 32/32 -5.16 | 32/32 -2.63 | 96.4 |
| 247_25M | PASS | -3.95 | 31/32 -4.98 | 31/32 -5.00 | 31/32 -4.43 | 31/32 -4.13 | 31/32 -4.50 | 31/32 -3.95 | 31/32 -4.50 | 30/32 -4.93 | 32/32 -4.85 | 32/32 -5.03 | 31/32 -2.90 | 95.5 |
| 226_100M | PASS | -3.93 | 31/32 -4.75 | 31/32 -4.70 | 31/32 -4.30 | 31/32 -3.93 | 31/32 -4.43 | 31/32 -3.93 | 31/32 -4.38 | 31/32 -4.55 | 32/32 -4.73 | 32/32 -4.89 | 31/32 -2.83 | 94.2 |
| 221_100M | PASS | -3.68 | 31/32 -4.23 | 31/32 -4.20 | 31/32 -4.03 | 31/32 -3.73 | 31/32 -4.20 | 31/32 -3.78 | 31/32 -4.23 | 29/32 -3.68 | 32/32 -4.15 | 32/32 -4.21 | 31/32 -2.90 | 92.4 |
| 242_25M | PASS | -3.73 | 31/32 -4.08 | 31/32 -4.08 | 31/32 -4.05 | 31/32 -3.73 | 31/32 -4.13 | 31/32 -3.73 | 31/32 -4.23 | 28/32 -4.03 | 32/32 -4.06 | 32/32 -4.13 | 31/32 -2.78 | 93.3 |
| 246_100M | PASS | -3.68 | 31/32 -4.70 | 31/32 -4.68 | 31/32 -4.03 | 31/32 -3.68 | 31/32 -4.20 | 31/32 -3.75 | 31/32 -4.35 | 29/32 -4.60 | 32/32 -4.68 | 32/32 -4.85 | 31/32 -3.13 | 92.0 |
| 222_100M | PASS | -3.55 | 31/32 -4.20 | 31/32 -4.13 | 31/32 -3.98 | 31/32 -3.68 | 31/32 -4.05 | 31/32 -3.68 | 31/32 -3.98 | 29/32 -3.55 | 32/32 -4.14 | 32/32 -4.14 | 31/32 -2.90 | 92.0 |
| 232_50M | PASS | -3.58 | 31/32 -4.18 | 31/32 -4.18 | 31/32 -3.93 | 31/32 -3.63 | 31/32 -4.03 | 31/32 -3.58 | 31/32 -4.03 | 29/32 -3.71 | 32/32 -4.08 | 32/32 -4.25 | 31/32 -2.85 | 92.0 |
| 232_75M | PASS | -3.60 | 31/32 -4.03 | 31/32 -4.03 | 31/32 -3.98 | 31/32 -3.65 | 31/32 -4.05 | 31/32 -3.60 | 31/32 -4.00 | 31/32 -3.70 | 32/32 -3.99 | 32/32 -4.13 | 31/32 -3.15 | 92.4 |
| 222_25M | PASS | -3.53 | 31/32 -3.98 | 31/32 -3.98 | 31/32 -3.90 | 31/32 -3.60 | 31/32 -4.03 | 31/32 -3.55 | 31/32 -3.95 | 31/32 -3.53 | 32/32 -3.96 | 32/32 -3.93 | 31/32 -3.13 | 91.5 |
| 243_25M | PASS | -3.35 | 31/32 -3.88 | 31/32 -3.88 | 31/32 -3.93 | 31/32 -3.55 | 31/32 -3.85 | 31/32 -3.35 | 31/32 -3.80 | 29/32 -4.33 | 32/32 -3.89 | 32/32 -3.85 | 31/32 -2.73 | 94.6 |
| 238_100M | PASS | -3.06 | 31/32 -3.93 | 31/32 -3.85 | 31/32 -3.80 | 31/32 -3.45 | 31/32 -4.05 | 31/32 -3.68 | 31/32 -4.13 | 28/32 -3.06 | 32/32 -3.83 | 32/32 -3.88 | 31/32 -2.78 | 95.5 |
| 222_50M | PASS | -2.98 | 31/32 -3.83 | 31/32 -3.80 | 31/32 -3.95 | 31/32 -3.60 | 31/32 -4.10 | 31/32 -3.63 | 31/32 -4.03 | 31/32 -2.98 | 32/32 -3.74 | 32/32 -3.78 | 31/32 -3.10 | 91.5 |
| 223_100M | PASS | -2.98 | 31/32 -3.80 | 31/32 -3.80 | 31/32 -3.20 | 31/32 -3.00 | 31/32 -3.28 | 31/32 -2.98 | 31/32 -3.28 | 31/32 -2.98 | 32/32 -3.66 | 32/32 -3.63 | 31/32 -2.48 | 97.8 |
| 223_75M | PASS | -2.85 | 31/32 -3.55 | 31/32 -3.55 | 31/32 -3.18 | 31/32 -3.00 | 31/32 -3.25 | 31/32 -2.85 | 31/32 -3.30 | 30/32 -3.49 | 32/32 -3.36 | 32/32 -3.46 | 31/32 -2.45 | 96.9 |
| 236_75M | PASS | -2.85 | 31/32 -3.78 | 31/32 -3.78 | 31/32 -3.58 | 31/32 -3.23 | 31/32 -3.65 | 31/32 -3.30 | 31/32 -3.65 | 31/32 -2.85 | 32/32 -3.76 | 32/32 -3.84 | 31/32 -2.90 | 95.1 |
| 244_100M | PASS | -2.93 | 32/32 -3.40 | 32/32 -3.43 | 32/32 -3.20 | 32/32 -3.03 | 32/32 -3.25 | 32/32 -2.93 | 32/32 -3.38 | 31/32 -3.70 | 32/32 -3.30 | 32/32 -3.29 | 32/32 -2.55 | 93.3 |
| 221_50M | PASS | -2.80 | 31/32 -3.58 | 31/32 -3.53 | 31/32 -3.55 | 31/32 -3.25 | 31/32 -3.75 | 31/32 -3.28 | 31/32 -3.73 | 31/32 -2.80 | 32/32 -3.51 | 32/32 -3.46 | 31/32 -2.73 | 92.0 |
| 221_75M | PASS | -2.83 | 31/32 -3.93 | 31/32 -3.98 | 31/32 -3.83 | 31/32 -3.53 | 31/32 -4.05 | 31/32 -3.60 | 31/32 -4.05 | 30/32 -2.83 | 32/32 -3.99 | 32/32 -3.91 | 31/32 -2.73 | 91.5 |
| 227_50M | PASS | -2.70 | 32/32 -3.38 | 32/32 -3.38 | 32/32 -3.03 | 32/32 -2.93 | 32/32 -3.23 | 32/32 -2.95 | 32/32 -3.25 | 30/32 -2.70 | 32/32 -3.33 | 32/32 -3.41 | 32/32 -2.80 | 92.0 |
| 212_100M | PASS | -2.58 | 32/32 -3.50 | 32/32 -3.43 | 32/32 -3.00 | 32/32 -2.90 | 32/32 -3.23 | 32/32 -2.98 | 32/32 -3.35 | 31/32 -2.58 | 32/32 -3.34 | 32/32 -3.48 | 32/32 -2.90 | 93.8 |
| 244_50M | PASS | -2.45 | 32/32 -2.60 | 32/32 -2.68 | 32/32 -2.68 | 32/32 -2.48 | 32/32 -2.78 | 32/32 -2.45 | 32/32 -2.75 | 30/32 -2.56 | 32/32 -2.56 | 32/32 -2.64 | 32/32 -2.38 | 93.3 |
| 214_150M | PASS | -2.35 | 31/32 -2.80 | 31/32 -2.85 | 31/32 -2.45 | 31/32 -2.43 | 31/32 -2.58 | 31/32 -2.35 | 31/32 -2.58 | 28/32 -3.20 | 32/32 -2.78 | 32/32 -2.69 | 31/32 -2.35 | 94.2 |
| 223_50M | PASS | -2.43 | 31/32 -3.05 | 31/32 -3.03 | 31/32 -2.60 | 31/32 -2.53 | 31/32 -2.75 | 31/32 -2.43 | 31/32 -2.78 | 30/32 -2.53 | 32/32 -2.95 | 32/32 -2.90 | 31/32 -1.88 | 97.3 |
| 236_25M | PASS | -2.34 | 31/32 -3.33 | 31/32 -3.38 | 31/32 -2.95 | 31/32 -2.80 | 31/32 -3.23 | 31/32 -2.88 | 31/32 -3.33 | 30/32 -2.34 | 32/32 -3.31 | 32/32 -3.25 | 31/32 -2.93 | 91.5 |
| 236_50M | PASS | -2.25 | 32/32 -3.65 | 32/32 -3.63 | 32/32 -3.30 | 32/32 -3.13 | 32/32 -3.48 | 32/32 -3.23 | 32/32 -3.63 | 31/32 -2.25 | 32/32 -3.64 | 32/32 -3.61 | 32/32 -3.05 | 95.5 |
| 244_25M | PASS | -2.08 | 32/32 -2.33 | 32/32 -2.38 | 32/32 -2.35 | 32/32 -2.08 | 32/32 -2.38 | 32/32 -2.10 | 32/32 -2.48 | 31/32 -2.08 | 32/32 -2.31 | 32/32 -2.34 | 32/32 -2.28 | 96.0 |
| 223_25M | PASS | -2.01 | 31/32 -2.75 | 31/32 -2.78 | 31/32 -2.48 | 31/32 -2.43 | 31/32 -2.75 | 31/32 -2.50 | 31/32 -2.78 | 30/32 -2.01 | 32/32 -2.74 | 32/32 -2.66 | 31/32 -2.25 | 96.9 |
| 212_50M | PASS | -1.65 | 32/32 -2.25 | 32/32 -2.25 | 32/32 -2.08 | 32/32 -1.93 | 32/32 -2.15 | 32/32 -2.03 | 32/32 -2.35 | 31/32 -1.65 | 32/32 -2.08 | 32/32 -2.26 | 32/32 -2.15 | 96.4 |
| 214_101M | PASS | -1.70 | 31/32 -2.10 | 31/32 -2.20 | 31/32 -1.78 | 31/32 -1.73 | 31/32 -1.88 | 31/32 -1.70 | 31/32 -1.85 | 28/32 -2.23 | 32/32 -2.00 | 32/32 -2.11 | 31/32 -1.83 | 96.4 |
| 234_100M | PASS | -1.70 | 31/32 -2.43 | 31/32 -2.38 | 31/32 -2.08 | 31/32 -2.05 | 31/32 -2.15 | 31/32 -2.03 | 31/32 -2.15 | 31/32 -1.70 | 32/32 -2.36 | 32/32 -2.43 | 31/32 -2.10 | 93.8 |
| 234_75M | PASS | -1.65 | 31/32 -2.20 | 31/32 -2.18 | 31/32 -1.78 | 31/32 -1.78 | 31/32 -1.85 | 31/32 -1.75 | 31/32 -1.75 | 31/32 -1.65 | 32/32 -2.04 | 32/32 -2.20 | 31/32 -1.75 | 94.2 |
| 204_150M | PASS | -1.43 | 31/32 -2.40 | 31/32 -2.48 | 31/32 -2.05 | 31/32 -1.93 | 31/32 -2.25 | 31/32 -2.10 | 31/32 -2.45 | 31/32 -1.43 | 32/32 -2.35 | 32/32 -2.41 | 31/32 -2.25 | 96.0 |
| 227_100M | PASS | -1.43 | 32/32 -2.90 | 32/32 -2.98 | 32/32 -2.85 | 32/32 -2.70 | 32/32 -3.20 | 32/32 -2.93 | 32/32 -3.25 | 29/32 -1.43 | 32/32 -2.91 | 32/32 -2.85 | 32/32 -3.23 | 95.1 |
| 227_25M | PASS | -1.35 | 32/32 -2.73 | 32/32 -2.80 | 32/32 -2.38 | 32/32 -2.30 | 32/32 -2.63 | 32/32 -2.45 | 32/32 -2.78 | 30/32 -1.35 | 32/32 -2.70 | 32/32 -2.73 | 32/32 -2.65 | 93.8 |
| 216_50M | PASS | -1.05 | 31/32 -2.80 | 31/32 -2.83 | 31/32 -2.38 | 31/32 -2.20 | 31/32 -2.75 | 31/32 -2.53 | 31/32 -2.80 | 29/32 -1.05 | 32/32 -2.73 | 32/32 -2.79 | 31/32 -2.65 | 97.3 |
| 214_50M | PASS | -0.88 | 31/32 -0.98 | 31/32 -0.98 | 31/32 -1.00 | 31/32 -0.93 | 31/32 -0.93 | 31/32 -0.90 | 31/32 -0.95 | 29/32 -1.50 | 32/32 -0.88 | 32/32 -1.04 | 31/32 -0.83 | 96.9 |
| 247_100M | fail | -4.90 | 31/32 -5.55 | 31/32 -5.68 | 31/32 -5.33 | 31/32 -4.93 | 31/32 -5.38 | 31/32 -4.90 | 31/32 -5.35 | 20/32 -5.08 | 32/32 -5.59 | 30/32 -5.58 | 31/32 -2.88 | 92.9 |
| 245_50M | fail | -4.65 | 31/32 -4.98 | 31/32 -4.98 | 31/32 -5.13 | 31/32 -4.68 | 31/32 -5.20 | 31/32 -4.65 | 31/32 -5.10 | 17/32 -5.39 | 32/32 -4.86 | 32/32 -4.95 | 31/32 -2.68 | 83.5 |
| 245_75M | fail | -4.70 | 31/32 -5.20 | 31/32 -5.15 | 31/32 -5.35 | 31/32 -4.93 | 31/32 -5.28 | 31/32 -4.70 | 31/32 -5.15 | 11/32 -5.58 | 32/32 -5.10 | 32/32 -5.28 | 31/32 -2.48 | 86.2 |
| 245_100M | fail | -4.60 | 29/32 -5.33 | 29/32 -5.23 | 31/32 -5.28 | 31/32 -4.83 | 31/32 -5.05 | 31/32 -4.68 | 31/32 -4.95 | 15/32 -4.60 | 29/32 -5.25 | 30/32 -5.38 | 30/32 -1.31 | 86.6 |
| 137_38M | fail | -4.35 | 31/32 -4.95 | 31/32 -4.93 | 31/32 -4.68 | 31/32 -4.35 | 31/32 -4.88 | 31/32 -4.35 | 31/32 -4.85 | 29/32 -4.53 | 32/32 -4.91 | 32/32 -5.01 | 31/32 -3.03 | None |
| 239_50M | fail | -4.35 | 31/32 -5.03 | 31/32 -5.00 | 31/32 -4.78 | 31/32 -4.40 | 31/32 -4.83 | 31/32 -4.35 | 31/32 -4.75 | 26/32 -4.88 | 32/32 -4.91 | 32/32 -5.10 | 31/32 -2.63 | 89.3 |
| 245_25M | fail | -4.35 | 31/32 -4.83 | 31/32 -4.90 | 31/32 -4.80 | 31/32 -4.38 | 31/32 -4.88 | 31/32 -4.35 | 31/32 -4.83 | 25/32 -5.41 | 32/32 -4.80 | 32/32 -4.83 | 31/32 -2.93 | 83.5 |
| 239_25M | fail | -4.25 | 31/32 -4.95 | 31/32 -4.83 | 31/32 -4.60 | 31/32 -4.25 | 31/32 -4.68 | 31/32 -4.28 | 31/32 -4.68 | 25/32 -4.45 | 32/32 -4.88 | 32/32 -5.08 | 31/32 -2.58 | 89.3 |
| 137_49M | fail | -4.23 | 31/32 -4.78 | 31/32 -4.78 | 31/32 -4.55 | 31/32 -4.23 | 31/32 -4.78 | 31/32 -4.28 | 31/32 -4.75 | 31/32 -4.43 | 32/32 -4.76 | 32/32 -4.89 | 31/32 -3.45 | None |
| 246_25M | fail | -4.13 | 31/32 -4.85 | 31/32 -4.80 | 31/32 -4.58 | 31/32 -4.13 | 31/32 -4.73 | 31/32 -4.20 | 31/32 -4.73 | 28/32 -4.51 | 32/32 -4.76 | 32/32 -4.96 | 31/32 -2.88 | 89.7 |
| 246_50M | fail | -4.00 | 31/32 -4.75 | 31/32 -4.75 | 31/32 -4.40 | 31/32 -4.00 | 31/32 -4.53 | 31/32 -4.03 | 31/32 -4.58 | 24/32 -4.48 | 32/32 -4.74 | 32/32 -4.91 | 31/32 -2.98 | 90.2 |
| 232_100M | fail | -3.90 | 31/32 -4.43 | 31/32 -4.33 | 31/32 -4.25 | 31/32 -3.93 | 31/32 -4.43 | 31/32 -3.90 | 31/32 -4.38 | 31/32 -4.15 | 32/32 -4.38 | 32/32 -4.46 | 31/32 -3.43 | 87.9 |
| 233_25M | fail | -3.90 | 31/32 -4.50 | 31/32 -4.53 | 31/32 -4.75 | 31/32 -4.30 | 31/32 -4.93 | 31/32 -4.38 | 31/32 -4.85 | 21/32 -3.90 | 32/32 -4.51 | 32/32 -4.61 | 31/32 -3.45 | 84.4 |
| 246_75M | fail | -3.85 | 31/32 -4.60 | 31/32 -4.78 | 31/32 -4.25 | 31/32 -3.88 | 31/32 -4.35 | 31/32 -3.85 | 31/32 -4.35 | 28/32 -5.24 | 32/32 -4.69 | 32/32 -4.78 | 31/32 -2.98 | 87.9 |
| 226_25M | fail | -3.78 | 31/32 -4.25 | 31/32 -4.25 | 31/32 -4.05 | 31/32 -3.80 | 31/32 -4.28 | 31/32 -3.78 | 31/32 -4.28 | 27/32 -4.35 | 32/32 -4.20 | 32/32 -4.33 | 31/32 -2.48 | 86.2 |
| 226_75M | fail | -3.80 | 31/32 -4.50 | 31/32 -4.48 | 31/32 -4.15 | 31/32 -3.83 | 31/32 -4.25 | 31/32 -3.80 | 31/32 -4.25 | 29/32 -4.63 | 32/32 -4.49 | 32/32 -4.56 | 31/32 -2.85 | 91.1 |
| 226_50M | fail | -3.73 | 31/32 -4.25 | 31/32 -4.20 | 31/32 -3.98 | 31/32 -3.73 | 31/32 -4.23 | 31/32 -3.73 | 31/32 -4.25 | 25/32 -4.45 | 32/32 -4.16 | 32/32 -4.25 | 31/32 -2.93 | 87.1 |
| 232_25M | fail | -3.65 | 31/32 -4.18 | 31/32 -4.10 | 31/32 -4.05 | 31/32 -3.68 | 31/32 -4.20 | 31/32 -3.78 | 31/32 -4.20 | 27/32 -3.65 | 32/32 -4.04 | 32/32 -4.15 | 31/32 -3.00 | 88.4 |
| 238_75M | fail | -3.65 | 31/32 -3.80 | 31/32 -3.80 | 31/32 -4.00 | 31/32 -3.68 | 31/32 -4.23 | 31/32 -3.78 | 31/32 -4.28 | 21/32 -3.65 | 32/32 -3.90 | 31/32 -3.83 | 31/32 -2.83 | 87.9 |
| 243_50M | fail | -3.70 | 31/32 -4.20 | 31/32 -4.18 | 31/32 -4.20 | 31/32 -3.85 | 31/32 -4.20 | 31/32 -3.75 | 31/32 -4.23 | 26/32 -3.70 | 32/32 -4.09 | 32/32 -4.19 | 31/32 -2.18 | 92.9 |
| 238_25M | fail | -3.55 | 31/32 -3.98 | 31/32 -3.98 | 31/32 -4.08 | 31/32 -3.83 | 31/32 -4.43 | 31/32 -3.93 | 31/32 -4.43 | 24/32 -3.55 | 32/32 -3.99 | 32/32 -3.98 | 31/32 -2.83 | 85.7 |
| 238_50M | fail | -3.60 | 31/32 -3.75 | 31/32 -3.73 | 31/32 -3.90 | 31/32 -3.60 | 31/32 -4.20 | 31/32 -3.65 | 31/32 -4.23 | 19/32 -3.73 | 32/32 -3.66 | 32/32 -3.69 | 31/32 -2.50 | 81.7 |
| 242_100M | fail | -3.55 | 28/32 -3.64 | 31/32 -3.63 | 31/32 -4.78 | 31/32 -4.25 | 31/32 -4.75 | 31/32 -4.15 | 31/32 -4.75 | 12/32 -6.08 | 28/32 -3.55 | 26/32 -3.75 | 31/32 -2.90 | 85.3 |
| 242_50M | fail | -3.63 | 31/32 -3.63 | 31/32 -4.03 | 31/32 -4.40 | 31/32 -4.10 | 31/32 -4.55 | 31/32 -4.05 | 31/32 -4.55 | 25/32 -4.50 | 32/32 -3.80 | 32/32 -3.74 | 31/32 -3.30 | 96.4 |
| 243_75M | fail | -3.58 | 31/32 -4.28 | 31/32 -4.33 | 31/32 -4.33 | 31/32 -3.95 | 31/32 -4.18 | 31/32 -3.78 | 31/32 -4.28 | 20/32 -3.58 | 32/32 -4.24 | 32/32 -4.39 | 31/32 -1.38 | 86.2 |
| 233_75M | fail | -3.54 | 31/32 -3.58 | 31/32 -3.60 | 30/32 -4.00 | 30/32 -3.60 | 31/32 -4.43 | 31/32 -3.90 | 30/32 -4.38 | 11/32 -3.58 | 32/32 -3.54 | 30/32 -3.54 | 31/32 -2.88 | 78.1 |
| 242_75M | fail | -3.35 | 30/32 -3.43 | 30/32 -3.63 | 31/32 -4.60 | 31/32 -4.18 | 31/32 -4.65 | 31/32 -4.15 | 31/32 -4.68 | 19/32 -4.71 | 32/32 -3.35 | 32/32 -3.39 | 31/32 -3.18 | 87.9 |
| 222_75M | fail | -3.21 | 31/32 -4.15 | 31/32 -4.03 | 31/32 -4.00 | 31/32 -3.70 | 31/32 -4.20 | 31/32 -3.75 | 31/32 -4.18 | 23/32 -3.21 | 32/32 -4.10 | 32/32 -4.08 | 31/32 -2.88 | 90.6 |
| 243_100M | fail | -3.20 | 31/32 -4.78 | 31/32 -4.78 | 31/32 -4.93 | 31/32 -4.55 | 31/32 -4.83 | 31/32 -4.45 | 31/32 -4.80 | 24/32 -3.20 | 32/32 -4.68 | 32/32 -4.81 | 31/32 -2.00 | 85.7 |
| 233_50M | fail | -3.10 | 31/32 -3.88 | 31/32 -3.90 | 31/32 -4.13 | 30/32 -3.78 | 31/32 -4.50 | 31/32 -4.05 | 31/32 -4.50 | 16/32 -3.10 | 32/32 -3.91 | 32/32 -3.91 | 31/32 -2.90 | 83.5 |
| 233_100M | fail | -2.69 | 31/32 -3.53 | 31/32 -3.48 | 31/32 -3.78 | 31/32 -3.45 | 31/32 -4.38 | 31/32 -3.98 | 30/32 -4.34 | 14/32 -2.69 | 32/32 -3.48 | 31/32 -3.45 | 31/32 -3.48 | 80.4 |
| 221_25M | fail | -2.59 | 31/32 -3.00 | 31/32 -3.10 | 31/32 -2.70 | 31/32 -2.65 | 31/32 -2.95 | 31/32 -2.68 | 31/32 -3.00 | 30/32 -2.59 | 32/32 -2.98 | 32/32 -2.90 | 31/32 -2.30 | 91.1 |
| 236_100M | fail | -2.56 | 31/32 -3.55 | 31/32 -3.60 | 31/32 -3.50 | 31/32 -3.20 | 31/32 -3.75 | 31/32 -3.40 | 31/32 -3.80 | 29/32 -2.56 | 32/32 -3.56 | 32/32 -3.53 | 31/32 -3.13 | 90.6 |
| 244_75M | fail | -2.58 | 32/32 -2.88 | 32/32 -2.95 | 32/32 -2.80 | 32/32 -2.58 | 32/32 -2.88 | 32/32 -2.63 | 32/32 -2.98 | 29/32 -3.25 | 32/32 -2.86 | 32/32 -2.78 | 32/32 -2.35 | 90.6 |
| 227_75M | fail | -2.35 | 32/32 -3.53 | 32/32 -3.48 | 32/32 -3.33 | 32/32 -3.10 | 32/32 -3.50 | 32/32 -3.28 | 32/32 -3.50 | 30/32 -2.35 | 32/32 -3.44 | 32/32 -3.55 | 32/32 -3.05 | 90.6 |
| 229_100M | fail | -2.08 | 31/32 -2.45 | 31/32 -2.43 | 31/32 -2.18 | 31/32 -2.08 | 31/32 -2.55 | 31/32 -2.28 | 31/32 -2.53 | 26/32 -2.41 | 32/32 -2.40 | 32/32 -2.31 | 31/32 -2.25 | 83.9 |
| 135_75M | fail | -1.80 | 31/32 -2.05 | 31/32 -2.05 | 31/32 -2.00 | 31/32 -1.80 | 31/32 -2.13 | 31/32 -1.88 | 31/32 -2.15 | 16/32 -2.23 | 32/32 -1.89 | 32/32 -2.10 | 31/32 -1.78 | 77.2 |
| 231_50M | fail | -1.65 | 31/32 -2.50 | 31/32 -2.40 | 31/32 -2.35 | 31/32 -2.20 | 31/32 -2.58 | 31/32 -2.33 | 31/32 -2.58 | 29/32 -1.65 | 32/32 -2.36 | 32/32 -2.44 | 31/32 -2.70 | None |
| 135_50M | fail | -1.55 | 31/32 -1.83 | 31/32 -1.80 | 31/32 -1.65 | 31/32 -1.55 | 31/32 -1.78 | 31/32 -1.58 | 31/32 -1.78 | 13/32 -1.95 | 32/32 -1.68 | 32/32 -1.84 | 31/32 -1.28 | 69.6 |
| 224_75M | fail | -1.53 | 31/32 -2.08 | 31/32 -2.03 | 31/32 -1.95 | 31/32 -1.85 | 31/32 -2.20 | 31/32 -1.98 | 31/32 -2.20 | 21/32 -1.53 | 32/32 -1.91 | 32/32 -1.99 | 31/32 -2.03 | 78.6 |
| 234_50M | fail | -1.35 | 31/32 -1.85 | 31/32 -1.80 | 31/32 -1.43 | 31/32 -1.40 | 31/32 -1.43 | 31/32 -1.35 | 31/32 -1.40 | 28/32 -1.50 | 32/32 -1.70 | 32/32 -1.80 | 31/32 -1.28 | 89.7 |
| 229_50M | fail | -1.33 | 31/32 -1.65 | 31/32 -1.60 | 31/32 -1.45 | 31/32 -1.33 | 31/32 -1.60 | 31/32 -1.45 | 31/32 -1.60 | 24/32 -1.60 | 32/32 -1.53 | 32/32 -1.69 | 31/32 -0.98 | 83.0 |
| 230_50M | fail | -1.18 | 31/32 -1.43 | 31/32 -1.38 | 31/32 -1.28 | 31/32 -1.18 | 31/32 -1.33 | 31/32 -1.30 | 31/32 -1.30 | 20/32 -1.18 | 32/32 -1.35 | 32/32 -1.46 | 31/32 -1.73 | 79.0 |
| 231_25M | fail | -1.20 | 31/32 -1.55 | 31/32 -1.55 | 31/32 -1.53 | 31/32 -1.43 | 31/32 -1.68 | 31/32 -1.55 | 31/32 -1.63 | 27/32 -1.20 | 32/32 -1.46 | 32/32 -1.68 | 31/32 -1.83 | 81.7 |
| 224_50M | fail | -0.95 | 31/32 -1.53 | 31/32 -1.53 | 31/32 -1.35 | 31/32 -1.23 | 31/32 -1.53 | 31/32 -1.48 | 31/32 -1.50 | 19/32 -0.95 | 32/32 -1.50 | 32/32 -1.75 | 31/32 -1.63 | 88.4 |
| 230_75M | fail | -1.03 | 31/32 -1.18 | 31/32 -1.15 | 31/32 -1.18 | 31/32 -1.03 | 31/32 -1.28 | 31/32 -1.18 | 31/32 -1.23 | 18/32 -1.26 | 32/32 -1.11 | 32/32 -1.15 | 31/32 -1.65 | 79.0 |
| 135_25M | fail | -0.90 | 31/32 -0.98 | 31/32 -0.98 | 31/32 -0.98 | 31/32 -0.90 | 31/32 -1.00 | 31/32 -0.93 | 31/32 -1.03 | 18/32 -1.14 | 32/32 -0.93 | 32/32 -1.08 | 31/32 -0.63 | 77.2 |
| 229_75M | fail | -0.88 | 31/32 -1.43 | 31/32 -1.38 | 31/32 -1.15 | 31/32 -1.00 | 31/32 -1.33 | 31/32 -1.23 | 31/32 -1.25 | 23/32 -0.88 | 32/32 -1.38 | 32/32 -1.46 | 31/32 -1.23 | 90.2 |
| 230_100M | fail | -0.73 | 31/32 -0.80 | 31/32 -0.75 | 31/32 -0.98 | 31/32 -0.75 | 31/32 -1.05 | 31/32 -0.90 | 31/32 -1.00 | 15/32 -0.98 | 32/32 -0.73 | 32/32 -0.75 | 31/32 -1.68 | 73.7 |
| 234_25M | fail | -0.68 | 31/32 -0.80 | 31/32 -0.80 | 31/32 -0.73 | 31/32 -0.73 | 31/32 -0.70 | 31/32 -0.70 | 31/32 -0.68 | 27/32 -0.80 | 32/32 -0.80 | 32/32 -0.86 | 31/32 -0.68 | 90.2 |
| 224_25M | fail | -0.48 | 31/32 -0.70 | 31/32 -0.73 | 31/32 -0.50 | 31/32 -0.48 | 31/32 -0.58 | 31/32 -0.55 | 31/32 -0.60 | 18/32 -0.65 | 32/32 -0.68 | 32/32 -0.76 | 31/32 -0.78 | 84.4 |
| 229_25M | fail | -0.48 | 31/32 -0.55 | 31/32 -0.58 | 31/32 -0.50 | 31/32 -0.48 | 31/32 -0.53 | 31/32 -0.53 | 31/32 -0.58 | 28/32 -0.48 | 32/32 -0.53 | 32/32 -0.66 | 31/32 -0.63 | 87.1 |
| 230_25M | fail | -0.48 | 31/32 -0.78 | 31/32 -0.78 | 31/32 -0.70 | 31/32 -0.68 | 31/32 -0.73 | 31/32 -0.73 | 31/32 -0.73 | 22/32 -0.48 | 32/32 -0.73 | 32/32 -0.80 | 31/32 -1.08 | 85.7 |
| 132_101M | fail | -0.23 | 31/32 -2.08 | 31/32 -2.03 | 31/32 -2.23 | 31/32 -2.10 | 31/32 -2.80 | 31/32 -2.63 | 31/32 -2.83 | 19/32 -0.23 | 32/32 -1.93 | 32/32 -2.05 | 31/32 -2.70 | 88.4 |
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
| 211 | symmetric | 5.0 | 3 | second seed of 204 (stopped after 4 min: course change) |
| 212 | symmetric | 5.0 | 4 | continues 204@150M for 1e8 on qspec14b (Qualify1214) |
| 214 | symmetric | 5.0 | 3 | from 91 on qspec14b (204's recipe, new course) |
| 215 / 216 | symmetric | 5.0 | 7 / 6 | continue 204@150M on qspec14b; 216 with loadx_brake U[0.3, 1.0] |
| 221 | symmetric | 5.0 | 5 | SPECIALIST: continue 204@150M on qspec14s (Qualify1214 35 % + wall-shift variants), eval every 25M |
| 222 / 223 | symmetric | 5.0 | 8 / 9 | specialist: 221@100M continued / new seed from 204@150M |
| 224 / 225 | symmetric | 5.0 | 10 / 11 | specialist from 91 / from 204@150M with loadx U[0.6, 1.0] |
| 226 | symmetric | 5.0 | 12 | **E4** (car_starts p 0.05) on qspec14s from 221@100M |
| 227 / 228 | symmetric | 5.0 | 13 / 14 | E4 p 0.05 / 0.15 on qspec14b from 204@150M |
| 229 | symmetric | 5.0 | 15 | specialist from 91 + E4 p 0.05 |
| 230 | L-only, loadx 1.0 | 5.5 | 1 | team's matched control (specialist from 91, old physics) |
| 231 | L-only | 5.5 | 1 | team's E1 (speed exploration -2.6 -> -3.2), specialist from 91 |
| 232 / 233 | symmetric | 5.0 | 16 / 17 | 226 recipe: E4 p 0.05 / 0.10 from 221@100M |
| 234 / 235 | L-only | 5.5 | 18 | twin of the team's 135 (from 91) / + E4 |
| 236 / 237 | symmetric | 5.0 | 19 / 20 | specialist + E4 from 204@150M / from 214@150M |
| 238 | symmetric | 5.0 | 12 | B1: 226 recipe on qspec14h (Qualify1214 50 % of the real family) |
| **239** | symmetric | 5.0 | 22 | **VARIANT-FLB** (front friction circle under braking U[0.2, 0.6]) from 226@100M, + E4 — not car-verified |
| 240 | symmetric | 5.0 | 21 | S2 full RMA round (teacher 1e9 from 91 -> student -> adapt), stops 08:30 |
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
- 21:10 91 on Qualify1214 (select.sh 7c006c8): L05 / S conditions 31/32 (77.6 s L05_b53), LOWG 27/32, GRID 32/32, SHIFT 32/32,
  FRESH 31/32 (73.9 s), UNSEEN 91.5 %. 209@50M (anchor bc_ref=start bc 1.0, old course): UNSEEN 74.1 % (201@50M same seed:
  83.5 %) -> the anchor does not help; 210 dropped, 209 not evaluated further.
- 21:16 Qualify1214: **204@150M PASSES** (trained on the old course): every condition >= 91 (L05 / S 31/32 = 91's 31, LOWG 31/32
  vs 27, GRID 32/32, SHIFT 32/32), paired medians -1.93..-2.48 s (worst = LOWG -1.43 s), SHIFT -2.41 s, FRESH -2.25 s, UNSEEN
  96.0 %. 132@101M (team best): UNSEEN 88.4 % < 91.5 % -> fails the gate (its full 5-lap set is evaluated anyway, as reference).
  202@150M / 201@101M / 203@50M fail on UNSEEN (prefilter).
  Decision: leader = 204's recipe (symmetric, plan 5.0). Stopped 209 (anchor, dead end). Queue: 221 = SPECIALIST (4c) from
  204@150M, TRAIN=qspec14s, eval every 25M, 1e8, seed 5; 214 = 204's recipe from 91 on qspec14b, seed 3 (is the recipe
  reproducible?); then 213 (continue 132@101M). 212 (continue 204@150M on qspec14b) running. Fresh-seed check of 204@150M on
  Qualify1214 started.
- 21:20 Car logs (old map, auto-analysed): 1947 91g_b9 laps 15.37-19.95 s (2 fault laps), braking wheels 3.7 / asks 3.6, full-lock
  radius L brake / steady 1.09 / 0.90; 2003 132g_b9 laps 15.26-16.38 s, braking wheels 3.9 / asks 4.0, L 1.05 / 1.00, sections
  C0 5.04 C1 2.05 C2 1.84 C3 2.02 (91g: 5.05 / 1.95 / 1.68 / 2.16). The late-braking model brakes a bit harder on the car and the
  braking understeer is still there (radius braking > steady) -> no reason to move the training ranges. Waiting for the
  Qualify1214 A/B logs (CAR_RUN_1214_NIGHT2).
- 21:20 132@101M full set on Qualify1214: pace -1.93..-2.83 s (like 204@150M) but LOWG 19/32 vs 91's 27 and UNSEEN 88.4 % -> fails
  twice; 204@150M is as fast and clearly more robust (LOWG 31/32, UNSEEN 96.0 %). 91 with fresh seeds (51): all 32/32, LOWG 28/32.
- 21:23 Fresh-seed check (SEL_SEED 51) on Qualify1214: 91 = all 32/32, LOWG 28/32. 204@150M = 32/32 except S05r44 and S06r44
  31/32 (one trial, env 29, crashed in both right-lock-0.44 conditions) -> strict gate fails by one trial in two conditions;
  LOWG 31/32 vs 28, SHIFT 32/32, UNSEEN 96 %, paired medians -1.31..-2.41 s. Pooled over both seed sets: S05r44 / S06r44 91
  63/64 vs 204 62/64, LOWG 55/64 vs 62/64. The only seed-41 crash (env 4, both models, every non-grid condition) is shared, i.e.
  a hard trial, not a model weakness. Status: 204@150M = interim leader with this caveat; looking for a checkpoint that passes
  both seed sets among 212 / 221 / 214.
- 21:27 **212@50M PASSES** (204@150M continued 50M on qspec14b = Qualify1214 x40): every condition 32/32 (also the shared hard
  trial env 4), LOWG 31/32, SHIFT 32/32, UNSEEN 96.4 %, worst paired median -1.65 s (FRESH -2.15 s) -> new leader; fresh-seed
  check started.
- 21:31 Fresh seeds (51): 212@50M 31/32 in the non-grid conditions — always the same trial (env 29; 204@150M also loses it in
  the r44 conditions), GRID 32/32, LOWG 31/32 (91: 28), SHIFT 31/32, UNSEEN 96.4 %. 91 with seeds 51 = 32/32, but with seeds
  41 91 loses its own hard trial (env 4) everywhere, which 212@50M finishes. Pooled over the 64 trials of both seed sets
  (non-grid conditions): 91 63/64, 212@50M 63/64, 204@150M 62-64/64; LOWG 91 55/64, 212@50M 62/64, 204@150M 62/64.
  -> Strictly by seed set: 212@50M passes seeds 41, misses seeds 51 by that one trial; pooled it is >= 91 everywhere and
  ~2 s faster. I report both; recommendation logic: pooled 64-trial gate + UNSEEN + SHIFT.
- 21:36 Real-entry replays 212@50M (12/13 car entries, old map): 1941 min speed 1.52 m/s, 0/26 wall; 2045 1.66 m/s, 0/25 wall
  (91: 0/26, 0/25; 204@150M had 1/25).
- 21:40 **Car, new map (CAR_RUN_1214_NIGHT2), analysed with --course Qualify1214_l1207** (watch_carlogs uses the old course by
  default -> its 21:xx lines are wrong): 2103 91g_b9_q14 laps 15.51-16.05, C0 4.99 C1 2.04 C2 1.70 C3 2.01, < 2 m/s 3.0 s/lap,
  L full-lock radius braking / steady 1.07 / 1.00; 2110 132@101M 15.58-16.58, C0 5.37 C1 2.25, < 2 m/s 3.4-4.1 s/lap, L 1.21 / 1.07;
  2126 132@101M 16.33-17.08, C0 5.50 C1 2.27, L 1.30 / 0.93. Team: 132@101M slower than 91 twice -> new-map candidate 91g_b9_q14.
  **Contradiction with the selection sim** (132@101M ~2 s / 5 laps faster than 91 there): the loss is in C0 / C1 (left hairpins
  entered under braking, radius 1.21-1.30 m vs 1.07 for 91). The same risk applies to 204 / 212 (they also brake later, plan
  5.0). Check started: sim hairpin sections of 91 / 132@101M / 204@150M / 212@50M on Qualify1214 from the grid at L-only loadx
  0.5 and 0.3 — does any sim condition reproduce the car's order (132 slower than 91 in C0 / C1)?
- 21:50 **Sim hairpin sections on Qualify1214 from the grid (n 16)** vs the car (2103 / 2110):
  | | C0 sim (v in / min) | C1 sim (v in / min) | C3 sim (v in) | lap | car C0 / C1 / C3 / lap |
  |---|---|---|---|---|---|
  | 91 L05 | 5.03 (3.87 / 1.19) | 1.85 (3.96 / 1.47) | 1.80 (3.97) | 15.41 | 4.99 / 2.04 / 2.01 / 15.55 |
  | 132@101M L05 | 4.80 (**4.08** / 1.44) | 1.85 (**4.18** / 1.33) | 1.75 (4.06) | 14.98 | **5.37 / 2.25** / 1.95 / 16.2 |
  | 204@150M L05 | 4.74 (3.83 / 1.47) | 1.82 (3.97 / 1.42) | 1.73 (3.99) | 14.91 | - |
  | 212@50M L05 | 4.78 (3.83 / 1.44) | 1.82 (4.04 / 1.40) | 1.73 (4.01) | 14.93 | - |
  | 91 / 132 / 204 / 212 L03 | 5.14 / 5.04 / 4.90 / 4.96 | 1.93 / 1.99 / 1.92 / 1.92 | 1.90 / 1.90 / 1.83 / 1.84 | 15.71 / 15.53 / 15.28 / 15.33 | |
  Reading: 132@101M enters the hairpins 0.2 m/s faster than 91 (late braking) — exactly what costs it on the car, and the sim
  under-penalises it (C0 sim 4.80 vs car 5.37). 204 / 212 enter at 91's speed (C0 3.83 vs 3.87, C1 3.97-4.04 vs 3.96) and gain
  through a higher minimum / exit speed (C0 min 1.44-1.47 vs 1.19) -> they are much less exposed to the car's entry understeer.
  Car-risk screen for finalists: hairpin entry speed <= 91's + 0.1 m/s. Even 91's car C1 / C3 are ~0.2 s slower than sim L05
  (between L05 and L03) -> the car's left braking understeer is a bit harsher than L05.
  Decision: dropped 213 (continue 132@101M: car-slow, fast entries). Queue: 214 (204 recipe from 91, qspec14b, seed 3), 216 =
  continue 204@150M with loadx_brake U[0.3, 1.0] (car-informed harsher end, PLAN section 6 allows other ranges), 215 = sibling of
  212 (continue 204@150M, seed 7).
- 21:45 New passes on Qualify1214: **212@100M** (all 32/32 incl. 91's hard trial, LOWG 31/32, SHIFT 32/32, UNSEEN 93.8 %,
  -2.90..-3.50 s in the car conditions, worst LOWG -2.58 s); **221@50M / 221@75M** (specialist, qspec14s): -3.25..-4.05 s,
  31/32 like 91, LOWG 31 / 30, SHIFT 32/32 (-3.46 / -3.91 s), UNSEEN 92.0 / 91.5 % (= 91: at the edge). 221@25M UNSEEN 91.1 %
  -> fails by one trial. Fresh-seed checks (51) and the hairpin entry screen started for 212@100M, 221@50M, 221@75M.
- 21:55 Hairpin entry screen (sim L05, grid, n 16; 91: C0 / C1 / C3 entry 3.87 / 3.96 / 3.97 m/s, 132@101M 4.08 / 4.18 / 4.06):
  221@75M 3.92 / 4.04 / 4.03 (ok; lap 14.56 s, C0 min 1.62), 221@50M 3.92 / **4.11** / 4.06, 212@100M 3.92 / **4.16** / 4.07
  (C1 entry as fast as 132@101M — the corner where 132 lost 0.21 s on the car), 212@50M 3.83 / 4.04 / 4.01 (ok), 204@150M
  3.83 / 3.97 / 3.99 (ok). -> 212@100M carries a car risk in C1 despite the best sim robustness; 221@75M and 212@50M pass.
- 22:00 The seed-51 hard trial (env 29) that the 204 family loses: a standing start on the main straight at (-2.84, -0.05),
  the car accelerates straight to 5.6 m/s and touches the wall 1.1 s after the start; env 2 starting 0.2 m away finishes, 91
  finishes env 29 -> a noise / car-draw combination at a random standing start, not a corner problem. At the real grid pose
  (GRID) every candidate is 32/32 with both seed sets. 221@50M with seeds 51: 31/32 in the 5 symmetric conditions (env 29),
  L05 32/32, LOWG 31/32 (91: 28), SHIFT 32/32, UNSEEN 92.0 %.
- 22:05 221@100M PASSES: -3.68 s worst (LOWG 29/32 vs 27), -4.1..-4.6 s in the L05 / S conditions, SHIFT 32/32, UNSEEN 92.4 %.
  Housekeeping: 214 had been started twice (21:31 from the queue, again 21:47 because I re-wrote the queue without noticing it
  had already launched) -> killed the 21:47 copy before it wrote a checkpoint (214/adapt/eval50M.pt at 21:46 is from the first
  copy; train_214.log was truncated by the second start, so its 50M eval line is lost). 216 starts in the freed slot.
- 22:00 **Team NEWS 22:05** (pulled 157163f): on the car 132@101M commands lower apex speeds itself (same entry speed) -> my
  sim entry-speed screen does not describe the car; replaced by the team's CAR GATE (realobs14). Results (min command, margin
  vs 91 on 2103 / 2110): 204@150M fail (C0 -0.13, C1 -0.12 on 2103; = team's numbers), 212@50M fail, 212@100M fail (C1 -0.23),
  214@50M fail (-0.07 / -0.06), 221@50M fail (C0 -0.08), 221@75M fail (C0 -0.10), **221@100M PASS** (2103 C0 -0.05 at the edge,
  C1 -0.04, C3 +0.04; 2110 +0.03 / +0.09 / +0.09). Queue: 230 (team's matched control, first), 222 = 221@100M continued on
  qspec14s (1e8, eval 25M, seed 8), 223 = specialist from 204@150M seed 9; dropped 215. 216 (loadx U[0.3, 1.0], qspec14b) and
  214 continue. New tool cargate.sh (runs realobs14 vs 91 on both runs, writes "cargate" lines). Watcher rebuilt from the team's
  new watch_carlogs.sh (UPDATE lines) + Qualify1214 course for new-map sessions.
- 22:05 (clock check: entries 21:50-22:10 above were written with estimated times, ~5-10 min late; from here on they are
  read from the clock.) 221@100M with seeds 51: PASS (worst -3.60 s) -> passes the select gate on both seed sets and the car
  gate. 212@100M seeds 51: 31/32 (one trial). 214@101M: 31/32 like 91, LOWG 28/32, UNSEEN 96.4 %.
- 22:12 214 (204's recipe from 91 on qspec14b, seed 3): select PASS at 50M / 101M / 150M (worst -0.88 / -1.70 / -2.35 s, UNSEEN
  96.9 / 96.4 / 94.2 %) but CAR GATE fail at 101M / 150M (2103 C0 -0.09 / -0.08, 2110 C0 -0.03 / -0.04) -> the recipe is
  reproducible in the sim, and again only the specialist passes the car gate. Queued 224 = specialist (qspec14s) straight from
  91 with our physics (symmetric, plan 5.0), seed 10, eval every 25M (less total drift than the 221 lineage).
- 22:16 216@50M (204@150M continued with loadx_brake U[0.3, 1.0]): select PASS (worst -1.05 s, UNSEEN 97.3 %) but CAR GATE fail
  with the largest margins so far (2103 C0 -0.12, C1 -0.12) -> a harsher braking-understeer range makes the policy MORE cautious
  at the apex, the opposite of what the car gate asks. Stopped 216 at ~60M (slot -> 222). The team's control 230 (loadx 1.0,
  old physics, specialist) tests the same lever from the other side.
- 22:21 **230@25M (team's matched control: specialist from 91, OLD physics loadx 1.0, L-only plan 5.5)**: CAR GATE PASS with
  margin (2103 C0 +0.06, C1 +0.01, C3 +0.01; 2110 +0.00 / +0.01 / +0.01) but select FAIL: LOWG 22/32 (91: 27), UNSEEN 85.7 %,
  pace only ~-0.8 s. -> old physics keeps 91's apex commands but loses low-grip / unseen robustness; the braking-understeer
  physics buys robustness but lowers the apex commands (204 / 212 / 214 / 216 fail the car gate, 216 most). The new-physics
  SPECIALIST (221@100M) is so far the only checkpoint with both.
- 22:27 230@50M: LOWG 20/32, UNSEEN 79.0 % (worse than 25M). Queued 225 = specialist from 204@150M with a MILDER braking
  understeer range loadx_brake U[0.6, 1.0] (between 230's 1.0 and 221's U[0.4, 1.0]): can the specialist keep the robustness
  and get the apex commands back further?
- 22:35 230@75M: LOWG 18/32, UNSEEN 79.0 % (fails; 230 ended). 222@25M (221@100M continued on qspec14s): select PASS (31/32 = 91,
  LOWG 31/32, SHIFT 32/32, UNSEEN 91.5 %), ~-3.6 s. Team NEWS 22:40 / 23:00 pulled (2ae7d49; new flags default off, no RNG change
  when off -> running jobs unaffected, no shell script changed). Queue re-ordered to the team's priorities: 226 = E4 on my
  specialist line (from 221@100M, car-derived hairpin starts car_start_p 0.05, seed 12; paired with 222 = same start without
  E4), 231 = E1 (team's exact command, paired with their 135), then my 224 / 225.
- 22:39 CAR GATE: 222@25M / 50M (221@100M continued) **fail** (2103 C0 -0.10 / -0.12, C1 -0.10 / -0.14) -> 221@100M's pass was at
  the edge and does not survive more training (221 line on 2103 C0: 1.21 / 1.19 / 1.24 / 1.19 / 1.17 at 50 / 75 / 100 / +25 / +50M).
  230 (old physics control) **passes with a growing margin**: @50M C0 +0.07, @75M +0.13 / C1 +0.06, @100M +0.13 / +0.07.
  **Challenge / finding for the team:** the car gate and the LOWG / UNSEEN gates pull in opposite directions through the braking
  understeer physics: loadx 1.0 (230) -> apex commands at / above 91, LOWG 18-22/32, UNSEEN 79-86 %; U[0.4, 1.0] (204 / 212 /
  214 / 222) -> LOWG 28-31/32, UNSEEN 92-97 %, apex commands 0.05-0.15 m/s below 91 on 2103 C0 / C1; U[0.3, 1.0] (216) -> most
  cautious (-0.12 / -0.12). So the braking-understeer training is what teaches the lower apex commands that cost 132 on the car.
  Only the specialist briefly had both (221@100M). Next: 225 (specialist, milder U[0.6, 1.0]) as the compromise; 226 (E4)
  adds the car's own apex states, which may raise the apex commands directly.
- 22:44 222@75M: LOWG 23/32, UNSEEN 90.6 % -> fails (over-specialisation after 175M on the specialist set).
- 22:46 222 ended (100M); 226 (E4) started: '[car starts] 95 states, 67 tracks tagged Q14F*, p 0.05' — the option is active.
- 22:50 222@100M: select PASS (LOWG 29/32, UNSEEN 92.0 %) but car gate fail (2103 C0 -0.07, C1 -0.09); 223@25M car gate fail (2103
  -0.13 / -0.12). **Car-gate nuance (challenge):** the car slow model 132@101M commands LOWER apex speeds than 91 on BOTH runs
  (C1: 2103 -0.14, 2110 -0.05). Our new-physics models are lower only on 2103 (= 91's own trajectory) and HIGHER than 91 on 2110
  (222@100M C1 +0.09 / C3 +0.11, 223@25M C1 +0.14, 221@100M C1 +0.09 / C3 +0.09). Open loop on a model's own run favours that
  model (its recorded states are consistent with its own commands), so a 2103-only shortfall is weaker evidence than 132's
  two-run shortfall. Suggestion: also look at the mean over both runs (222@100M: C0 -0.03, C1 +0.00, C3 +0.07 vs 91; 132@101M:
  +0.01 / -0.10 / -0.01). I still apply the gate as written (each run) for the recommendation.
- 22:53 223@25M: select PASS (LOWG 30/32, UNSEEN 96.9 %), car gate fail. Started autogate.sh: runs the car gate for every new Qualify1214 'sel' checkpoint automatically.
- 23:05 **Car result of 221@100M (team NEWS 23:15, runs 2236 / 2239, Qualify1214):** 91g laps 15.94 / 15.41 / 15.29 / 15.45, C0 4.93
  C1 1.96 C3 1.79; 221@100M laps 15.13 / 18.23 (VESC fault) / 15.50 / 15.65 / 15.89, C0 5.20 C1 2.19 C3 1.78, braking asks 4.1 vs 3.4
  -> 221 not better over 5 laps; loses C0 / C1 like 132; late braking partly transferred (first lap 15.13). Its car gate margin
  was -0.05 (edge) -> the gate pointed the right way. Team tightened the gate: C0 and C1 >= 91 on 2103 and 2110 (no tolerance).
  cargate.sh now writes "cargate2" lines with this rule (C3 reported only); autogate re-runs every Qualify1214 checkpoint.
  Decision: the target is now the car gate first. E4 (car-derived hairpin starts) is the only lever that raised the 2103 apex
  commands of a new-physics model (226@25M: C0 +0.04, C1 -0.03 vs 221@100M -0.05 / -0.04), but on the specialist set its UNSEEN
  fell to 86.2 %. qspec14b also contains 40 Q14F copies -> queued 227 = E4 on qspec14b from 204@150M (p 0.05, seed 13; paired
  with 212 = same start without E4, UNSEEN 94-96 %) and 228 = same with p 0.15 (dose), then 225; dropped 224.
- 23:15 Tightened car gate (cargate2, C0 / C1 >= 91 on 2103 and 2110) over all 25 Qualify1214 checkpoints: PASS only 230@25M and
  230@75M (old physics; they fail LOWG / UNSEEN). Closest new-physics models are the E4 ones: 226@25M C0 +0.04 / C1 -0.03,
  226@50M +0.02 / -0.04, **226@75M -0.02 / +0.01** (2110 all positive; LOWG 29/32, UNSEEN 91.1 % = one trial below 91). 223 (second
  specialist seed) 25-100M: select PASS (UNSEEN up to 97.8 %) but car gate fail (-0.07..-0.13). Car: run 2259 = team's 133@101M,
  also slower than 91 (15.48-16.38 s, C0 5.08, C1 2.23); VESC faults 91 0 / 221 2 / 133 2, all in low-speed braking (duty -0.95)
  -> the new models' harder low-speed braking is a second car-side cost. 226 ended; E4 dose test 228 (p 0.15) is the next hope.
- 23:25 **226@100M (E4 from 221@100M, qspec14s, car_start_p 0.05) passes BOTH**: select (worst -3.93 s = fastest so far, LOWG
  31/32, SHIFT 32/32 -4.89 s, UNSEEN 94.2 %) and the strict car gate (2103 C0 +0.03 / C1 +0.01, 2110 +0.05 / +0.07). Fresh-seed
  check running. 230@100M: car gate PASS, select fail (LOWG 15/32, UNSEEN 73.7 %). 231@25M (E1): LOWG 27/32, UNSEEN 81.7 %.
  Team NEWS 23:30 / 23:40 (pulled): their 135@50M (specialist FROM 91, L-only, plan 5.5) passes the strict gate with margin
  (2103 C0 1.47 / C1 1.10 vs 91 1.29 / 0.98); VESC faults come with low-speed braking at full lock -> tie-breaker "low-speed
  brake events at lock per lap". Decision: re-queued specialists FROM 91 with our physics, first: 229 = + E4 (p 0.05, seed 15),
  224 = without E4 (seed 10); then 228 (E4 p 0.15 on qspec14b), 225.
- 23:33 226@100M fresh seeds (51): PASS (worst -3.85 s) -> passes everything; recommended for the car A/B. 231 (E1) ended.
- 23:43 227 (E4 p 0.05 on qspec14b from 204@150M): select PASS at 25M / 50M (LOWG 30, UNSEEN 93.8 / 92.0 %) but car gate fail
  (2103 C0 -0.13 / -0.11, C1 -0.15 / -0.12) -> E4 at 5 % of the 40 Q14F copies in qspec14b is too diluted (vs 67 copies at
  35 % share in qspec14s for 226). 231@50M (team's E1): car gate fail (2103 C1 -0.16, 2110 C1 -0.08). Running: 229 (specialist
  from 91 + E4), 224 (specialist from 91).
- 00:02 Specialists FROM 91 with our physics: 229 (E4) car gate PASS with margin (25M +0.07 / +0.03, 50M **+0.19 / +0.08** on
  2103) but LOWG 28 / 24 / 23 and UNSEEN 87.1 / 83.0 / 90.2 % (25 / 50 / 75M) -> select fail; 224 (no E4) @25M gate PASS
  (+0.05 / +0.07) but LOWG 18/32, UNSEEN 84.4 %. 227@75M / 100M: gate worse with training (2103 C0 -0.10 / -0.16, C1 -0.19 /
  -0.20). Picture: from 91 = apex commands kept, robustness lost (like 230 / the team's 135); 204 -> 221 line = robust, apex
  commands low; E4 on top of the robust line (226) = the only combination with both. Decision: stopped 228 (E4 on diluted
  qspec14b, 227 got worse with training); queued 232 = 226's recipe with seed 16 (reproducible?) and 233 = same start with
  E4 p 0.10 (dose), then 225.
- 00:05 Team audit commit caa675c pulled (style_check UNSEEN_SEED default 21 = unchanged; realobs14 3 decimals; 2126 replay).
  NEWS 23:50 OVERNIGHT PLAN followed where my data does not contradict it: queued 234 = independent-seed twin of the team's 135
  (specialist from 91, L-only, plan 5.5, U[0.4, 1.0], seed 18) and 235 = 234 + E4 (= 136 recipe, seed 18); 222 / 223 had already
  ended; 230 and 231 done. **Where my evidence differs:** the plan drops the 204 -> 221 line because 221@100M lost on the car,
  but 226@100M (that line + E4) passes the strict gate and every select gate with both seed sets, so its replicas 232 (running)
  and 233 stay queued. Specialists from 91 with our physics (224, 229) and the old-physics 230 pass the car gate but fail
  LOWG / UNSEEN in my selection -> I am evaluating the team's 135@25 / 50 / 75M with select.sh to check the same on their line.
  cargate.sh = morning gate (cargate3): unrounded C0 / C1 >= 91 and C3 >= 91 - 0.05 on 2103 and 2110; 2126 reported as info.
- 00:12 Morning gate (cargate3, unrounded, C3 tolerance, 2126 info) over all checkpoints: PASS = 226@100M (2103 +0.035 / +0.006 / +0.025, 2110 +0.047 / +0.073 / +0.104, 2126 -0.006 / +0.006 / +0.032), 229@25/50/75M (2103 C0 up to +0.195, 2126 +0.135), 224@25M, 230@75M; 230@25M / 100M now fail by 0.001-0.002 on 2110. Of these only 226@100M passes the select gates (229 / 224 / 230: LOWG 15-28, UNSEEN 74-90 %). 224@50M: LOWG 19/32, UNSEEN 88.4 %.
- 00:15 **Team's 135@50M in my selection: LOWG 13/32 (91: 27), UNSEEN 69.6 % (91: 91.5 %)** -> fails the hard completion gates
  badly, although its car gate is excellent (2103 C0 +0.184 / C1 +0.121, 2126 +0.071 / +0.115). Pace -1.55..-1.95 s. 224@75M:
  LOWG 21, UNSEEN 78.6 %.
  **Challenge to NEWS 00:30 "all new runs from 91@250M":** in my selection every specialist started from 91 fails the HARD
  completion gates — 135@50M LOWG 13 / UNSEEN 69.6, 224 LOWG 18-21 / 78-88 %, 229 (E4) 23-28 / 83-90 %, 230 15-22 / 74-86 % —
  while passing the car gate. The only checkpoint passing completion (both seed sets) AND the car gate is 226@100M, whose
  parent line (204@150M = 91 + 150M of the new physics on the general set) supplies the robustness and E4 the apex commands.
  So I split the GPU: the team's breadth runs from 91 (234 = 135 twin running, 235 = +E4) AND more seeds of the 226 recipe
  from robust parents: 232 (running), 233 (E4 p 0.10), 236 = specialist + E4 directly from 204@150M, 237 = specialist + E4 from
  214@150M (91 -> 150M general new physics, i.e. a 91-lineage robust parent), then 225.
  GPU: 2 runs = 93-95 % utilisation; a third 16384-env run does not fit (12 GB each, 32.6 GB card), so I keep 2 + >= 4 queued.
- 00:23 Tie-breaker "low-speed brake events at lock per lap" (NEWS 23:40) measured in the sim (tools/lap5_traj_lock.py +
  lockbrake.py: decel > 2 m/s^2, |steer| >= 0.9 lock, v < 3 m/s; L05_b53 from the grid, 16 x 5 laps): 91 6.69, 226@100M 6.50,
  229@50M 6.52, 135@50M 6.76, 221@100M 6.41, 132@101M 6.22 per lap -> no separation (132, the car's worst for faults, is lowest),
  so the sim version of this metric cannot rank candidates; it would need car logs.
- 00:30 Team NEWS 01:10 / 01:20 (their clock): 226@100M named first candidate for the morning car A/B (with their 135@50M);
  division of work: 5090 = B1, A2 pilot, independent E4 / E1 seeds from 91, the 226 line; 5060 = half-lr continuations of 135 / 136.
  Done: TO_TEAM section (pushed a4735b0); B1 = 238 queued (qspec14h, 50 % Q14 within the real family, = 226 recipe and seed);
  A2 deferred (preview observation change needs car-side parity; reason in TO_TEAM). 135@75M: LOWG 16/32, UNSEEN 77.2 %.
- 00:34 232 (226 recipe, seed 16): 50M / 75M select PASS (-3.58 / -3.60 s, LOWG 29 / 31, UNSEEN 92.0 / 92.4 %), car gate 2103 C0 -0.006 (50M) / C0 -0.013, C1 -0.006 (75M), 2110 all positive -> E4 on the 221 line reproduces, with margins around zero; 232@50M is admissible under the team's 00:30 rule (one corner within -0.05, pace gain > 1 s). Fresh-seed check started for both. 234@25M (135 twin): LOWG 27, UNSEEN 90.2 % (fail), gate 2103 C1 -0.033.
- 00:45 Team NEWS 01:40 / 02:20 (their clock) pulled: 135@50M out (their select agrees), 226@100M lead, S1 main line, S2 = full RMA
  round in parallel until 08:30. S2 = IDX 240 via s2_rma.sh, queued first (queue_5090.sh now counts the S2 pipeline as one slot
  and accepts 'S2||||IDX=240' lines; restarted). Teacher warm start = 91@250M (89@300M not available here).
- 00:43 232@100M: car gate PASS (2103 +0.034 / +0.008, 2110 +0.004 / +0.114) but UNSEEN 87.9 % -> select fail; 232@50M seeds 51: LOWG 31/32, UNSEEN 92.0 %. S2 (240) teacher phase started 00:42 ('[teacher] continuing from 91@250M', 1e9 steps, eval 1e8, E4 on).
- 00:48 234 (135 twin, seed 18): 75M select PASS (-1.65 s, LOWG 31, UNSEEN 94.2 %) but car gate fail (2103 C1 -0.081, 2126 C1 -0.081); 25M / 50M fail UNSEEN (90.2 / 89.7 %) -> the from-91 recipe varies strongly with the seed (team's 135: gate pass / completion fail at 50M).
- 01:02 233 (E4 p 0.10 from 221@100M): LOWG 21 / 16 / 11 of 32 and UNSEEN 84.4 / 83.5 / 78.1 % at 25 / 50 / 75M, SHIFT 30/32 at 75M; car gate 2103 C1 -0.04..-0.07 -> doubling E4 destroys robustness; p 0.05 is the right dose. 234@100M: LOWG 31, UNSEEN 93.8 %, car gate fail (2103 C1 -0.047, 2110 C0 -0.034). 238 (B1) starts in the freed slot.
- 01:36 238 (B1: 226 recipe, same seed, Qualify1214 50 % of the real family): car gate PASS at 50M / 75M with larger margins than 226 (2103 C0 +0.084 / +0.045, 2126 +0.062 / +0.026) but LOWG 24 / 19 / 21 and UNSEEN 85.7 / 81.7 / 87.9 % at 25 / 50 / 75M (226 same seed: LOWG 27 / 25 / 29, UNSEEN 86.2 / 87.1 / 91.1 %) -> a higher course share buys apex commands and costs robustness, the same trade-off again; 238@100M pending (226 recovered at 100M).
- 02:18 238@100M fresh seeds (51): PASS (worst -3.10 s, LOWG 30/32, SHIFT 32/32) -> 238@100M passes everything (select x2 + car gate), like 226@100M. 236@100M: LOWG 29, UNSEEN 90.6 % (fail), car gate fail (2103 C1 -0.068). Team NEWS 02:15 / 02:50 pulled: evaluating their 137@38M / 49M (select seeds 41 + 51, car gate); recorded-command open-loop replay (GPT r43 test) running on runs 2103 / 2236 / 2126 / 2239 under old (1210 j0), current (sym 0.5) and FLB physics (tools/openloop_rec.py; drive.csv commands).
- 02:30 **Physics correction adopted (NEWS 02:20-02:50, 3-way agreement):** the sim spins at full lock for loadx_brake >= 0.7, and our
  training range U[0.4, 1.0] spent most episodes there. Actions: (1) S2 restarted as **241** on loadx U[0.0, 0.4] (240 stopped at
  teacher 601M), stop 14:00, teacher 1.3e9 -> student 3e8 -> adapt 4e8. (2) Queue rebuilt on loadx U[0.0, 0.4] (E4 5 %, qspec14s,
  plan 5.0, 1e8, eval 25M): 242 from 238@100M, 243 from 221@100M, 245 from 226@100M (other seed than the team's 139), 244 from
  204@150M, 246 = FLB arm (front_fc_brake U[0.3, 0.6]) from 226@100M; dropped the old-physics 235 / 237 / 225 (235 had already
  started at 02:26 from the old queue and was stopped). 239 (FLB on U[0.4, 1.0]) finishes as is. (3) New selection set
  select_x.sh / rank_x.py: XS02r42 (loadx 0.2 both sides, main pace), XS00r42, XS04r42, XS02F (+FLB 0.5), XLOWG02, XGRID02;
  running on 91, 226, 238, 221, 137@49M, 132, 135@50M (221 / 132 = the car-slow references: does the new set rank them behind
  91?). New checkpoints of 239 / 241-246 get both select.sh and select_x.sh automatically (autox.sh). lap5_check.py now also
  reads FRONT_FC_BRAKE (no change when unset).
