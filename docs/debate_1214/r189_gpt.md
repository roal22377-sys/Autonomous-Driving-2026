# Round 189 — Standing launch and lap 1

**Keep 675 (run 37) as the race baseline. Fix the launch trigger before testing run 41.** The apparent 0.30 s advantage of 674 comes almost entirely from lap timing. There is substantial wheel-speed excess during acceleration, but the logs do not establish that reducing motor torque will improve acceleration.

The realistic target from the available evidence is approximately **10.9–11.0 s from the first drive command**. Getting to 10.6 s requires a significant improvement in actual traction or acceleration.

I analyzed all eight requested starts, replayed both RMA checkpoints, and ran additional closed-loop launch simulations. I left the hairpin reference work to r188. No VESC limits or repository files were changed.

## 1. Why 674 apparently beat 675 by 0.30 s

### The lap timer is giving 674 a head start

I reproduced P36 exactly using the existing nearest-raceline-index lap splitting method in `tools/lap_sector_loss.py`.

| Timing measurement | 2305 · 674 | 2312 · 675 |
|---|---:|---:|
| First positive `/ackermann_cmd` | 328.519 | 74.204 |
| Start of the reported lap relative to that command | **+0.348** | **−0.026** |
| End of the reported lap | 11.098 | 11.023 |
| Published lap 1 | **10.750** | **11.049** |
| First command → next physical `s=0` | 11.093 | 10.985 |
| First command → own starting position after one revolution | **11.053** | **11.083** |
| First command → own starting position after five revolutions | 51.917 | **51.623** |

2305 started approximately 0.30 m upstream of the raceline origin. The lap splitter discarded the initial partial lap, including 348 ms of acceleration. 2312 started approximately 0.76 m downstream and the splitter retained the entire acceleration.

**The corrected lap-1 difference is 0.030 s**, within localization and run-to-run uncertainty. The corrected five-lap comparison actually strengthens the case for 675.

### Physical launch comparison

The following uses scan-to-map position estimates, with positive lateral error to the left of the raceline. Wheel speed is VESC ERPM divided by 2975.

| Measurement | 674 | 675 |
|---|---:|---:|
| Start `s` | −0.30 m | +0.76 m |
| Lateral error | −0.021 m | −0.139 m |
| Heading error | −2.95° | −11.95° |
| Initial speed command | 7.283 | 6.295 m/s |
| Initial steering command | −0.141 | +0.133 rad |
| Battery immediately before launch | 16.42 | 16.32 V |
| First wheel motion, >0.2 m/s | 45 ms | 46 ms |
| Median motor current, 0.05–1.60 s | 29.95 | 29.98 A |
| Wheel distance at 0.5 s | 0.526 | 0.534 m |
| Independent scan displacement at 0.5 s | 0.220 | 0.222 m |
| Body reaches +2 m | 1.302 | 1.359 s |
| Body reaches +4 m | 1.737 | 1.733 s |
| Wheel reaches 4 m/s | 1.268 | 1.344 s |
| Heading change in first second | −5.3° | +16.8° |
| Peak wheel speed before corner | 6.11 | 5.57 m/s |

674 had better placement and gained approximately 57 ms by 2 m. That advantage disappeared by 4 m. The 675 start had less distance available before the first corner.

I also swapped the two checkpoints on identical recorded observations in open-loop replay. The initial command changed by only 0.035–0.049 m/s. The mean difference at `s=2–5.5` was 0.033–0.063 m/s.

The approximately 1 m/s difference between the two *logged* initial commands is largely explained by their different starting observations.

## 2. Physical gate splits for every start

### Measurement method

- `t=0` is the first positive post-mux `/ackermann_cmd`.
- The closed `Final1216L_l1207` raceline measures **47.7049 m**, including its closing segment.
- I re-registered LiDAR scans against `maps/run_1216_1335`, using logged poses as initialization, then projected onto raceline segments and interpolated gate crossings.
- `+2` and `+4` are distances along the raceline from the particular starting position. `s4`, `s6`, etc. are fixed map gates.
- Each flying baseline uses subsequent completed clean revolutions between the same gates. The number of flying laps is shown as `N`.
- Independent crossings derived from logged localization agree within approximately 0.05 s at +4 m. Interpret hundredths as estimates.

### Starts near `s=0`

All entries are cumulative seconds from the first command.

| Log | Model | Start s | +2 | +4 | s4 | s6 | s8.6 | s11 | s17.3 | s29 | s37.9 | Lap 1 | Flying median | N |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1709 | 622 | 0.20 | 1.32 | 1.73 | 1.70 | 2.08 | 2.78 | 3.83 | 5.95 | 7.64 | 9.41 | 11.18 | 10.25 | 6 |
| 1940 | 622 | 0.17 | 1.30 | 1.71 | 1.68 | 2.06 | 2.79 | 3.77 | 5.92 | 7.63 | 9.38 | 11.15 | 10.28 | 5 |
| 2018 | 622 | −0.17 | 1.37 | 1.80 | 1.83 | 2.21 | 2.92 | 3.91 | 6.25 | 7.95 | 9.76 | 11.49 | 10.27 | 5 |
| 2159 | 622 | 1.01 | 1.41 | 1.79 | 1.59 | 1.95 | 2.79 | 3.92 | 6.12 | 7.83 | 9.63 | 11.54 | 10.41 | 5 |
| **2305** | **674** | **−0.30** | **1.30** | **1.74** | **1.78** | **2.13** | **2.85** | **3.88** | **5.93** | **7.59** | **9.41** | **11.05** | **10.22** | 5 |
| **2312** | **675** | **0.76** | **1.36** | **1.73** | **1.59** | **1.96** | **2.73** | **3.74** | **5.77** | **7.47** | **9.25** | **11.08** | **10.16** | 6 |

### Starts near `s=23–24`

These are genuine standing starts on the opposite straight. The earlier reports primarily counted their subsequent `s=0`-to-`s=0` laps.

| Log | Model | Start s | +2 | +4 | s29 | s31 | s33 | s37.9 | s0 | s8.6 | s17.3 | Lap 1 | Flying median | N |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2122 | 622 | 23.51 | **1.21** | **1.63** | 1.87 | 2.17 | 2.54 | 3.64 | 5.37 | 7.01 | 10.26 | 11.31 | 10.29 | 2 |
| 2156 | 622 + HPA | 23.57 | 1.32 | 1.75 | 1.99 | 2.29 | 2.68 | 3.75 | 5.48 | 7.14 | 10.58 | 11.64 | 10.51 | 4 |

2122 is the best physical acceleration example in this set. It reaches 4 m approximately **0.10 s faster than either 674 or 675**.

### Where lap 1 loses time

Cumulative standing-minus-flying time, in seconds. The first corner exit is `s11` on grid A and `s37.9` on grid B.

| Log | +2 m | +4 m | First corner entry gate | First corner exit | Entire lap |
|---|---:|---:|---:|---:|---:|
| 1709 | +1.03 | +1.17 | +1.16 | +1.12 | +0.94 |
| 1940 | +1.03 | +1.16 | +1.16 | +1.07 | +0.87 |
| 2018 | +1.09 | +1.24 | +1.25 | +1.17 | +1.22 |
| 2122 | +0.97 | +1.15 | +1.21 | +1.13 | +1.02 |
| 2156 | +1.08 | +1.28 | +1.34 | +1.24 | +1.13 |
| 2159 | +1.12 | +1.22 | +1.18 | +1.31 | +1.13 |
| 2305 | +1.03 | +1.19 | +1.20 | +1.07 | +0.84 |
| 2312 | +1.07 | +1.17 | +1.14 | +1.09 | +0.92 |
| **Median** | **+1.05** | **+1.18** | | | **+0.98** |

The main opportunity is concentrated in the **first 1.3 s and first 2 m**. Approximately 1.05 s has already been lost there. Some of the deficit is recovered subsequently because the standing lap enters corners in a more favorable state.

## 3. Current limitation and traction limitation

### Both effects are present in the measurements

I independently registered scans approximately 0.5 s after launch against the stationary pre-launch scan, without using wheel odometry for displacement.

| Log | ERPM-integrated travel | LiDAR displacement | Excess wheel travel | Median motor current |
|---|---:|---:|---:|---:|
| 1709 | 0.532 | 0.227 | 0.305 m | 29.9 A |
| 1940 | 0.548 | 0.253 | 0.295 m | 30.0 A |
| 2018 | 0.517 | 0.215 | 0.302 m | 30.0 A |
| 2122 | 0.548 | 0.252 | 0.296 m | 29.9 A |
| 2156 | 0.532 | 0.207 | 0.325 m | 29.9 A |
| 2159 | 0.552 | 0.210 | 0.342 m | 30.0 A |
| 2305 | 0.526 | 0.220 | 0.306 m | 29.9 A |
| 2312 | 0.534 | 0.222 | 0.312 m | 30.0 A |

Across all eight launches, motor current from 0.05–1.60 s has a median of **29.96 A**, with a 10th–90th percentile range of 28.38–31.55 A. Duty ranges approximately 0.06–0.30.

The displacement discrepancy also persists beyond 0.5 s.

| Time | Median integrated wheel distance | Median scan-map progress | Median wheel speed |
|---|---:|---:|---:|
| 0.20 s | 0.122 | 0.047 m | 1.06 m/s |
| 0.35 s | 0.306 | 0.110 m | 1.34 m/s |
| 0.50 s | 0.533 | 0.234 m | 1.74 m/s |
| 0.75 s | 1.020 | 0.528 m | 2.19 m/s |
| 1.00 s | 1.618 | 0.977 m | 2.78 m/s |
| 1.25 s | 2.439 | 1.756 m | 3.71 m/s |
| 1.50 s | 3.489 | 2.762 m | 4.88 m/s |

My interpretation:

- **Current saturation is established.** A higher initial speed request offers practically no additional motor torque.
- **Substantial early slip is likely.** Approximately 58% of indicated wheel travel at 0.5 s is missing from body displacement.
- Low-speed sensorless motor estimation could account for part of the discrepancy. `/odom` is derived from ERPM, so comparing those two cannot independently establish tire slip.
- The difference in displacement cannot be explained by ordinary 20–50 ms timestamp uncertainty alone.
- We have no measured tire-force-versus-slip curve. We cannot assume that recovering 0.30 m of wheel travel translates into recovering 0.30 m of body travel.

### How much speed-command margin actually changes current?

I grouped motor-current samples from the first laps at wheel speeds between 1 and 3.2 m/s, excluding the initial launch, using speed command approximately 20 ms earlier.

| Command minus wheel speed | Median motor current | Samples |
|---|---:|---:|
| 0–0.10 m/s | 11.1 A | 50 |
| 0.10–0.20 | 13.6 A | 44 |
| 0.20–0.40 | 17.8 A | 114 |
| 0.40–0.60 | 23.7 A | 104 |
| 0.60–0.90 | 28.6 A | 115 |
| 0.90–1.30 | 29.9 A | 79 |

This is an empirical guide, affected by PID history, acceleration and cornering. It explains why a gentle-looking command ramp can still produce full current.

### Run 34

Current `tools/today.sh` maps run 34 to **675** with the hold ceiling.

```text
t ≤ 0.20       ceiling = 2.0
t > 0.20       ceiling = 2.0 + 6.0 × (t − 0.20)
```

On the recorded wheel trajectories, the minimum speed-command margin is **0.78–0.93 m/s**. It spends zero time below 0.50 m/s margin.

**Verdict:** probably retains essentially full current through the period of greatest wheel-speed excess. Low expected gain.

### Run 41 — launch B

The implemented ceiling is

```text
t ≤ 0.60
    raw = max(
        2.0 − 2.0 × max(t − 0.10, 0),
        3.0 × max(t − 0.12, 0) + 0.45,
        v_wheel + 0.12
    )
    ceiling = rate_limit(raw, down=2.0, up=6.0)

t > 0.60
    ceiling += 6.0 × dt

command = min(policy_command, ceiling)
```

With the launch correctly armed, replaying the actual checkpoint inputs gives approximately:

| Time | Run 34 | Run 41 |
|---|---:|---:|
| 0.10 | 2.00 | 1.98 |
| 0.20 | 2.04 | 1.80 |
| 0.30 | 2.60 | 1.60 |
| 0.35 | 2.90 | 1.50 |
| 0.40 | 3.20 | 1.48–1.52 |
| 0.50 | 3.80 | 1.64–1.68 |
| 0.60 | 4.40 | 2.04–2.07 |
| 0.80 | 5.60 | 3.24–3.27 |

Run 41 is a meaningful traction experiment. On the fixed recorded trajectories, the margin falls below 0.25 m/s for approximately 0.29 s. Delayed wheel feedback can even put the ceiling briefly below actual wheel speed.

It could remove too much torque. The `v_wheel + 0.12` term follows wheelspin upward and cannot independently measure body speed.

### A softer candidate if run 41 is too aggressive

Use the existing slip logic with one additional configurable wheel margin.

```yaml
launch_test: true
launch_mode: slip
launch_hold_v: 2.0
launch_hold_t: 0.45
launch_body_acc: 3.0
launch_margin: 0.45
launch_ramp: 6.0
launch_wheel_margin: 0.42  # new parameter replacing hard-coded 0.12
```

Keep the existing +6/−2 ceiling rates. Expected ceiling on recorded wheel trajectories is 2.00 → 1.82 → 1.63 → 1.77 → 2.21 → 2.76 m/s at 0.10–0.60 s in 0.10 s increments.

The minimum replayed margin remains approximately 0.17–0.27 m/s. This is a less aggressive torque-reduction experiment.

### Closed-loop simulation

I ran 675 with the repository's `REAL_p50` simulator, current speed slew and braking-onset parameters, on both grids, six repetitions per grid and arm. I also tested a sensitivity case with acceleration multiplied by 0.43 below 2.4 m/s, selected to reproduce the observed approximately 1.35 s to 2 m.

The simulator does not reproduce the physical transient launch wheelspin. The second case is a low-speed acceleration sensitivity test. Neither is a validated traction-control model.

| Arm | Change in time to 4 m, nominal grid A/B | Change with weak initial acceleration A/B |
|---|---:|---:|
| 37 unchanged | 0 / 0 | 0 / 0 |
| 34 hold 0.20 s | +0.056 / +0.034 | +0.006 / 0.000 |
| 41 slip ceiling | +0.381 / +0.359 | +0.050 / +0.017 |
| Softer candidate | +0.296 / +0.247 | +0.045 / +0.014 |
| Straight steering for 0.40 s | −0.002 / 0.000 | +0.001 / 0.000 |

Positive means slower.

The existing run-41 simulation warning of approximately +0.33 s to 4 m is credible. A real tire-grip improvement must compensate for this torque reduction.

**Race default remains full policy speed with normal steering.** A fixed straight-steering override offers negligible benefit in simulation and prevents correction of a poor initial heading on the actual car.

## 4. Important implementation finding — 34 and 41 can silently do nothing

This needs fixing before interpreting the next launch experiment.

The relevant files are:

- `src/f1tenth_ros/f1tenth_stack/config/mux.yaml`
- `src/f1tenth_ros/f1tenth_stack/f1tenth_stack/agent_node.py`
- `src/f1tenth_ros/teleop_tools/key_teleop/key_teleop/key_teleop.py`

The keyboard's `r` stops publishing teleop. The mux releases the higher-priority teleop input after **0.20 s**. The agent considers teleop active for **0.25 s after its last received teleop callback**, with a subscription queue depth of 10.

`launchCeiling()` returns immediately while `teleop_active`. When it eventually becomes false, the launch state machine requires wheel speed below 0.3 m/s. At 0.5 m/s or above it permanently marks the launch done.

The car can therefore already be accelerating before the launch logic becomes eligible.

### Checkpoint replay evidence

I reconstructed the normalized observations, 12-command history, RMA history and logged preview using the actual checkpoints. The history-reset duration that best reproduces the logged outputs was:

| Log | Inferred first retained history step | Wheel speed then | Raw speed replay MAE, first 3.2 s |
|---|---:|---:|---:|
| 2305 | 0.355 s | 1.302 m/s | 0.0043 m/s |
| 2312 | 0.184 s | 0.978 m/s | 0.0035 m/s |

The reset timing is inferred because the teleop callback state itself was not recorded.

I then replayed the actual `launchCeiling()` function.

| Log | Run 34 capped steps | Run 41 capped steps |
|---|---:|---:|
| 2305, inferred existing timing | **0** | **0** |
| 2312, inferred existing timing | **0** | **0** |
| 2305, correctly synchronized launch | 43 | 51 |
| 2312, correctly synchronized launch | 41 | 51 |

### Required node-side correction

Use an explicit first-race-release event, generated by the existing single `r` keypress.

- Publish a fresh release sequence on the `s → r` transition.
- Use latest-only teleop subscription depth 1 for agent state observation.
- Synchronize mux handover and launch eligibility to that release.
- Arm only at an established standstill, `|v| < 0.30 m/s`, valid localization and clear start gate.
- Begin the experimental ceiling with the first selected positive autonomous command.
- Cancel eligibility permanently after a race hold/restart or completed launch.
- Preserve teleop stop priority, watchdog, H2H stopping, start-clear checks, start kick and all VESC guards.
- Log release timestamp, actual mux handover, launch state, ceiling, wheel speed and capped-step count.

**Until that is fixed, an experimental start with no `[rule] launch_test` activation and no measured 2.0 m/s first command is an invalid trial.**

### Separate opportunity — the `r` handover delay

| Log | Last teleop → first positive mux command | First command → wheel motion |
|---|---:|---:|
| 1709 | 0.209 | 0.052 s |
| 1940 | 0.742 | 0.047 s |
| 2018 | 0.240 | 0.047 s |
| 2122 | 0.204 | 0.043 s |
| 2156 | 0.210 | 0.039 s |
| 2159 | 0.211 | 0.037 s |
| 2305 | 0.220 | 0.045 s |
| 2312 | 0.227 | 0.046 s |

P31 correctly identifies the short command-to-motion delay. It misses the earlier mux handover interval.

The exact keyboard event is absent from the bags. Teleop normally publishes every 18 ms, so the last message provides a close proxy. 1940 also had a gap in agent publication.

An explicit, validated release could plausibly recover **0.15–0.19 s from the race signal**. This gain applies to a signal-based race clock. It contributes zero to a lap metric that starts at the first positive command.

Do not simply reduce every mux timeout. The measured teleop message stream occasionally has gaps exceeding 50 ms.

## 5. First-corner braking and RMA history

### The policy already brakes later on lap 1

I defined commanded braking onset as the first three consecutive VESC samples with speed command at least 0.15 m/s below wheel speed, above 4.5 m/s. Negative motor current provides a separate physical check.

| Log | Standing brake s | Flying brake s | First sustained negative current s | Standing peak speed |
|---|---:|---:|---:|---:|
| 1709 | 4.09 | 1.93 | 4.73 | 5.85 |
| 1940 | 3.90 | 2.13 | 4.38 | 5.93 |
| 2018 | 3.75 | 2.12 | 4.39 | 5.91 |
| 2122 | 28.95 | 26.62 | 30.34 | 6.94 |
| 2156 | 29.06 | 26.58 | 30.37 | 6.85 |
| 2159 | 4.74 | 1.93 | 5.70 | 5.65 |
| 2305 | 3.50 | 1.94 | 4.29 | 6.11 |
| 2312 | 4.42 | 2.05 | 5.19 | 5.57 |

For the two main candidates:

| Metric | 674 standing / flying | 675 standing / flying |
|---|---:|---:|
| Wheel speed at s4 | 5.92 / 6.22 | 5.22 / 6.21 |
| Wheel speed at s6 | 4.70 / 4.74 | 4.76 / 4.67 |
| Wheel speed at s7.5 | 3.26 / 2.70 | 2.85 / 2.55 |
| s4→11 time | **2.103 / 2.234** | **2.146 / 2.209** |
| Minimum wheel speed s4→11 | 1.56 / 1.39 | 1.68 / 1.58 |

The standing start reaches approximately the same speed by `s6` and carries more speed into `s7.5`. Its first-corner section is already 0.13 s faster for 674 and 0.06 s faster for 675.

The opposite-grid starts also traverse `s29–37.9` approximately 0.07–0.10 s faster than their flying medians.

**Do not add a lap-1 brake delay.** There is no consistent early-braking loss to recover.

### Does empty RMA history matter?

Yes. Its effect is measurable.

At `s4`, the reconstructed RMA history contains approximately 50–51 retained steps out of 240. It fills around 6.87–7.15 s after launch.

I replayed the checkpoints with the recorded observations and commands, changing the adaptation history. The following is the change in mean raw policy speed over `s2–5.5`.

| History experiment | 674 | 675 |
|---|---:|---:|
| Normal empty initialization | 0 | 0 |
| Substitute flying-lap z at matching s | +0.394 | +0.303 m/s |
| Initialize with a real flying history and update normally | +0.357 | +0.277 m/s |
| Fill with 240 stationary observations and stopped actions | **−0.661** | **−0.549 m/s** |
| Freeze initial empty-history z | −0.003 | −0.022 m/s |

The stationary-history idea is counterproductive. A zero-filled normalized tensor is already the trained episode initialization. Repeated stationary observations represent a different state.

I additionally tested flying-history initialization in closed loop using 675's preceding simulated flying-lap history at matched starting positions.

- Grid A first-corner exit improved approximately 0.06 s.
- Grid B first-corner exit worsened approximately 0.01 s.
- The complete lap improvement was inconsistent, including a 0.047 s regression at the nominal `s=0` grid.
- Reproducing a 0.20–0.35 s delay in history accumulation changed median lap time by less than 0.01 s in the matched low-acceleration simulation.

**Keep the trained empty initialization.** If pursuing a separate experiment, initialize with a model-specific recorded 240×134 flying history only at grid A, update normally, and leave the observation's 12-command buffer initialized for a real standing start. Never carry this state into a recovery or unrelated checkpoint.

## 6. Which starting position?

**Prefer the opposite straight, `s≈23.85`, if the team can choose. Confidence is moderate-to-low.**

The available real-car comparison is confounded by model, battery, placement and the HPA controller in 2156. Neither 674 nor 675 has a measured start from that grid.

The evidence supporting the preference is:

- 2122 achieves the best measured +2 m and +4 m times.
- Both opposite-grid starts require very little initial steering.
- The opposite straight provides more space before meaningful braking.
- In 16 matched 675 simulation pairs with the low-speed acceleration sensitivity model, grid B won **12/16**, median advantage **0.056 s**. The middle 50% of differences favored B by 0.016–0.120 s.

The simulated absolute times were approximately 11.65 versus 11.60 s, slower than the real car. I would budget only **0.00–0.08 s** from grid selection until a paired car test confirms it.

### Exact placement

Coordinates below are calculated from the actual `Final1216L_l1207.npz` raceline and a centered tangent over ±0.15 m.

| Grid | s | Raceline x | Raceline y | Heading in map frame |
|---|---:|---:|---:|---:|
| A | 0.000 | 8.381 | 3.564 | −11.50° |
| A, if actual mark is downstream | 0.500 | 8.868 | 3.452 | −14.32° |
| B | 23.000 | 7.122 | 7.032 | −169.20° |
| B | 23.500 | 6.630 | 6.941 | −169.68° |
| **B, exact half lap** | **23.852** | **6.283** | **6.878** | **−169.76°** |
| B | 24.000 | 6.138 | 6.852 | −169.75° |

Placement rules:

- Respect the organizer's longitudinal starting mark. Match the tangent at that actual location.
- Target lateral error **within ±0.03 m** and heading error **within ±2°**. Re-place before release if outside ±0.06 m or ±4°.
- Center the steering mechanically before releasing.
- Confirm valid stationary localization for at least 0.5 s, with no pose jump and the start corridor clear.
- Use a matched fresh pack, preferably ≥16.4 V at rest, consistent tire cleaning and temperature.
- Use the same physical vehicle reference for placement and timing. `CarPreview.ref_pose()` is 0.04 m behind logged `base_link` because of the 0.13 versus 0.17 m LiDAR offsets. At exact half lap, the corresponding `base_link` target is approximately `(6.244, 6.871)`. The bumper must still comply with the actual race mark.

Do not deliberately copy 675's −12° heading error or place the car upstream to benefit from the existing timing bug.

## 7. One ranked list of changes and car tests

Expected savings below are provisional. The handover gain belongs to the race-signal clock. The remaining gains refer to command-to-finish timing.

| Rank | Change | Expected saving | Exact test and promotion rule |
|---|---|---:|---|
| **1** | Explicit single-`r` release and synchronized launch trigger | **0.15–0.19 s race clock** | Preserve existing priorities and safety gates. Verify 10 stationary stop/release sequences, including a blocked start, before driving. Then compare 3 existing versus 3 revised starts. Require median release-to-mux ≤0.06 s, no premature motion and no stop regression. |
| **2** | 675 run 37, precise alignment, fresh matched pack, grid B if available | **0.00–0.08 s** | 3 full standing laps per grid, alternating A/B/B/A/A/B. Placement ±3 cm and ±2°. Prefer B if median advantage ≥0.04 s with no new instability. |
| **3** | Run 41 traction experiment | **0 credited initially**, possible 0.05–0.15 s upside | Compare 37/41/41/37/37/41 on the assigned grid. Existing 2.0 m/s kick, 0.60 s slip ceiling, body acceleration 3.0, margin 0.45, wheel margin 0.12, ramp +6. Require ≥0.05 s median gain to 4 m and faster first-corner exit. |
| **4** | Softer slip ceiling if 41 reduces current excessively | **0.00–0.08 s exploratory** | Same 6-start comparison against 37. Change only `launch_hold_t=0.45` and wheel margin to 0.42. Require the same promotion criteria. |
| **5** | Flying-history initialization, grid A only | **0.00–0.06 s through first corner**, whole-lap gain uncertain | Baseline versus model-specific 240-step rolling seed, 3 full starts each. Require ≥0.05 s faster median lap 1 and no deterioration in minimum corner speed, lateral error or laps 2–3. |
| **6** | Run 34, fixed straight steering, extra first-corner acceleration | **Approximately 0 s** | Deprioritize. Run 34 is useful as a diagnostic control if needed. Leave steering and first-corner braking with the policy. |

### Mandatory measurement and abort criteria

For each experimental start, restart the agent so the first-launch state machine is rearmed. Use one `r`. Keep the circuit clear for launch testing and record side-on video, preferably at 120 fps.

Record:

- `r` event, first accepted command, first wheel motion.
- Actual first speed command, `launch_hits` and release timestamp.
- Body displacement at 0.25, 0.50 and 1.00 s.
- ERPM displacement and motor current over the same intervals.
- Time to +2 m, +4 m, first brake, first-corner exit and full revolution.
- Heading error, lateral error, battery voltage, VESC faults and holds.

**Reject the trial** if the ceiling never activates, the initial experimental command exceeds 2.1 m/s, or localization is unreliable.

**Abort the arm immediately** for a VESC fault, unintended stop, visible hesitation or oscillation, loss of localization, contact, or a new sustained lateral error exceeding 0.20 m during the first 4 m.

For promotion, require at least two of three paired wins, median improvement ≥0.05 s to 4 m, improvement retained at corner exit, and three subsequent clean full standing laps. Reduced wheelspin alone is insufficient.

## 8. Can launch changes alone reach 10.6 s?

The corrected target calculation is more demanding than the original P36 numbers suggest.

| | 674 | 675 |
|---|---:|---:|
| Corrected standing lap | 11.053 | 11.083 |
| Required saving | 0.453 | 0.483 |
| Current time to +4 m | 1.737 | 1.733 |
| Required +4 m time with identical remainder | **1.285** | **1.250** |
| Equivalent constant acceleration after 40 ms response | 5.16 | 5.46 m/s² |

The best real +4 m time among all eight starts is 1.632 s.

Even matching that start would put 675 around **10.98 s**, assuming the rest of its lap remained unchanged. Achieving 10.6 s through launch alone would require near-full available acceleration almost immediately from rest.

**My race recommendation is run 37, correct placement, synchronized release, unchanged VESC protection, and a properly instrumented run-41 comparison.** The release delay is the clearest recoverable race-clock loss. Traction control is the remaining experiment with meaningful upside, but it needs real-car evidence before promotion.

The analysis and simulation were performed in memory because this workspace is read-only. The Markdown above is the round report. No implementation was deployed, and the newer brake shaper that arrived during analysis was not included in the closed-loop sensitivity simulations. Keep it enabled during physical testing.