# Open issues for the final (12/17 15:30) — one list for lab PC, 5090, Codex and the car side (12/16 18:20, kept up to date by the lab-PC Claude)

Final model **622@38M** (car 1709 solo: 10.14 best, median 10.26; 1742 H2H 10.37; 1802 H2H 10.51 with the 5.5 guard). Sum of best sectors 9.14 s, Codex r171: ~10.08 s
realistic from the best contiguous parts. Status: OPEN / WORKING (who) / FIXED (commit, needs [빌드]?) / VERIFY ON CAR.

## L. Lap time
**18:50 key fact: the race-line plan itself (raceline + raceline_v) is 10.30 s/lap and the car already drives 10.24.** Same sectors car vs real node: s4-8.6 1.10 / 1.29,
s8.6-11 1.16 / 0.96, s11-17.3 2.26 / 2.32 -> the car enters the hairpin faster than the sim and loses it at the apex; the s 4-17.3 total is equal (4.52 / 4.57).
Car full-lock radius (PF path, 1709/1742/1802) 0.85 m at 2.0-2.5 m/s (sim 0.89-0.90). Car-side speed tweaks give nothing on the real node (floor 0.9 +0.28 s,
Codex C 10.39 vs 10.37). Straights: 0.8 s/lap at the 8 m/s cap (raising it <= 0.05 s). **=> 9.x needs a faster LINE (Codex r178 hairpin/S, 5090 min-time line
with the car's measured limits) + PPO fine-tune on it tonight.**

| # | Loss | Evidence | Who / status |
|---|---|---|---|
| L1 | **Hairpin s 6-9.5**: line radius 0.85 m at full lock, brake -> throttle -> brake, near-stop 1.2-2.0 m/s at s 9, 0.95-1.39 s per lap (best 0.63 s in s 8-9.5) | 1709, 1802 per lap (lab PC `hairpin.py`) | real node 18:25: section_floor 7.0:10.5:0.9 -> vmin 1.76 -> 2.10, re-brakes 4.5 -> 2.2/lap, but exit + S slower, **lap +0.28 s (rejected)**: the line is tighter than the car can hold above ~1.8 m/s. Now: Codex r177 variant C (floor 7.7:9.35:0.78 + cap 7.4:8.6:2.10) on the real node; **Codex r178: wider hairpin/S line** (largest apex radius with 0.30 m margin) -> 5090 overnight fine-tune if >= 0.25 s/lap; 5060 runs from 224: re-brake cost window 1.2-5.5 m/s (was 2.5-3.6), cost 2 |
| L2 | **S complex s 9.5-17.3**: radius 0.84-1.05 m at s 11-12 and 14-15, speed dips 1.7-2.3 | 1709 sectors | same as L1 |
| L3 | **H2H config +0.1-0.3 s/lap** vs solo (1631, 1742, 1802) | commands/s 39.1 solo -> 35.4 / 36.2 with H2H (detection thread on the Jetson) | OPEN (lab PC): check h2h_detect_hz 20 -> 10-15, detection cost per scan |
| L4 | 5.5 m/s brake guard: hairpin +0.2-0.27 s on the car, fault anyway | 1802 (P23) | FIXED 18:15: back to 4.0 (configs only) |
| L5 | Lap 1 from standstill 10.9-11.2 s | all runs | low priority |
| L6 | Low battery slower + more VESC faults | P22 | rule: start >= 16.4 V, swap < 16.0 V |

**19:15 faster-line candidates (training tonight, eval on their own line):** (1) Codex r178 `Final1216L_cx178.npz` (apex R 0.85/0.95/0.84 -> 1.06/1.02/1.03 m, s 4-17.5 0.44 m
shorter, clearance >= 0.316 m; unchanged 622 is slower on it 10.35 -> 10.49 -> needs PPO): 5060 run 226 (622@38M, 50M, after 225) + 5090 (629@100M, line pipeline);
(2) 5090 line ml6 (max-radius, apex 0.97 m): 5090 run 641. Reward-only lever (step cost 1.2-5.5): 5090 639 re-brakes -12 %, hairpin time unchanged; 5060 224 10.30 vs 10.32.
Gate for the morning: real node on its own line 0/8, median >= 0.15 s/lap faster than 622@38M, hairpin clean; then car 5 laps (course npz = the same line).

## H. H2H seen on the car
| # | Problem | Evidence | Who / status |
|---|---|---|---|
| H1 | False STOP from 5 m/s at a moved wall (last corner s 46-47) | 1718 t 112 (h2h csv: "new" opponent at gap 0.74, ofree v_cap 0) | FIXED 18:00 (today's walls: course Final1216L + map run_1216_1335), VERIFY ON CAR (24) |
| H2 | After that stop: restart with heading +30-38 deg -> left wall s 1.4 | 1718 t 113 | agent A (steering hold at standstill) + 5090 H2H training (restarts with heading error) |
| H3 | Box seen only at 3.2-3.5 m at 5.5 m/s, stops 0.4-0.7 m behind | 1746 (P20) | agent B (detection range, stop distance) |
| H4 | Pose lost standing behind the box -> never restarts | 1746 (P20) | agent A: standstill pose hold + restart when clear [빌드, ~18:25] |
| H5 | VESC fault on H2H braking (TRAIL for the box) | 1718 t 130 | FIXED 2a023cbd (H2H cap keeps the guard, STOP ramp 4.5 m/s^2); flaw (ramp from a command above wheel speed) fixed in agent A's next commit |
| H6 | Steering swings full lock at standstill behind an obstacle | 1746 | agent A |

## FOR 5090 (car side, 20:40) — the user: "H2H 알고리즘이 ㅈㄴ 구려", people / slow cars / marshals on the track are normal in the race
Car runs 1940 / 2002 / 2018 (details: `docs/CAR_RUNS_1216_DAY.md` P25–P27, logs `logs/run_1216_{1940,2002,2018}_extracted` with `agent_node.log` + `h2h_*.csv`).
What the POLICY side (your H2H robustness training) must cover — please train / eval exactly these and report per item:
1. **Swerve when a car appears ahead on the straight** (2002 t 121.7–122.6: H2H cut 7.6 → 3.8 m/s in 0.2 s, then steering −0.49 / −0.47 on the straight, 0.5 m off the line, then loc lost in the loop → wall). Is it the policy reacting to the LiDAR car / the sudden cap? Train: car appears 6–8 m ahead at 7–8 m/s + sudden speed cap → keep the line, no swerve.
2. **Long stop-and-go behind a slow leader, then normal corners** (1940 t 393–419: 20 s of stop/go, then with nothing ahead the car slowed in the loop and hit the loop-exit wall). Suspect the RMA history (240 steps) / action history full of "command, no motion". Train / eval: 10–20 s of capped stop/go, then free driving → corners must be normal (or reset the history on the car side — tell us which).
3. **Restarts after a stop with a car / person 1–3 m ahead moving away** (2018: stopped for a person and never went again; 1746, 2002 the same) — the hold itself is node code (lab PC), but the policy must start cleanly from standstill with heading error ±30° and something ahead.
4. **Following at the leader's speed** (0.7–3 m/s leaders, gap 1–2 m, no full stop while the leader moves) — node law + policy must agree; every stop/go cycle is a low-speed brake = VESC fault 4 trigger.
5. **Model choice on the car:** 638 (your H2H model) = 622 on clean laps (10.18–10.37 vs 10.14–10.34), not faster; it crashed in the real-car H2H run (2002, items 1 + node bugs). 645 (cx178 line) comes next on the car (run 27).
Report in this file: item → sim result (contacts, time lost, stops) on today's walls.

## H2H audit (Codex r174 -> docs/debate_1214/r175_gpt.md, 88 sim runs on 622@38M, today's map)
Fix tonight (H2H agent B: A1 straight 5 m/s late visibility, A5 stopped car in hairpin / S / loop 4/5 contacts, A6 crosswise car missed, B3 hard-braking car 2/2 contacts
(safe_t_react 0.50 -> 0/3), B5 spline reuse jitter, B7 slow car stop/go, C1 phantom STOP still on the new-map replay, C2/C3 narrow box / wall-touching car rejected,
C5 8 m/s range) - (race-mode agent A: A4 steering at rest, A7 occluder release, D4 PF jumps vs odom, D5 two-car grid pose, E1 final ramp, **node stall 1.86 s at 1746 t 115.6
(/drive stopped while scans arrived, watchdog stop) = race risk**). Residual: B6 wrong-way car, C4 occlusion, D3 placement > 60 deg, E3 battery.

## P. Possible in the final, not yet seen (docs/H2H_SCENARIOS_1216.md)
A5/A6 stopped or crashed car in hairpin / S / loop exit, C2/C3 opponent sizes and an opponent touching a wall, C4 partly hidden opponent, C5 8 m/s detection range,
B1-B6 slower / braking / passing / side-by-side / spinning opponent, D2 race-mode HOLD while blocked by a car, D5 grid start: **agent B** (closed-loop sim, H2H code), **Codex r174** (review,
classification), **5090** (H2H robustness training: stopped car in corners, crashed car at a wall, hard-braking car, car passing us, restarts with heading error).

## Loc. Localization / race mode / hardware
| # | Problem | Who / status |
|---|---|---|
| Loc1 | PF 1.5-2.3 m ahead on the long straight -> loop-entry crashes (1626, 1648) | FIXED 18:00 map (replay jumps 20 -> 6); root cause /odom queue backlog (Codex r172) -> depth 1 in agent A's commit [빌드] |
| Loc2 | Walls move between days | race day: morning map -> map_dir, race_map_dir AND course occupancy (H2H walls) all from it (lab PC updates tools/race_day.py tonight) |
| R1 | Race-mode restart 6-12 s on the car | FIXED 1621dce6 (sim 1.1 s), VERIFY ON CAR (17) |
| R2 | Restart refused if the car is put > 4 m away / > 60 deg | marshal instruction: near the crash place, along the track |
| V1 | VESC fault 4 = abrupt low-speed braking, 10x worse at low battery | guard 4.0 (0.3 s onset), keep the hairpin speed up (L1), battery rule |

## T. Training tonight
- 5060: from 622@38M, override 1216v (40 % of starts in hairpin / S) + loop-apex wall margin (wall_sec ...+0.66:0.86:0.42:10).
- 5090: 627 (1216v) / 628 (1216r) from 622@38M, hairpin gate p10 >= 14 cm; 636 / 637 H2H continuation; H2H robustness run (NEWS 17:55 / 18:05).
- Gate for any new car model: realeval >= 62/64, real node 0/8, hairpin clean, faster than 622@38M by >= 0.1 s; then car 5 laps vs 622.
