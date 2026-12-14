# Debate brief: how to train the QUALIFYING model (F1TENTH-style 1/10 car, RL policy)

You are a peer reviewer debating with another AI (Claude) who runs the training. Goal: agree on the best training plan for
tomorrow's qualifying. Be concrete and critical; challenge assumptions with numbers. You may READ files (read-only) to check
claims. Do not start any training or modify files.

## Competition
- Qualifying Tue 12/15 15:30: 5 laps from a standing start, forward direction, 3 attempts, best counts; crash = scored by
  waypoints passed. Models may be swapped between attempts. Seeding matters (1st vs 8th in the H2H bracket).
- Car test window: tomorrow morning (~2-4 short sessions of 5 laps). GPU: one RTX-class GPU, one 1.5e8-step run ~ 2h20.
- Now 18:20 Mon. Runs possible before the morning: ~5 (sequential).

## Car / hardware (measured)
- Rear-wheel drive, front steering, VESC speed control (PID, Kd just lowered 0.0002 -> 0.00015: 0 faults in 21 laps since).
- Motor current limit 30 A (user rule: never raise protection/current limits). On straights the current sits at 30 A,
  real accel 4.0-4.6 m/s^2 (2.5-6 m/s).
- Steering: command +-0.5 rad maps to the full servo range (0..1) -> already at the hardware limit. Wheel angle ~0.44 L / 0.40 R.
- Braking (rear only): straight braking events show wheel decel 5.3-5.7 m/s^2 with the same wheel-vs-localization distance
  ratio as gentle braking (no extra slip); slip appears ~6.5 (slew 12 run). Fully locked stop from 8 m/s (TELEOP 's') is
  <= 4 m/s^2 and loses steering (run 1703). The policy (model 91) itself asks only 3.7-4.3 m/s^2 when braking from 8.3 m/s.
- Car speed command post-processing: speed_slew_down (6 default; 9 = config b9, fastest today, 15.45 s best lap on new tires,
  0 faults; 12 no better), slew_up 6, below 2.5 m/s the command may drop at most 3 m/s per s (gentle filter, VESC faults at
  low-speed drive->brake switches: 4.6 % sharp vs 0.5 % gentle).
- Low speed (<2 m/s): pull-away judders; time below 2 m/s per lap 1.7 s (lap 1) rising to 4 s (lap 20).
- Within a session laps get slower: 14.5 -> 16.7 s over 20 laps (old tires), also on new tires 15.5 -> 17.1 over 10.
  Not: voltage (16.1 -> 15.7 V, straight accel same), motor power (30 A, same accel), software rates (37.5 Hz steady),
  servo angle at low speed (same radius), the policy's own decision on same observations (replay: commands the same).
  What changes: full-lock radius WHILE BRAKING grows (~0.95 -> 1.2-1.3 m), lock time per lap 5.1 -> 7.7 s, car runs
  wider at the left-hairpin apex. Suspected heat (tire/servo); user is checking temperatures. NOT to be modeled in sim
  (user decision: find the cause instead).
- New tires today: first sessions slightly lower front response (yaw/kinematic 0.47 -> 0.42), user believes they'll be better.

## Course (Qualify1213, 54.5 m lap) and where time goes
Race line: MLTS min-time with per-side curvature limit (left R 0.86, right R 0.95), plan apex 2.46 m/s, plan lap 13.35 s.
Sections (corners = plan speed < 4 m/s). Times in s, laps 2-6 median:

| section | plan | sim 91 (old sim) | car 1427 (91g, best, fresh) | car 1522 (91g, 21 laps, laps 2-6) | car 1636 (b9, new tires) |
|---|---|---|---|---|---|
| C0 S-hairpin after main straight (L-R-L, right R~1.0) | 3.79 | 4.32 | 4.36 | 4.73 | 4.82 |
| S0 straight | 2.34 | 2.31 | 2.39 | 2.37 | 2.39 |
| C1 left hairpin (top) | 1.55 | 1.67 | 1.94 | 1.99 | 2.08 |
| C2 right S (middle) | 1.57 | 1.75 | 1.70 | 1.74 | 1.84 |
| C3 left hairpin (bottom) | 1.55 | 1.65 | 1.78 | 1.91 | 2.13 |
| S3 main straight | 2.26 | 2.30 | 2.25 | 2.17 | 2.37 |
| lap | 13.35 | 14.30 | 14.69 | 15.16 | 15.87 |
Car min speeds in C1/C3 1.1-1.4 m/s (judder zone), sim 1.8-2.1.

## Sim-to-real findings today
- Old sim (91's training sim): braking load transfer (a*h, h=0.074) loads the front -> sim car ROTATES under braking at full
  lock (radius 0.19/0.36/0.81 m at 1.2-1.8/1.8-2.5/2.5-3.3 m/s) while the car's radius GROWS (0.86-0.96/0.98-1.12/1.24-1.57).
  The policy learned "brake into the hairpin and it turns", on the car it runs wide and nearly stops.
- Section sweep of model 91 in the car-matched eval sim with LOADX settings (n=8, laps 2-5):
  - loadx_brake 1 (old): C0 4.34 C1 1.68 C2 1.75 C3 1.64, lap 14.29 (too fast in LEFT hairpins)
  - loadx_brake 0 both sides, acc 0.55 (run 131's training sim): C0 5.45 C2 2.18 ..., lap 16.5 (far too slow)
  - loadx 0.5 LEFT turns only, acc 1.0: C0 4.72 C1 1.85 C2 1.73 C3 1.89, lap 15.14 (car 1522: 15.16) <- best match
  - loadx 0.7 both, acc 0.8: lap 14.87 (C2 1.88 too slow)
- Run 131 (trained with loadx 0 both sides): new-course generalisation collapsed (95 % -> 62-80 %), real-entry hairpin
  commands not better than 91 -> rejected.

## Current plan (running)
- 132 (started 17:40, from 91@250M, 1.5e8 steps, adapt phase of RMA; base policy + history-encoder phi):
  car-matched sim (loadx LEFT-only, per-episode U[0.4, 0.8], acc 1.0) + late braking (preview plan a_brake 4.5 -> 5.5,
  sim a_brake range 3.8-6.5 nom 5.0 -> 4.0-6.5 nom 5.5, slew_down 6 -> 9) + gentle low-speed filter in the sim + new course
  Qualify1213 x40 (12.8 % of the real family). Rewards / exploration / grip (csf 0.60-0.95) = model 91's.
- 133 (after 132): same + a wider race line on Qualify1213 ("k100": MLTS with curvature limit left 1.00 / right 0.91 ->
  min R 0.91 / 1.06 m, plan apex 2.64 m/s, plan lap 13.29 s, wall clearance 0.25 m like the current line), seed 29.
  Zero-shot 91 on k100 = same lap as on the old line (in the harsh sim).
- Selection: 5 laps standing start in the car-matched sim (left-only 0.5, a_brake 5.3, slew 9) + low-grip sim,
  closed-loop replay of real hairpin entries, completion on unseen courses (must not drop vs 91). Then car A/B tomorrow morning
  vs 91g_b9 (current car best).

## Rejected (with reasons)
- Locked-wheel braking / drift: car loses steering, stops worse (1703). Power oversteer: 30 A cannot spin the rear (exit radius grows).
- Low-speed cost, VESC fault model, wider low-grip range (0.40-0.95): made models cautious on the car (111, 124 tests); user rejected.
- Cap above 8 m/s: ~1 s/lap at cap, est. gain < 0.05 s/lap; action range maps to max 8.
- Modeling in-session degradation (run 130): user rejected.

## Key files (read-only)
- Car logs: /home/daehyeok/projects/ad_carnext/logs/run_1214_*_extracted/driving.csv (columns t, mode, cmd_speed, cmd_steer,
  agent_speed, agent_steer, odom_speed, erpm, motor_current, battery_v, loc_x, loc_y, loc_yaw, loc_valid)
- Course + line: /home/daehyeok/projects/ad_carnext/src/f1tenth/installation/maps_real/Qualify1213_l1207.npz (and _k100)
- Sim: /home/daehyeok/projects/ad_h2h/src/f1tenth/utils/gpu_sim.py (_dyn, integrate, LOADX_*), train_ppo_s2r.py (rewards)
- Training sim override: /home/daehyeok/projects/ad_h2h/src/f1tenth/configs/task/sim_override_1214_brake.yaml
- Section scripts: /tmp/claude-1000/s/822700645467/scratchpad/segs.py, segs_sim.py, corner.py
- Run log: /home/daehyeok/projects/ad_rmasim/src/f1tenth/results/rma_main1205/runs.log ; cmd_132.sh

## Questions for you
1. What is wrong or risky in the current plan (132/133)? Anything that could make the car slower or less robust?
2. Is "left-only braking understeer" a sound sim fix, or is there a better physical explanation of the section data
   (e.g. steering asymmetry, servo rate under load, per-side grip csf_scale_left) we should model instead?
3. Late braking: is plan a_brake 5.5 / sim 4.0-6.5 / slew 9 the right size? Risk of overshooting hairpins on the car?
4. Race line: keep the current line, the wider k100 line, or something else (e.g. speed-dependent curvature table)?
5. What would you do differently with ~5 runs before the morning car test to maximize the chance of a faster qualifier
   that still finishes 5 laps with very high probability? Give a ranked plan.
Answer in English, structured, max ~900 words. State numbers and which file/evidence supports each point.
