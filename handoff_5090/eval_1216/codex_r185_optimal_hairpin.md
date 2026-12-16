# Round 185 — Hairpin and slow S

**My estimate is 4.37 s for the minimum-time hairpin + S with 11 cm modeled body clearance, or 4.44 s with 12.6 cm clearance.** With the existing 5.79 s remainder, that gives **10.16–10.23 s/lap**. I would train the 4.44 s trajectory first, then test the tighter one.

I computed this independently of 622's best laps. The optimization does find a different trajectory, particularly through the hairpin exit. Unfortunately, the measured car dynamics leave substantially less room for improvement than the original cx178 calculation suggested.

## A. Why 645/cx178 lost on the car

### 1. First correct the sector comparison

There is a coordinate-system problem in P28. The two racelines have different lengths. cx178's `s=17.3` corresponds to **l1207's s=17.748**. That alone adds approximately 0.10 s to the reported S2 time.

I projected every flying lap onto `Final1216L_l1207.npz`, excluding standing, interrupted and obstacle laps.

| Median seconds | 1940 / 622 | 2018 / 622 | 2046 / 645 |
|---|---:|---:|---:|
| Flying laps | 5 | 5 | 7 |
| 4–8.6 | 1.129 | 1.170 | **1.085** |
| 8.6–11 | 1.060 | **1.000** | 1.170 |
| 11–13.5 | 0.980 | 0.992 | **0.958** |
| 13.5–17.3 | 1.250 | 1.260 | 1.320 |
| Contiguous 4–17.3 | 4.454 | **4.410** | 4.472 |
| Lap | 10.31 | **10.26** | 10.41 |

Using cx178's own coordinates on 2046 gives 1.191 / 1.440 s for hairpin exit / S2, reproducing the handoff figures closely.

I also independently refined the poses against today's map using the raw scans and estimated body motion by scan-to-scan ICP. The resulting contiguous medians were 4.517 / 4.486 / 4.601 s. The corresponding 2046 losses against 2018 were **+0.164 s hairpin exit and +0.085 s S2**.

Both methods agree on the diagnosis. Some of the apparent sector loss is recovered on entry, and approximately half the original S2 deficit was a measurement artifact.

### 2. The actual trajectory

Signed offsets in metres, positive left. These are median scan-refined CG positions at common l1207 stations.

| s | 1940 vs l1207 | 2018 vs l1207 | 2046 vs l1207 | 2046 vs cx178 |
|---:|---:|---:|---:|---:|
| 6.7 | −0.07 | −0.04 | −0.01 | **+0.19** |
| 9.2 | +0.02 | +0.11 | −0.05 | **−0.11** |
| 10.5 | −0.10 | −0.06 | −0.18 | **−0.11** |
| 11.7 | +0.03 | +0.02 | +0.05 | +0.16 |
| 13.5 | +0.10 | +0.11 | +0.12 | +0.04 |
| 14.5 | +0.00 | +0.05 | +0.12 | −0.11 |
| 15.5 | −0.11 | −0.05 | −0.04 | −0.14 |

**645 never established the wide hairpin entry that cx178 required.** At s6.7 it was 19 cm inside its intended approach. By s9.2 it was outside its intended path, then it cut toward the inside of S1.

Median minimum footprint clearances against the map, using the measured 0.60 × 0.30 m body and conservative occupied-cell geometry:

| Sector | 1940 | 2018 | 2046 |
|---|---:|---:|---:|
| Hairpin entry | 19 cm | 13 cm | 18 cm |
| Hairpin exit | 10 cm | 8 cm | **5 cm** |
| S1 | 12 cm | 11 cm | **9 cm** |
| S2 | 9 cm | 9 cm | **7 cm** |

Absolute map clearances have several centimetres of localization and wall-position uncertainty. The independent raw LiDAR footprint check also found less room at the 2046 hairpin exit, approximately 12 cm versus 21 cm on 2018.

### 3. Speed and re-braking explain most of the loss

Median wheel speed in m/s, with the final two columns showing the actual post-filter speed command.

| s | 1940 | 2018 | 2046 | 2018 cmd | 2046 cmd |
|---:|---:|---:|---:|---:|---:|
| 4.0 | 6.32 | 6.23 | 6.07 | 5.49 | 5.40 |
| 7.5 | 2.64 | 2.58 | 2.64 | 2.15 | 2.29 |
| 8.6 | 2.14 | 2.09 | 2.15 | 1.76 | 1.82 |
| 9.2 | 1.60 | 1.71 | **1.45** | 2.08 | **1.53** |
| 9.5 | 1.76 | 1.92 | **1.56** | 3.10 | 2.79 |
| 10.5 | 3.08 | 3.13 | 2.95 | 3.11 | 2.96 |
| 12.0 | 2.09 | 2.04 | 2.14 | 1.93 | 1.67 |
| 13.5 | 3.01 | 3.03 | 2.88 | 2.58 | 2.54 |
| 15.5 | 3.12 | 2.85 | 2.69 | 3.65 | 3.32 |
| 16.0 | 4.32 | 4.30 | 3.95 | 4.58 | 4.45 |
| 17.3 | 4.53 | 4.57 | 4.47 | 6.13 | 5.76 |

| Diagnostic | 1940 | 2018 | 2046 |
|---|---:|---:|---:|
| Hairpin wheel vmin | 1.59 | 1.66 | **1.43** |
| Hairpin ICP body vmin | 1.39 | 1.39 | **1.26** |
| S1 wheel vmin | 2.08 | 2.04 | 2.07 |
| S2 wheel vmin | 2.10 | 2.10 | **2.00** |
| Hairpin time below 2 m/s | 0.575 | 0.450 | **0.675** |
| S2 body time below 2 m/s | 0.025 | 0.050 | **0.275** |
| From s8.6 until cmd recovers to 2.5 | 0.457 | 0.401 | **0.580** |
| Total steering saturation time | 3.025 | 2.975 | 3.025 |

Saturation means `abs(cmd_steer) >= 0.45`.

The hairpin re-brake is present in **all 17 flying laps**. I counted an interior peak in the filtered speed command in s7–9.6 with prominence ≥0.25 m/s. Its median subsequent drop was 1.05 / 0.93 / 0.92 m/s.

645's problem is the depth and timing of the second trough. It reaches s8.6 at comparable wheel speed, then spends another **0.18 s** before recovering the 2.5 m/s command.

On 2046 alone, hairpin wheel minima were:

`1.85, 1.43, 1.30, 1.39, 1.47, 1.45, 1.31`

Their rank correlation with hairpin-exit time is **−1.00** across those seven laps. Across all 17 laps it is −0.94.

### 4. Steering and yaw response

I used scan-to-scan rotation rather than the wheel odometry yaw estimate.

| S1 → S2 reversal | 1940 | 2018 | 2046 |
|---|---:|---:|---:|
| Steering command crosses zero, s | 12.43 | 12.45 | 12.44 |
| Body yaw rate crosses zero, s | 12.81 | 12.81 | 12.88 |
| Command-zero → yaw-zero | 147 ms | 134 ms | **166 ms** |
| Command-zero → +1.8 rad/s | 342 ms | 330 ms | **363 ms** |
| −1.8 → +1.8 rad/s | 337 ms | 352 ms | 357 ms |
| Heading at s13.5 | 1.013 | 1.064 | 1.004 rad |
| Yaw rate at s13.5 | 1.98 | 2.01 | 1.78 rad/s |
| Yaw rate at s14 | 2.23 | 2.26 | 2.22 rad/s |

645 has a roughly 30 ms response disadvantage entering S2. Its rotation largely catches up by s14. The larger continuing deficit is its speed through and out of S2.

The geometric weakness of cx178 is clearer when examining curvature transitions. At the preview speed, its S1→S2 path-rate transition from −1.8 to +1.8 rad/s takes approximately **0.15 s using 0.5 m curvature smoothing, or 0.24 s using 1 m smoothing**. The measured body response takes approximately 0.35 s, and the measured path response is slower still. Sideslip makes these quantities different, but both comparisons indicate insufficient transition distance.

Increasing the three individual apex radii did not solve the connected-turn problem.

### 5. The sim discrepancy is measurable

I reprocessed the saved real-node `m622_head/solo` and `line_645_75M` traces on the same physical l1207 gates, 24 complete flying sections each.

| Metric | Sim 622 | Sim 645 | Car 2018 | Car 2046 |
|---|---:|---:|---:|---:|
| Section, scan-refined car comparison | 4.593 | **4.475** | **4.486** | 4.601 |
| Hairpin exit | 0.955 | 0.958 | 0.983 | 1.147 |
| S2 | 1.363 | 1.301 | 1.316 | 1.401 |
| Hairpin body minimum | 1.76 | 1.82 | 1.39 | 1.26 |
| Cmd at s9.2 | 3.26 | **3.02** | 2.08 | **1.53** |
| Hairpin re-brake prevalence by the above definition | 0/24 | 0/24 | 5/5 | 7/7 |

This reverses the model ranking by approximately **0.23 s in this section**. The sim also puts 645 within 5 cm of its intended wide entry, versus the car's 19 cm error.

Battery is a weak explanation. `run_meta.json` gives 16.5 V at 2046 start. `sensors_core.csv` gives 16.3 V median during the flying block, 15.9 V minimum under load, versus 15.7 V median for 2018. All four 2046 VESC faults occurred later while following. The flying H2H samples were GB throughout.

**Verdict:** the dominant failure is the interaction between the learned policy and inaccurate simulated dynamics/observations. cx178 additionally asks for very fast curvature reversals and has little tracking tolerance. I cannot cleanly separate policy from line without a car-side crossed experiment, but the data rule out the simple explanation that 645 just needed more full-lock time everywhere.

---

## B. Minimum-time trajectory for this car

### Measured constraints

I used the three evening flying blocks for calibration, with raw scan matching over approximately 100 ms for body speed and yaw rate. I also checked the yaw fit independently on 1709.

The previously quoted 0.85 m full-lock radius needs qualification. It is a useful favorable path-radius measurement. The evening scans show a strong dependence on direction, speed and longitudinal load.

| Body speed | Left sustained-lock median \(v/|r|\) | Right sustained-lock median |
|---|---:|---:|
| 1.2–1.7 | 0.85 m | Insufficient samples |
| 1.7–2.0 | 0.98 m | 0.89 m |
| 2.0–2.5 | 1.15 m | 0.88 m |
| 2.5–3.0 | 1.24 m | 1.25 m |
| 3.0–3.5 | 1.50 m | 1.44 m |

These bins require at least 0.15 s of sustained lock. Restricting the 2–2.5 m/s samples to relatively steady speed and yaw gives approximately **1.08 m left / 0.96 m right**, with limited right-turn samples. Body \(v/|r|\) differs from geometric path radius when sideslip is changing.

Other measured constraints:

- Hairpin apex yaw typically 1.7–2.2 rad/s. S1 reaches 2.6–2.7 rad/s. Powered S2 exit briefly reaches 2.8–2.9 rad/s.
- Typical apex lateral acceleration approximately 4–6 m/s², with 7–8 m/s² available during the faster portions.
- Entry body deceleration approximately 5.4–5.8 m/s². Low-speed braking approximately 3.0–3.5 m/s².
- Hairpin exit acceleration 3.28 m/s² median at approximately 30 A. S1 exit 3.06 m/s². S2 exit under continued lock approximately 2.28 m/s².
- Steering reversal effective yaw acceleration approximately 10–11 rad/s².

### Optimization result

I ran a nonlinear minimum-time trajectory optimization with 120 intervals, using a car-fitted single-track model with sideslip, steering dynamics, speed-command dynamics and the actual `run_1216_1335/map.pgm`.

I constrained the 0.60 × 0.30 m footprint, path radius ≥0.858 m, speed ≤8 m/s, physical acceleration +3.3/−6.0 m/s², lateral acceleration ≤7.6 m/s², yaw acceleration ≤12 rad/s², and speed command slew and low-speed guards. I used conservative guard thresholds to accommodate wheel-speed error.

The start state is a flying approach at 6.65 m/s body speed, command 5.5 m/s, heading −0.21 rad. The exit must be aligned with the following straight and retain at least 4.25 m/s.

Both l1207 and cx178 initializations converged to the same fast solution. I independently integrated the resulting controls at ≤4 ms steps and checked the oriented footprint against occupied map cells.

| Minimum verified body clearance | Entry | Hairpin exit | S1 | S2 | Total | Lap with 5.79 rest |
|---|---:|---:|---:|---:|---:|---:|
| 11.2 cm | 1.278 | 0.869 | 0.982 | 1.236 | **4.365** | **10.155** |
| 12.6 cm | 1.268 | 0.894 | 1.013 | 1.263 | **4.438** | **10.228** |
| 15.1 cm | 1.271 | 0.937 | 1.009 | 1.321 | **4.538** | **10.328** |

The fast trajectory is 12.67 m long through the section. The defining choice is **accepting a slower entry to maintain rotation and avoid the second braking trough**.

### Fast trajectory geometry

All s values below use l1207 coordinates.

| Feature | s | Map x,y | Geometric radius | Body speed |
|---|---:|---|---:|---:|
| Wide hairpin setup | 6.7 | ≈14.96, 2.19 | Opening into turn | 3.65 |
| Hairpin maximum curvature | 8.82 | 15.875, 3.794 | 0.985 m | 2.12 |
| Hairpin minimum speed | 8.96 | 15.810, 3.895 | 0.992 m | 2.11 |
| S1 maximum curvature | 11.76 | 14.054, 5.542 | 0.857 m | 2.15 |
| S1 minimum speed | 12.21 | 14.156, 5.919 | 0.887 m | 2.00 |
| S2 maximum curvature | 14.24 | 15.029, 7.525 | 0.950 m | 2.16 |
| S2 minimum speed | 14.60 | 14.949, 7.780 | 0.981 m | 2.10 |
| Straight handover | 17.3 | ≈12.68, 8.28 | Unwinding | 4.35 |

The important difference from cx178 is that S1 can be tighter. Spending the available width on a smooth reversal and the S2 exit is more valuable than maximizing all three apex radii.

### Speed and steering schedule

- Begin the main brake around **s2.5–2.8**, depending on approach speed. Arrive at s4 already braking, body speed 6.65.
- Establish the outside position by s6.5–6.8. Reach 2.80 at s7.5, 2.35 at s8.0 and 2.11 at s9.
- Minimum filtered speed command **2.11 at s8.77**. Start recovering immediately. Reach command 3.33 around s9.87 and body speed 2.99 at s10.32.
- Brake once for S1. Command minimum 1.93 at s11.98. Body minimum 2.00 at s12.21.
- Recover command to 2.97 around s12.87, then brake once for S2. Body speed peaks at 2.67 around s13.2.
- S2 command minimum 2.01 around s14.09. Begin sustained exit acceleration, reaching 2.67 / 3.22 / 3.70 / 4.35 body speed at s15.5 / 16 / 16.5 / 17.3.
- Effective road-wheel angle crosses zero around **s9.73 and s12.67**. Body yaw reverses around **s9.97 and s12.86**. The policy must anticipate those events.

At 40 Hz the optimized speed commands stay within +4.82/−7.29 m/s². Even with a 16% wheel-speed underestimate, the sampled falls below 3 and 4 m/s remain within 2.97 and 3.98 m/s² respectively.

### Reference arrays for tonight

These are the actual optimization samples, so the 5090 can reproduce the targets without guessing the apex construction.

Use `P_new(s) = P_l1207(s) + d(s) * left_normal_l1207(s)`. Cubic-interpolate the offsets, then resample by new arclength. Blend the ends into the existing course outside the section.

```python
s = [4,4.5,5,5.5,6,6.5,7,7.5,8,8.5,9,9.5,10,10.5,
     11,11.5,12,12.5,13,13.5,14,14.5,15,15.5,16,16.5,17,17.3]

# 4.365 s solution, signed offsets in mm
d_fast = [25,12,-22,-75,-138,-184,-181,-111,8,100,129,105,9,-102,
          -155,-159,-138,-125,-62,67,175,224,197,112,28,-1,17,40]

v_fast = [6.65,6.19,5.68,5.12,4.50,3.87,3.35,2.80,2.35,2.18,
          2.11,2.40,2.91,2.95,2.68,2.30,2.04,2.11,2.59,2.59,
          2.27,2.11,2.20,2.67,3.22,3.70,4.12,4.35]

# 4.438 s solution, my first training choice
d_train = [25,12,-21,-74,-136,-181,-178,-112,-3,81,106,87,4,-93,
           -137,-135,-115,-111,-66,47,152,208,193,118,40,11,23,45]

v_train = [6.65,6.19,5.69,5.13,4.51,3.88,3.38,2.86,2.40,2.21,
           2.09,2.32,2.86,2.93,2.67,2.29,2.02,2.06,2.53,2.51,
           2.16,2.00,2.18,2.71,3.25,3.72,4.14,4.37]
```

The rounded half-metre offset reconstruction differs from the optimized paths by less than 7 mm laterally. The speed arrays are **body-speed references**. Do not send them directly as motor commands.

### How certain is 4.37?

The principal uncertainty is sustained turning under braking and power. Perturbing the fitted front cornering stiffness gave **4.26–4.49 s** at the tight margin. A simpler yaw-envelope optimization gave 4.27 s, but it was optimistic compared with the model including sideslip and steering dynamics.

My engineering estimate for an achievable, clean, well-trained pass is **4.35–4.50 s**, with approximately 0.10–0.15 s model uncertainty. This is a local optimum under an identified model, without a global optimality guarantee.

So yes, the best real 622 passes are already near the estimated physical optimum. That conclusion comes from the independent solve. The existence of 2046's exceptionally fast first pass also shows why this estimate should not be treated as a hard physical floor.

**9.x from this section alone requires approximately 4.20 s with the existing rest of lap. I cannot support that forecast from tonight's measurements.** The shortcut or additional gains elsewhere still matter.

---

## C. What the 5090 should do tonight

### Step 1 — Correct the simulator before more cx178 PPO

I replayed the logged steering and speed commands through a reduced implementation of the current REAL_p50 lateral dynamics, forcing the measured body speed to isolate yaw response. I fitted on 1940 and 2018, and checked against 2046 and 1709.

| Yaw-rate MAE, rad/s | Existing nominal | Revised candidate |
|---|---:|---:|
| 1940 + 2018 | 0.398 | **0.214** |
| 2046 | 0.385 | **0.213** |
| 1709 | 0.408 | **0.216** |

Start with this **calibration candidate**:

| Parameter | Current nominal | Candidate |
|---|---:|---:|
| `steer_delay` | 0.107 | **0.025 s**, also test 0.050 |
| `steer_rate_max` | 3.618 | **2.6 rad/s** |
| `yaw_inertia` multiplier | 3.904 | **3.2** |
| `csf_scale` | 0.7024 | **0.80** |
| `csf_scale_left` multiplier | 1 | **0.875**, effective left 0.70 |
| Left/right effective lock | 0.42/0.43 | Retain |
| `LOADX_BRAKE` | 0.2 | **0.0**, test 0.2 |
| `LOADX_ACC` | 1.0 | **0.3** |

The shorter pure delay combined with a slower steering slew reproduces the observed reversal much better. These are effective identification parameters. Delay, tire stiffness and yaw inertia are partially interchangeable in this fit.

On 2046 the nominal model predicts a 225 ms steering-zero → yaw-zero delay. The candidate gives 163 ms, versus 166 ms measured.

**Two local discrepancies remain unresolved.** Even the revised model overpredicts yaw at s7.5–8.6 by approximately 0.32 rad/s and underpredicts powered yaw at s15.5–16.5 by approximately 0.61 rad/s. A single global yaw cap would make one of these worse.

For longitudinal dynamics, start a paired calibration branch with effective speed gain 5.0/s, acceleration 3.3, braking 6.0 and speed delay 0–25 ms. Retain the current corner-drag branch as a control. My simplified 250 ms body-speed prediction reduced held-out MAE from 0.216 to approximately 0.185 m/s. This improvement is smaller than the lateral improvement.

The wheel-speed observation needs particular attention:

| 2046 wheel speed minus body speed | Car | REAL_p50 reconstructed |
|---|---:|---:|
| s4–5.5 | −0.79 | −1.31 |
| s6.5–7.5 | −0.21 | −0.92 |
| s8.6–9.5 | +0.14 | +0.01 |
| s15.5–16.5 | **+0.76** | **+0.11** |

The current acceleration-only slip model misses the powered S2 wheel-speed increase. Fit the observation error conditional on steering, acceleration and motor load. Use the logged command cadence of approximately 35–36 Hz, including actual hold intervals.

### Step 2 — Require the simulator to reproduce the failure

Before selecting another policy, evaluate frozen **622/l1207 and 645/cx178** with the same protocols.

Use 1940 and 2018 for calibration. Reserve 2046 and 1709 for checking transfer. Replay complete approaches with RMA history populated.

My acceptance criteria:

- Hairpin and S2 median sector errors ≤0.07 s each, contiguous section error ≤0.10 s.
- Hairpin vmin error ≤0.15 m/s, evaluated separately for wheel and body speed.
- Reproduce the s7–9.6 secondary command peak and subsequent trough in most car-like rollouts.
- Mean lateral error at s6.7, 9.2, 10.5 and 14.5 within 5 cm of each car distribution.
- Steering-zero → yaw-zero within 30 ms and S reversal duration within 50 ms.
- Reproduce the observed ranking of the two deployed model/line combinations.

All timing gates must remain fixed in **l1207 world coordinates**, including when evaluating a shorter line.

### Step 3 — One PPO recipe

Start from **622@38M** and use the `d_train` / `v_train` trajectory above.

One implementation detail matters here. `utils/preview.py`'s `TrackPreview` recomputes its speed plan from geometry. Both the GPU track builder and car `CarPreview` use that class. Replacing `raceline_v` alone will not install the optimized speed profile. For example, cx178's stored apex speed near s14.5 is 2.13, while the deployed preview calculation gives approximately 2.50.

Use the explicit optimized profile consistently in training, evaluation and the car preview.

| Setting | Recommendation |
|---|---|
| Phase | RMA adapt, 100M steps |
| Learning rate | 2e−5, decay to 5e−6 |
| Environments / horizon | 16384 / 64 |
| Checkpoints | Every 12.5M |
| Curriculum | 60% full laps, 40% flying approaches covering the section |
| Physics | 60% revised fit, 25% neighboring fitted variants, 15% existing REAL_p50 |
| Pace reward | 40, using the new reference profile |
| Signed line tracking | Cost 8, tolerance 0.05 m, cap 0.4 per step, active s4–17.3 |
| Speed tracking | Add `0.15 * max(abs(v_body-v_ref)-0.20,0)^2` per step in the section |
| Re-brake | Additional 2.0 × renewed filtered-command fall in m/s after a ≥0.25 m/s recovery within s7–9.4 |
| Wall protection | Retain crash cost and add footprint-gap cost below 0.15 m |
| VESC | Preserve +6/−9 slew, −3 below 3, onset 4/0.30/4.0 |
| Apex speed bonus / hard floor | Off |

Use full-history starts or a sufficiently long rolling approach. A reset immediately before the hairpin with empty adaptation history risks learning another unrepresentative solution.

The existing `LINE_REF` implementation in the lab simulator assumes 1 m offset spacing. It needs explicit knot spacing or resampling for these arrays.

Select checkpoints on at least 64 five-lap GPU evaluations followed by the real-node suite. Require no wall hits, no new severe low-speed brake events and a contiguous section improvement that survives the unfavorable physics variants. Keep 622 available until an alternating car test confirms the gain.

**My recommendation for tonight is to spend the first compute on reproducing 2046's failure, then train the 12.6 cm-clearance trajectory.** Continuing 645 → 651 solely because REAL_p50 reports better laps risks repeating exactly this transfer failure.

I completed the log analysis, trajectory solves and independent numerical replay read-only. The revised physics and new PPO trajectory have not yet been evaluated closed-loop in the full real-node simulator or on the car. No repository files were changed.