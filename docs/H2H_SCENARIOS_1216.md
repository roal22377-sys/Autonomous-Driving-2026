# H2H: every situation the final must handle — request to LAB PC + 5090 (12/16 18:10)

**From the user (car side):** "H2H에서 발생할 수 있는 모든 상황을 5090이랑 학습컴에 전달해서 토론해서 이런 상황 모두 고려해서 해결하라."
Please debate this list on both PCs (debate_1214, next round numbers), split the work, and answer in `docs/RUN_TODAY_1216.md` with
(a) which items are already handled (with the test that shows it), (b) fixes with [빌드] marks, (c) a car test for each fix.
Final rules to keep in mind: the team may only press `r` once at the start; after a crash marshals re-place the car (any heading) and it must go again by itself; opponents' cars and detection boxes vary in size and colour; walls are grey and appear in the LiDAR exactly like today.

Evidence so far: P10/P14 (H2H without an opponent: 0 false detections, laps +0.1–0.3 s), P17 (race-mode restarts 6–12 s), P18/P19 (VESC fault 4 = abrupt braking at low speed, incl. H2H TRAIL braking), **P20 (box test 1746: stops, then loses the pose and never restarts)** in `docs/CAR_RUNS_1216_DAY.md`. Logs: `logs/run_1216_1718_extracted`, `run_1216_1746_extracted` (+ h2h csv).

## 0. PRIORITY (user, 18:15): stopping or avoiding must NOT cost us — above all, never hit a wall
"멈추거나 피하더라도 우리가 손해는 안 봐야지. 벽에 박아 버리면 손해가 크다."
- **A wall hit is the worst outcome**: contact + race-mode hold + marshal re-place + relocalization ≈ 5–15 s (today: restarts 6–12 s, P17), plus VESC/crash risk. A careful trail costs tenths. So every avoid/pass decision must be **wall-safe first, fast second**.
- Rank of outcomes to optimise: (1) no contact with walls or the opponent, (2) no VESC cut-out (P19), (3) least time lost.
- Concretely:
  - Pass only where the free width ≥ car width + margin on the whole manoeuvre; otherwise trail at a gap and pass on the next straight. No swerve at full lock towards a wall (1746 swings, 1718 swerve + brake).
  - Stop behind a blocker smoothly (VESC-safe), wheels straight, and restart the instant the lane clears (A2–A4) — waiting must not turn into a 36 s stand.
  - Speed when trailing = opponent's speed (not a fixed low cap), so trailing costs only what the opponent costs us.
  - Report for each fix: time lost per encounter (sim + car) and wall-contact count, e.g. "box on the straight: −0.8 s, 0 contacts in N".

## 0b. TRACKING must be good too, not only stopping (user, 18:20)
"멈추는 것만이 아니라 트래킹도 잘해야 한다."
Stopping behind a box is the easy case. In the final the opponent MOVES, so we need:
1. **Opponent tracking (perception):** one stable track per opponent (no ID flips, no drops when it is partly hidden in a corner or close to a wall), accurate s / d / speed (opp_s, opp_d, opp_vs in the h2h csv) and a short prediction of where it will be (hairpin, S, loop).
   - Report: track drop-outs per lap, speed error vs truth, how far ahead it is first seen at 5 and 8 m/s.
2. **Following (trailing) well:** keep a steady gap (no saw-tooth brake/throttle, no "accordion"), match the opponent's speed instead of a fixed low cap, stay on our line (no drifting to a wall while trailing), VESC-safe ramps (P19).
   - Report: gap min / mean / std while trailing, time lost vs the opponent's own lap, contacts.
3. **Path tracking of our own car while trailing / passing:** the policy + H2H path must still follow the line — today the car drifts right and touches the loop apex (P11, P15); during a pass the line must keep the wall margin.
4. **Car test proposal:** pulled box (B7) at 1–2 m/s steady, then speed changes (stop–go), on the straight first, then hairpin exit; later a second car driven by hand at 2–4 m/s. Measure 1–3 above from the h2h csv.

## A. Opponent stopped / very slow in front (box test = this case)
| # | Situation | Seen on the car? | What must happen |
|---|---|---|---|
| A1 | Stopped car on a straight | 1746: detected at 3.2–3.5 m (want ≥ 4 m at 5 m/s, more at 8 m/s), stopped 0.4–0.7 m behind | Detect early enough for the current speed; stop ~1 m behind with a VESC-safe ramp |
| A2 | **Ego stopped behind it → pose lost** | **1746: loc invalid 1–2 s after every stop, never recovered** | Keep the last pose while the wheels do not turn; occlusion by the opponent / people must not drop the pose; relocalize from the last pose |
| A3 | **Opponent removed / drives off → restart** | **1746: no restart (36 s once, never the last time)** | Go again within ~1 s once the lane is free, with a valid pose, without any key |
| A4 | Ego steering swings while stopped | 1746: full lock left↔right at standstill (TRAIL "bounds") | Hold the steering straight/towards the planned pass while cmd = 0, so the restart does not launch into a wall |
| A5 | Stopped car in a corner (hairpin, S s 8.6–17.3, loop exit s 37.9–41.6) | not tested (we were told not to put boxes there) | Must still stop or pass safely; the late-visibility spots are exactly where crashed cars end up in a race |
| A6 | Crashed opponent across the track / against a wall | no | Pass if there is room (≥ car width + margin), else stop and wait; never push it |
| A7 | Stopped opponent and marshals/people next to it | 1746 had people near the car | People are not walls and not cars: do not drive at them; occlusion must not kill localization |

## B. Opponent moving
| # | Situation | What must happen |
|---|---|---|
| B1 | Slower car ahead on a straight | Close in, overtake on the side with room, no contact; or trail at a safe gap |
| B2 | Slower car ahead in the hairpin / S / loop | Trail (no pass where there is no room), pass on the next straight |
| B3 | Opponent brakes hard in front of us | Gap control that never hits it, with VESC-safe braking (P19) |
| B4 | Opponent overtakes us / comes from behind (LiDAR rear view?) | Do not swerve into it; keep the line; do not brake for a car behind |
| B5 | Side by side (start, overtakes) | No steering into the other car; no false "wall" or false stop |
| B6 | Opponent wobbles / spins / goes wrong way | Do not follow it into the wall; stop or avoid |
| B7 | Pulled box (moving 0.5–2 m/s) — runs 18/19 | Same as B1/B2 at low closing speeds |

## C. Detection
| # | Situation | What must happen |
|---|---|---|
| C1 | Wall taken as a car (grey walls, wall pieces) | 0 false TRAIL on our laps (P10/P14 OK so far) — keep it with today's walls (map run_1216_1335) |
| C2 | Different opponent shapes/sizes (small car, big box, low car, open frame) | Detection must not depend on one box size; test with 2–3 box sizes |
| C3 | Opponent touching / very close to a wall | Must still be seen as an obstacle (not merged into the wall) |
| C4 | Opponent partly hidden (in a corner, behind the wall corner) | Detect when it appears; no last-moment hard brakes |
| C5 | Detection at 8 m/s on the long straight | Range enough to stop/plan at full speed (A1 only tested at 5 m/s) |

## D. Localization and race mode with an opponent around
| # | Situation | What must happen |
|---|---|---|
| D1 | Opponent / people block the LiDAR (A2) | Keep the pose (odometry), no false "lost" |
| D2 | Race-mode HOLD triggers because ego is stuck behind an opponent (wheels not turning, scan "frozen") | Being blocked by a car is not a crash; wait and go when free |
| D3 | Crash with the opponent → marshals re-place both cars | Restart by itself (P17: now faster); do not start while a person or car is right in front |
| D4 | Loop-entry pose jump (P15: PF 2.3 m ahead on the straight) while overtaking or trailing | Must not cause a wall hit (maps fixed at 18:05 — verify with H2H) |
| D5 | Start: both cars on the grid, `r` once | Start without bumping the other car; no false hold at the start |

## E. Safety / hardware
| # | Situation | What must happen |
|---|---|---|
| E1 | VESC fault 4 from H2H braking (1718 at s 19.9) | All H2H speed cuts ramped with the P19 guard (18:05 build does this — verify) |
| E2 | Lap-time cost of H2H with no opponent (16: +0.3 s, 24: ~+0.1 s) | Near 0 when nobody is near |
| E3 | Battery low (15.4–15.9 V today) and the 20 W Jetson | Note any behaviour that changes with voltage |

## Car tests we can run after the fixes (please confirm or change)
1. Box on the long straight at 5 m/s → stop ~1 m behind → remove the box → restart within ~1 s, **no keys** (A1–A4, D1).
2. Same with a person standing next to the car for 5 s (A7, D1).
3. Pulled box at 1 m/s on the straight (B7), then on the hairpin exit (B2) once 1–2 are clean.
4. Two box sizes (C2); box touching the wall (C3).
5. 8 m/s with a box at the end of the long straight (C5) only after 1–4.
6. Crash + re-place with the box still nearby (D3).
