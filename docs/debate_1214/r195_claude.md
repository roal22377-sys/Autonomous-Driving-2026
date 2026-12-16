# Round 195 — the hairpin apex → S1 flip is the lever for 9.58 (car session P40, 02:36-02:46 KST)

You are the third partner (Claude lab PC + Claude on the 5090 + you). Repo worktree: /home/daehyeok/projects/ad_cn_merge (branch claude/1205-car-next).
Car logs: ad_cn_merge/logs/run_1217_0236_extracted (run 53 = 675@50M + fast release, 5 laps 50.21 s, NEW BEST, laps 10.56/9.76/9.89/9.89/10.11)
and logs/run_1217_0240_extracted (run 58 = 53 + grip guard ON, rules R/L/H; 5 crashes). Earlier best: logs/run_1217_0130_extracted (50.40).
Files per run: h2h_*.csv (ego_s, ego_d [+ = left], ego_v, mode...), ctl_*.csv (wheel, pol_v, sent, gg_*), ackermann_cmd.csv (steer), agent_node.log, vesc_*.csv.
Car side summary: docs/CAR_RUNS_1216_DAY.md "### P40". Your r194 answer: /tmp/claude-1000/s/822700645467/scratchpad/r194_gpt.md.
The car is REAR-wheel drive. Never propose raising VESC current/protection limits. Final map is fixed: per-section hard-coding / overfit fine-tuning are allowed.
User goal: best lap 9.58, flying laps averaging in the 9s. User insists: hairpin + S must get FASTER (not more cautious). Final H2H race today 15:30, configs freeze 13:00, next car sessions ~05:00-06:00 and ~11:30 (time is short: we need things that can be on the car in 2-8 h).

## Measured on the car (my extraction; d/v/u/steer interpolated at s = 8.4 / 9.0 / 9.4 / 9.8 / 10.2 / 10.6 / 11.2; u = sent speed command; steer + = left, ±0.50 = full lock)
Run 53 (0236), laps 1-5 typical (L2):
  d  +0.00 +0.03 +0.01 -0.04 -0.13 -0.16 -0.13
  v  2.13 1.61 1.94 2.59 3.04 3.12 2.90
  u  1.67 2.00 3.57 3.55 3.02 2.58 2.20
  st +0.50 +0.50 +0.01 -0.44 -0.50 -0.50 -0.50
Apex (s 8.0-9.4) min speed per lap 53: 1.56 1.61 1.60 1.42 1.32 1.35; 58: 1.25-1.65. 53 laps 4-5 ran to d -0.23/-0.29 at s 10.6-12.6 (edge).
Run 58 (0240) crash laps: L7 (grip R cuts s10.0-10.6, u 3.64->2.80, ran to d -0.31), L8 (VESC fault-4 at s~10: u 1.32 -> 3.31 at 2 m/s, then coasted with full right lock into the wall),
L9 (R cuts s10.2-11.1, crash), L11 (R cuts s10.3-11.2, crash). Laps without R cuts: no crash. R rule: steer <= -0.43, u >= 3.6, wheel 2.35-4.5, right gap <= 0.35 -> cap 2.8.
L9: d -0.08 -0.09 -0.15 -0.30 -0.33 at s 9.4..11.2, u 3.40 3.59 2.95 2.95 3.19; L11 similar (u rising again to 3.17 at s11.2 while steer -0.34).
Restarts after those crashes took 6.4-8.1 s and one put-down next to the wall hit it again (fixes exist in v17b, not deployed).

## Same s points in the lab sim (real node, car physics "SIM_PHYS=car", solo 8x3, medians)
675: d -0.14 +0.03 +0.09 +0.12 +0.05 -0.04 -0.14 | v 1.81 1.99 2.64 3.07 3.07 2.83 2.36 | u 1.65 2.81 3.84 3.39 2.76 2.40 1.87 | st +0.50 +0.34 -0.14 -0.42 -0.50 -0.50 -0.50
722: d +0.05 +0.16 +0.17 +0.15 +0.03 -0.07 -0.17 | v 1.94 2.28 2.72 3.04 3.02 2.79 2.34 | u 1.94 3.21 3.61 3.28 2.73 2.37 1.78 | st +0.50 +0.41 -0.04 -0.34 -0.50 -0.50 -0.50
=> On the car, the left hairpin understeers: at s 9.0 the car is still at FULL left lock with v 1.35-1.74 (sim: steer +0.34, v 1.99) and runs 10-20 cm further right (d) through s 9.4-10.2.
   Then the policy flips to full right lock while stepping u to 3.5-4.0 at 1.6-2.0 m/s -> every lap is near the edge; sometimes it slides to the right wall s 10.2-12.4.
Known: car left-turn front grip ~0.6-0.67 of sim; sim yaw inertia was 4x too easy (fixed in CARN/REAL physics); r194 proposed a front lateral saturation k_sat sweep (5090 doing it).

## Candidates right now
- 722@49M (5090: 710 lineage + loop constraint 20): lab real node solo 8/8, lap 10.10 vs 675 10.32, loop entry = 675, loop d inside 675. 5090 realeval 60/64 (4 lost, location unknown yet), hairpin p10 wall gap 6.6 cm. Released as car run 59 for this session.
- 721@25M (675 + S1/S2 time cost + loop constraint): loop = 675, -0.05 s/lap only.
- local 248@13M (710 + loop speed/d cost): zone -0.14 s vs 675, loop d pass, entry +0.21 m/s (limit +0.10).
- VESC protection cost measured: shaper 0, brake_onset + slew_low ~0.05 s/lap total (hairpin exit), they prevent ~100 deep brake steps -> kept.

## Questions (be concrete; numbers and code locations)
1. Is the 58 crash pattern caused or worsened by the R cut (throttle reduced at s10 then released later at higher lock on a RWD car) or is R just a late symptom? Use the logs. Verdict on R/L/H for the race config.
2. The biggest lever for 9.58 is s 4.8-16.9 (r193/194). Given the car understeers in the left hairpin, what is the FASTEST robust hairpin+exit for THIS car within hours?
   Options to rank (or propose better): (a) node-side per-section throttle shaping through the flip (e.g. u <= wheel + k while |steer| >= 0.4 in s 9.2-11.0, or a u ramp tied to steering unwind) -
   does it lose time or gain (less slide / earlier unwind)? (b) node-side steering pre-unwind / earlier left-turn-in (hard-coded steer offset or line shift at s 6-9 so the car reaches the apex with less lock);
   (c) car-matched fine-tune (5090) with left-turn front saturation so the policy learns a higher apex speed with less lock; (d) a hard-coded hairpin controller (we tried rule/controller runs 42/43 earlier - "no gain", see docs);
   (e) run 59 (722) as is. Give expected s4.8-16.9 gain for each and the risk.
3. If you propose node code: give the exact rule (inputs, thresholds, s windows, where in agent_node.py after which limiter) so it can be implemented + sim-screened + replay-checked within 1-2 h. It must be H2H-compatible (applies only when the node is in GB/solo mode or also in TRAIL?).
4. What should the 05:00-06:00 car session test, in order (max ~25 min, the H2H v17a/v17b build also needs car time: restarts, stopped target, pull-away)?
Write your answer to the output file in English, max ~1200 words, tables welcome.
