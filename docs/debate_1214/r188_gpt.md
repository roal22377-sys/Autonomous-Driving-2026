# Round 188 — Connected hairpin + S reference for 675

**The best connected, clearance-screened reconstruction takes 3.932 s through s4.8–16.9. The favorable-response minimum-time optimization takes 3.764 s.**

There is a significant qualification. The 3.764 s solution requires the unusually strong turning response measured on the first traversal of 2305. It fails the clearance requirement when driven through the response models fitted to 675's flying laps.

I would implement the controller tonight with three selectable tables.

| Table | Purpose | s4.8–16.9 | Minimum nominal footprint clearance |
|---|---|---:|---:|
| **A** | Stitched car demonstrations, BC teacher | **3.932 s** | 13.9 cm |
| **B** | Favorable-response minimum-time target | **3.764 s** | 13.4 cm |
| **C** | Commissioning controller for 675 | **4.165 s** mean modeled replay | 12.4 cm in seven nominal replays |
| 675, 2312 F1–F4 | Measured reference, same gates | 4.139 s mean | — |

**Use A for imitation learning, B for optimization and C for initial controller verification. Keep 675 as the actual driving baseline until the closed-loop checks pass.**

The tables are included below. I processed the nine requested runs in the shared workspace using Python, NumPy, SciPy and CasADi/IPOPT. I made no repository changes.

---

# 1. Reconstructed car envelope

## 1.1 Measurement method

I used `Final1216L_l1207.npz` as the common station coordinate, including for 1709.

- Closed race-line length 47.705 m.
- Continuous cubic race-line projection and interpolated gate crossings.
- Raw scan-to-map registration against `maps/run_1216_1335/map.pgm`.
- Motion-compensated scan-to-scan ICP over approximately 100 ms.
- Robust smoothing combining scan registration, relative motion and a weak localization prior.
- Body speed from the reconstructed trajectory.
- Commands from `ackermann_cmd.csv`, synchronized by publication time.
- Motor current and wheel speed from `sensors_core.csv`.
- Oriented 0.60 × 0.30 m footprint with longitudinal extent −0.31 to +0.29 m relative to the vehicle reference.
- Independent clearance checks against the PGM, course NPZ occupancy and adjacent raw LiDAR returns.

I assumed the effective scan observation time was approximately 15 ms before the recorded scan receipt. This is an estimation uncertainty, particularly important for command station assignment.

### Important coordinate correction

The node uses a 0.13 m physical laser offset from `base_link`, while the simulator reference uses 0.17 m.

All offsets in this answer use the latter reference.

```python
x_ref = x_base - 0.04 * cos(yaw)
y_ref = y_base - 0.04 * sin(yaw)
```

Apply this once after scan alignment if `pc_pose` still contains `base_link`.

## 1.2 All nine runs

I found 66 candidate traversals, 65 covering the complete reference interval. I retained 58 for the donor search after excluding the obstacle/recovery block of 1940 and the final compromised portion of 2018.

The first traversal of 2122 and 2156 is already a flying approach because those runs started on the opposite side of the track.

| Run | Model | Retained passes | First traversal | Best flying | Median flying |
|---|---|---:|---:|---:|---:|
| 1709 | 622 | 8 | 4.021 | 4.178 | 4.238 |
| 1940 | 622 | 6 | **3.999** | 4.186 | 4.265 |
| 2018 | 622 | 6 | 4.183 | 4.207 | 4.229 |
| 2122 | 622 | 3 | 4.136 | 4.136 | 4.152 |
| 2127 | 228 | 7 | 4.238 | 4.214 | 4.285 |
| 2156 | HPA | 6 | 4.331 | 4.331 | 4.442 |
| 2159 | 622 | 7 | 4.278 | 4.207 | 4.332 |
| 2305 | 674 | 7 | **3.922** | **4.131** | 4.187 |
| 2312 | 675 | 8 | **3.925** | **4.114** | **4.188** |

All times are seconds through **s4.8–16.9**. The individual fastest passes in this table have not yet been subjected to the 12 cm donor clearance constraint.

### Correction to the timing budget in P36

The first four flying passes of 675 give:

| 2312 | s4.8–8.6 | s8.6–11 | s11–13.5 | s13.5–16.9 | Total |
|---|---:|---:|---:|---:|---:|
| F1 | 1.101 | 1.008 | 0.800 | 1.278 | 4.188 |
| F2 | 1.076 | 1.030 | 0.824 | 1.184 | **4.114** |
| F3 | 1.095 | 0.960 | 0.867 | 1.204 | 4.126 |
| F4 | 1.171 | 0.911 | 0.804 | 1.242 | 4.127 |
| Mean | 1.111 | 0.977 | 0.824 | 1.227 | **4.139** |

Their median through **s4–17.3** is **4.353 s**.

This resolves much of the difference from the reported 4.25–4.35 s. Use the same physical gates in all future comparisons.

A genuine 3.80 s through the requested gates would save about 0.34 s against these four flying laps. Holding the remaining lap constant, that gives approximately **9.76 s**.

## 1.3 The new 674/675 finding

The standing-start traversals of both new models already approach 3.92 s.

Their advantage comes partly from a remarkably fast S1. However, the scan-refined geometry also shows how aggressively they cut the S1 inside.

| Pass | Total | S1 time | Minimum PGM gap | Minimum raw scan gap |
|---|---:|---:|---:|---:|
| 2305 standing | 3.922 | 0.802 | ≈0 cm | 10.1 cm |
| 2312 standing | 3.925 | 0.801 | 1.8 cm | 12.4 cm |
| 2312 F2 | 4.114 | 0.824 | 7.5 cm | 14.3 cm |
| 2122 F1 | 4.136 | 0.924 | 13.3 cm | 17.3 cm |
| 1940 standing | 3.999 | 0.935 | 10.8 cm | 17.5 cm |

A modeled zero gap is **not evidence that the car physically touched the wall**. The raw scans and the clean-run records disagree with that interpretation. Across the pooled samples, the median raw-minus-map clearance difference was approximately +5 cm.

There is enough map and pose uncertainty here that I would retain the conservative footprint requirement for the hard-coded controller.

**Do not copy the 674/675 S1 lateral offsets blindly.** Their observed S1 times are valuable targets for learning.

---

# 2. Table A — selecting mutually compatible donors

## 2.1 Stitching algorithm

I resampled all eligible passes at 0.1 m stations and searched for a minimum-time sequence of contiguous donor sections.

The cost includes the elapsed time, a switch penalty and normalized state disagreement at the switch. I constrained minimum section length and checked clearance more densely between stations.

For the selected reference, the matching tolerances were approximately:

| State | Allowed disagreement |
|---|---:|
| Lateral offset | 3.2 cm |
| Body heading | 0.055 rad |
| Body speed | 0.23 m/s |
| Yaw rate | 0.40 rad/s |
| Sideslip estimate | 0.075 rad |
| Speed command | 0.32 m/s |
| Steering command | 0.105 rad |
| Minimum section length | 1.9 m |

A second search tightening body-speed disagreement to 0.10 m/s produced essentially the same sequence and moved one join by 0.1 m.

The selected joins are blended with a smoothstep over ±0.45 m. I integrated the blended station-time derivatives and independently checked the geometry/body-speed integral.

## 2.2 Selected donors

Pass indices below are **zero-based chronological traversals of s4**. Thus `1940.0` is the standing lap and `2122.0` is its first flying traversal.

| Course s | Donor | Bag-relative command time | Contribution inside timing gates |
|---|---|---|---:|
| 4.0–6.3 | **1940.3**, 622 | 359.166–359.559 | 0.272 |
| 6.3–8.5 | **2127.0**, 228 standing | 55.245–55.870 | 0.624 |
| 8.5–10.7 | **1940.0**, 622 standing | 329.786–330.730 | 0.944 |
| 10.7–13.2 | **2122.0**, 622 F1 | 119.055–119.969 | 0.914 |
| 13.2–17.5 | **1940.0**, 622 standing | 331.657–332.981 | 1.175 |
| **Total before smoothing** | | | **3.930** |

The 228 result is particularly useful. Its complete lap is slower, but the standing traversal contains an excellent hairpin approach with continued rotation during braking.

### State disagreement at the joins

Signed difference is incoming donor minus outgoing donor.

| s | Δd, m | Δheading, rad | Δbody speed | Δyaw rate | Δcommand | Δsteer |
|---:|---:|---:|---:|---:|---:|---:|
| 6.3 | +0.025 | +0.033 | −0.041 | +0.296 | −0.269 | −0.002 |
| 8.5 | +0.015 | +0.032 | −0.069 | +0.147 | +0.044 | 0.000 |
| 10.7 | −0.029 | +0.053 | −0.043 | −0.054 | +0.086 | 0.000 |
| 13.2 | −0.027 | +0.055 | −0.027 | +0.305 | 0.000 | 0.000 |

These are unusually good matches given the number of independently driven runs.

### Result

| Metric | Table A |
|---|---:|
| s4.8–16.9, stitched time | **3.932 s** |
| Independent XY/body-speed integral | 3.930 s |
| s4–17.3 | 4.155 s |
| Actual driven-path length through timing gates | 11.645 m |
| Minimum PGM clearance | 14.2 cm |
| Minimum equivalent NPZ clearance | 13.9 cm |
| Body speed at s16.9 | 3.72 m/s |

Changing the smoothing half-width from 0.30 to 0.60 m changed the reconstruction from 3.930 to 3.933 s.

A more permissive search using shorter donor sections found 3.89–3.90 s, but introduced additional switches and larger speed mismatches. I would use the 3.932 s reference.

**This is a reconstructed demonstration. No car has driven that exact sequence.**

---

# 3. Minimum-time analysis

## 3.1 Measured response

The command-to-yaw reversal timing is very consistent across the retained data.

| Reversal | Median steering zero | Median yaw zero | Delay p10 | Median | p90 |
|---|---:|---:|---:|---:|---:|
| Hairpin → S1 | 9.557 | 9.885 | 131 ms | **138 ms** | 152 ms |
| S1 → S2 | 12.405 | 12.811 | 136 ms | **147 ms** | 164 ms |
| S2 unwind | 16.243 | 16.729 | 132 ms | **144 ms** | 155 ms |

The speed deficit matters strongly.

Using a short filtered command and reconstructed body speed, restricted to body speeds of 2–3 m/s:

| Command deficit | Median body acceleration |
|---|---:|
| 0.20–0.40 m/s | −1.71 m/s² |
| 0.40–0.60 m/s | −3.88 m/s² |
| 0.60–0.80 m/s | −4.58 m/s² |

There is no justification for assuming an immediate −6 m/s² at a small apex speed deficit.

The aggressive acceleration demonstrations reach approximately 30 A motor current. The response also shows reduced body acceleration at full lock during S2 exit despite rapidly rising wheel speed.

## 3.2 Optimization model

I solved a spatial nonlinear trajectory optimization over 135 intervals using the measured course geometry.

The state includes lateral offset, body heading, body speed, two steering-response states and a speed-command response state.

The principal model assumptions were:

| Quantity | Value |
|---|---:|
| Steering command | ±0.499 rad |
| Steering response | Two cascaded 73 ms first-order states |
| Steering slew | 3.8 rad/s |
| Speed-command response | 35 ms |
| Effective speed-loop gain | 5.2/s |
| Maximum acceleration | 3.3 m/s² |
| Full-lock acceleration reduction | Up to 0.85 m/s² |
| Braking saturation | Approximately 4–5.95 m/s² depending on speed |
| Low-speed command fall | 2.90 m/s² |
| Speed-command rise | 5.85 m/s² |
| Minimum geometric radius | 0.81 m |
| Maximum body yaw/speed | 1.20 m⁻¹ |
| Maximum geometric lateral acceleration | 8.45 m/s² |
| Yaw build through reversals | 13.5 rad/s² |
| Nominal optimization clearance | 13.4 cm |

The yaw gain and sideslip profiles were fitted from the reconstructed passes as functions of station and speed. I used a station-dependent correction to account for the asymmetry between the three corners.

The acceleration limit represents the measured current-limited behavior. I did not simulate the VESC electrical controller or establish a fault-free current envelope.

### The critical uncertainty is available yaw response

The fitted overall yaw-response multipliers relative to the pooled model were:

| Fit | Relative response |
|---|---:|
| 2312 F2 | 1.006 |
| Pooled median | 1.015 |
| 1940 standing | 1.050 |
| 2122 F1 | 1.051 |
| 2312 standing | 1.057 |
| 1709 standing | 1.079 |
| **2305 standing** | **1.086** |

These multipliers are empirical fit residuals. They can include differences in grip, load transfer, battery state, localization and model error.

I reoptimized the entire trajectory for each response case.

| Response model | Optimized s4.8–16.9 | Difference from A |
|---|---:|---:|
| Pooled nominal | 4.085 | +0.153 |
| 2312 F2 | 4.049 | +0.117 |
| 2122 F1 | 3.894 | −0.038 |
| 1940 standing | 3.871 | −0.061 |
| **2305 standing** | **3.764** | **−0.168** |

This is the strongest reason to avoid promising 3.8 s yet. The optimization is sensitive to a few percent of yaw response, and the pooled model does not reproduce the stitched best.

**My estimate of the useful development range is 3.85–4.05 s. The 3.76 s result is an aggressive conditional target.** I cannot establish a global physical minimum from these logs.

## 3.3 Where Table B gains time

| Sector | 675 F1–F4 mean | A | B | B gain vs A |
|---|---:|---:|---:|---:|
| 4.8–8.6 | 1.111 | 0.938 | 0.965 | −0.027 |
| 8.6–11 | 0.977 | 0.989 | **0.870** | **+0.119** |
| 11–13.5 | 0.824 | 0.925 | 0.892 | +0.033 |
| 13.5–16.9 | 1.227 | 1.080 | **1.037** | +0.043 |
| **Total** | **4.139** | **3.932** | **3.764** | **+0.168** |

The optimization deliberately gives away approximately 27 ms on entry to improve the hairpin release.

### Apex and release targets

| Quantity | A | B |
|---|---:|---:|
| Hairpin minimum body speed | 1.43 | **2.05** |
| Hairpin minimum speed command | 1.30 | **1.77** |
| S1 minimum body speed | 2.00 | **2.39** |
| S1 minimum speed command | 1.70 | **2.27** |
| S2 minimum body speed | 2.24 | **2.56** |
| S2 minimum speed command | 1.96 | **2.36** |
| Body speed at s16.9 | 3.72 | **4.20** |

The optimized S1 profile removes most of the pronounced accelerate-brake cycle around s11.5–12.5.

The existing 675 already traverses S1 faster than the clearance-constrained optimized profile. The main opportunity is the **combination of hairpin release and S2 exit**.

### Steering targets

| Event | A command zero | B command zero | B yaw zero |
|---|---:|---:|---:|
| Hairpin → S1 | 9.615 | **9.534** | 9.946 |
| S1 → S2 | 12.396 | **12.410** | 12.796 |
| S2 unwind | 16.363 | **16.443** | 16.992 |

Do not add another 150 ms of feed-forward lead to these stations.

---

# 4. Controller implementation

## 4.1 Node changes

I checked the current `agent_node.py` implementation, including the updated checkout at `ae1a8671`. The passage control block is now around lines 1359–1480.

The current `passage_vtab` path applies `minimum()` to the underlying speed profile, followed by a braking-envelope calculation. It cannot directly realize these speed commands.

Add a table mode with independent fields:

```yaml
passage_ctrl: '4.0:17.5:1.0'
passage_pre: 0.0
passage_align: true
passage_hist: true
passage_h2h: false
passage_lowv: 0.0

passage_gains: '2.0,0.8,0.145,0.035'
passage_kus: 0.0
passage_ffla: 0.0
passage_lead: 0.0
passage_lead_acc: 0.0
passage_link: ''
passage_blend: 0.6
passage_eyhold: 0.08

# New parameters
passage_direct_table: 'hair_s_C.csv'
passage_entry_blend: 0.5
passage_cmd_phase: 0.006
passage_ff_feedback_max: 0.14
```

Use `passage_line` for optional visualization or for generating the shifted geometry. Keep the actual lookup coordinate on l1207.

The measured steering feed-forward already includes the linkage response, understeer compensation and anticipatory steering of the original policy. Setting `passage_kus=0.015` on top of it would double-count part of that compensation.

## 4.2 Reference representation

The seven control fields are:

```text
s         m        original l1207 station
d_offset  m        positive left
v_cmd     m/s      direct speed command
steer_ff  rad      steering command, positive left
v_body    m/s      target body speed
r         rad/s    target body yaw rate
epsi      rad      target body heading minus l1207 tangent
```

Generate world coordinates as:

```python
p_ref = p_l1207(s) + d_offset * np.array([
    -np.sin(h_l1207(s)),
     np.cos(h_l1207(s))
])

yaw_ref = wrap(h_l1207(s) + epsi)
```

**Use the recorded body heading for feedback.** The tangent of the reconstructed XY path can differ substantially from body heading during braking, sideslip and reversal.

Use linear interpolation for commands and feedback fields. Use continuous segment projection for station estimation. Quantizing the station to `int(hint)*ds` produces unnecessary timing jitter through the reversals.

## 4.3 Timing and prediction

The selected donor windows contained a median scan-observation-to-command publication displacement of approximately 49–54 ms under my timestamp assumption.

Separate these two delays:

1. Observation age up to the current command publication time.
2. Future actuator response over approximately 145 ms.

First propagate the measured pose to the expected publication time using measured motion. Then look up the physical command station.

```python
age = measured_observation_age
s_now = project_l1207(propagate(pose, motion, age))

s_cmd = s_now + ds_dt * 0.006
```

The 6 ms phase is the recommended initial value for C. The continuous optimization used a midpoint convention. A larger command phase degraded clearance in the simulated timing perturbations.

For feedback, use the following initial law. All deviations are **actual minus reference**.

```python
ke, kp, T, kd = 2.0, 0.8, 0.145, 0.035

ref = lookup(s_now)
ff = lookup(s_cmd)

ed = d_actual - ref.d_offset
eh = wrap(yaw_actual - h_l1207(s_now) - ref.epsi)
er = r_actual - ref.r

ed_pred = ed + v_body * T * (eh + 0.5*T*er)
eh_pred = eh + T*er

correction = (
    -np.arctan(ke * ed_pred / (max(v_body, 1.0) + 0.5))
    -kp * eh_pred
    -kd * er
)

delta = np.clip(
    ff.steer_ff + np.clip(correction, -0.14, 0.14),
    -0.499, 0.499
)
```

The reference-relative predictor prevents the controller from treating the intended high yaw rate as an error.

For the speed correction used in the commissioning replay:

```python
turn = np.clip(ref.r / 1.5, -1.0, 1.0)

dv = (
    0.5 * (ref.v_body - v_body)
    + turn * (2.0*eh + 0.5*ed + 0.20*er)
)

v_request = ff.v_cmd + np.clip(dv, -0.40, 0.10)
```

Suppress the positive correction on uncertain alignment, insufficient predicted clearance or outward tracking error.

Use a causal body-speed observer combining scan motion and wheel speed. The raw `/odom` value alone is especially misleading during S2 acceleration. If a reliable observer is unavailable, initially disable the speed-error term and revalidate the controller.

### Blending

```python
w = np.clip(min(
    (s_now - 4.0) / 0.5,
    (17.5 - s_now) / 0.6
), 0.0, 1.0)

steer_out = (1-w)*steer_675 + w*delta
speed_out = (1-w)*speed_675 + w*v_request
```

This gives full ownership from s4.5 through s16.9, including both reversals and the initial S2 unwind.

Keep the policy running throughout. Update the RMA history with the action actually executed, respecting the existing hold-freeze behavior.

Retain all downstream saturation, slew, brake onset, H2H, stop, restart and fault protection.

## 4.4 Independent forward check

I independently integrated the fitted spatial dynamics in time at 2.5 ms, with a 40 Hz sampled controller, simplified command slew constraints, measured initial states and recorded 675 commands as the entry/exit blending proxy.

This was a reduced-model replay. It did not execute the complete ROS node, a live localization loop or the electrical controller.

| Replay | s4.8–16.9 | Clearance outcome |
|---|---:|---|
| B with favorable 2305 response, nominal entry | 3.774 | 13.1 cm minimum |
| A under seven 675 flying response fits | — | **0/7 meet 12 cm** |
| B under seven 675 flying response fits | — | **0/7 meet 12 cm** |
| C under seven 675 flying response fits, 12.5 ms command phase | 4.165 mean | 7/7, minimum 12.4 cm |
| C, 6 ms command phase | 4.198 mean | 7/7, minimum 13.8 cm |
| C, 6 ms phase, faster steering response | 4.149 mean | 7/7, minimum 12.2 cm |
| C, 6 ms phase, slower steering response | 4.265 mean | 7/7, minimum 12.9 cm |
| C, 25 ms command phase | 4.127 mean | **9.4 cm minimum** |

The failure mechanism is primarily accumulated heading error at saturated steering, followed by insufficient rotation around s15.5–16.7.

C is an additional commissioning table obtained by interpolating the 2312-response solutions with 13.4 and 15.5 cm planning margins, followed by a bounded entry-steering adjustment. I included it because neither A nor B passes that replay.

**C has not demonstrated a lap-time advantage.** It provides a way to establish the tracking and timing behavior before attempting the faster references.

---

# 5. Table A — complete measured reference

CSV, 0.1 m spacing. `clear` is the modeled oriented-footprint clearance against today's PGM, in metres. `epsi` is in radians.

The command values are rounded measured commands. Clamp the displayed ±0.500 values to the actual node limits.

```csv
s,d_offset,v_cmd,steer_ff,v_body,r,clear,epsi
4.0,0.080,5.64,0.008,7.01,0.01,0.409,0.012
4.1,0.080,5.56,0.012,6.91,0.02,0.382,0.006
4.2,0.081,5.45,0.020,6.82,0.03,0.377,-0.001
4.3,0.081,5.31,0.037,6.71,0.06,0.377,-0.008
4.4,0.079,5.09,0.075,6.61,0.09,0.377,-0.015
4.5,0.078,4.89,0.109,6.50,0.13,0.377,-0.021
4.6,0.075,4.74,0.136,6.38,0.19,0.377,-0.027
4.7,0.072,4.60,0.165,6.27,0.26,0.378,-0.032
4.8,0.067,4.47,0.196,6.16,0.35,0.382,-0.036
4.9,0.063,4.36,0.213,6.06,0.45,0.400,-0.039
5.0,0.057,4.24,0.231,5.96,0.56,0.420,-0.041
5.1,0.051,4.16,0.261,5.87,0.69,0.452,-0.042
5.2,0.045,4.14,0.280,5.78,0.83,0.501,-0.040
5.3,0.038,4.14,0.290,5.71,0.98,0.498,-0.037
5.4,0.031,4.17,0.295,5.64,1.12,0.462,-0.032
5.5,0.024,4.24,0.294,5.58,1.26,0.427,-0.024
5.6,0.017,4.39,0.280,5.52,1.38,0.386,-0.015
5.7,0.010,4.34,0.290,5.46,1.50,0.372,-0.005
5.8,0.004,4.29,0.299,5.39,1.58,0.372,0.007
5.9,-0.002,4.33,0.294,5.30,1.64,0.369,0.020
6.0,-0.006,4.31,0.294,5.20,1.68,0.362,0.034
6.1,-0.009,4.12,0.321,5.09,1.72,0.351,0.049
6.2,-0.009,3.95,0.345,4.96,1.75,0.336,0.065
6.3,-0.007,3.83,0.365,4.84,1.81,0.329,0.082
6.4,-0.003,3.75,0.382,4.72,1.90,0.332,0.101
6.5,0.003,3.68,0.393,4.62,1.99,0.338,0.121
6.6,0.010,3.51,0.415,4.53,2.08,0.322,0.141
6.7,0.017,3.36,0.440,4.45,2.15,0.312,0.158
6.8,0.023,3.32,0.455,4.38,2.20,0.329,0.171
6.9,0.029,3.13,0.477,4.31,2.25,0.350,0.182
7.0,0.035,2.92,0.488,4.24,2.30,0.376,0.190
7.1,0.040,2.79,0.492,4.16,2.33,0.366,0.195
7.2,0.045,2.69,0.494,4.07,2.35,0.389,0.197
7.3,0.047,2.59,0.496,3.95,2.35,0.388,0.195
7.4,0.048,2.47,0.497,3.82,2.35,0.369,0.189
7.5,0.046,2.32,0.497,3.67,2.34,0.341,0.178
7.6,0.041,2.22,0.498,3.49,2.34,0.312,0.163
7.7,0.035,2.24,0.498,3.30,2.35,0.285,0.144
7.8,0.027,2.28,0.498,3.10,2.38,0.274,0.123
7.9,0.018,2.19,0.498,2.90,2.47,0.272,0.103
8.0,0.011,2.36,0.496,2.74,2.57,0.270,0.086
8.1,0.008,2.22,0.499,2.61,2.61,0.268,0.072
8.2,0.009,2.11,0.499,2.53,2.48,0.264,0.059
8.3,0.017,2.00,0.500,2.48,2.19,0.259,0.039
8.4,0.030,1.91,0.500,2.45,1.85,0.251,0.008
8.5,0.046,1.78,0.500,2.39,1.66,0.226,-0.035
8.6,0.062,1.66,0.500,2.29,1.68,0.198,-0.082
8.7,0.076,1.55,0.500,2.15,1.79,0.174,-0.121
8.8,0.087,1.41,0.500,1.97,1.79,0.155,-0.151
8.9,0.092,1.30,0.500,1.75,1.68,0.144,-0.178
9.0,0.089,1.41,0.500,1.54,1.66,0.143,-0.200
9.1,0.078,1.53,0.499,1.43,1.80,0.149,-0.200
9.2,0.067,1.89,0.495,1.48,1.83,0.163,-0.184
9.3,0.062,2.33,0.435,1.64,1.75,0.176,-0.173
9.4,0.060,2.73,0.220,1.82,1.75,0.190,-0.167
9.5,0.058,2.96,0.118,2.00,1.71,0.220,-0.163
9.6,0.054,3.18,0.020,2.18,1.50,0.233,-0.163
9.7,0.048,3.53,-0.114,2.35,1.12,0.265,-0.174
9.8,0.038,3.58,-0.208,2.52,0.65,0.279,-0.200
9.9,0.024,3.47,-0.333,2.69,0.16,0.269,-0.233
10.0,0.007,3.35,-0.431,2.84,-0.31,0.218,-0.253
10.1,-0.011,3.22,-0.485,2.96,-0.73,0.184,-0.243
10.2,-0.028,3.13,-0.497,3.06,-1.11,0.178,-0.219
10.3,-0.043,3.01,-0.499,3.12,-1.45,0.172,-0.197
10.4,-0.059,2.95,-0.499,3.17,-1.75,0.165,-0.177
10.5,-0.075,2.87,-0.500,3.20,-2.00,0.158,-0.157
10.6,-0.088,2.81,-0.500,3.21,-2.20,0.155,-0.134
10.7,-0.100,2.73,-0.500,3.21,-2.34,0.156,-0.109
10.8,-0.107,2.64,-0.500,3.19,-2.42,0.162,-0.080
10.9,-0.111,2.56,-0.500,3.15,-2.47,0.165,-0.049
11.0,-0.111,2.48,-0.500,3.11,-2.50,0.165,-0.016
11.1,-0.105,2.39,-0.500,3.04,-2.52,0.171,0.016
11.2,-0.096,2.29,-0.500,2.94,-2.54,0.185,0.044
11.3,-0.083,2.20,-0.500,2.82,-2.57,0.204,0.067
11.4,-0.069,2.15,-0.500,2.67,-2.62,0.210,0.084
11.5,-0.054,1.96,-0.500,2.50,-2.67,0.220,0.094
11.6,-0.041,1.86,-0.500,2.32,-2.71,0.236,0.091
11.7,-0.032,1.72,-0.500,2.15,-2.66,0.255,0.077
11.8,-0.030,1.70,-0.500,2.04,-2.49,0.252,0.061
11.9,-0.035,2.03,-0.499,2.00,-2.30,0.230,0.047
12.0,-0.046,2.26,-0.490,2.03,-2.20,0.211,0.037
12.1,-0.058,2.49,-0.413,2.11,-2.18,0.197,0.029
12.2,-0.069,2.82,-0.240,2.23,-2.16,0.188,0.022
12.3,-0.078,3.11,-0.065,2.35,-2.02,0.179,0.018
12.4,-0.085,3.27,0.003,2.47,-1.75,0.177,0.020
12.5,-0.088,3.50,0.075,2.58,-1.37,0.166,0.034
12.6,-0.088,3.55,0.184,2.69,-0.94,0.161,0.057
12.7,-0.084,3.50,0.310,2.80,-0.48,0.160,0.094
12.8,-0.077,3.42,0.409,2.91,-0.03,0.157,0.140
12.9,-0.067,3.32,0.466,3.02,0.40,0.149,0.191
13.0,-0.055,3.13,0.496,3.10,0.79,0.171,0.227
13.1,-0.041,3.05,0.499,3.15,1.16,0.203,0.238
13.2,-0.027,2.93,0.499,3.18,1.52,0.235,0.240
13.3,-0.014,2.80,0.499,3.20,1.83,0.212,0.245
13.4,-0.002,2.71,0.500,3.24,2.05,0.195,0.252
13.5,0.007,2.57,0.500,3.28,2.17,0.194,0.254
13.6,0.013,2.52,0.500,3.29,2.23,0.202,0.247
13.7,0.016,2.39,0.500,3.25,2.30,0.216,0.229
13.8,0.016,2.31,0.500,3.16,2.37,0.236,0.207
13.9,0.012,2.21,0.500,3.02,2.44,0.263,0.184
14.0,0.007,2.10,0.500,2.84,2.50,0.295,0.162
14.1,0.002,2.01,0.500,2.64,2.54,0.330,0.143
14.2,0.001,2.10,0.500,2.44,2.55,0.356,0.129
14.3,0.008,1.96,0.500,2.29,2.50,0.381,0.120
14.4,0.024,2.01,0.500,2.24,2.36,0.399,0.116
14.5,0.051,2.34,0.500,2.28,2.20,0.408,0.095
14.6,0.082,2.56,0.500,2.39,2.09,0.399,0.063
14.7,0.113,2.82,0.500,2.51,2.04,0.382,0.032
14.8,0.139,2.80,0.500,2.63,2.07,0.368,-0.012
14.9,0.160,2.84,0.500,2.75,2.12,0.359,-0.054
15.0,0.176,2.97,0.500,2.86,2.16,0.354,-0.094
15.1,0.188,3.10,0.500,2.96,2.19,0.354,-0.130
15.2,0.194,3.30,0.500,3.03,2.23,0.366,-0.159
15.3,0.196,3.40,0.500,3.08,2.31,0.389,-0.180
15.4,0.194,3.60,0.499,3.12,2.42,0.424,-0.190
15.5,0.188,3.79,0.499,3.14,2.55,0.455,-0.189
15.6,0.180,3.93,0.497,3.17,2.69,0.437,-0.175
15.7,0.170,4.13,0.476,3.19,2.82,0.394,-0.151
15.8,0.161,4.25,0.437,3.21,2.92,0.360,-0.117
15.9,0.152,4.44,0.377,3.23,2.98,0.337,-0.074
16.0,0.146,4.57,0.317,3.25,2.99,0.348,-0.024
16.1,0.143,4.73,0.270,3.26,2.92,0.329,0.030
16.2,0.143,4.96,0.196,3.29,2.79,0.341,0.084
16.3,0.147,5.07,0.120,3.32,2.58,0.338,0.137
16.4,0.155,5.40,-0.070,3.36,2.30,0.319,0.185
16.5,0.166,5.54,-0.144,3.41,1.93,0.312,0.227
16.6,0.180,5.68,-0.170,3.47,1.48,0.301,0.259
16.7,0.197,5.88,-0.222,3.54,0.98,0.299,0.279
16.8,0.217,5.96,-0.246,3.62,0.47,0.302,0.287
16.9,0.238,5.95,-0.264,3.72,-0.01,0.315,0.282
17.0,0.261,5.86,-0.288,3.82,-0.45,0.354,0.267
17.1,0.284,5.78,-0.294,3.93,-0.83,0.376,0.244
17.2,0.306,5.81,-0.270,4.04,-1.14,0.397,0.212
17.3,0.327,5.94,-0.232,4.14,-1.35,0.439,0.175
17.4,0.346,6.06,-0.195,4.22,-1.47,0.457,0.136
17.5,0.362,6.26,-0.112,4.29,-1.52,0.483,0.096
```

---

# 6. Tables B and C — optimized target and commissioning reference

The two references share the same station column. Each has six fields.

```text
d       d_offset [m]
cmd     speed command [m/s]
steer   steering feed-forward [rad]
v       body-speed reference [m/s]
r       yaw-rate reference [rad/s]
e       body heading relative to l1207 [rad]
```

The maximum spacing is 0.2 m with additional knots through important transitions.

**B is the aggressive offline target. C is the reference to implement first for verification.**

```csv
s,B_d,B_cmd,B_steer,B_v,B_r,B_e,C_d,C_cmd,C_steer,C_v,C_r,C_e
4.0,0.080,5.64,0.008,7.01,0.01,0.012,0.080,5.64,0.008,7.01,0.01,0.012
4.2,0.082,5.41,0.003,6.84,0.02,-0.001,0.082,5.39,-0.003,6.84,0.02,-0.001
4.4,0.080,5.17,0.030,6.66,0.03,-0.016,0.080,5.15,0.030,6.66,0.02,-0.016
4.6,0.075,4.93,0.074,6.49,0.05,-0.031,0.075,4.90,0.079,6.48,0.05,-0.031
4.8,0.066,4.69,0.143,6.30,0.12,-0.045,0.066,4.65,0.153,6.30,0.13,-0.045
5.0,0.053,4.45,0.225,6.11,0.27,-0.059,0.053,4.42,0.228,6.11,0.32,-0.058
5.2,0.035,4.21,0.296,5.91,0.52,-0.069,0.036,4.18,0.291,5.91,0.62,-0.066
5.4,0.015,3.98,0.334,5.71,0.87,-0.071,0.016,3.96,0.306,5.71,1.00,-0.063
5.6,-0.007,3.75,0.334,5.49,1.26,-0.061,-0.004,3.75,0.283,5.49,1.39,-0.049
5.8,-0.028,3.52,0.314,5.27,1.60,-0.040,-0.022,3.55,0.257,5.27,1.69,-0.024
6.0,-0.045,3.31,0.310,5.04,1.84,-0.009,-0.036,3.37,0.267,5.04,1.87,0.009
6.2,-0.058,3.13,0.343,4.79,1.95,0.026,-0.045,3.21,0.322,4.79,1.94,0.044
6.4,-0.065,2.98,0.395,4.53,2.00,0.062,-0.049,3.07,0.402,4.54,2.00,0.079
6.6,-0.066,2.88,0.445,4.26,2.08,0.097,-0.046,2.98,0.460,4.26,2.10,0.115
6.8,-0.062,2.86,0.491,3.96,2.24,0.134,-0.038,2.90,0.484,3.98,2.26,0.152
7.0,-0.050,2.85,0.499,3.69,2.44,0.175,-0.023,2.80,0.499,3.72,2.41,0.191
7.2,-0.032,2.81,0.499,3.47,2.58,0.216,-0.003,2.64,0.499,3.48,2.48,0.227
7.4,-0.008,2.73,0.499,3.29,2.59,0.249,0.022,2.47,0.499,3.26,2.43,0.250
7.6,0.020,2.62,0.499,3.13,2.50,0.259,0.048,2.29,0.499,3.03,2.29,0.247
7.8,0.047,2.49,0.499,2.98,2.39,0.238,0.073,2.10,0.499,2.81,2.16,0.214
8.0,0.072,2.31,0.499,2.83,2.30,0.186,0.093,1.90,0.499,2.59,2.04,0.152
8.2,0.091,2.12,0.499,2.67,2.25,0.112,0.107,1.69,0.499,2.37,1.97,0.070
8.4,0.101,1.92,0.499,2.50,2.22,0.035,0.112,1.49,0.499,2.13,1.92,-0.010
8.6,0.101,1.77,0.499,2.31,2.21,-0.039,0.107,1.40,0.499,1.89,1.88,-0.081
8.7,0.098,1.77,0.499,2.22,2.19,-0.070,0.102,1.40,0.499,1.78,1.86,-0.109
8.8,0.092,1.84,0.499,2.13,2.19,-0.096,0.094,1.47,0.499,1.69,1.86,-0.130
9.0,0.075,2.21,0.499,2.05,2.18,-0.131,0.076,1.91,0.499,1.63,1.86,-0.152
9.2,0.057,2.72,0.491,2.13,2.21,-0.145,0.058,2.53,0.499,1.81,1.92,-0.156
9.4,0.040,3.17,0.200,2.36,2.13,-0.143,0.041,3.03,0.285,2.11,1.96,-0.151
9.5,0.032,3.32,0.047,2.48,1.92,-0.144,0.034,3.20,0.115,2.25,1.84,-0.148
9.6,0.025,3.43,-0.092,2.61,1.59,-0.152,0.027,3.32,-0.045,2.39,1.58,-0.151
9.7,0.016,3.48,-0.173,2.73,1.16,-0.169,0.018,3.39,-0.181,2.52,1.19,-0.164
9.8,0.004,3.47,-0.242,2.84,0.68,-0.197,0.008,3.41,-0.269,2.65,0.71,-0.189
10.0,-0.028,3.34,-0.439,3.02,-0.25,-0.248,-0.022,3.32,-0.455,2.87,-0.28,-0.239
10.2,-0.062,3.15,-0.499,3.11,-1.10,-0.210,-0.055,3.13,-0.499,3.00,-1.13,-0.204
10.4,-0.088,2.98,-0.499,3.12,-1.75,-0.170,-0.081,2.95,-0.499,3.03,-1.73,-0.169
10.6,-0.108,2.80,-0.499,3.08,-2.14,-0.140,-0.101,2.77,-0.499,3.01,-2.09,-0.140
10.8,-0.121,2.63,-0.499,3.01,-2.34,-0.103,-0.115,2.59,-0.499,2.94,-2.26,-0.103
11.0,-0.127,2.46,-0.499,2.91,-2.46,-0.056,-0.122,2.41,-0.499,2.84,-2.36,-0.055
11.2,-0.124,2.36,-0.499,2.79,-2.55,-0.004,-0.119,2.27,-0.499,2.72,-2.44,0.000
11.4,-0.115,2.38,-0.499,2.67,-2.68,0.037,-0.110,2.21,-0.499,2.59,-2.55,0.043
11.6,-0.103,2.41,-0.499,2.58,-2.79,0.062,-0.097,2.22,-0.499,2.47,-2.65,0.069
11.8,-0.092,2.36,-0.499,2.52,-2.75,0.074,-0.086,2.19,-0.499,2.38,-2.59,0.081
12.0,-0.085,2.27,-0.499,2.46,-2.57,0.077,-0.078,2.18,-0.499,2.31,-2.42,0.083
12.2,-0.082,2.37,-0.309,2.40,-2.37,0.070,-0.075,2.34,-0.399,2.27,-2.27,0.074
12.3,-0.082,2.50,-0.161,2.39,-2.18,0.064,-0.075,2.47,-0.244,2.28,-2.15,0.066
12.4,-0.083,2.67,-0.013,2.40,-1.87,0.062,-0.077,2.60,-0.088,2.30,-1.92,0.059
12.5,-0.084,2.85,0.116,2.44,-1.46,0.069,-0.078,2.71,0.066,2.35,-1.55,0.060
12.6,-0.083,3.01,0.202,2.50,-0.98,0.088,-0.079,2.78,0.199,2.41,-1.10,0.073
12.8,-0.070,3.17,0.439,2.66,0.02,0.168,-0.071,2.74,0.447,2.52,-0.06,0.143
13.0,-0.037,3.09,0.499,2.81,0.85,0.257,-0.043,2.54,0.499,2.58,0.76,0.229
13.2,0.007,2.88,0.499,2.88,1.47,0.266,-0.003,2.31,0.499,2.55,1.32,0.237
13.4,0.048,2.68,0.499,2.88,1.89,0.259,0.035,2.07,0.499,2.46,1.66,0.234
13.6,0.083,2.48,0.499,2.81,2.14,0.247,0.070,1.84,0.499,2.31,1.84,0.228
13.7,0.098,2.40,0.499,2.76,2.21,0.234,0.086,1.73,0.499,2.22,1.88,0.220
13.8,0.111,2.36,0.499,2.71,2.26,0.215,0.100,1.69,0.499,2.13,1.90,0.207
14.0,0.129,2.43,0.499,2.61,2.33,0.161,0.123,1.89,0.499,1.98,1.94,0.168
14.2,0.139,2.64,0.499,2.56,2.39,0.092,0.140,2.34,0.499,1.97,1.99,0.114
14.3,0.141,2.76,0.499,2.56,2.42,0.054,0.146,2.56,0.499,2.02,2.03,0.081
14.4,0.142,2.86,0.499,2.58,2.44,0.021,0.150,2.72,0.499,2.10,2.06,0.052
14.6,0.139,2.96,0.499,2.65,2.42,-0.067,0.156,2.86,0.499,2.29,2.09,-0.036
14.8,0.131,3.03,0.499,2.73,2.40,-0.140,0.154,2.93,0.499,2.45,2.09,-0.115
15.0,0.115,3.15,0.499,2.81,2.39,-0.203,0.145,3.04,0.499,2.59,2.10,-0.189
15.2,0.093,3.32,0.499,2.90,2.47,-0.237,0.126,3.22,0.499,2.72,2.19,-0.235
15.4,0.063,3.56,0.499,3.02,2.67,-0.230,0.097,3.46,0.499,2.86,2.38,-0.243
15.6,0.031,3.84,0.437,3.16,2.87,-0.182,0.064,3.74,0.499,3.03,2.58,-0.209
15.8,0.004,4.13,0.334,3.32,2.95,-0.104,0.032,4.04,0.458,3.19,2.78,-0.142
16.0,-0.013,4.43,0.233,3.48,2.85,-0.013,0.008,4.35,0.296,3.34,2.88,-0.048
16.2,-0.016,4.72,0.147,3.63,2.58,0.079,-0.001,4.65,0.148,3.49,2.69,0.053
16.3,-0.013,4.86,0.094,3.71,2.39,0.121,0.001,4.80,0.085,3.57,2.48,0.100
16.4,-0.005,5.00,0.030,3.79,2.14,0.158,0.007,4.95,0.020,3.65,2.20,0.142
16.6,0.020,5.27,-0.108,3.95,1.45,0.216,0.030,5.23,-0.105,3.82,1.47,0.205
16.8,0.058,5.53,-0.211,4.12,0.71,0.243,0.066,5.50,-0.197,3.98,0.73,0.235
16.9,0.080,5.66,-0.243,4.20,0.34,0.245,0.087,5.63,-0.225,4.07,0.37,0.238
17.0,0.103,5.78,-0.260,4.28,-0.03,0.240,0.110,5.76,-0.241,4.15,0.02,0.234
17.2,0.150,6.02,-0.260,4.43,-0.66,0.211,0.156,6.01,-0.245,4.31,-0.59,0.207
17.4,0.193,6.25,-0.230,4.58,-1.09,0.160,0.197,6.25,-0.224,4.46,-1.01,0.159
17.5,0.210,6.36,-0.210,4.65,-1.23,0.130,0.215,6.37,-0.210,4.53,-1.16,0.130
```

---

# 7. Safety and abort rules

These are proposed commissioning thresholds. They have not been validated on the physical car.

## 7.1 Entry eligibility

Evaluate continuously from s3.2, latch eligibility at s4.

| Signal | Initial requirement |
|---|---|
| Localization | Valid, scan alignment accepted |
| Absolute lateral error from selected reference | ≤0.06 m |
| Absolute heading error from selected reference | ≤0.05 rad |
| Body-speed error | ≤0.35 m/s |
| Scan age | ≤60 ms |
| Control publication interval | ≤60 ms |
| Estimated footprint clearance | ≥0.15 m |
| H2H | No active speed cap, TRAIL, OT or stop |
| Recovery | No restart, hold, relocation or teleop |
| VESC | No fault |

If entry fails, retain 675 for the complete combination. Reconsider on the next lap.

The initial reference assumes approximately 7.0 m/s body speed at s4. A standing launch generally does not enter with the same velocity and steering history. Keep the standing lap on 675 during initial evaluation.

## 7.2 In-window monitoring

Calculate the footprint at the current pose and predicted poses over at least the next 250 ms. Include the steering already commanded but not yet realized.

Use a raw LiDAR check alongside the map check.

| Condition | Action |
|---|---|
| Predicted gap below 0.15 m | Suppress positive speed correction |
| Predicted gap below 0.12 m | Terminate the performance experiment and invoke the existing conservative safety behavior |
| Current gap below 0.12 m | Reject the traversal |
| Lateral error over 0.08 m | Suppress acceleration and evaluate recovery |
| Lateral error over 0.12 m | Abort |
| Heading tracking error over 0.14 rad | Abort |
| Body speed over target by 0.35 m/s | Suppress acceleration |
| Body speed over target by 0.50 m/s | Abort |
| Alignment rejected or pose stale | Remove performance override |
| H2H intervention | Yield to the existing H2H safety controller |
| Any electrical fault or contact | End the test |

Avoid an uncontrolled switch from full left lock to an unrelated policy command. Preserve a coherent steering transition whenever the safety controller permits it. Emergency intervention always takes precedence.

### Additional reversal checks

For C, the expected yaw zero stations are approximately 9.94 and 12.82.

- At s10.2, persistent positive yaw indicates a late first reversal.
- At s13.1, persistent negative yaw indicates a late second reversal.
- At s14.0, compare the measured heading with the selected reference heading, including its nonzero `epsi`.
- From s15.4 onward, monitor predicted right-side clearance especially closely.

A delayed second reversal combined with continuing full acceleration is the principal failure to reject.

## 7.3 Electrical protection

Keep the existing 675 settings.

```yaml
speed_slew_up: 6.0
speed_slew_down: 9.0
slew_low_v: 3.0
slew_low_down: 3.0
slew_low_cmd: false
brake_onset_rate: 4.0
brake_onset_t: 0.30
brake_onset_vmax: 4.0
h2h_keep_guard: true
```

The raw measured A table contains short command fluctuations that can exceed these nominal derivatives when interpolated by position. Always apply the existing time-domain command protection after interpolation and blending.

Log both the requested and published values. Otherwise a failed speed profile may simply be the result of the downstream guard modifying it.

---

# 8. BC dataset specification for the 5090

## 8.1 Starting checkpoint

```text
results/rma_main1205/675/adapt/eval50M.pt
```

The car startup log confirms:

```text
Observation dimension    132
LiDAR features            88
Speed input                1
Action history            24  (12 actions)
Speed-limit input          1
Preview features          18
RMA history              240 steps
RMA latent                 8
```

Preserve the deployed checkpoint's architecture and normalization.

## 8.2 Primary demonstrations

Use the original observations from each donor. Do not manufacture a sequence of scans by concatenating different runs.

| Run/pass | Supervised station window | Approximate `/drive` samples |
|---|---|---:|
| 1940.3 | 4.0–6.3 | 14 |
| 2127.0 | 6.3–8.5 | 22 |
| 1940.0 | 8.5–10.7 | 35 |
| 2122.0 | 10.7–13.2 | 31 |
| 1940.0 | 13.2–17.5 | 48 |
| **Total** | | **150** |

These 150 samples are the highest-priority measured demonstrations. They are highly correlated and insufficient for unrestricted fine-tuning.

Include context outside the supervised window for each donor. Extract at least 240 preceding policy steps when available, with the actual reset and hold history where the run is shorter.

### Secondary positive demonstrations

| Run/pass | Window | Reason |
|---|---|---|
| 2122.0–1 | 4.8–11.0 | Repeated fast and clearance-screened hairpin |
| 1940.1 | 9.5–17.5 | Clean connected S1/S2 |
| 1709.1 | 9.7–12.2 | Strong compatible first reversal |
| 2018.3, 2018.5 | 8.6–11.0 | Fast hairpin release |
| 2127.0 | 11.5–13.5 | Alternative connected reversal |
| 2018.0 | 13.8–16.9 | Early S2 recovery, subject to clearance filtering |
| 2305.0, 2312.0 | 5.5–8.0 and 14.0–17.5 | Favorable rotation and exit demonstrations, filtered locally |
| 2312 F1–F4 | Outside s4–17.5 | Preserve the new baseline's other sectors |

Use local clearance screening before admitting a secondary window. Exclude any sample and its immediate future interval that violate the clearance requirement.

Treat the aggressive 674/675 S1 cuts as comparison trajectories until map/scan disagreement there is resolved.

### Negative and recovery data

Keep the following for contrastive evaluation and simulator initialization.

- 1709 F6, excessive hairpin slowdown and tight S1.
- 2156 HPA, especially the delayed transition through s9.5–11.5.
- 2159 slower S2 traversals.
- 2312 F5–F7 for changing-condition evaluation.
- 1940 obstacle encounters and 2018 final intervention cases for regression testing only.

Do not label obstacle interventions as desirable solo driving.

## 8.3 Dataset signals

I would export one record for every actual policy evaluation, with independent observation and command timestamps.

```python
dataset = {
    "run_id": ...,
    "pass_id": ...,
    "scan_stamp": ...,
    "publish_time": ...,
    "dt": ...,

    # Exact deployed actor inputs
    "obs_132": ...,
    "lidar_88": ...,
    "odom_speed": ...,
    "action_history_12x2": ...,
    "speed_limit": ...,
    "preview_18": ...,

    # Temporal context
    "rma_history_240x134": ...,
    "reset_mask": ...,
    "hold_mask": ...,

    # Executed actions
    "ack_speed": ...,
    "ack_steer": ...,
    "drive_speed": ...,
    "drive_steer": ...,

    # Offline annotations
    "s_l1207": ...,
    "d_refined": ...,
    "epsi_refined": ...,
    "v_body": ...,
    "yaw_rate": ...,
    "beta_est": ...,
    "clear_map": ...,
    "clear_scan": ...,
    "motor_current": ...,
    "battery_voltage": ...,
    "fault_code": ...,

    # Teacher references
    "A_d": ...,
    "A_cmd": ...,
    "A_steer": ...,
    "A_vbody": ...,
    "A_r": ...,
    "A_epsi": ...,
    "teacher_weight": ...,
}
```

Reconstruct the policy input using the same causal preview and LiDAR processing as on the car. Where available, use the H2H log's recorded `feat_before`/`feat_after` to verify the reconstruction.

The offline scan-refined trajectory is used to select and annotate demonstrations. Feeding future-smoothed localization into the actor input would introduce information unavailable on the car.

### Action targets

The recorded commands are downstream of filtering. Avoid treating every filtered speed as an exact raw actor action.

The deployed normalization is:

```python
a_steer = np.clip(steer_rad / 0.5, -1.0, 1.0)
a_speed = np.clip((v_cmd - 4.25) / 3.75, -1.0, 1.0)
```

For speed labels, train through a replica of the deployed speed guard where practical.

```python
u_executed_pred = apply_deployed_guard(
    u_actor_pred,
    previous_command,
    odom_speed,
    brake_since,
    dt,
)

loss_speed = huber(
    u_executed_pred,
    u_executed_measured
)
```

If that is impractical for tonight, reduce the direct speed-label weight on strongly slew-limited samples and retain full weight on steering.

## 8.4 Fine-tuning recipe

I recommend two short runs starting independently from 675.

### BC-1 — measured donor actions

Freeze the RMA adaptation network and observation normalization initially. Update the actor's final layers.

```yaml
actor_lr: 0.000003
batch_size: 128
grad_clip: 0.5
updates: 1500
eval_every: 100
anchor_policy: 675_50M
```

Suggested minibatch composition:

| Source | Share |
|---|---:|
| Primary donor windows | 25% |
| Secondary clean demonstrations | 25% |
| Original 675 behavior outside target | 30% |
| Simulated perturbed states with validated teacher | 20% |

The primary dataset is small enough that repeated training can memorize individual scan artifacts. Early stopping and closed-loop testing are essential.

### BC-2 — reference-conditioned residual imitation

Apply Table A targets to compatible states from other clean passes.

For a first implementation:

```python
weight = np.exp(
    -0.5 * (
        ((d - A_d) / 0.060)**2
        + ((epsi - A_epsi) / 0.080)**2
        + ((v_body - A_vbody) / 0.30)**2
        + ((r - A_r) / 0.45)**2
    )
)
```

Reject incompatible states rather than assigning the nominal table action to a car already on a different trajectory.

Use the measured donor actions for primary samples and bounded reference corrections for secondary samples.

```python
loss = (
    1.0 * loss_steering
    + 0.65 * loss_speed
    + 0.35 * loss_reversal_timing
    + 0.50 * loss_675_anchor
)
```

These are recommended initial loss weights, not experimentally tuned weights.

### Window emphasis

| Station | Relative weight |
|---|---:|
| 4.0–6.3 | 0.6 |
| 6.3–8.3 | 1.0 |
| 8.3–9.8 | **2.0** |
| 9.8–11.0 | 1.0 |
| 11.0–11.9 | 0.6 |
| 11.9–13.1 | **2.0** |
| 13.1–14.2 | 1.5 |
| 14.2–15.6 | **2.0** |
| 15.6–17.5 | 1.2 |

I would initially preserve more of 675's S1 behavior because it is already exceptionally fast there.

## 8.5 PPO continuation

After BC, use a short fixed-map PPO continuation with the same real-car physics distribution.

Use A for the initial imitation objective. Introduce B's speed targets only in simulations that can reproduce the measured favorable yaw response without violating clearance.

The training objective should include:

- Actual elapsed time through s4.8–16.9.
- Actual elapsed time through s4–29.
- Completion and wall clearance.
- Hairpin acceleration recovery.
- Steering and yaw reversal timing.
- S2 exit speed.
- Preservation of behavior outside the target sector.
- Exposure to low-speed braking faults.

Randomize steering response, command latency, braking effectiveness, entry state and grip. Include the weaker-response 2312 F5–F7 fits.

Hold out complete passes rather than randomly splitting adjacent frames. Use 2312 F5–F7 and the 2159 block as separate changing-condition checks.

---

# 9. Tonight's execution order

## Lab PC

1. Implement the direct table branch, continuous original-course station lookup, body-heading reference and command-age compensation.
2. Load A, B and C as separate selectable tables.
3. Run the controller in shadow mode against all 2312 and 2305 logs.
4. Run the full node simulator with C first, including observation delay, missed updates, guard behavior and the actual 675 policy during blends.
5. Check the controller against the seven 2312 entry and response conditions.
6. Require every accepted simulated traversal to retain ≥12 cm footprint clearance. Keep the aggressive B table offline while it fails this test.

## 5090

1. Export the 150 highest-priority donor actions and their actual histories.
2. Add the secondary demonstration windows and 675 preservation data.
3. Train BC-1 and BC-2.
4. Evaluate the candidates through the complete real-node simulation.
5. Continue the better candidate with targeted PPO.

## Car

After the controller passes full-node verification, use a closed, clear test course with the existing safety protections, starting with commissioning checks before flying-lap comparisons.

Use the existing in-run ABBA machinery for the accepted challenger against 675. Log the following gates:

```text
4.0 4.8 6.3 7.6 8.6 9.2 10.0 11.0
12.4 13.5 14.25 15.5 16.9 17.3 20.0 29.0
```

Promotion criteria:

- Zero faults, contacts and localization failures.
- Minimum clearance ≥12 cm.
- No deterioration through s17.3–29.
- At least 0.08 s paired improvement through s4–29.
- At least three wins in four paired comparisons.

---

# 10. Final decision

The most valuable new result is that **the car has already demonstrated compatible pieces of a 3.93 s hairpin + S trajectory**, including a very useful section from 228's standing approach.

The 3.8 s target is plausible under favorable turning response. I would rank the approaches as follows.

| Priority | Approach | Development objective |
|---|---|---|
| 1 | BC from A while retaining 675's fast S1 | 3.95–4.05 s |
| 2 | Existing H/V and S2 ABBA experiments | Establish which improvements transfer to the car |
| 3 | Connected controller C with measured response adaptation | Establish reliable tracking and timing |
| 4 | Progressively approach B after clearance validation | 3.80–3.90 s |
| 5 | Direct deployment of B | **Reject for now** |

Against the 675 first-four-flying average of 10.0975 s, holding the remainder of the lap unchanged:

| Hairpin + S result | Implied flying lap |
|---|---:|
| 4.05 s | 10.01 s |
| 3.95 s | 9.91 s |
| **3.932 s — A** | **9.89 s** |
| 3.85 s | 9.81 s |
| 3.80 s | 9.76 s |
| **3.764 s — B** | **9.72 s** |

These are conditional arithmetic projections. The connected exit through s29 still needs verification.

**I would put the main 5090 effort into A-based imitation immediately. The hard-coded controller is worth implementing, but its measured-response sensitivity makes it a development candidate rather than tonight's replacement for 675.**