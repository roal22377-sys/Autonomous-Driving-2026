# Round 197 — the hairpin (x≈15-16, s 4.8-16.8) is where the lap time goes. What is the fastest SAFE way through on THIS car, and how do we get a model that does it by ~11:00?

You are the third partner (Claude lab PC + Claude on the 5090 + you). Repo: /home/daehyeok/projects/ad_cn_merge (branch claude/1205-car-next).
Car logs: logs/run_1217_0236_extracted (53 = 675, 5 laps 50.21 s), logs/run_1217_0130_extracted (53), logs/run_1217_0352_extracted (730, best lap 9.72),
logs/run_1217_0358_extracted (60 = node apex floor u>=1.6 at s 8.2-9.6), logs/run_1217_0442_extracted (53, low pack). h2h_*.csv has ego_s/ego_d/ego_v (wheel), pose; ctl_*.csv has sent cmd;
ackermann_cmd.csv steering. Course: src/f1tenth/installation/maps_real/Final1216L_l1207.npz (raceline, raceline_v). Previous rounds docs/debate_1214/r195_gpt.md, r196_gpt.md.
Goal: best lap 9.58 s, 5 laps < 50 s. Now: 53 flying ~9.76-10.1, 5 laps 50.21.

Facts (car, medians):
- time per 0.8 m bin vs plan (raceline_v): s 5.6-6.4 0.164 plan / 0.206 car(53) / 0.218 (730); 6.4-7.2 0.199/0.235/0.199; 8.0-8.8 0.284/0.354/0.305;
  **8.8-9.6 0.271 / 0.541 / 0.479**; 9.6-10.4 0.228/0.264/0.291; 14.4-15.2 0.280/0.338/0.325; 15.2-16.0 0.234/0.277/0.248; total s 4.8-16.8 3.505/3.930/3.859.
- 53 apex at s 8.0/8.4/8.8/9.2/9.6/10.0: v 2.35 2.12 1.70 1.52 2.22 2.78 | cmd 1.92 1.74 1.44 2.81 3.76 3.33 | steer +0.50 +0.50 +0.50 +0.31 -0.24 -0.49 (0.50 = full lock) | d ~0.
- 60 (cmd floored at 1.6 at the apex): same v (1.72/1.55) but runs 0.13-0.17 m WIDE at s 8.8-9.2 -> the car cannot carry more speed at full lock steady-state.
- Full-lock radius vs speed (PF curvature, maybe biased wide): left 0.77 m (0.5-1.5 m/s), 1.05 (1.5-2), 1.16 (2-2.5), 1.37 (2.5-3.2). Line apex R 0.84 m; max-radius line with
  0.3 m wall margin gives only 0.95 m. Steering left/right full-lock wheel angle checked equal by the user. Car is REAR-wheel drive (motor brakes the rear only).
- Rear wheel spin at the hairpin exit precedes the S1 crashes (r195). VESC fault-4 (motor cut ~1.5 s) happens on drive->brake transitions at 2-3.4 m/s and in deep low-speed braking;
  the node has a brake shaper; user rule: guards must not cost lap time, never raise VESC limits.
- A senior team (same car type) does ~13.65 s on its course with a "V profile": late hard braking, low apex, no coasting, and the car ROTATES below the steady radius in hairpins
  (trail-braking); our car logs never show rotation (we brake early, coast to 1.5 m/s at full lock).
- Sim: gpu_sim has braking load transfer LOADX_BRAKE x h 0.074 m but runs it at 0.2-0.4 (weak). The 5090 will fit LOADX_BRAKE 0.2->1.0 and a front saturation k_sat to the car hairpin table.
  The 5090 has 2 GPU training slots (~10 min per 49M-step fine-tune) and is now training safety fine-tunes 746/747/748 from 738/735/675.

Questions (numbers, ranked, concrete):
1. From the logs: is there evidence the car can rotate (yaw rate above v/R_steady) at all, e.g. under braking at turn-in on any pass? Which passes of s 7-10 were fastest and what did they do differently
   (brake point, speed at turn-in, steer timing, throttle at apex)? Give the best-pass profile as a target.
2. Is trail braking compatible with VESC fault-4 (braking at 2-3.4 m/s)? If braking must end above 3.4 m/s, what profile is fastest (e.g. brake hard to ~3.5, coast/steer, earliest throttle)?
3. Which lever gives the most of the 0.27 s in bin s 8.8-9.6: (a) physics-fit + fine-tune, (b) node-side hard-coded hairpin speed/steer profile (allowed on the final map), (c) line change, (d) other?
   If (b): give the exact profile (s -> speed cap/floor, steer timing) from the best car passes, and the risk.
4. Plan for the next 6 hours to reach 9.58 / < 50 s with two car sessions left; what to test first.
Write the answer to the output file in English, max ~1100 words.
