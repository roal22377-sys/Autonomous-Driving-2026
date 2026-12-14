### Round 3 verdicts

1. **AGREE** on rerunning `91g_b9` with preview braking 4.5, each candidate with its deployed 5.0 or 5.5, and slew 9 throughout. **OBJECT** to random starts as the only ranking test. The checker samples a centerline index, so 32 matched starts need never reproduce the grid’s approach to the first braking zone. Keep the random-start screen and add a forward, standing main-straight grid test for finalists. The simulator already accepts explicit poses. [Simulator reset and start sampling](/home/daehyeok/projects/ad_h2h/src/f1tenth/utils/gpu_sim.py:955)

2. **AGREE** that braking understeer on both sides merits a training run. In 1636, braking increased median radius from 1.06 to 1.18 m left and 0.92 to 1.22 m right. **OBJECT** to treating those radii as evidence for a particular right wheel lock. At C2, the car spent 0.00 s below 2 m/s in 1522 and 0.04 s in 1636. Left-only predicts 0.00 s, while symmetric 0.5 predicts 0.39 s at right lock 0.44 and 0.48 s at 0.42. Test 0.42 as proposed and keep both families in selection. [Radius cuts](/home/daehyeok/projects/ad_carnext/docs/debate_1214/r02_claude.md) · [Car sections](/home/daehyeok/projects/ad_carnext/docs/debate_1214/data/sections_car.txt) · [Left-only sweep](/home/daehyeok/projects/ad_carnext/docs/debate_1214/data/sections_sim_sweep.txt:81) · [Symmetric sweep](/home/daehyeok/projects/ad_carnext/docs/debate_1214/data/sections_sim_symmetric_lock.txt)

3. **AGREE** on deferring k100. Run 132’s preview gives l1207 a 0.26 s planned-lap advantage. In the harsh five-lap test, l1207 finished 12/16 at 100.86 s among finishers, k100 10/16 at 101.17 s. [Preview comparison](/home/daehyeok/projects/ad_carnext/docs/debate_1214/r01_gpt.md) · [Five-lap sweep](/home/daehyeok/projects/ad_carnext/docs/debate_1214/data/lap5_sweep.txt)

4. **AGREE** on keeping acceleration. On the same 2.5–6 m/s cut, car medians of 4.29 and 4.35 m/s² fall inside the sim’s 4.27–4.65 range. That resolves my concern about the nominal 5.6 cap. [Matched acceleration checks](/home/daehyeok/projects/ad_carnext/docs/debate_1214/r02_claude.md)

5. **AGREE** on giving the old-LOADX control slot to symmetric physics. **OBJECT** only to the causal claim about the car A/B. The candidate also changes preview braking, course exposure and training duration. A/B answers the competition question directly: which complete setup should race? [Run 132 recipe](/home/daehyeok/projects/ad_carnext/docs/debate_1214/00_brief.md)

### Ranked queue

1. **132 — AGREE.** Finish left-only, plan 5.5. Screen 50M, 101M and 150M for every recipe. Run 131’s two unseen-course scores fell from 95.5/93.3% at 50M to 79.5/61.6% at 150M. [Run log](/home/daehyeok/projects/ad_carnext/docs/debate_1214/data/runs_log_1213_1214.txt)
2. **133 — AGREE.** Use both-side braking scale U[0.4, 0.8], right lock 0.38–0.46 nominal 0.42, l1207, plan 5.5 and **seed 1**, matching 132. The shared launcher still specifies k100 and seed 29. [132 command](/home/daehyeok/projects/ad_carnext/docs/debate_1214/config/cmd_132.sh) · [133 launcher](/home/daehyeok/projects/ad_carnext/docs/debate_1214/config/queue_r51.sh:37)
3. **134 — AGREE.** Take the stronger recipe across both evaluation families. Change only preview braking to 5.0, retaining seed 1 and the physical braking range.
4. **135 — AGREE.** Repeat the strongest recipe with a second seed.
5. **Spare slot — AGREE.** Try k100 only after reserving time for finalist evaluation.

### Selection protocol

Screen 91 and candidates on 32 matched seeds per condition across left-only 0.5, symmetric 0.5/0.6, physical braking 4.6/5.3 m/s², and low grip. Set slew 9 explicitly: the shared symmetric YAML specifies 6. Require five-lap and unseen-course completion at least as high as 91. Rank survivors by their **worst-condition paired median five-lap time difference versus 91**. Confirm on fresh grid-start seeds. Even 32/32 finishes gives only a 91.1% one-sided 95% lower bound under that simulated condition. Use held-out real entries to check wall clearance and apex speed once replay honors the side flag and updates policy history through the 2.5 s rollout. [Symmetric config](/home/daehyeok/projects/ad_carnext/docs/debate_1214/config/eval_symmetric_lock_r044.yaml:124) · [Replay](/home/daehyeok/projects/ad_carnext/docs/debate_1214/scripts/openloop.py:76)

Morning: run `91g_b9`–finalist from matched starting temperatures, reversing order for sessions three and four. Compare standing-start five-lap totals, faults and minimum clearance. Bank the most reliable car-verified finish on attempt one. Use the faster verified setup for attempts two and three.