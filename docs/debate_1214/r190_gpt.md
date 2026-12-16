# Round 190 — 675 car analysis and race-day recommendation

**Keep 675 as the race policy. Test fast release (#53) first, retain the VESC shaper, and let the localization and control threads stabilize before releasing the car. Test #42 before the broader speed floors.**

I found four important corrections to P37.

1. **2344's 50.80 s is not a standing-start five-lap result.** Its actual five revolutions from the first positive motor command took approximately **52.10 s**, versus **51.61 s for 2312**.
2. **The flying improvement is real.** On consistently interpolated physical gates, 2344 improved from 10.137 to 10.025 s, of which approximately **84 ms came from the hairpin + S**.
3. **2350 hit 3 is an inside-wall collision during the right-hand S1.** Its yaw response was already stronger than normal entering S1. A generic understeer detector would miss the mechanism.
4. **The localization losses are predominantly a control-computer timing problem.** There is particularly strong evidence for the asynchronous pose-age rejection. The PF itself was accepting nearly every update during the first crash.

I analyzed the supplied logs read-only, including raw LiDAR, and replayed the actual `vescShape` implementation. The guard results below are open-loop command replays. They establish intervention timing and command reductions. They cannot establish the resulting vehicle trajectory or guarantee collision prevention.

---

# A. Where 2344 gained

## A1. Correct the five-lap comparison first

The two runs started on opposite straights.

| Measurement | 2312 | 2344 |
|---|---:|---:|
| First positive `/ackermann_cmd`, log time | 74.204 | 44.244 |
| Starting station | 0.74 m | **23.78 m** |
| Starting lateral offset | −0.130 m | +0.159 m |
| Starting heading error | −12.0° | **+0.3°** |
| Battery at launch | 16.3 V | 16.6 V |
| First subsequent crossing of s0 | +10.972 s | **+5.319 s** |
| First return to starting station | 11.069 s | 11.412 s |
| Fifth return to starting station | **51.613 s** | **52.095 s** |
| Independent result using logged PF poses | 51.629 s | 52.118 s |
| Published five-lap sum | 51.44 s | 50.80 s |

The lap splitter discards 2344's initial partial lap from s23.8 to s0. Its reported 10.79 s first lap is already a flying lap, although a particularly poor one because of the timing disturbance discussed in C.

There is also a smaller bias from summing durations between the first and last samples within each lap. This drops the intervals between successive lap records.

**For race predictions, use 51.6 s as the demonstrated standing-start reference.** The fresh-pack flying pace suggests that a clean run can improve that substantially, but 50.80 s from standing has not yet been demonstrated in these logs.

## A2. Physical sector timings

I reconstructed poses using the following common reference.

- `Final1216L_l1207.npz`, closed length 47.705 m.
- Raw scan registration against `maps/run_1216_1335/map.pgm`.
- Motion-compensated scan registration and approximately 100 ms scan-to-scan constraints.
- Smoothed trajectory combining those measurements with weak wheel-motion and localization priors.
- Continuous cubic raceline projection, with the −0.04 m correction from `base_link` to the simulator reference.
- Interpolated gate crossings.

Numbers below are estimates. Individual short sectors can move by tens of milliseconds with the trajectory estimator, particularly around the poorly constrained straights. My reconstructed 2312 F1–F4 zone mean is 4.116 s, versus 4.139 s in r188. I use the same reconstruction for both runs here.

### All flying laps

For 2344, P1 is its first complete s0-to-s0 lap, followed by the ABBA sequence.

| Run / lap | Arm | 0–4.8 | 4.8–8.6 | 8.6–11 | 11–13.5 | 13.5–16.9 | 16.9–29 | 29–37.7 | 37.7–41.6 | 41.6–line | Lap |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2312 F1 | Base | .672 | 1.080 | 1.029 | .791 | 1.281 | 1.772 | 1.804 | .843 | .912 | 10.183 |
| 2312 F2 | Base | .658 | 1.055 | 1.039 | .819 | 1.164 | 1.829 | 1.801 | .809 | .908 | 10.081 |
| 2312 F3 | Base | .665 | 1.075 | .969 | .873 | 1.186 | 1.809 | 1.858 | .784 | .905 | 10.125 |
| 2312 F4 | Base | .684 | 1.152 | .919 | .807 | 1.226 | 1.803 | 1.868 | .770 | .927 | 10.158 |
| 2312 F5 | Base | .654 | 1.149 | 1.114 | .827 | 1.183 | 1.828 | 1.837 | .845 | .917 | 10.354 |
| 2312 F6 | Base | .676 | 1.087 | 1.037 | .847 | 1.258 | 1.791 | 1.912 | .771 | .954 | 10.306 |
| 2344 P1 | Base | .649 | 1.037 | 1.038 | .834 | 1.224 | 2.080 | 2.116 | .927 | .899 | 10.803 |
| 2344 P2 | OFF | .686 | 1.090 | .928 | .850 | 1.129 | 1.793 | 1.756 | .852 | .913 | **9.997** |
| 2344 P3 | ON | .676 | .977 | 1.040 | .852 | 1.161 | 1.796 | 1.794 | .799 | .918 | 10.012 |
| 2344 P4 | ON | .682 | 1.047 | 1.011 | .789 | 1.201 | 1.801 | 1.800 | .819 | .912 | 10.062 |
| 2344 P5 | OFF | .673 | 1.090 | .987 | .795 | 1.183 | 1.801 | 1.787 | .807 | .908 | 10.030 |
| 2344 P6 | Base | .695 | 1.037 | .997 | .800 | 1.155 | 1.808 | 1.800 | .809 | .919 | 10.021 |

### Fine gates

All entries in milliseconds. The final column compares the first four 2312 flying laps against the four ABBA laps of 2344. Negative means 2344 gained time.

| Gate | 2312 F1 | F2 | F3 | F4 | 2344 OFF | ON | ON | OFF | Δ mean |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0–4 | 547 | 531 | 541 | 559 | 559 | 547 | 554 | 541 | +6 |
| 4–4.8 | 125 | 126 | 124 | 126 | 127 | 129 | 128 | 133 | +4 |
| 4.8–6.3 | 282 | 284 | 290 | 293 | 294 | 292 | 290 | 294 | +5 |
| 6.3–7.6 | 350 | 347 | 361 | 401 | 387 | 344 | 363 | 362 | −1 |
| **7.6–8.6** | 447 | 424 | 424 | 459 | 409 | 340 | 394 | 434 | **−44** |
| **8.6–9.2** | 371 | 383 | 328 | 319 | 294 | 317 | 361 | 340 | **−22** |
| 9.2–10 | 370 | 368 | 351 | 320 | 346 | 428 | 365 | 363 | +23 |
| 10–11 | 287 | 288 | 291 | 280 | 288 | 295 | 286 | 284 | +2 |
| 11–12.4 | 414 | 450 | 508 | 424 | 495 | 478 | 422 | 424 | +6 |
| 12.4–13.5 | 377 | 369 | 365 | 382 | 355 | 374 | 367 | 370 | −7 |
| **13.5–14.25** | 278 | 259 | 259 | 263 | 219 | 236 | 256 | 246 | **−26** |
| **14.25–15.5** | 579 | 507 | 518 | 554 | 498 | 532 | 546 | 525 | **−14** |
| 15.5–16.9 | 423 | 398 | 409 | 410 | 412 | 393 | 399 | 411 | −6 |
| 16.9–17.3 | 105 | 138 | 125 | 122 | 128 | 127 | 137 | 125 | +7 |
| 17.3–20 | 499 | 511 | 508 | 506 | 503 | 505 | 503 | 508 | −1 |
| 20–29 | 1169 | 1180 | 1176 | 1176 | 1162 | 1163 | 1160 | 1168 | −12 |
| 29–33 | 706 | 691 | 695 | 698 | 701 | 690 | 697 | 703 | 0 |
| 33–34 | 251 | 239 | 258 | 253 | 235 | 239 | 243 | 238 | −12 |
| **34–37.7** | 847 | 870 | 905 | 917 | 820 | 865 | 860 | 846 | **−37** |
| 37.7–37.9 | 40 | 41 | 40 | 38 | 40 | 42 | 38 | 55 | +4 |
| 37.9–41.6 | 802 | 768 | 744 | 733 | 812 | 757 | 780 | 752 | +14 |
| 41.6–line | 912 | 908 | 905 | 927 | 913 | 918 | 912 | 908 | 0 |

The useful decomposition is straightforward.

| Section | 2312 | 2344 | Gain |
|---|---:|---:|---:|
| Hairpin entry 4.8–8.6 | 1.090 | 1.051 | 40 ms |
| Hairpin exit 8.6–11 | .989 | .992 | −2 ms |
| S1 11–13.5 | .823 | .821 | 1 ms |
| S2 13.5–16.9 | 1.214 | 1.168 | **46 ms** |
| **Connected zone 4.8–16.9** | **4.116** | **4.032** | **84 ms** |
| Straight 16.9–29 | 1.804 | 1.798 | 6 ms |
| Loop 29–41.6 | 2.634 | 2.603 | 31 ms |
| Whole lap | 10.137 | 10.025 | **112 ms** |

## A3. Pack, placement or trajectory?

### The straight is almost unchanged

| Measurement, flying laps | 2312 | 2344 |
|---|---:|---:|
| Loaded voltage s20–29 | 16.02 V | 16.33 V |
| Mean motor current s16.9–20 | 29.95 A | 29.96 A |
| Wheel speed at s20 | 6.34 | 6.35 |
| Mean wheel speed s20–29 | 7.86 | 7.86 |
| Peak wheel speed | 8.47 | 8.48 |
| Time s17.3–29 | 1.681 | 1.668 |

2344 has approximately 0.3 V more under load, but the acceleration phase is already at the same motor-current limit. The entire straight gain is about 13 ms from s17.3.

The fresh pack remains desirable. These measurements do not support attributing the 112 ms flying improvement primarily to greater straight-line acceleration.

### The trajectory changed in exactly the profitable places

| Measurement | 2312 | 2344 |
|---|---:|---:|
| s7.6–8.6 mean wheel speed | 2.25 | **2.42** |
| s7.6–8.6 mean speed command | 1.96 | **2.15** |
| s7.6–8.6 mean lateral error | +0.005 | **+0.058** |
| Estimated path length s7.6–8.6 | 1.003 m | .946 m |
| s8.6 body speed | 1.91 | 2.09 |
| s9.2 body speed | 1.67 | 1.57 |
| s13.5 lateral error | −0.001 | **+0.056** |
| Estimated path length s13.5–16.9 | 3.314 m | 3.276 m |
| Mean body speed s13.5–16.9 | 2.73 | 2.81 |
| Estimated whole-zone path length | 11.717 m | 11.574 m |

The hairpin improvement is a combination of a tighter inside trajectory and carrying more speed through the apex. Part of that advantage is surrendered immediately after s9.2.

The S2 gain also involves geometry. Its average command actually decreases slightly.

The better starting heading of 2344 is real. The different starting station and the first-lap timing disturbance prevent a clean placement comparison.

## A4. Did the 15 ms lead work?

| Measurement | OFF, P2/P5 | ON, P3/P4 | ON minus OFF |
|---|---:|---:|---:|
| Whole lap | 10.014 | 10.037 | +24 ms |
| s4.8–16.9 | 4.025 | 4.039 | +14 ms |
| s12.4–16.9 | 1.518 | 1.552 | +34 ms |
| s13.5–16.9 | 1.156 | 1.181 | +25 ms |
| s12.4–17.3 | 1.645 | 1.684 | +40 ms |

There is an interesting logging detail. The 2344 `agent_node.log` is truncated at 8192 bytes, during P4.

I inverted the steering-lead formula using the published steering, original 70 ms history rule, reconstructed preview gates and raw clearance. This reproduces the logged P3 result of eight steps and +0.084 rad. It also reproduces 2350's six and eight steps on its two ON passes.

For 2344 P4, the same reconstruction indicates approximately seven additional modified samples, with a maximum around +0.079 rad.

| 2344 | Estimated steering-zero advance | Actual yaw-zero station |
|---|---:|---:|
| P2 OFF | — | 12.843 |
| P3 ON | 18 ms | 12.892 |
| P4 ON | 22 ms | 12.928 |
| P5 OFF | — | 12.880 |

The command lead appears to have acted on both ON laps. The second activation is inferred because the log ends early.

**The command moved earlier, but the body yaw reversal did not move earlier. Retire #38 and #39 from today's speed experiments.**

---

# B. Reconstructing the three crashes

## B1. An important yaw-rate measurement limitation

`odom.csv` contains a steering-derived angular velocity. During full lock, its values follow

\[
r_{\rm odom}=\frac{v_{\rm wheel}\tan(\delta_{\rm servo})}{0.35}.
\]

For example, immediately before hit 3, wheel speed 3.3815 m/s produces an odometry yaw rate of −5.265 rad/s. The reconstructed body yaw rate is approximately −2.15 rad/s.

**Do not implement a yaw-deficit guard using `/odom.twist.angular.z`.** It would compare the kinematic prediction with another version of the same prediction.

The yaw rates below come from reconstructed scan headings. Motor current and wheel speed come from `sensors_core.csv`, with ERPM divided by 2975.

I also checked the raw points against the r188 vehicle footprint, extending from −0.31 to +0.29 m longitudinally and ±0.15 m laterally, with the laser at +0.17 m. I use the first substantial cluster within approximately 1 cm of the footprint as the contact estimate. There is uncertainty of several centimetres and approximately one scan period.

## B2. Hit 1 — loop exit

| Log t | s | Wheel | Body | Cmd v | Steer | Body yaw rate | d | Current |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 53.865 | 34.0 | 3.67 | 3.65 | 3.91 | +.459 | +1.77 | −.36 | +10 |
| 54.333 | 35.5 | 3.94 | 3.56 | 3.77 | +.081 | +.88 | +.06 | +12 |
| 54.580 | 36.5 | 3.82 | 3.99 | 3.89 | −.131 | −.21 | +.30 | +2 |
| 54.852 | 37.7 | 4.27 | 4.32 | 3.77 | +.371 | **−.07** | +.07 | +12 |
| 54.924 | 37.95 | 3.75 | 4.14 | 3.08 | +.499 | +.62 | −.10 | +1 |
| 55.045 | 38.27 | 3.44 | 3.37 | 2.43 | +.500 | +1.56 | −.41 | −5 |
| 55.126 | 38.44 | 2.87 | 2.89 | ≈2 | +.500 | +1.57 | −.54 | −5 |

Velocities are m/s, steering radians, yaw rate rad/s, offsets metres and currents amperes throughout B.

The raw right-front gap falls through approximately 34 cm, 21 cm, 8 cm and zero between t=54.976 and 55.126.

At s37.7, the clean reference from 2305/2312/2344 has:

- Body speed 4.66 m/s.
- Yaw rate **+1.60 rad/s**.
- Heading error +0.02 rad.
- Lateral error +0.16 m.

The crash lap is already pointing **−0.53 rad, approximately −30°**, relative to the raceline, with virtually zero leftward rotation. It loses roughly 0.61 m of lateral position in the next 274 ms.

**Hit 1 is primarily a badly timed steering and trajectory recovery following the control disturbance.** The clean cars are faster at the same gate.

By full left lock the policy is already trying to brake. An acceleration ceiling alone cannot rescue that state.

## B3. Hit 2 — post-restart last corner

This one starts earlier than the full-left-lock observation.

| Log t | s | Wheel | Body | Cmd v | Steer | Body yaw rate | d | Current |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 64.246 | 40.38 | 2.30 | 2.20 | 2.98 | −.380 | −.78 | −.15 | +30 |
| 64.346 | 40.62 | 2.63 | 2.94 | 3.58 | −.418 | −1.41 | −.13 | +30 |
| 64.446 | 40.95 | 3.19 | 3.87 | **4.18** | −.306 | −1.19 | −.18 | +30 |
| 64.515 | 41.20 | 3.60 | 3.99 | 3.85 | +.385 | −.99 | −.25 | +26 |
| 64.568 | 41.39 | 3.85 | 3.75 | **4.15** | +.473 | −1.00 | −.32 | +30 |
| 64.619 | 41.56 | 4.04 | 3.49 | 3.80 | +.491 | −.70 | −.41 | +23 |
| 64.697 | 41.80 | 3.96 | 3.30 | 3.23 | +.488 | +.30 | −.57 | +9 |
| 64.797 | 42.11 | 3.85 | 3.31 | 2.83 | +.488 | +1.01 | −.77 | +1 |
| 64.836 | 42.26 | 3.70 | 3.25 | ≈2.7 | +.491 | +1.01 | −.82 | +1 |

The automatic restart's 2.5 m/s limit releases after 1.5 m of odometry. Immediately after that, the controller accelerates at approximately 30 A into substantial **right** steering. It then reverses to full left while the body is still rotating right.

The wheel peaks around 4.06 m/s. Lateral error grows by approximately 0.50 m over 268 ms during the attempted recovery.

### Comparison with clean passes

| Station | Clean steer | Clean body v | Clean yaw | Clean d | Crash steer | Crash yaw | Crash d |
|---|---:|---:|---:|---:|---:|---:|---:|
| 40.5 | .00 | 4.95 | +.54 | −.04 | −.43 | −1.17 | −.14 |
| 41.2 | −.12 | 5.31 | −.36 | −.13 | +.37 | −.99 | −.25 |
| 41.7 | −.18 | 5.39 | −.66 | −.24 | +.49 | −.13 | −.50 |
| 42.25 | −.24 | 5.89 | −.94 | −.31 | +.49 | +1.01 | −.82 |

The last corner itself bends right here. Full left is an emergency recovery command.

**The intervention should start when the restart cap releases into the first large steering command.** Waiting for full left lock throws away roughly 300 ms of useful warning.

## B4. Hit 3 — hairpin exit to S1

This is the most important correction for the training PC.

| Log t | s | Wheel | Body | Cmd v | Steer | Body yaw rate | d | Current |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 129.897 | 9.78 | 2.69 | 2.07 | 3.66 | −.402 | −.75 | +.03 | +28 |
| 129.974 | 9.96 | 2.64 | 2.32 | 3.61 | −.494 | −1.39 | .00 | +29 |
| 130.025 | 10.07 | 2.68 | 2.50 | 3.86 | −.499 | −1.76 | −.04 | +30 |
| 130.049 | 10.13 | 2.74 | 2.60 | **3.88** | −.499 | −1.91 | −.06 | +30 |
| 130.096 | 10.25 | 2.90 | 2.81 | 3.85 | −.499 | −2.13 | −.11 | +30 |
| 130.145 | 10.39 | 3.19 | 3.03 | 3.70 | −.499 | −2.18 | −.18 | +29 |
| 130.172 | 10.48 | 3.33 | 3.10 | 3.54 | −.499 | −2.15 | −.22 | +26 |
| 130.194 | 10.54 | 3.35 | 3.13 | ≈3.44 | −.498 | −2.14 | −.25 | +22 |
| 130.250 | 10.76 | 3.46 | 2.99 | 3.32 | −.493 | −2.40 | −.33 | +19 |
| 130.344 | 11.13 | 3.32 | 2.43 | 3.50 | −.187 | −3.60 | −.41 | +25 |

### Raw LiDAR establishes the collision side and timing

| Scan time | Right footprint gap |
|---:|---:|
| 129.993 | 26.9 cm |
| 130.043 | 21.2 cm |
| 130.094 | 14.5 cm |
| 130.144 | 7.4 cm |
| **130.194** | **0.4 cm** |
| 130.243 | Overlapping nominal footprint |

At t=130.243 there are over 250 right-side returns within 1 cm of the nominal footprint.

The raceline curvature is approximately −0.74 m⁻¹ at s10.5 and −1.0 m⁻¹ at s11. Negative lateral error is **inside** this right turn.

The reported wall location at s12.4 is a later PF estimate while the car is already in sustained contact and sliding or rotating against the wall.

### Comparison with 22 clean traversals

| s | Measurement | Clean median | Clean p10–p90 | Hit 3 |
|---|---|---:|---:|---:|
| 9.95 | Yaw rate | −.52 | −.82 to −.24 | **−1.37** |
| 10.25 | Speed command | 3.30 | 3.18–3.36 | **3.84** |
| 10.25 | Body speed | 3.12 | 3.05–3.20 | 2.82 |
| 10.25 | Yaw rate | −1.55 | −1.79 to −1.31 | **−2.13** |
| 10.25 | Heading error | −.28 | −.33 to −.25 | **−.46** |
| 10.5 | Wheel speed | 3.16 | 3.07–3.23 | **3.34** |
| 10.5 | Body speed | 3.25 | 3.16–3.32 | 3.11 |
| 10.5 | Yaw rate | −2.08 | −2.26 to −1.92 | −2.15 |
| 10.5 | Lateral error | −.12 | −.14 to −.09 | **−.23** |
| 10.5 | Heading error | −.26 | −.30 to −.22 | **−.48** |
| 10.5 | Motor current | +11.3 | +7.4 to +17.2 | **+24.4** |

This is an excessive commanded acceleration combined with an early, strong right rotation and an inside trajectory.

The car is already approximately 12° farther right than normal at s10.5. Its body speed is actually slightly lower than the clean median despite the higher wheel speed.

### One additional near-contact on the preceding lap

The preceding 2350 traversal, around t=119.5–120.0, is extremely informative.

- Speed command peaks at 3.83 m/s during full right lock.
- Wheel speed reaches 3.53 m/s.
- At s10.25 the yaw rate is −2.01 rad/s and heading error −0.42 rad.
- Right footprint clearance reaches approximately zero at t=119.774, s10.87.
- The vehicle continues and completes the lap.

This is consistent with a brush or exceptionally close pass. I would retain the official count of three immobilizing hits, while marking this pass unsafe for BC and grip calibration.

**Both dangerous S1 approaches show an unusually large speed request before the wheel-speed peak.** That gives us a practical way to intervene.

---

## B5. Measured turning envelope

I used clean traversals of 2305, 2312 and 2344, compensating the steering command by 140 ms and requiring approximately sustained steering across the compensated interval.

For reference,

\[
a_{y,\mathrm{proxy}}=v_\mathrm{body}r,\qquad
\rho=\frac{|r|}{v_\mathrm{body}|\tan\delta|/0.35}.
\]

Body yaw rate times speed is an approximation to lateral acceleration. During sideslip transients, trajectory curvature also depends on the changing sideslip angle. I independently checked the trajectory-normal acceleration from the smoothed velocity direction.

| Turn | Delayed steer magnitude | Body speed band | Median yaw magnitude | Median \(\rho\) | Median \(v|r|\) | p90 \(v|r|\) |
|---|---:|---:|---:|---:|---:|---:|
| Left | .20–.35 | 3.3–4.5 | 1.56 | .40 | 6.31 | 8.29 |
| Left | .35–.45 | 3.3–4.5 | 1.71 | .35 | 7.25 | 8.33 |
| Left | .45–.50 | 1.7–2.5 | 2.01 | .61 | 4.32 | 5.13 |
| Left | .45–.50 | 2.5–3.3 | 2.20 | .51 | 6.25 | 7.56 |
| Left | .45–.50 | 3.3–4.5 | 2.25 | .41 | 8.18 | 9.15 |
| Right | .45–.50 | 1.7–2.5 | 2.31 | .65 | 5.29 | 6.59 |
| Right | .45–.50 | 2.5–3.3 | 2.65 | .56 | 7.77 | 8.33 |
| Right | .45–.50 | 3.3–4.5 | 2.30 | .44 | 7.70 | 8.06 |

The side asymmetry is particularly clear when matching body speeds more tightly.

| Sustained full lock at 2.8–3.15 m/s | Left | Right |
|---|---:|---:|
| Median speed | 2.98 | 3.00 |
| Median yaw rate magnitude | **2.20** | **2.67** |
| Median yaw/kinematic ratio | .48 | .58 |
| Median \(v|r|\) | 6.56 | 8.02 |
| Median trajectory-normal acceleration | 6.48 | 8.24 |

The left response is approximately **18% weaker** around 3 m/s.

For conservative planning at that speed I would use approximately 6.5–7.0 m/s² left and 7.5–8.0 m/s² right, with additional margin during accelerating reversals.

These are empirical operating targets, not universal tyre limits. The clean data contains many healthy turns at only 30–50% of uncorrected kinematic yaw. A fixed 60% yaw-ratio trigger would intervene constantly.

---

## B6. Proposed grip guard

### Design principle

Use three different observable situations.

1. High demand approaching the inside of S1.
2. Strong steering immediately after an automatic restart, including the preceding steering direction.
3. Repeated invalid previews during a moderate-speed turn.

The third condition is an optional precaution for hit 1.

The guard can be implemented with the existing scan, requested steering, wheel speed, odometry age, validity and race state. It does not need a new yaw-rate estimator or race-map station.

### Exact candidate thresholds

| Condition | Trigger | Nominal ceiling |
|---|---|---:|
| R — dangerous right exit | δ ≤ −.43, requested speed ≥3.60, wheel 2.35–4.5, right footprint gap ≤.35 m | **2.80** |
| L — left recovery | δ ≥+.40, wheel ≥3.15, steering reached ≤−.25 within previous .25 s | **3.10** |
| H — automatic restart | First 2.0 s after automatic restart, wheel ≥2.0, maximum steering magnitude over .25 s ≥.35 | **2.50** |
| T — timing disturbance | Two successive invalid previews, wheel 3.0–4.5 | **3.00** |

For R, keep the ceiling eligible for 250 ms after a trigger, while current steering remains ≤−.30 rad.

For H, start the timer at the first positive command following an automatic HOLD/restart. A normal `r` launch must not arm it.

The right clearance is the fifth-smallest distance from right-side scan points to the nominal vehicle rectangle. This rejects isolated spurious returns.

```python
# car m/s, steering radians, age seconds
# u is the otherwise-final command before vescShape

x = 0.17 + ranges * np.cos(angles)
y = ranges * np.sin(angles)

mask = (
    np.isfinite(ranges)
    & (ranges > 0.045)
    & (ranges < 3.0)
    & (y < 0.0)
)

dx = np.maximum(np.maximum(-0.31 - x, x - 0.29), 0.0)
dy = np.maximum(-y - 0.15, 0.0)
gaps = np.hypot(dx[mask], dy[mask])
right_gap = np.partition(gaps, 4)[4] if len(gaps) >= 5 else np.inf

if (
    steer <= -0.43
    and u >= 3.60
    and 2.35 <= wheel <= 4.50
    and right_gap <= 0.35
):
    last_right_risk = now

ceiling = np.inf

if now - last_right_risk <= 0.25 and steer <= -0.30:
    ceiling = min(ceiling, 2.80)

if steer >= 0.40 and wheel >= 3.15 and min_steer_250ms <= -0.25:
    ceiling = min(ceiling, 3.10)

if auto_restart_age < 2.0 and wheel >= 2.0 and max_abs_steer_250ms >= 0.35:
    ceiling = min(ceiling, 2.50)

if invalid_now and invalid_previous and 3.0 <= wheel <= 4.5:
    ceiling = min(ceiling, 3.00)

if odom_age <= 0.100:
    wheel_allowance = max(0.10, 6.0 * odom_age)
    u = min(u, max(ceiling, wheel + wheel_allowance))

# Existing final shaper, called once
u_sent = vescShape(u, now_t)
```

The important feature is the final `max(ceiling, wheel + allowance)`. Even if the vehicle is already above the nominal ceiling, the guard does not demand braking against the latest available wheel measurement.

Existing lower commands, H2H braking requests, STOP and HOLD always retain priority. Preserve the existing upward slew limit when the ceiling releases. Feed the transmitted action back into the appropriate command history.

### Open-loop replay on all available 675 runs

I found four extracted runs with checkpoint 675 in the supplied 12/16–12/17 workspace. There were no additional extracted 12/17 runs available.

For 2344/2347/2350 I used the controller's logged wheel measurement and odometry age. For 2312, which predates `ctl_*.csv`, I reconstructed a causal odometry sample. Its zero-intervention result also holds with assumed delays from zero through 80 ms.

| Run | Positive auto commands | Clean comparison commands | Guard cuts on clean commands | Other cuts |
|---|---:|---:|---:|---:|
| 2312 | 2,945 | 2,945 | **0** | 0 |
| 2344 | 2,881 | 2,881 | **0** | 0 |
| 2347 | 3,145 | 2,790 | 8 | 0 |
| 2350 | 2,805 | 2,110 | 9 | 26 |
| **Total** | **11,776** | **10,726** | **17** | **26** |

The clean-comparison denominator excludes 2347's faulted opening lap, and uses 2350's successful post-restart block through the final completed lap. It deliberately includes the preceding S1 near-contact.

- Eight cuts occur on one 2347 pass, which completes successfully.
- Nine occur on 2350's preceding near-contact.
- No interventions occur on 2312 or the 2344 best run.
- The separate 674/2305 cross-check also gives zero interventions in 2,548 commands.

For comparison, a symmetric `|steer| ≥ .43` and 2.8 m/s ceiling with the same wheel allowance changes **462 clean commands**.

### Intervention before each hit

| Event | First intervention | Lead before estimated contact | Commands changed | Maximum cut | Mean cut |
|---|---:|---:|---:|---:|---:|
| Hit 1 | 53.906 | 1.220 s | 2 | .463 | .328 |
| Hit 2 | 64.246 | **.590 s** | **14** | **1.072** | .684 |
| Prior S1 near-contact | 119.505 | .269 s | 9 | 1.020 | .707 |
| Hit 3 | 129.974 | **.220 s** | **9** | **1.062** | .781 |

There is one additional 0.032 m/s intervention after hit 2 has already occurred.

Selected actual command changes:

| Event | Time | Original | Guarded |
|---|---:|---:|---:|
| Hit 1 | 54.005 | 4.697 | 4.234 |
| Hit 2 | 64.246 | 2.980 | 2.500 |
| Hit 2 | 64.346 | 3.580 | 2.655 |
| Hit 2 | 64.415 | 4.000 | 2.928 |
| Hit 2 | 64.446 | 4.180 | 3.114 |
| Hit 2 | 64.568 | 4.149 | 3.888 |
| Hit 3 | 129.974 | 3.614 | 2.800 |
| Hit 3 | 130.025 | 3.862 | 2.800 |
| Hit 3 | 130.049 | 3.882 | 2.873 |
| Hit 3 | 130.096 | 3.852 | 2.971 |
| Hit 3 | 130.145 | 3.702 | 3.165 |

I passed both the original and guarded streams through the actual VESC shaper. The changed-command count stays the same. At the changed commands, comparison against the independent sensor measurement at publication time gives at most approximately 0.14 m/s below wheel speed, despite odometry latency.

### Sensitivity to the right-turn demand threshold

| Demand threshold | Clean command cuts | Hit 3 cuts | First hit 3 cut |
|---|---:|---:|---:|
| 3.55 | 62 | 9 | ≈129.97 |
| **3.60** | **17** | **9** | **129.974** |
| 3.65 | 8 | 8 | 129.998 |
| 3.70 | 8 | 7 | 130.025 |

I prefer **3.60**. The additional protection comes at the cost of a single intervention on an otherwise successful 2347 lap.

### My confidence in prevention

- **Hit 2:** reasonably promising. Removing much of the acceleration for 350 ms before the emergency reversal is a substantial intervention.
- **Hit 3:** promising as a demand limiter, with much less certainty about avoidance. The excessive inward heading is developing before the trigger, and less acceleration could also change the yaw response. The essential improvement would be an earlier, clearance-aware correction of the trajectory.
- **Hit 1:** low confidence. The timing disturbance and wrong heading dominate.

The guard is fitted to the same incidents on which it was evaluated. I would run it in shadow mode during the first baseline and verify the interventions before treating it as race-ready. Zero changed commands on 2344 is strong evidence of low direct interference, but it does not measure closed-loop lap cost.

---

# C. Localization loss in the loop

## C1. The warning counts are misleading

The warning is throttled to one message per second. It also includes time before the mux releases the car.

I matched `loc_pose.header.stamp` against positive post-mux commands.

| Run | All invalid poses | Invalid while receiving positive auto commands | Matched poses | Invalid percentage |
|---|---:|---:|---:|---:|
| 2122 | 0 | 0 | 1,245 | 0% |
| 2159 | 6 | 4 | 2,524 | .16% |
| 2305 | 0 | 0 | 2,548 | 0% |
| **2312** | **16** | **0** | **2,945** | **0%** |
| 2344 | 21 | 21 | 2,881 | .73% |
| 2347 | 29 | 27 | 3,145 | .86% |
| 2350 | 29 | 29 | 2,710 | 1.07% |

All 16 invalid 2312 poses occur **before the car starts**.

Of the 77 invalid moving-command poses in the three new runs, only 12 are in the logged s34–37.7 interval. There are many losses at startup, the hairpin, the S and the straight.

The distribution is much more strongly associated with elapsed time since starting the agent than with track geometry.

| Run | First `/drive` | Main loss interval, log t | Relative to first `/drive` |
|---|---:|---:|---:|
| 2312 | 37.72 | 47.22–57.62 | +9.5–19.9 s |
| 2344 | 38.76 | 50.29–59.39 | +11.5–20.6 s |
| 2347 | 39.33 | 49.04–63.38 | +9.7–24.0 s |
| 2350 | 41.11 | 52.50–56.26 | +11.4–15.1 s |

2350 also has short disturbances around startup and both recoveries.

**This time alignment is the strongest clue in the entire localization analysis.** The older 2312 build experienced a closely related disturbance while stationary. The car was released substantially later in that run.

## C2. PF acceptance versus asynchronous pose age

The active PF implementation is `src/f1tenth/utils/localizer_pf.py`, called through `localizer.py`.

Its relevant settings are:

- 1,000 particles in these car configurations.
- Position spread threshold 0.15 m.
- Yaw spread threshold 0.12 rad.
- Relaxed spread criterion with successful ICP refinement.
- Explained-scan fraction and running mean both at least 0.60.
- Eight consecutive rejected PF updates before loss under the normal tracking rejection path.

There is another independent gate in `agent_node.py::locAsync`:

```python
age = stamp - stamp_then
return pose, bool(valid) and age <= self.loc_max_age, info, step_dt
```

The configured maximum is **250 ms**.

The implementation publishes a wheel-propagated PF pose on every scan callback. The background PF updates much more slowly.

Around hit 1, `agent_node.log` reports:

| Window ending approximately | PF updates/s | Accepted | Gate rejects | Recovered | PF p95 |
|---|---:|---:|---:|---:|---:|
| t51.05 | 12.2 | 61 | 0 | 0 | 117.5 ms |
| **t56.06** | **8.6** | **43** | **0** | **0** | **145.1 ms** |
| Later steady operation | 13–13.6 | ≈65–68 | 0 | 0 | ≈95 ms |

In the critical five seconds, the PF accepted approximately **43 of 43 updates**. No recovery was reported.

I also found 54 invalid samples across the three new runs where the immediately preceding valid sample had the identical stored ICP residual. This is consistent with reusing an accepted PF result until it becomes too old.

The actual per-result stamp difference and particle spread were not recorded in the controller CSV. Therefore I cannot assign every invalid sample to an exact internal rejection condition. The evidence strongly favors pose age over repeated geometric rejection for hit 1.

## C3. Raw scan geometry

I re-registered the raw scans and measured the fraction of returns within 10 cm of the map, along with the normalized smaller eigenvalue of the ICP translational constraint matrix. Larger values of that constraint measure indicate better two-dimensional geometric observability.

| 2350 section | Median explained fraction | Median constraint |
|---|---:|---:|
| Straight s20–27 | .980 | .042 |
| Hairpin s7–10 | .997 | .340 |
| Loop s33–38, valid | .898 | .180 |
| Loop s33–38, invalid | **.957** | **.181** |

These are offline measurements, not the PF's unavailable internal particle statistics.

The loop is less constrained than the hairpin. However, the actual invalid scans around hit 1 are generally very good map matches.

At s34.1, s34.5 and s34.8, the independently registered scans explain approximately 97%, 97% and 96% of returns.

The data does not establish a need for more particles or looser scan-match thresholds.

## C4. Control timing

### Whole-run and steady-state comparison

| Run | Median command interval | p95 interval | Median scan-to-ack age | p95 scan-to-ack age |
|---|---:|---:|---:|---:|
| 2305 | 28.0 ms | 39.7 | 37.6 ms | 53.2 |
| 2312 | 27.7 | 38.1 | 37.2 | 53.1 |
| 2344 | 25.0 | 40.7 | 19.7 | 41.7 |
| 2347 | 24.7 | 41.8 | 19.8 | 42.8 |
| 2350 | 24.7 | 38.7 | 20.1 | 39.7 |

The newer build's normal command delivery is substantially faster.

The problem is the temporary disturbance.

| Measurement | 2344 first 12 s | 2347 first 12 s | 2350 first 12 s |
|---|---:|---:|---:|
| `/drive` p95 interval | 57 ms | 74 ms | 75 ms |
| Maximum interval | 100 | 127 | 148 |
| Fraction above 50 ms | 11.5% | 29.6% | 18.1% |
| PF p95 step | 124 | 145 | 148 |
| Policy p95 | 23 | 33 | 27 |

After the disturbance, the three runs have approximately 24–25 ms median command intervals, 34–35 ms p95 and approximately 94–95 ms p95 PF steps.

### Hit 1 specifically

During t53.74–54.77 in 2350:

| Measurement | Median | p95 |
|---|---:|---:|
| `/drive` interval | **89 ms** | 118 ms |
| PF step | **154 ms** | 205 ms |
| Scan age | 86 ms | 110 ms |
| Odometry age | 78 ms | 196 ms |
| Callback wall time | 64 ms | 84 ms |
| Callback CPU time | 17 ms | 21 ms |

One command at t54.121 has a 248 ms PF step and 205 ms odometry age.

The important distinction is that `ctl.loc_age` measures elapsed time since a result completed. The validity gate uses the difference between the current scan stamp and the scan stamp used to compute that result. A freshly completed 200 ms PF operation can already provide a very old observation.

The recorded PF-valid sequence around the loop is also more complicated than the original notes.

- Six consecutive invalid callbacks around s33.4–35.0.
- A valid callback around s35.69.
- Three more invalid callbacks around s35.7–36.8.
- Valid again around s37.42, followed by another single invalid sample at s37.86.

During this episode the policy is issuing commands at roughly 10–12 Hz in a corner where it normally receives 40 Hz observations.

### Was the 00:40 build worse?

Normal inference and command latency improved. PF throughput decreased modestly from approximately 14.1 Hz in 2312 to approximately 13–14 Hz in the new runs.

The severe temporary loss of throughput existed in 2312 as well. The timing of release determined whether the disturbance happened while the car was driving.

I cannot isolate TorchScript, the 1 ms GIL interval, thermal state, scheduling, or another startup workload as the underlying cause from these CSVs. The `nice 10` change I found is applied to the superseded background relocation search. I found no evidence that it demotes the regular PF worker.

### Recommendation for today

**Keep the PF settings, calibrated yaw motion model, particle count and 250 ms validity gate unchanged. Keep TorchScript and the 1 ms GIL interval.**

Make these operational changes first:

1. Start the agent and localize well before the race release.
2. Allow **at least 30 seconds of active scan processing after the first `/drive`** while stationary and safely held by teleop.
3. Before release, check a fresh five-second window for approximately 13 Hz or better PF throughput, at least 37 Hz command production, no invalid previews and no major timing stalls.
4. Avoid clicking a new initial pose immediately before release.
5. Log `stamp - stamp_then`, the unmodified PF valid flag, particle spread, explained fraction and PF rejection reason in the next build if feasible.

The suggested 30 seconds is based on the observed startup windows. It is a commissioning recommendation, not a proven guarantee.

I would not relax the age gate. At 4.5 m/s an additional 100 ms represents 45 cm, and this car's wheel-derived yaw is particularly inaccurate during recovery.

---

# D. 2347 fault 4 — exact shaper replay

I extracted and executed `vescShape` from the supplied 01:20-era node at commit `22cc98b1`, with its declared defaults, recorded scan stamps, node wheel measurements and original final drive requests.

The relevant default settings are:

```text
vesc_shape_vmax       4.5
vesc_shape_on_t       0.30
vesc_shape_on_err     0.70
vesc_shape_step       0.30
vesc_shape_on_rate    0
vesc_shape_rate_mid   9.0
vesc_shape_rate_low   3.0
```

## D1. Actual sequence

| `/drive` t | Policy request | Original sent | Node wheel | Shaped | Old wheel−cmd | New wheel−cmd |
|---:|---:|---:|---:|---:|---:|---:|
| 55.103 | 3.516 | 3.241 | 1.939 | 3.241 | −1.302 | −1.302 |
| 55.203 | 3.552 | 3.552 | 2.189 | 3.552 | −1.363 | −1.363 |
| 55.280 | 2.517 | 3.312 | 2.573 | 3.312 | −.739 | −.739 |
| 55.341 | 2.078 | 3.102 | 2.573 | 3.102 | −.529 | −.529 |
| **55.397** | **1.379** | **2.382** | **3.049** | **2.802** | **.667** | **.247** |
| 55.467 | 1.548 | 2.302 | 3.049 | 2.502 | .747 | .547 |
| 55.482 | 1.614 | 2.062 | 2.834 | 2.202 | .772 | .632 |
| 55.544 | 1.677 | 1.862 | 3.059 | 2.202 | 1.197 | .857 |
| 55.613 | 1.796 | 1.796 | 2.920 | 2.202 | 1.124 | .718 |

The motor timeline is decisive.

| Sensor t | Wheel speed | Motor current | Fault |
|---:|---:|---:|---:|
| 55.3386 | 3.049 | +19.40 A | 0 |
| 55.3797 | 3.126 | +11.13 A | 0 |
| 55.4009 | 3.170 | +10.82 A | 0 |
| 55.4212 | 2.834 | +2.13 A | 0 |
| **55.4414** | **2.855** | **−26.90 A** | **4** |
| 55.4655 | 3.046 | 0 | 4 |

Fault code 4 persists for approximately 3.0 seconds.

The last post-mux command before the fault was **2.382 at t55.3995**. The frequently cited 2.062 command is at t55.4887, approximately 47 ms after the first fault record.

## D2. Does the shaper prevent it?

It changes the exact causal command.

- Original step: 3.102 → 2.382, a **0.720 m/s drop**.
- Shaped step: 3.102 → 2.802, a **0.300 m/s drop**.
- Difference from contemporaneous sensor speed near 3.17 m/s decreases from approximately 0.79 to 0.37 m/s.

This is a large reduction in the initiating brake request.

**I expect the shaper to materially reduce the probability of this fault. I cannot certify prevention from this replay.** The original fault occurs before a recorded 1 m/s wheel-command deficit. The empirical 1 m/s criterion is a risk indicator rather than a necessary condition.

There is also a subtle implementation detail. `min(base, wheel - on_err)` means that when the prior command is already unusually far below a newly increased wheel reading, the shaper does not actively raise the command to enforce the 0.7 limit. The replay reaches a 0.857 deficit after the fault, although those subsequent wheel measurements are already affected by the cut.

Keep the current shaper for the next car turn. On 2344's successful run, it changes 123 of 2,881 commands, with a maximum increase of 0.355 m/s. Therefore a clean five-lap validation with the shaper enabled is still important, particularly around S1 and when following another car.

---

# E. Ranked action list for the next car turn

## E1. Replay of the queued speed rules

I additionally executed the node's hairpin rule calculations against the three new controller logs, using recorded policy requests, reconstructed preview coordinates, recorded wheel speed, timing and corresponding raw LiDAR scans.

I forced the experimental arm ON to measure eligibility across 17 complete traversals. These are estimated pre-slew command changes under solo-clear conditions. I did not roll the modified actions back through the policy or simulate the changed trajectory.

| Rule | Positive command changes | Negative changes | Mean changed steps/pass | Positive steps s9.2–10.5 | Positive steps s10.5–13.5 |
|---|---:|---:|---:|---:|---:|
| **42 H** | 402 | 0 | 23.6 | **0** | **0** |
| **43 V** | 629 | 35 | 39.1 | 10 | 0 |
| **50 Z75** | 769 | 0 | 45.2 | 0 | 158 |
| **49 Z85** | 973 | 0 | 57.2 | 1 | 190 |

On 2350's final approach before the inside-wall contact:

| Rule | Changed steps | Maximum raise | Last changed s |
|---|---:|---:|---:|
| 42 H | 24 | +.193 | 8.50 |
| 43 V | 45 | +.250 | 8.87 |
| 50 Z75 | 28 | +.400 | 8.98 |
| 49 Z85 | 35 | +.400 | 8.98 |

None of these rules directly raises the already excessive 3.8 m/s request at s10.1 in this recorded traversal. They can still change the speed, steering timing and adaptation state with which the car enters that reversal.

A particular weakness of Z is its outward-error condition. In a right turn, `out = ey`. The dangerous negative lateral error at the inside of S1 does not activate that condition. Its 20 cm wall test is a distance from the laser, which can leave very little body clearance.

**Add the inside-clearance and strong-steering veto before widening the zone-floor tests.**

## E2. My ranking

| Priority | Configuration | Decision |
|---:|---|---|
| **1** | **37 / 53 — 675, shaper, fast release** | Highest-value immediate test. Establish the corrected standing-start baseline. |
| **2** | **Grip guard in shadow mode, then enabled** | Validate right-clearance calculation, restart transitions and final shaping. |
| **3** | **42 — H** | First pace experiment. Small, bounded change in the section where measured gains already exist. |
| **4** | **43 — V** | Test after H. Broader intervention and additional dependence on release timing. |
| **5** | **50 — Z75** | Only with the guard and an additional inside-clearance release. |
| **6** | **49 — Z85** | Higher exposure than Z75. Promote only with demonstrated clearance and connected-zone improvement. |
| **7** | **47 — Table C** | Commission separately if the remapped course and controller alignment are verified. |
| **8** | **51/52 — BC from A** | Evaluate in simulation and shadow replay first. Require recovery and H2H regression evidence. |
| **9** | **48 — Table A direct controller** | Defer unless it has substantially better closed-loop validation than currently available. |

Table C was the commissioning choice in r188 because it survived the nominal response replays. Table A is the more aggressive demonstration target. The new evidence increases the importance of that distinction.

The gap to Table A has also shrunk substantially.

| Reference | s4.8–16.9 |
|---|---:|
| 2312 reconstructed mean | 4.116 |
| 2344 ABBA mean | **4.032** |
| 2344 P6 | **3.990** |
| r188 Table A | 3.932 |
| r188 Table C nominal model | 4.165 |

The theoretical gain over the fresh-pack baseline from matching A is now about 0.10 s/lap on average and only 0.06 s against the best connected traversal. That is a much smaller incentive to accept controller or BC integration risk on race morning.

## E3. Concrete car-turn sequence

### Before the remap

1. Fresh pack, H2H active, actual race configuration.
2. Verify #53 on the stand, including repeated stop/release cycles and blocked-start behavior.
3. Allow controller and PF timing to stabilize for at least 30 seconds.
4. Run a five-lap 675 baseline with the VESC shaper and grip guard in shadow.
5. Record the actual release, first positive post-mux command, first wheel motion and five returns to the same starting gate.
6. Test one controlled automatic restart with the proposed restart ceiling.
7. Run #42 with ABBA, followed by #43 if clean.

The measured last-teleop-to-first-positive-command intervals in the four 675 runs are approximately 200–227 ms. A successful #53 implementation has a plausible one-time race gain of roughly 0.15–0.20 s, independent of the hairpin grip problem.

### After the 10:00 remap

Reproject the physical hairpin, S1, S2 and AB gate onto the new raceline. Recheck the camera-independent LiDAR footprint convention and the controller's station offsets.

Disable hard-coded experimental station windows until that alignment has been verified. The proposed grip guard itself needs no station remapping.

### Before the 13:00 freeze

My proposed acceptance criteria are:

- Two consecutive completed five-lap runs from the race starting position.
- Zero wall contacts, faults and automatic recoveries.
- No repeated severe timing gaps after warm-up.
- No deterioration in the right-side S1 minimum clearance.
- At least one H2H following-and-release validation.
- Promote a speed rule only if it demonstrates a repeatable connected-zone gain of approximately 50 ms/lap or more without compromising those checks.

A 50 ms/lap improvement saves 0.25 s over the race. One 3 s VESC cut erases twelve such gains. One 6.5 s restart erases twenty-six.

---

# Final recommendation to both PCs

**Lab PC:** prioritize stable startup timing, fast release, the existing VESC shaper and early restart protection. Instrument the actual PF observation age. The first crash is strong evidence that driving through the startup timing disturbance is unsafe.

**5090 PC:** add the two 2350 S1 approaches around t119.5 and t129.97 as negative examples. Penalize excess inward heading and shrinking inside footprint clearance while accelerating at right lock. Do not teach the model that all negative lateral errors during this transition indicate ordinary outward understeer.

**Race configuration today:** 675@50M, fresh pack, aligned placement, H2H active, warmed-up localization, VESC shaping and verified fast release. The only speed-raising rule I would prioritize before the freeze is #42, provided it earns promotion on the car.

The central result of Round 190 is that **675 already has approximately 10.02 s flying pace. The remaining opportunity is to reproduce that pace from a clean standing start without entering the rare, expensive failure states.**