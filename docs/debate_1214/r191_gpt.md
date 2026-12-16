# Round 191 — H2H / race failure-mode review

**My recommendation is to race #37, with the morning map and the highest-priority fixes below.** Promote #53 only after validating the actual mux and watchdog together. I would move H2H and recovery verification ahead of the hairpin optimization runs.

I reviewed the repository through `aa35d5f8`, including the newly consolidated RUN_TODAY plan and #47/#48. I also ran read-only, in-memory probes against the actual planner, tracker, watchdog, brake shaper and recorded car scans. No repository files were changed.

## Executive findings

Five findings deserve immediate attention from the other two agents.

1. **P27's 30-second standstill has a reproducible explanation.** The raw start gate sees mapped walls as obstacles on 1,073/1,073 recorded frames. Applying the existing detector alignment eliminates all 1,073 false blocks in replay.
2. **The normal driving script launches the watchdog with the wrong YAML.** Its race-mode anti-latch protection is consequently disabled, despite the race agent having `race_mode: true`.
3. **TRAIL ONLY still generates and drives overtaking splines.** This is confirmed in the current code and all four relevant H2H car logs.
4. **The morning map generator can leave global crash recovery using yesterday's map.**
5. **A localization dropout removes a moving trailing cap immediately.** The subsequent speed guards can even turn a race-requested zero into a 2 m/s start kick.

### Why these dominate the race

Our nominal advantage is approximately `5 × (10.6 − 10.0) = 3.0 s`. On equal standing-start assumptions, an uninterrupted race probably involves no encounter.

The opponent losing just another two seconds could create an encounter. Our own three-second VESC interruption can erase the entire advantage. A second collision costs approximately another ten seconds.

That makes the principal optimization target **five clean laps with dependable autonomous recovery**. The proposed fast release saves approximately 0.17 s once.

---

## 1. Ranked top 10

Ranking is qualitative expected race cost, incorporating the observed car history, conditional exposure during a five-lap race and the consequences of failure. I would avoid assigning numerical probabilities from these few runs.

| Rank | Failure | Likelihood | Consequence | Priority |
|---:|---|---|---|---|
| 1 | Frozen-pose start gate mistakes walls for obstacles | High after stopping | 15 s, possible contact on expiry | P0 |
| 2 | PF dropout removes trailing protection and permits blind acceleration | High exposure, medium failure | Wall, collision, 3–15 s | P0 |
| 3 | Watchdog launched without race configuration | Configuration confirmed, trip sequence conditional | Permanent stop, DNF | P0 |
| 4 | Morning remap leaves incompatible recovery map or steering sectors | High if normal generator used | Wrong restart, DNF | P0 |
| 5 | Brake shaper depends on stale wheel speed and has a 4.5 m/s discontinuity | Medium | Fault 4, overshoot, collision | P0 |
| 6 | TRAIL drives a cached overtaking spline | Confirmed whenever certain encounters occur | Swerve, wall, unintended pass | P0 |
| 7 | Marshal movement and in-place restart state disagree | Medium after collision | 8–30+ s, DNF, second collision | P0 |
| 8 | Actual stopping distance exceeds detection horizon, with additional wall-related blind spots | Medium conditional on encounter | High-speed collision | P0 |
| 9 | Shortcut opponent projects incorrectly onto our long-route tracker | Medium conditional on encounter | Late STOP, side contact | P1 |
| 10 | Follow speed and track freshness survive the wrong events | Medium during following | Rear-end, phantom STOP, oscillation | P1 |

### Location abbreviations

- `N` = `src/f1tenth_ros/f1tenth_stack/f1tenth_stack/agent_node.py`
- `W` = `src/f1tenth_ros/f1tenth_stack/f1tenth_stack/drive_watchdog.py`
- `H/` = `src/f1tenth/utils/h2h/`
- `U/` = `src/f1tenth/utils/`
- `C/` = `src/f1tenth_ros/f1tenth_stack/config/`
- `R.yaml` = `C/agent_preview_race675g_finL_vgm_h2h.yaml`

Line numbers below refer to the reviewed version with the new HSC controller included.

---

## 2. Detailed findings and incremental tests

### 1 — P27 reproduced. The start gate and detector use different wall alignments

**Location:** `N:2149–2249`, `N:3985–4043`, `H/detect.py:156–181,234–250`.

At standstill, `standHold()` freezes the localization pose. The start gate projects the raw scan with that frozen pose and interprets three returns more than 15 cm from mapped walls as an obstacle.

The H2H detector independently corrects the laser pose against the walls through `_align()`. The start gate never uses that correction.

This explains how H2H can report GB, zero tracks, a high allowed speed and a valid pose while the final command remains zero.

#### Recalculation from the actual logs

I matched `scan.npz` to `loc_pose.csv` by scan timestamp, using the recorded pose, the configured 0.13 m laser offset, the Final1216L occupancy map and the current gate thresholds.

| Replay window | Matched scans | Raw gate blocked | With same-scan detector alignment |
|---|---:|---:|---:|
| 2018 P27, t=144–172 s | 1,073 | **1,073** | **0** |
| 2018, person still close, t=143.05–143.23 s | 4 | 4 | 4 |
| 2204, t=63–74 s | 295 | **295** | **0** |

In P27, the frozen pose was approximately `(2.76686, 6.27295, 170.3665°)`.

- Every one of the 1,073 scans passed the 60% map-match condition.
- Every scan had three to six offending returns.
- On the first matched frame, beams at 4.25°, 4.50° and 4.75° had wall distance **0.1581 m**.
- After alignment, the maximum offending-cone wall distance over the window was approximately **0.071 m**.

At t=143.073, the wheel speed was already zero and the raw gate still saw 44 returns more than 30 cm from mapped walls. This supports the old sticky object classification and its 60-second timeout.

This overturns the provisional wall-distance assessment in `docs/CAR_RUNS_1216_DAY.md:277–283`. The old build's raw start gate is a strong explanation for P27.

The current build caps the wait at 15 seconds. `logs/run_1216_2204_extracted/agent_node.log:55–67` already contains an actual 15-second expiry followed by wheel motion and localization loss.

**Additional race-specific defect:** `start_block_first` survives intervening clear periods and is also accumulated while teleop owns the car. A marshal standing ahead during grid preparation can consume the timeout before `r`. A subsequent genuine blocker can then receive little or no start-gate protection.

**Minimal fix**

- Apply a fresh, accepted wall alignment to the gate's map-distance calculation while standing.
- Preserve the independent near-field raw obstacle veto.
- Require fresh clear scans before release.
- Reset the obstruction episode at the actual handover and after a sufficiently long clear period.
- Reject stale `last_det` observations in the gate.
- Do not permit timeout alone to override positive evidence of a physical blocker.

I would test alignment before widening the 15 cm threshold globally.

**Sim/replay test — `gate_frozen_wall_bias`**

Replay both windows above, then inject a real car at 0.5, 1.0 and 1.5 m. Sweep pose errors of ±5–15 cm, heading errors of ±2–8°, and wall offsets of 5–20 cm. Add a 20-second pre-grid obstruction followed by a different obstruction at release.

**Pass:** clear road releases within 1 s, genuine blocker never receives a launch command, no timeout-induced creep.

**Car:** repeat H2 and the P27 stopping position near s=27.4 using the race map. This is the highest-value stop/restart experiment.

---

### 2 — PF loss can remove all moving-leader protection in one scan

**Location:** `H/planner.py:251–258`, `N:1789–1815,1875–1901,1976–1979,2006–2067,2144–2148,2284–2292,4190–4203,4256–4347`.

`H2H.lost()` immediately sets `v_cap=None` and `res=None`.

The node preserves a latched STOP separately, but a moving trailing cap has no equivalent protection. Stanley steering also requires valid localization. The curvature ceiling has a separate 0.5-second holdover.

The ordinary lost-localization cap takes effect after 0.2 s, and the race-mode moving slowdown starts after 1.5 s.

There is therefore a period in which the policy can accelerate toward a leader exactly when position-dependent steering and gap information have disappeared.

**Observed example:** `logs/run_1216_2204_extracted/h2h_1216_220442.csv:522–526`, matched to `drive.csv`.

| Stage | Command |
|---|---:|
| Last valid TRAIL, static target, gap 2.635 m | 2.07 m/s |
| First invalid scan | 2.37 m/s |
| Third invalid scan | 2.79 m/s |

I found 11 moving positive-cap-to-invalid transitions in 2204 alone.

#### A second defect in the same path

The race-mode no-blind-start guard writes zero at `N:2018–2023`. The low-speed slew guard subsequently applies a lower bound at `N:2067`. The kick runs at `N:2287`.

With a clear start gate, no H2H cap, wheel speed zero and previous command 1.0 m/s, the relevant arithmetic is:

```text
race lost-standing request       0.000
low-speed limit                 0.925
ordinary slew                   0.925
start kick                      2.000 m/s
```

I reproduced the final arithmetic using the current observation utilities. The shaper passes commands unchanged below 0.15 m/s wheel speed.

**Related steering exposure**

- `N:1886–1894` excludes targets moving below 1 m/s from the straight clamp.
- The clamp reads the previous scan's urgency. Current urgency is computed later at `N:4248`.
- The sector Stanley latch drops above 6.5 m/s.
- A PF correction larger than 0.3 m is logged at `N:3726–3735` but remains usable for the current preview.

P37 records six, nine and eight localization losses in the three solo runs. This is frequent exposure.

**Minimal fix**

Introduce a final explicit propulsion inhibit for a standing lost pose, immune to positive slew floors and kick. On a short PF dropout with a relevant leader, prohibit acceleration and conservatively propagate remaining gap until fresh observations restore confidence. Recompute urgency before steering selection.

**Sim — `trail_pf_flicker`**

Replay leader-following through s=34–43 and s=8–13. Inject alternating 1–8 scan losses, valid-looking 0.3–0.8 m corrections and odom slip. Force speed crossings around 0.3 m/s.

**Pass:** no positive speed increase caused by loss, no kick while lost and standing, no contact, no outward steering jump when localization returns.

**Car:** low-speed following through the loop with the actual async PF and diagnostics enabled.

---

### 3 — The real watchdog probably runs with `race_mode=False`

**Location:** `tools/drive_session.sh:30–34,161,183–184`, `launch/bringup_launch.py:32–36,54–57,87–93,150–156`, `W:97–148,171–194`.

The current session script launches bringup with `use_agent:=false` and a VESC config. It subsequently launches the selected race agent separately.

Bringup passes its own `agent_config` to the watchdog. The default is installed `config/agent.yaml`, which contains imitation model 8 and has neither `race_mode` nor `course`.

The watchdog consequently initializes with:

```text
race = False
latch = True
line = None
```

This also disables its forward-heading check.

I exercised the actual `WatchdogLogic` with a 750 ms interruption, a successful normal resume, followed by another interruption within ten seconds.

| Watchdog configuration | Trips | Final state |
|---|---:|---|
| Default launch behavior | 2 | **latched** |
| Correct race configuration | 2 | armed |

A first quick resume alone does not arm this latch. The first interruption in this sequence must produce a normal resume.

A second problem exists at the mux boundary. `C/mux.yaml:4–15`, `topic_handle.hpp:103–106,182–215`, and `ackermann_mux.cpp:205–225` give watchdog priority 50 for 0.2 seconds after its last message. The watchdog returns to armed state after publishing the final handover command. Navigation commands can remain masked for another 200 ms, including a newly requested H2H stop or steering correction.

**Minimal fix**

Pass the selected race YAML explicitly as bringup's `agent_config`. Verify both watchdog startup messages for the correct course and race mode. Give watchdog handover an explicit, tested release mechanism or a validated shorter ownership timeout.

**Sim — `watchdog_double_trip_mux_tail`**

Run actual watchdog logic and mux arbitration. Inject a 750 ms gap, complete normal handover, then a 200 ms gap within ten seconds. Separately command H2H STOP 25 ms after quick handover.

**Pass:** no permanent latch, fully autonomous resume when conditions are met, and no extra 200 ms of stale propulsion after handover.

**Car:** secured bench test with the installed executables. Record `/drive`, `/watchdog` and `/ackermann_cmd` together.

**This is a deployment fix I would make regardless of the simulated race result.**

---

### 4 — The morning remap can silently split localization and recovery

**Location:** `R.yaml:39–40,79–80,104`, `tools/race_day.py:488–506`, `N:2398–2414`.

The current race config has three independent map-related inputs.

| Consumer | Setting |
|---|---|
| PF localization | `map_dir` |
| H2H occupancy, widths, raceline | `course` |
| Global crash recovery | `race_map_dir` |

`race_day.py` updates only `course` and `map_dir`.

If the new config is generated from #37, `race_map_dir` can remain `maps/run_1216_1335`. Because that directory exists, the node loads it without a missing-directory warning and runs recovery using the new centerline with the previous range table.

This can remain invisible for the entire solo verification run and fail at the first crash.

A separate hazard is that the steering windows `0:19,24:48` are absolute raceline meters. Regenerating or rotating the raceline start index can move these windows into different physical corners.

**Minimal fix**

Use the same verified morning map for both PF and recovery. An empty `race_map_dir` reuses the primary PF localizer. Verify the occupancy frame, laser offset, centerline, raceline direction, widths, entry to the loop and hairpin stationing.

**Sim — `remap_split_brain`**

Generate the proposed race config, compare all resolved map paths and origins, and run both start localization and global relocation using scans rendered from the new map. Deliberately retain yesterday's map for one negative-control run.

**Pass:** no wrong accepted pose, correct travel direction, physical steering sectors within their intended locations, and autonomous recovery at the straight, hairpin and loop.

**Car:** before 13:00, verify at least three standing poses on the actual remapped course, including the ambiguous long straight.

---

### 5 — VESC shaping can sustain propulsion against a zero request

**Location:** `N:1434–1466,1501–1521,2284–2287,2325–2329,2350–2386,4372–4468`.

The shaper is useful, but its state depends on reported wheel speed, previous commanded speed, scan time, urgency and teleop ownership.

I extracted and ran the current `vescShape()` using its declared defaults, repeated zero requests, 25 ms steps and urgency level 2.

| Constant reported wheel speed | First six shaped outputs |
|---|---|
| 3.00 m/s | 2.70, 2.40, 2.10, **2.00, 2.00, 2.00** |
| 4.49 m/s | 4.19, 3.89, 3.59, **3.49, 3.49, 3.49** |
| 4.51 m/s | **0, 0, 0, 0, 0, 0** |

These are deliberately fixed-wheel inputs. Normal wheel deceleration should reduce the floor. The problematic physical cases are delayed odometry, repeated timestamps, unloaded wheels spinning while carried, and a wheel spinning against a wall.

The node accepts odometry by receipt time for up to 0.5 s. Scan/odom skew over 0.1 s produces a warning. In 2350, the moving `ctl` log reached 218.9 ms odometry age and 148.4 ms publication interval.

Additional weaknesses:

- The 4.5 m/s cutoff creates an abrupt change in brake behavior.
- Urgency can stay stale during race HOLD because the policy's H2H clamp is skipped.
- `prev_speed_cmd` and action history retain pre-shaper values. The controller's subsequent state can diverge from the actual command.
- Teleop bypasses shaping and updates `vs_prev` from agent commands that may never reach the car.
- `/watchdog` and `/teleop` bypass the agent's brake shaper completely.

The five 2204 faults and the 2347 fault predate this shaper. They motivate the change but cannot demonstrate that it works.

**Minimal fix**

Track wheel-message source age and monotonic age separately. Bound the duration for which an unchanged wheel reading can sustain a positive brake floor. Reset brake state on ownership changes. Validate a continuous transition around 4.5 m/s and log requested, shaped and mux-applied commands.

Keep the existing VESC electrical protections.

**Sim — `brake_stale_wheel`**

Replay wheel measurements delayed by 50–500 ms, repeated timestamps, 4.4–4.6 m/s threshold crossings, zero requests during HOLD, and an intervening teleop or watchdog command.

**Pass:** stale measurements cannot indefinitely sustain propulsion, no renewed drive pulse, no stop-distance regression, and no unmatched command discontinuity at 4.5 m/s.

**Car:** repeated low-speed stop-and-go and controlled braking with a fresh pack and again at realistic fifth-lap voltage. Require zero fault-4 events and inspect motor current and actual stopping distance.

---

### 6 — `ot_sectors: []` does not enforce TRAIL ONLY

**Location:** `C/h2h_final_L_trail.yaml:11–13`, `H/state_machine.py:175–201,218–250`, `H/spliner.py:79–127`, `H/planner.py:339–344`, `N:1789–1812`.

This is a direct violation of the intended race behavior.

The sector restriction prevents transition into OT. However, even when overtaking is forbidden:

1. The state machine still computes splines.
2. It stores valid splines in `last_plan`.
3. TRAIL can subsequently select `last_plan` when `|d_ego| > 0.4 m` or an obstacle is beside the car.
4. A cached spline can survive for two seconds.
5. The selected path modifies lateral error, heading and curvature in the policy preview.
6. A nonempty path also prevents fresh entry into the normal slow TRAIL Stanley condition.

#### Actual car evidence

| Run | TRAIL rows | TRAIL with `path=1` |
|---|---:|---:|
| 1940 | 1,225 | **184** |
| 2002 | 1,073 | **72** |
| 2018 | 437 | **7** |
| 2204 | 1,283 | **20** |

At `logs/run_1216_2002_extracted/h2h_1216_200301.csv:699`:

```text
ego_s       26.27
ego_d       +0.4268
ego_v       5.301
mode        TRAIL
spl_valid   0
reason      bounds
path        1
```

The logged preview features changed.

I also reproduced `TRAIL`, `path=1`, `reason=sector` using the current race YAML and a synthetic obstacle at s=26 with ego at s=22, d=0.43.

This is a credible contributor to unwanted avoidance steering. The logs alone do not establish it as the sole cause of P26.

**Minimal fix**

For explicit trail-only operation, bypass overtaking spline generation, clear `last_plan` and `frozen`, and enforce `path=None` in every state. Keep the longitudinal obstacle-cap calculation.

Also review the beside-car case. The cap loop accepts only strictly positive gaps, so eliminating the spline alone cannot guarantee that we never physically pass.

**Sim — `trail_only_invariant`**

Sweep lateral ego displacement through ±0.35–0.65 m, pass the target through zero longitudinal gap, then make an initially valid spline bounds-invalid.

**Pass:** zero OT transitions, zero nonempty paths, unchanged geometric preview features, zero unintended overtakes, zero contacts.

**Car:** repeat the P26 straight approach with an offset obstacle and inspect the actual `path` column.

---

### 7 — Crash recovery can wait forever after a legitimate marshal placement

**Location:** `U/race_mode.py:33–75`, `N:2421–2529,2559–2628,3985–4090`, `U/relocalize.py:210–220,362–425,533–576`.

There are several independent definitions of movement and standing.

| Decision | Evidence used |
|---|---|
| Crash detected | Wheel speed, prior command, changing scan fraction |
| Car was carried | More than 50% of comparable beams changed |
| Car is standing again | Wheel speed and scan-to-scan ICP |
| Frozen pose remains trustworthy | Increase in beams going through mapped walls |

These predicates can disagree.

#### A. Second in-place recovery can deadlock

A marshal picks the car up and puts it back nearly where it crashed. ICP can subsequently accept the correct pose, while `R.carried` remains false.

The first in-place retry waits eight seconds. A second qualifying crash within ten seconds of restart can hit `R.retries >= 1` and remain in HOLD indefinitely.

The retry reset is evaluated in DRIVE. Waiting longer in HOLD does not restore it. The 30-second last-resort pose acceptance does not bypass the later retry guard.

#### B. Moving an already stopped car can escape crash detection

If H2H has commanded zero, wheels are stopped and a marshal moves the car, neither ordinary stuck predicate necessarily triggers.

`standHold()` can continue reporting the previous pose as valid. Its consistency check primarily observes beams going *through* mapped walls. Closer returns from hands, legs or an opponent can leave this test satisfied. Insufficient comparable beams also produce no rejection.

At the 60-second timeout, the previous pose can be marked valid again and become eligible for another freeze.

#### C. The car can appear stationary while held in the air

Once wheel speed reaches zero, a steadily held car with the scanner still at a plausible height can pass the standing test. The fast crash tier only requires 0.8 s standing evidence, alongside the two-second minimum HOLD.

Conversely, spinning wheels can prevent acceptance indefinitely. The gentle restart distance is based on odometry, so wheelspin can consume the 1.5 m restart protection before the body has traveled that distance.

#### D. Accepted-pose state is not atomic

`raceSearch()` replaces `R.accepted` on a successful result, but a subsequent failed search does not necessarily revoke the previous acceptance. `raceRestart()` retrieves its tier from mutable `R.rel.last`.

During the minimum-HOLD or eight-second wait, the accepted pose and latest search verdict can therefore belong to different scans.

**Minimal fix**

Use one placement generation identifier, store the accepted pose, timestamp, tier and supporting scan together, and revalidate against the latest standing scan immediately before restart. Require actual progress to reset retry state. Re-evaluate the retry block when fresh placement evidence arrives.

A 2D scanner and stopped wheel speed cannot conclusively establish ground contact. Marshal procedure matters here.

**Sim — `same_place_double_recovery`**

Crash twice within ten seconds. Re-place 10–30 cm away both times, with hands occluding different scan regions. Repeat with a wheel-silent pickup from H2H STOP, a 3–10 s stationary airborne interval, and a delayed successful search followed by a contradictory result.

**Pass:** no restart using a superseded acceptance, no permanent retry deadlock after valid placement, no propulsion while motion is still evident, and gentle acceleration until genuine progress.

**Car:** secured stationary handling and controlled put-down tests. I would remove the plan's instruction to manually lift a running car.

---

### 8 — The configured stopping law requires more range than the detector can supply

**Location:** `H/detect.py:31–32,229,234–266`, `H/tracking.py:30–43`, `H/planner.py:292–326`, `H/state_machine.py:92–145`.

The race law uses:

- Static standstill clearance of 1.4 m center-to-center.
- Reaction time of 0.25 s.
- Braking of 4 m/s² above 3 m/s and 3 m/s² below it.

The detector limits cluster range to 8 m. The tracker also limits longitudinal forward range to 8 m.

Using the actual `ego_stop_dist()` function:

| Ego speed | Required gap to stationary obstacle |
|---:|---:|
| 5.0 m/s | 6.15 m |
| 6.0 m/s | 7.78 m |
| 7.0 m/s | **9.65 m** |
| 7.5 m/s | **10.68 m** |
| 8.0 m/s | **11.78 m** |

At a measured gap of exactly 8 m, the actual trailing law permits approximately **6.13 m/s** against a stationary obstacle.

This is a model-based stopping requirement. Real tire grip, controller response, detector confirmation and wheel lag can make the available margin worse.

The 2204 moving detection-age median was 150 ms, p95 230 ms and maximum 430 ms. At 8 m/s, 230 ms represents 1.84 m of travel. The configured reaction budget is already almost consumed before considering additional actuation delay.

#### Wall-related blind spots

- `need_align=true` removes obstacles when alignment fails.
- A single cluster point within 5 cm of a mapped wall rejects the entire cluster.
- Out-of-grid points receive distance zero.
- `static_line_tol=0.25` removes never-dynamic objects before the ego-relative lateral cap gets a chance to evaluate them.

I reproduced the last case with the current planner:

```text
ego d          +0.25 m
object d       +0.42 m
object width    0.30 m
gap             1.30 m
result          GB, no speed cap
```

The object's edge is 0.27 m from the raceline, so it is skipped, despite just 0.17 m lateral separation from the actual ego center.

**Minimal fix**

Apply the static-ignore test only when the obstacle is outside both the nominal line and the ego's swept footprint. Add a conservative near-field check for failed alignment and clipped clusters. Validate speed against actual available stopping sight distance in the dangerous sectors.

Do not assume simply increasing `safe_range` solves the 8 m acquisition limit.

**Sim — `visibility_budget`**

Sweep stationary cars at wall clearance 0–30 cm, ego displacement ±0.4 m, partial wall contact, and first visibility distances of 3–10 m. Include corresponding empty-road shifted-wall controls.

**Pass:** no ignored object intersecting the swept footprint, no wall-induced permanent STOP, no contact whenever the measured physical braking envelope permits stopping. Flag physically impossible approaches separately.

**Car:** use a compliant target and progressive approach speeds with the track cleared. Establish the braking envelope before attempting a high-speed approach.

---

### 9 — The shortcut merge is outside the normal opponent model

**Location:** `H/tracking.py:104–112,132–134,227–244`, `H/planner.py:294–326`, `H/state_machine.py:108–116,236–250`, `tools/agent_sim_h2h.py:250–268`.

The normal scripted opponent moves by longitudinal gap and lateral offset on our line.

The actual opponent follows a different route. Its physical movement toward the merge can correspond to *decreasing* projected progress on our line.

I used `Final1215S_l1207.npz` as a proxy for the opponent's shortcut and projected it with the current `LineFrame` from the long route.

| Shortcut progress | Projected long-line progress | Lateral offset |
|---:|---:|---:|
| 31.23 m | 41.55 m | 1.91 m |
| 31.84 m | 41.11 m | 1.51 m |
| 32.44 m | 40.77 m | 0.97 m |
| 32.74 m | 40.77 m | 0.67 m |
| 33.04 m | 40.88 m | 0.39 m |
| 33.34 m | 41.07 m | 0.15 m |

In a synthetic 4 m/s versus 4 m/s merge using perfect Cartesian obstacle positions, the tracker initially estimated negative longitudinal velocity. The first active cap arrived at approximately ego s=39.6 with a projected gap of about one meter. It was already a zero cap.

That test excluded detection delays, occlusion and sensor noise. It establishes a geometric failure mode, not the probability of contact against the actual opponent.

**Minimal fix**

At the merge, evaluate physical Cartesian conflict and arrival time separately from long-line progress. A conservative merge speed ceiling conditional on an approaching object would be simpler to validate before freeze than a completely new multi-route tracker.

**Sim — `shortcut_xy_merge`**

Render the second vehicle along the actual shortcut XY trajectory. Sweep relative arrival time ±2 s, shortcut speed, stopping halfway through the passage, and emergence after wall occlusion. Include the case where we have just restarted near the merge.

**Pass:** no footprint overlap, no acceleration into a converging opponent, no phantom braking once it is clearly separated, no unintended pass.

**Car:** a low-speed controlled merge with the real opponent is much more informative than another same-line following test.

---

### 10 — Follow velocity and stale tracks can survive the wrong target

**Location:** `H/planner.py:100–128,148–236,251–305`, `H/tracking.py:186–225,227–244,258–337`, `H/detect_proc.py:80–109`, `N:4524–4578`.

#### A. Leader identity is missing from the follow state

`f_hist`, `f_vs`, `f_state` and `f_moving` belong to the planner, rather than a particular `cap_by.id`.

The history is cleared on certain large gap/time jumps. A target switch at a similar distance can preserve the previous leader's motion estimate.

For a newly static target, `vkf=0`. The follow bound then uses the previous positive `vl` because of:

```python
min(vl, vkf) if vkf > 0.0 else vl
```

I seeded the actual follow law with a moving leader, then supplied a different static target.

```text
new target gap                 1.35 m
static RSS cap                 0.000 m/s
returned follow cap            0.854 m/s
follow_on                      True
```

The positive follow result continued until the measurement history aged out. This also satisfies the follow-kick thresholds of 0.3 m/s cap and 1.3 m gap. The separate start gate can still prevent launch when it recognizes the blocker.

`h2hMidHold()` has a similar problem. Its minimum remembered gap can belong to another obstacle. A new obstacle 0.4 m farther away can look like the old obstacle moving away.

#### B. No detector output is different from an empty detector output

The tracker expires tracks in `update()`. The planner calls it only when a new detection timestamp arrives.

With a confirmed static track at 1.3 m and no subsequent detector results, I reproduced:

```text
det_age = 29.25 s
visible = True
mode = TRAIL
v_cap = 0
```

The configured `ttl_static=1.5` never executed. A dynamic track can instead extrapolate for an unbounded duration modulo the lap length.

The one-second detector-process fallback helps when new scans are submitted. It does not cover every absent-submission or stalled-thread path.

#### C. Soft association and re-identification can perpetuate ghosts

Soft detections call the normal track update and contribute to confirmation and classification. A previously moving track can also be restored within the 1.5 m re-identification gate without normal reconfirmation.

A shortcut car disappearing behind a wall followed by a visible leg or shifted board is a plausible identity transfer.

**Minimal fix**

Key the follow state and standing-gap timers by target identity and observation generation. Reset them on target change, recovery and direction switch. Apply zero moving-leader credit to positively classified stationary targets.

Track detector health separately using monotonic time. Reject out-of-order results and age track confidence even when no new packet arrives. Missing perception must trigger controlled degraded behavior rather than an automatic blind release.

**Sim — `identity_swap_detector_pause`**

Replace a moving leader with a stationary object at the same gap, pause detector output for 0.3–3 s, deliver an older result after a newer one, then restore observations. Repeat across map wrap and re-identification.

**Pass:** no inherited speed credit or kick for the new stationary object, no indefinitely visible stale track, and autonomous release within 1 s of confirmed clearance.

---

## 3. Additional edge cases worth testing

These are lower-ranked overall or conditional on optional features. Several still have DNF consequences.

| Failure and location | Physical trigger and consequence | Minimal fix and verification |
|---|---|---|
| **False start without `r`** — `N:1323–1357`, `key_teleop.py:159–182,221–234`, `C/mux.yaml:4–15` | A pre-grid teleop interruption longer than 200 ms lets navigation take over. The keyboard's initial `_is_start` is false. There is no independent race-start permission latch. Low–medium likelihood, false start or collision. | Explicit one-shot start authorization with validated release. Test pre-grid teleop gaps of 0.15, 0.21, 0.5 and 2 s. Require zero propulsion before authorization. |
| **Fast-release acknowledgement race** — `N:1376–1405`, `ackermann_mux.cpp:186–202`, `topic_handle.hpp:193–215` | A delayed release or wrong-sequence acknowledgement is accepted. Both sides suppress teleop messages for a 50 ms grace period, including a genuine new stop arriving in that period. Low likelihood, serious during testing. | Match sequence and release generation, enforce stop precedence. Inject delayed, duplicated and reordered release, acknowledgement and stop events. |
| **Watchdog blind interval after fast release** — `W:97–107` | #53 can apply a positive drive command while the watchdog still considers teleop active for 250 ms. If the agent then dies before another drive message, the watchdog may never arm. I reproduced `idle`, zero trips after one positive command at +50 ms. | Arm from actual autonomous ownership. Kill the test agent after its first positive command and verify timely controlled stopping. |
| **Backward placement** — `U/localizer.py:428–456,483–489,583–598`, `U/relocalize.py:29,213–219`, `N:2596` | A reversed `_rev.npz` exists. The preview can switch course direction after a wrong-heading recovery. Global search normally excludes a true backward orientation. Possible indefinite HOLD, aliased pose or wrong-way driving. | Lock legal race direction. Hold on conflict and resume autonomously after correct placement. Sweep 90°, 115°, 150° and 180°. |
| **Crash detector speed gap** — `U/race_mode.py:33–65` | A jammed wheel continuously turning at 0.25–0.33 m/s meets neither stuck branch. I reproduced no trigger with identical scans for 3 s at both speeds. Fewer than 30 comparable beams also clear the timers. | Add a commanded-motion versus verified-body-progress test across the gap. Test 0.18–0.40 m/s and intermittent moving hands. |
| **Corrupted odometry poisons future poses** — `N:1434–1466` | A finite raw pose and NaN speed enter `fitOdom()`. One such input made `odom_fit` entirely NaN in my probe, and the next finite message remained NaN. Low likelihood, DNF. | Validate all fields before updating receipt state or integration. Reset the integrator on invalid state. Inject one bad speed and require recovery. |
| **ROS time jumps and replayed timestamps** — `N:1500–1506,3924–3945,4391–4403`, `H/planner.py:268–292`, `W:196–209` | Negative PF age passes `age <= 0.25`. Detector updates use timestamp inequality, and `det_floor` can reject an entire new clock epoch. Clock jumps can also distort watchdog time. Low likelihood, serious. | Check both source and monotonic receipt freshness. Reset epoch-dependent history on discontinuity. Test duplicate stamps, ±0.5 s jumps and backward jumps after recovery. |
| **Async localization worker races a restart** — `N:2598–2600,3929–3978` | The worker dequeues a scan before acquiring `loc_lock`. A restart can reset localization while that older job is waiting, allowing a pre-placement scan into the new PF state. | Tag jobs and results with a localization generation. Delay a job across a restart and require rejection. |
| **Opponent LiDAR interference or self-returns** — `U/lidar.py:106–120`, `H/detect.py:191–196`, `R.yaml:108` | Invalid ranges become free space for policy input. The detector masks only −132° to −48° inside 0.34 m. A loose cable or self-return outside that region can affect the policy, PF and H2H differently. Interference remains unverified on this car. | Secure cables, compare stationary scans with both scanners operating, inject angular dropout and short-return bursts. Require no false cap, blind kick or persistent PF loss. |
| **Scan-size change during HOLD** — `U/race_mode.py:69–75`, `U/relocalize.py:369–375`, `N:1523–1529` | A 1081-to-1080 beam transition produces `(271,)` versus `(270,)` arrays in `scan_moved()`. I reproduced the broadcasting exception. Under 1080 beams also raises in policy preprocessing. Low likelihood, process exit. | Validate each scan layout and reset comparisons on incompatibility. Inject single malformed scans in DRIVE and HOLD. |
| **Start/finish line coincident with a blocker** — `H/tracking.py:132–134`, `H/state_machine.py:172–174,236–240` | Ordinary wrap works. My probe correctly stopped for a target 1.4 m across wrap. At exactly zero projected gap, the speed-cap loop ignores it. A PF jump or overlapping placement can change the sign without the physical hazard disappearing. | Use a physical footprint exclusion around zero gap. Test gaps −0.4 through +0.4 m and placements straddling the line. |
| **Other team's ROS traffic** — `tools/drive_session.sh:38`, `N:3583–3598` | Both cars sharing DDS discovery and domain 6 could mix generic topics. An unrelated `/initialpose` can also terminate race HOLD. Conditional likelihood, potentially catastrophic. | Check publisher identities with both cars operating. Isolate the race graph and disable external pose changes after arming. |

### Backward placement has real log evidence

`logs/run_1216_2350_extracted/agent_node.log:116–118` contains:

```text
localization lost
car faces the other way: using Final1216L_l1207_rev.npz
pose step 1.51 m against the wheel odometry
```

This confirms that reverse-course selection is live in the car stack. It does not establish that reverse selection caused the preceding crash.

---

## 4. RUN_TODAY and configuration audit

### Race config verdict

| Setting | #37 | Assessment |
|---|---|---|
| Model | 675@50M | Appropriate baseline |
| `speed_limit` | 8.0 | High-speed stopping exposure remains |
| `h2h_mode` | active | Correct |
| `h2h_cfg` | `h2h_final_L_trail.yaml` | Correct file, spline loophole remains |
| `race_mode` | true | Correct in agent, watchdog launch mismatch |
| `rma_hold_freeze` | true | Keep enabled |
| `vesc_shape` | true by node default | Needs current-build car verification |
| `fast_release` | false | Appropriate fallback |
| `launch_test` | off | Appropriate |
| Hairpin / HSC / A/B rules | off | **No accidental experimental rule found** |
| `race_map_dir` | `maps/run_1216_1335` | Must review after remap |
| `self_mask` | empty | Detector-only masking |
| `h2h_log` | empty | Automatic logging enabled |
| `speed_ramp_start` | 0.0 | Lap-dependent ramp disabled |
| `zone_cap_curve` | 0.0 | Straight zone cap also inactive |

### A. Do not leave H2H verification until the end

`docs/RUN_TODAY_1216.md:17–42` currently schedules:

```text
53 → 42 → 43 → 49 → 47 → 48 → 37 H2H
```

The plan allows time to run out before H1 and H4. The new brake shaper, crash recovery interaction, watchdog and final race configuration are more consequential than the experimental speed rules.

My preferred order is:

1. Confirm deployed source, binaries, maps, watchdog and topic ownership.
2. #37 on the exact current build, fresh pack, five clean laps.
3. #37 H1, H2, H3 and H4.
4. #53 real mux/watchdog fault-injection tests and five clean laps.
5. H5 with the opponent if available.
6. Hairpin optimization with remaining time.
7. Final uninterrupted five-lap rehearsal on the configuration actually being frozen.

### B. H2, H3 and H4 need revised acceptance criteria

**H2:** The stated 0.5–0.7 m clearance is a reasonable measured goal. Establish first detection distance, command onset, minimum body clearance and VESC current at progressively increasing approach speeds.

**H3:** An object centered 0.30 m off the raceline with 0.30 m width has an inner edge only 0.15 m off the raceline. The configured static threshold is 0.25 m, so it should ordinarily count.

The current instruction expects it to pass without hard braking. That expectation conflicts with the active detection geometry. Specify object width and nearest-edge distance, then test both genuinely clear and genuinely overlapping cases.

**H4:** Change the moving pickup procedure. Use controlled stationary handling with an independent test stop available. A car placed 1.5 m behind a stationary blocker should remain stopped until the path is genuinely clear. Remaining stopped in that circumstance is correct.

I would also avoid personnel entering the course to place obstacles during continued high-speed running. Use a prepared test area and compliant fixtures.

### C. The 50.80-second attribution needs qualification

`docs/CAR_RUNS_1216_DAY.md:175–198` records:

| Run | Config | Five laps | Outcome |
|---|---|---:|---|
| 2312 | #37 | 51.44 s | Clean |
| 2344 | #38 | 50.80 s | Clean, rule barely active |
| 2347 | #40 | ~53.8 s | Fault 4 |
| 2350 | #39 | Incomplete | Three wall contacts |

The 2344 OFF laps were competitive with its ON laps. This supports #37 as the race choice, while the directly measured #37 five-lap result remains 51.44 s.

The three P37 crashes were all associated with full-lock outward sliding, including a rule-OFF case and one immediately after restart. I would resist promoting a speed floor without an independently demonstrated grip margin.

### D. A/B switching can produce misleading experimental conclusions

**Location:** `N:3011–3036,3357–3406`, `tools/today.sh:27–35`.

#42/#43/#49/#50 and #48 use automatic switching. The usual pattern is `-ABBA`, with a gate at s=20.

Potential failures include:

- A localization jump across the gate advancing the segment.
- A small backward correction followed by recrossing advancing it twice.
- Marshal placement changing the segment independently of actual lap count.
- A missing crossing leaving the rule active on the wrong lap.
- Returning to A once the pattern is exhausted.

Consequently, putting obstacles onto lap six usually tests the baseline arm. It may provide little information about the interaction with the experimental B arm.

`hpClear()` and `hscBlock()` also check active caps and TRAIL modes, without comprehensively excluding tentative obstacles that have yet to generate a cap.

If a rule wins, create a dedicated fixed-rule race configuration and repeat the five-lap and H2H verification with it.

### E. #53 and #54 have different risk profiles

I verified that #53 differs from #37 in `fast_release=true`.

#54 adds the slip launch controller. Its ceiling is applied before the start kick at `N:2250–2287`. The subsequent kick can raise a sub-2 m/s command again.

Additionally, the `launch_wheel_margin=0.42` term is one input to a maximum in `N:3260–3263`. It is not a guaranteed maximum wheel-speed excess.

I would exclude #54 from this race unless its actual applied-command traces and repeated standing starts are clearly superior.

### F. Deployment can override the intended H2H configuration

`tools/today.sh:10` correctly unsets `H2H`, `H2H_CFG` and `H2H_ENC`.

However, `tools/drive_session.sh:30–34` means a direct invocation with `H2H=active` and no explicit H2H config selects `h2h_safe.yaml`. That can restore overtaking permissions.

`docs/RACE_DAY_1217.md:20–23,37,71,117–126` contains outdated race lengths, overtaking assumptions, model choices and manual intervention instructions. It should not be the operative checklist for this race.

Other deployment hazards:

- `tools/today.sh:49–57` performs a Git pull on each numbered run, after its initial config check.
- `tools/deploy_car.sh:65–68` treats an ackermann_mux build failure as a warning.
- `tools/today.sh:39–46` still filters bag and H2H uploads using December 16 filename patterns. December 17 evidence can be missed.
- `tools/drive_session.sh:165` omits release and acknowledgement topics from the default bag.

Freeze a verified SHA, generated YAML, H2H YAML, map files and installed mux/watchdog versions together. Avoid another automatic pull between final verification and the race.

---

## 5. Logging and exception paths that can leave the car stopped

### Synchronous H2H logging

**Location:** `N:4093–4104,4355`, `H/planner.py:78–86,371–381`.

`h2h_log: ''` enables automatic CSV generation. The H2H planner writes on the control path and flushes every 40 logged rows.

The H2H write occurs before the normal `/drive` publish. Unlike several other diagnostic sections, this write has no local exception handler.

A filesystem stall can trigger the watchdog. A disk-full or I/O exception can escape the scan callback and end the node.

The VESC logger is wrapped in exception handling, but also executes before the underlying publish. The control logger has additional synchronous work.

**Recommendation:** retain detailed logs through validation. For the final race, either use bounded nonblocking logging or disable optional CSV logging with the verified `none` settings and retain a lightweight bag. Test the exact reduced-logging configuration beforehand.

### Exception-path inventory

| Location | Exception or failure | Current result |
|---|---|---|
| `N:99–109,1619` | Nonfinite TorchScript action | Raises `ValueError` |
| `U/lidar.py:106–120` | Short malformed scan | Raises `ValueError` |
| `U/race_mode.py:69–75` | Mismatched HOLD scan lengths | Broadcasting error |
| `H/planner.py:371–381` | CSV write or flush fails | Exception can escape callback |
| `N:4150–4177` | H2H planner or marker exception | Clears speed cap, continues driving |
| `N:2245–2246` | Start-clearance calculation fails | Logs error, can continue with positive command |
| `N:3976–3978` | Repeated PF worker exception | Keeps retrying without fresh localization |
| `N:4378–4389` | Brake shaper failure | Original command can pass through unshaped |

`N:1483–1492` has a `finally` for timing diagnostics but no enclosing recovery handler. `N:4672–4675` calls `rclpy.spin()` directly.

There is also a particularly unpleasant PF-worker case. After `raceRestart()` clears `loc_result`, repeated worker failure can keep `trackPreview()` returning `None`. The callback exits before normal lost-localization timing is established. The watchdog can then wait indefinitely.

**Incremental test:** inject one exception per subsystem, then restore healthy input. Require no unhandled process termination, no blind positive propulsion and automatic recovery when valid data returns.

---

## 6. Battery and five-lap behavior

### Battery

There is no race-mode voltage-dependent state adjustment in the reviewed control path.

P27 started around 16.0 V and reached 13.7 V minimum. P37's 2347 fault occurred despite a 16.5 V starting pack. Battery condition matters alongside the brake-transition and traction behavior.

I support the plan's ≥16.4 V starting criterion and 16.6 V preference, subject to the team's normal battery procedures.

Use a fresh verified pack for the race. Compare the first and fifth laps for:

- Minimum loaded battery voltage.
- Maximum braking current and fault count.
- Wheel-to-body speed discrepancy.
- Hairpin exit speed at full lock.
- Localization loss and command timing.

The race test should include the standing launch. Five flying laps have a different electrical and timing profile.

### Does anything stop the car after five laps?

**No.**

`N:745–755,1541–1555,3736–3742` implement optional lap-based speed ramping.

In #37:

```yaml
speed_ramp_start: 0.0
speed_ramp_laps: 1
```

The zero ramp start leaves `self.ramp=None`. The associated lap counter is inactive.

There is no five-lap finish state, no finish-line STOP and no automatic shutdown. The car will continue into lap six and beyond.

If the ramp were enabled, its count relies on a valid localization-index transition from the last 20% to the first 20% of the raceline. A PF jump, backwards traversal or marshal relocation could create or lose a count.

**Resolve the finish procedure before the race.** Confirm how the organizer ends autonomous running after the timed fifth lap. I would not add a last-minute five-wrap hard stop based solely on this counter, particularly with another moving vehicle on track.

---

## 7. What the current simulator can falsely reassure you about

`tools/agent_sim_h2h.py` is valuable for policy and node behavior, but several important boundaries are stubbed or simplified.

| Simulator location | Difference from the car |
|---|---|
| `:42` | Default `SIM_TRACK` points to a Final1215L artifact in another tree |
| `:250–268` | Scripted opponent normally follows our raceline coordinates |
| `:294–300` | Forces active H2H and disables the odometry yaw correction |
| `:308–314` | ROS stubs and `TELEOP_HOLD=-1.0` |
| `:422–438` | Simulated fast-release acknowledgement after 2 ms |
| `:818–819` | Missing commands can become zero after 100 ms, unlike actual watchdog arbitration |
| `:1704–1705` | Default agent file is an older race161 config |

One additional car-stack discrepancy is worth recording. `C/vesc.yaml:40` specifies `use_servo_cmd_to_calc_angular_velocity: false`, while `vesc_to_odom.cpp:51–67` initializes `use_servo_cmd_` to true and declares the parameter without assigning the returned value. The recorded car odometry does contain substantial angular velocity. The actual odometry behavior should be preserved and measured in the replay harness before changing this setting.

For the 5090 agent, my first requested additions would be:

```text
gate_frozen_wall_bias
trail_pf_flicker
watchdog_double_trip_mux_tail
remap_split_brain
brake_stale_wheel
trail_only_invariant
same_place_double_recovery
visibility_budget
shortcut_xy_merge
identity_swap_detector_pause
```

For every scenario, evaluate the final applied command as well as the planner's output. A safe `v_cap` alone is insufficient evidence that the VESC received a safe command.

---

## 8. My freeze decision

### Fix before freeze

| Order | Change | Reason |
|---:|---|---|
| 1 | Pass the selected agent YAML to the watchdog | Confirmed deployment error, potential DNF |
| 2 | Synchronize morning `course`, `map_dir`, `race_map_dir` | Prevent invisible recovery failure |
| 3 | Enforce `path=None` for TRAIL ONLY | Confirmed violation of the race decision |
| 4 | Correct frozen-pose start-gate alignment | Strong real-scan replay evidence |
| 5 | Prevent blind kick and acceleration after PF loss | Confirmed guard-order problem |
| 6 | Make recovery acceptance and follow history generation-aware | Prevent stale state crossing physical events |
| 7 | Verify brake shaper and actual mux ownership on the car | Current car evidence predates the latest code |

### Keep conservative

- **#37** as the baseline.
- **#53** only after end-to-end release and watchdog validation.
- No unvalidated speed-increase rule, controller switch or launch-slip experiment.
- No overtaking.
- No reliance on keyboard intervention after `r`.
- No blind timeout release against a positively observed stationary opponent.
- No changes to VESC electrical protection limits.

**Bottom line:** The most valuable new result is the P27 replay. The strongest deployment finding is the watchdog YAML mismatch. The clearest H2H implementation defect is the cached passing spline under TRAIL. I would address those three before spending another battery on extracting 0.1 s from the hairpin.

The in-memory results establish the specific software behaviors described above. The complete ROS graph, installed car binaries, morning map, physical braking response and actual opponent's shortcut trajectory still require verification.