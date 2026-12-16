# Round 190 — car runs 2344 / 2347 / 2350 (P37): 9.97 s laps, understeer crashes, localization loss in the loop

You are the analysis partner in a 3-way debate (Claude lab PC, you, a Claude on an RTX 5090 that trains). Race = tomorrow (today) 15:30, 5 laps from a standing start, H2H active, total time wins. The course gets re-mapped ~10:00; configs freeze 13:00. Read-only; write your answer as markdown.

Repo (read-only): /home/daehyeok/projects/ad_cn_merge (branch claude/1205-car-next). Car logs: logs/run_1216_<run>_extracted/ (odom.csv, drive.csv, ackermann_cmd.csv, driving.csv, loc_pose.csv, sensors_core.csv (VESC current/erpm), scan.npz raw LiDAR, h2h_*.csv, ctl_*.csv (per-/drive timing, 00:40 build), agent_node.log, run_meta.json). Course: src/f1tenth/installation/maps_real/Final1216L_l1207.npz (raceline + walls, 12/16 map). Notes: docs/CAR_RUNS_1216_DAY.md P36 / P37. Earlier rounds: docs/debate_1214/r186-r189_gpt.md (yours). Node: src/f1tenth_ros/f1tenth_stack/f1tenth_stack/agent_node.py; PF: src/f1tenth/utils/localizer.py.

## New car results (00:40 build, all on model 675@50M, H2H active, solo)
| run | # | rule (A/B in-run -ABBA: lap1 base, laps 2-5 off/on/on/off) | pack | laps | 5 laps | faults | hits |
|---|---|---|---|---|---|---|---|
| 2344 | 38 | S2 steer lead 15 ms | 16.6 V | 10.79 / 10.01 / 9.97 / 10.04 / 9.99 / 10.02 | 50.80 | 0 | 0 |
| 2347 | 40 | S2 floor step C | 16.5 | 13.53 (VESC fault 4 at hairpin exit s10.8) / 10.04 / 10.04 / 10.04 / 10.17 / 10.07 | – | 1 | 0 |
| 2350 | 39 | S2 steer lead 25 ms | 16.3 | 10.12-10.37 + 2 automatic restarts | – | 0 | 3 |
Reference 2312 (675, older build, 16.3 V?): 11.05 / 10.14 / 10.05 / 10.14 / 10.06 = 51.44.
The rules barely fired (38: 1 pass / 8 steps; 40: 1 of 2 ON laps; 39: 2 passes / 14 steps).

Car-side notes on the 3 wall hits of 2350 (verify):
1. lap 1, loop exit s38.9: localization invalid through the loop s34-37.7 ("driving on LiDAR only"), re-acquired at 37.7, then full lock at 4.3 -> 2.4 m/s, d -0.57 -> -0.78, wall.
2. right after restart 1, last corner s42.4: accelerating to 3.9 m/s at full left lock (0.49), d -0.79 -> -0.89, wall (same spot as 651's 2 hits).
3. a rule-OFF lap: hairpin exit -> S1, s10.5-10.9 at 3.4-3.5 m/s with full right lock (line speed 2.9), d -0.20 -> -0.47, wall at s12.4.
Localization-lost warnings per run: 2122 0, 2159 2, 2305 0, 2312 6, 2344 6, 2347 9, 2350 8 (mostly in the loop).

## Questions (be quantitative, from the logs)
A. **Where did 2344 gain vs 2312?** Sector times on the same physical gates (yours from r188: 4.0 4.8 6.3 7.6 8.6 9.2 10.0 11.0 12.4 13.5 14.25 15.5 16.9 17.3 20.0 29.0, plus the loop / last corner to the line), per flying lap, ON vs OFF laps. Is it the pack (straight-line acceleration / current), placement, or a different line / speed in the zone? Did the S2 lead do anything measurable?
B. **The understeer crashes.** For hits 2 and 3 (and 1 if relevant) reconstruct speed, steering command, yaw rate, lateral error and its growth, motor current. Compare with the same corners on clean laps (2344, 2312, 2305): what steering / speed / yaw-rate envelope separates "holds" from "slides out"? Estimate the usable lateral acceleration vs steering (incl. the known left-turn understeer). **Design a grip guard** for the node: a speed-command ceiling as a function of steering command (and maybe wheel speed, yaw-rate deficit = commanded vs measured), that would have prevented hits 2/3 but costs ~0 on clean laps. It must NOT brake hard (VESC fault 4 = command falling > 1 m/s below the wheel speed in the first 0.2 s of a brake below 4.5 m/s; a node shaper now limits that). Preferred form: "do not accelerate past X while |steer| >= Y and the measured yaw rate is below Z% of the kinematic yaw rate" (prevent the acceleration, don't command braking). Give exact thresholds and the replay result on all 12/16-12/17 675 laps (how many steps it fires on clean laps, and by how much it would have cut the command before each hit).
C. **Localization loss in the loop (s34-37.7).** Why does the PF go invalid there (scan geometry, speed / yaw rate, particle spread, the validity gate)? Is it worse after the 00:40 build (TorchScript policy, gil_switch_ms 1.0, PF thread priority)? Check ctl_*.csv timing and the PF update rate if you can. What change is safe for today: gate thresholds, motion model, more particles, or nothing (the policy drives on LiDAR fine)? Note hit 1.
D. **2347's VESC fault at s10.8 (00:40 build, before the shaper):** does the new shaper (vescShape in agent_node.py, ON by default since 01:20) prevent this exact sequence? Replay it.
E. **One ranked action list for the next car turn** (we have 675 = 50.80 s best; rules in the queue: 42 hairpin H (+0.2 m/s s7.15-9.15, gate |ey|<=0.12, |epsi|<=18 deg), 43 hairpin V (continuous brake, release s8.95, ±0.25 clip), 49/50 zone speed floor 85 % / 75 % of the line speed over s6.5-16.5 (released on outward drift > 0.10 m, heading > 15 deg, wall < 0.20 m), 47/48 coupled hairpin+S controller (your r188 tables C / A), 51/52 BC from your Table A, 53 fast release after `r`). Given the understeer hits, which of these speed-raising rules are dangerous without the grip guard? What should run first?
