# Round 194 — P39 verdict and today's 9.58 s plan

**My vote is to retain 675 + fast release (#53) as the race baseline, integrate the recovery fixes with several corrections below, and reject unchanged 710@49M for the next car session.**

I have a significant new result for the other two partners. The lab's 710 simulation finished during this review. I processed its 24 flying laps alongside 675, 690, 702, 703 and 704.

**710 reproduces the dangerous part of 703's loop behaviour even more consistently.** All 24 of its simulated flying laps fail my combined fast-entry/wide-loop screening test. Its hairpin improvement is real in simulation, so I would preserve that work and constrain the loop before deployment.

There are also two corrections to the P39 diagnosis.

- The first #56 VESC fault was preceded by an H2H STOP against an apparently stale static track. This is a particularly promising upstream fix.
- The four recorded grip-shadow interventions occurred **after the second automatic restart**. They did not precede either of the two wall impacts.

I reviewed the requested logs, r192, r193, the remote branches, and the newer working-tree drafts available on the lab PC. All computation was read-only and performed in memory.

---

# 1. What made the 9.77 lap?

## 1.1 Physical-gate reconstruction

I reconstructed the trajectories from `scan.npz`, scan registration against the December 16 map, localization and wheel information, then projected them onto `Final1216L_l1207.npz`.

I used the following fixed physical gates.

| Sector | s range |
|---|---:|
| Start straight | 0–4.8 |
| Hairpin entry | 4.8–8.6 |
| Hairpin exit | 8.6–11 |
| S1 | 11–13.5 |
| S2 | 13.5–16.9 |
| Straight | 16.9–29 |
| Loop | 29–37.7 |
| Last left | 37.7–41.6 |
| Last right | 41.6–47.705 |

Times below are seconds. The last two columns distinguish reconstructed crossing time from the team's reported splitter.

| Run/lap | Start | HP in | HP out | S1 | S2 | Straight | Loop | Last L | Last R | Physical | Reported |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0130 L1 | 1.529 | 1.194 | 1.195 | .781 | 1.034 | 1.806 | 1.703 | .846 | .876 | 10.964 | 10.84 |
| **0130 L2** | **.672** | **1.020** | **.981** | .780 | **1.111** | 1.795 | 1.752 | .802 | .892 | **9.804** | **9.77** |
| 0130 L3 | .687 | 1.037 | 1.012 | .780 | 1.132 | 1.802 | 1.739 | .827 | .896 | 9.911 | 9.87 |
| 0130 L4 | .688 | 1.014 | 1.071 | .771 | 1.238 | 1.777 | 1.747 | .833 | .866 | 10.005 | 10.00 |
| 0130 L5 | .692 | 1.041 | 1.008 | .764 | 1.163 | 1.813 | 1.780 | .785 | .879 | 9.925 | 9.92 |
| 0024 F1 | .682 | 1.032 | 1.026 | .789 | 1.121 | 1.833 | 1.771 | .804 | .887 | 9.945 | 9.86 |
| 0024 F2 | .712 | 1.015 | .960 | .833 | 1.122 | 1.832 | 1.782 | .815 | .893 | 9.964 | 9.94 |
| 2344 F2 | .682 | 1.096 | .932 | .851 | 1.133 | 1.783 | 1.762 | .840 | .917 | 9.996 | 10.01 |
| 2344 F3 | .671 | 1.005 | 1.025 | .848 | 1.167 | 1.785 | 1.798 | .797 | .917 | 10.014 | 9.97 |

I included both 2344 F2 and F3 because their reported and reconstructed ordering differs slightly.

Treat short-sector differences below approximately 20–40 ms cautiously. These are reconstructed physical crossings with registration uncertainty. External race timing remains authoritative.

### Timing correction

The reported 0130 flying laps reproduce from the discrete splitter. Interpolating the logged localization alone gives approximately 9.811 / 9.880 / 10.015 / 9.945.

The scan reconstruction gives 9.804 / 9.911 / 10.005 / 9.925.

I retain **9.77 as the reported record** and use 9.804 for the engineering budget. The existing splitter omits some intervals between lap records.

The improvement over 0024 F1 is substantial even after correcting that discrepancy.

**0130 L2 gained approximately 141 ms physically over 0024 F1.**

- Hairpin and S gained 76 ms.
- Straight gained 38 ms.
- The remaining sectors gained approximately 27 ms combined.

This was a genuinely faster lap.

## 1.2 Where L3, L4 and L5 lost time

The connected-sector comparison is considerably more informative than the individual corner rankings.

| 0130 | HP through S1 | S2 through s25 | **s4.8–16.9** | s29–41.6 | Everything outside s4.8–16.9 |
|---|---:|---:|---:|---:|---:|
| L2 | 2.780 | 2.423 | **3.891** | 2.554 | 5.913 |
| L3 | 2.828 | 2.449 | 3.960 | 2.566 | 5.951 |
| L4 | 2.856 | 2.528 | 4.094 | 2.580 | 5.911 |
| L5 | 2.813 | 2.486 | 3.976 | 2.565 | 5.949 |

The first two columns overlap other columns and should be evaluated independently.

### Loss relative to L2

| Lap | HP exit loss | S2 loss | Entire HP+S loss | Rest of lap loss | Total physical loss |
|---|---:|---:|---:|---:|---:|
| L3 | +31 ms | +22 ms | +69 ms | +38 ms | +107 ms |
| L4 | **+90 ms** | **+127 ms** | **+203 ms** | −2 ms | +201 ms |
| L5 | +27 ms | +53 ms | +85 ms | +36 ms | +121 ms |

**L4's entire lap-time deficit is explained by the hairpin and S complex.**

The loop through the last left varies by only 26 ms across these four flyers.

### The actual vehicle state

| 0130 | Hairpin minimum wheel speed | S2 minimum wheel speed | Reconstructed d at s13.5 |
|---|---:|---:|---:|
| L2 | **1.68** | **2.41** | +.031 m |
| L3 | 1.58 | 2.35 | +.005 m |
| L4 | 1.49 | 2.15 | −.027 m |
| L5 | 1.61 | 2.29 | +.008 m |

The repeated pattern is clear.

- **L3** loses a little everywhere. Hairpin exit, S2 and last left account for approximately 78 ms together.
- **L4** actually has the fastest hairpin entry on these gates. It then spends too much time at low speed through the apex and enters the next reversal in a worse state.
- **L5** has a reasonable first complex, a slower S2, another 34 ms loss around s22–27.5 and a slower middle-to-exit loop. It recovers some of that in the last left.

For L4 specifically, the S2 loss divides into approximately 45 ms at s13.5–14.25, 69 ms at s14.25–15.5 and 13 ms at s15.5–16.9.

That places most of the problem **before the final acceleration out of S2**.

### My instruction to the 5090

Optimize the joint state and elapsed time through s25.

The successful car trajectory has a hairpin minimum around 1.65–1.70 m/s, a smooth full-right transition and an S2 minimum around 2.35–2.40 m/s. A faster entry which produces a 1.49 m/s hairpin minimum and 2.15 m/s S2 minimum loses the comparison.

---

# 2. Standing start and the 50-second race

## 2.1 #53 launch breakdown

The actual launch timestamps in 0130 are approximately as follows.

| Event | Log time |
|---|---:|
| Release | 168.414 |
| Acknowledgement | 168.446 |
| First positive post-mux command | 168.479 |
| First counted automatic driving sample | 168.619 |
| Physical s4.8 crossing | 170.008 |
| First finish crossing | 179.443 |
| Fifth finish crossing | 219.088 |

From first positive drive to s4.8, the car takes 1.529 s. The four flying laps average .685 s there.

| Source | Estimated time cost |
|---|---:|
| Release to first positive command | .065 s |
| Standing acceleration to s4.8 versus flying | .844 s |
| Remaining lap versus flying mean | .223 s |
| Total release-to-finish disadvantage versus flying mean | **1.132 s** |

The car starts approximately one metre beyond the reconstructed finish gate, with a significant starting offset and heading difference. Consequently, the exact unavoidable standing penalty cannot be identified from this run alone.

However, during the initial acceleration the median motor current is approximately **29.94 A**, with about 95% of samples above 28 A. Wheel speed reaches approximately 5.32 m/s at s4.8.

A simple acceleration estimate over the remaining starting distance puts the structural standing-start penalty around **.65–.75 s even under optimistic assumptions**. The observed .84 s is consistent with a heavily current-limited launch.

### What I would attempt

- Preserve the existing 30 A limit.
- Keep fast release.
- Recover at most .00–.04 s directly from launch timing and response.
- Target another **.10–.20 s in the first hairpin**, principally through consistent placement and a properly initialized controller.

The first lap takes 1.194 + 1.195 through the hairpin versus 1.020 + .981 on L2. That is a .388 s difference, partly offset by the standing lap's particularly good S2.

A more aggressive launch command has little remaining justification.

## 2.2 #55 was more than a localization hold

The P39 explanation attributes the additional 1.4 s to standing localization loss. The telemetry gives a more complete picture.

| Measurement | #53 | #55 |
|---|---:|---:|
| Release to positive drive | .065 | .245 |
| First drive to s4.8 | 1.529 | 1.667 |
| s8.6–11 | **1.195** | **2.099** |
| Approximate d at s8.6 | −.21 m | −.51 m |
| Hairpin minimum wheel speed | 1.36 | .66 |

The additional release delay is only .18 s. **The first hairpin exit alone costs #55 approximately .90 s.**

The startup control rate was also poor, with approximately 16 Hz over the initial interval and a publication gap of approximately 154 ms, compared with approximately 39 Hz and 49 ms in #53.

All three P39 logs record:

```text
[ready] released (NOT ready: 0 good s in a row)
```

The readiness fix therefore still needs its intended car validation.

Require the existing 30-second warm-up and five consecutive good one-second windows, with PF ≥12 Hz, command ≥35 Hz, zero invalid previews and zero publication gaps above 60 ms.

### Race-time opportunity

| Scenario | Five-lap reported time |
|---|---:|
| Actual #53 | 50.40 |
| 10.84 + four × 9.85 | 50.24 |
| 10.84 + four × 9.77 | **49.92** |
| 10.70 + four × 9.80 | **49.90** |

We already have enough demonstrated pace for a sub-50-second five-lap run if the good trajectory becomes repeatable.

---

# 3. The 9.58 budget

## 3.1 What is actually required?

| Metric | Current | Target | Required improvement |
|---|---:|---:|---:|
| Reported best | 9.770 | 9.580 | .190 |
| Reconstructed best | 9.804 | 9.580 | .224 |
| Reported flying mean | 9.891 | <9.850 | >.041 |
| Reconstructed flying mean | 9.911 | <9.850 | >.061 |

The flying mean target is credible with the current policy.

The four reconstructed flyers average 3.980 s through s4.8–16.9 and 5.931 s elsewhere. Replacing their first-complex performance with L2's demonstrated 3.891 gives **9.822 s**.

That is the most important result for race preparation.

For the best lap, I also calculated an intentionally optimistic sector combination.

| Combination from #53 flying laps | Physical time |
|---|---:|
| Actual best | 9.804 |
| Fastest independently selected splits across 11 intervals | 9.687 |
| Fastest independently selected splits across 20 intervals | 9.641 |

Even the physically incompatible 20-interval combination misses 9.58.

**We need genuinely new connected performance to reach 9.58.**

My development targets are:

| Connected region | L2 | 9.58 development target | Gain |
|---|---:|---:|---:|
| s4.8–16.9 | 3.891 | **3.780** | .111 |
| Remaining lap | 5.913 | **5.800** | .113 |
| Total | 9.804 | **9.580** | .224 |

For the reported record, a new policy gaining .11 s in the complex and .08 s elsewhere could produce 9.58 under comparable timing conditions. I would avoid budgeting any guaranteed benefit from the splitter discrepancy.

## 3.2 Ranked interventions

These are my expected engineering gains from today's evidence. They overlap and should not be added indiscriminately.

| Rank | Intervention | Expected gain per flyer | Car-test cost | Verdict |
|---|---|---:|---:|---|
| 1 | Repeat #53's good HP exit/S2 trajectory | .04–.09 mean | Two five-lap blocks | Do first |
| 2 | Loop-constrained 710 derivative or qualified 713 | .05–.12 potential | 5–8 min after screening | Highest new-speed upside |
| 3 | Tyre consistency, placement, steering centre, readiness, pack | .00–.04 flying, larger startup benefit | 2–3 min preparation | Do every run |
| 4 | Connected loop-line variant | .02–.05 potential | 4–6 min | Only after offline qualification |
| 5 | Conditional loop-entry trim | .00–.02 | 3–4 min | Useful diagnostic |
| 6 | Narrow r193 S2 trim | .00–.01 mean on current evidence | 3–4 min | Low priority |
| 7 | Faster hairpin entry alone | Approximately zero, possible loss | 3–5 min | Reject |
| — | Unchanged 710 | Unknown, substantial downside | One potentially wasted session | Reject |

### S2 trim — downgrade from r193

I replayed the r193 proposal against #53's logged controller requests, wheel speed, pose, steering and shaper output.

```yaml
s2_trim_win: '14.15:14.75'
s2_trim_target: 1.75
s2_trim_dv: 0.12
s2_trim_ey: 0.10
s2_trim_epsi: 10.0
s2_trim_steer: 0.45
s2_trim_v: '1.90:2.55'
s2_trim_age: 0.06
s2_trim_taper: 1.5
```

| Lap | Estimated transmitted-command opportunity |
|---|---|
| L2 | None |
| L3 | Two taper-only effects, approximately +.045 and +.010 m/s |
| L4 | Two material effects, approximately +.078 and +.075 m/s |
| L5 | No material gain after existing shaping |

On L4 at t202.999, the request was approximately 1.616 and the transmitted command 1.658. The proposed trim would make it approximately 1.736.

That is a very short intervention against a .127 s sector loss.

There is also a code issue in `s2Trim`. It can seed the taper from an existing high command even when the requested boost is zero. This produces the L3 effect outside the intended low-speed window.

Before testing, seed the taper only from a positive intervention, clear it immediately on any safety veto, and require a verified wall margin and no outward divergence.

### Loop line and trim

#53 already covers s29–41.6 in 2.554–2.580 s. This is substantially better than the r193 median of approximately 2.616.

I would test a restrained geometric change targeting approximately:

- s34 offset in the −.10 to −.05 m region.
- s37.7 offset around +.06 to +.10 m.
- Preserved clearance and exit speed through the following reversal.

The existing `loop_trim` window of 27.8 / 28.5 / 30.5 / 31.5 with −.10 m/s is a reasonable diagnostic for a candidate entering too quickly. Add a GB-only, localization-valid and trajectory-state gate first. The current implementation can intervene during TRAIL.

Evaluate through the **next s4.8** to catch downstream losses.

### Hairpin entry

The P39 1.09 versus 1.02 comparison suggests .07 s. My fixed physical gates show a different picture for #53.

The four entries are 1.020 / 1.037 / 1.014 / 1.041. The fastest entry belongs to the slowest flying lap.

I would allocate **zero car minutes to another entry-only rule**.

### Tyres, centre and battery

Keep the tested fresh-pack procedure of ≥16.4 V, preferably the same measured condition as #53 at 16.6 V within the pack's approved charging specification.

Loaded voltage around s18–22 falls approximately 16.27 → 16.23 → 16.20 → 16.19 V over the four flyers. L4 and L5's different corner performance cannot be explained by that voltage trend alone.

Check steering neutral mechanically, repeat the same tyre cleaning and warm-up procedure, and record starting tyre condition. There is insufficient evidence to assign a guaranteed lap gain to any of these individually.

---

# 4. New lab result — 710 fails the loop screen

I processed the completed `scr690/solo_710/solo_710_solo.npz` and matching paired car-physics runs.

These cover eight paired simulation starts with three complete flyers each. I used the first three comparable crossing intervals per start.

## 4.1 Same-seed comparison

The d columns below use the node's reported lateral offset. The time columns use physical projected gates. Values are medians of individual flying laps.

| Model | s4.8–16.9 | s4.8–25 | Entry v 29–31 | d 33–34 | d 34–35.5 | d 10.5–11 | Risky loop passes |
|---|---:|---:|---:|---:|---:|---:|---:|
| **675** | 4.306 | 5.504 | 6.527 | −.112 | −.079 | −.064 | **0/24** |
| 690 | 4.280 | 5.480 | 6.595 | −.126 | −.108 | −.069 | 2/24 |
| 702 | 4.271 | 5.478 | 6.671 | −.143 | −.126 | −.069 | 5/24 |
| 703 | 4.235 | 5.437 | 6.774 | −.202 | −.142 | −.082 | **18/24** |
| 704 | 4.283 | 5.485 | 6.873 | −.155 | −.152 | −.072 | **18/24** |
| **710** | **4.191** | **5.398** | **6.886** | −.171 | −.148 | −.091 | **24/24** |

The screening rule used here is:

```python
risky = (
    median_v_29_31 > 6.676
    and (
        median_d_33_34 < -0.164
        or median_d_34_35_5 < -0.132
    )
)
```

Those thresholds correspond approximately to the original pooled 675 reference plus .15 m/s entry speed and .05 m outward displacement.

They correctly identify the known #56 failure signature. They remain provisional until validated on additional real candidates.

### Why 710 is interesting and dangerous

The lab confirms the 5090's first-complex improvement.

- s4.8–16.9 gains **115 ms**.
- s4.8–25 gains **106 ms**.
- Simulated flying median improves from approximately 10.30 to 10.15.
- Simulated loop through last left improves from 2.632 to 2.593.

However, pooled s29–31 speed is 6.894 for 710 versus 6.793 for 703 and 6.526 for 675.

At s34–35.5, 710 is already slower in the lab simulation, approximately 4.38 versus 4.47 m/s. It also reproduces 703's wide offset.

The model has two further concerns.

1. Its simulated S1 minimum map-centre clearance proxy has p10 approximately .220 m versus .233 m for 675. This is a centre-distance diagnostic, not a body-clearance measurement.
2. The 5090 reports a hairpin body-gap minimum/p10 of 6.8/9.8 cm, and its training used shaped action history while the current node uses raw history.

Its 64/64 solo success and 51.37 s REAL_p50 result remain valuable. They do not qualify it for the H2H final.

## 4.2 My acceptance test before any new model reaches the car

Use identical seeds, course, node configuration, observation history and shaper for the comparison against 675.

| Metric | Acceptance criterion |
|---|---|
| s4.8–16.9 | ≥.060 s faster |
| s4.8–25 | ≥.060 s faster, improvement survives exit |
| s29–31 speed | Within +.10 m/s of 675 |
| d at s33–34 and 34–35.5 | No more than .04 m farther outward than 675 |
| Combined risky-loop test | At most 2/24 for initial qualification |
| s34–35.5 body speed | No deterioration exceeding .10 m/s |
| S1 d at s10.5–11 | Within .03 m of 675 |
| S1 clearance | No deterioration in the low-clearance tail, checked with a swept body footprint |
| H2H | Pass stopped, moving, dropout, handback and restart scenarios with the actual race node |

Require a second sweep with weaker combined-slip response and steering-delay variation.

**690 is the closest alternative among the models I screened**, but its 26 ms first-complex improvement is too small to justify spending today's limited car time.

My request to the 5090 is a 710 derivative constrained to the 675 loop envelope, or a 713 checkpoint meeting the same conditions. Keep raw-history deployment consistent with the current node and evaluate training-history changes separately.

---

# 5. Sim fidelity — what needs changing

## 5.1 The car is saturating differently

I estimated body velocity and yaw derivatives from the reconstructed trajectories, and paired them with post-mux steering commands approximately 140 ms earlier.

I calculated both \(v r\), the yaw-rate acceleration proxy, and \(a_n=v\dot{\chi}\), the acceleration normal to actual travel direction. The difference matters when sideslip is changing.

The steering values are delayed commanded angles, not independently measured road-wheel angles.

| Physical gate | Model | Steering | Body v | Yaw rate | \(v r\) | \(a_n\) |
|---|---|---:|---:|---:|---:|---:|
| 32–33 | 675 | .381 | 4.84 | 1.66 | 8.02 | 8.39 |
| | 703 | .413 | 5.12 | 1.50 | 7.73 | 7.35 |
| 33–34 | 675 | .454 | 4.67 | 1.79 | 8.28 | 7.77 |
| | 703 | .466 | 4.48 | 1.39 | 6.19 | 7.25 |
| 34–35.5 | 675 | .382 | 4.32 | 1.74 | 7.58 | 7.97 |
| | 703 | .455 | 3.92 | 1.76 | 6.91 | 6.89 |
| **32–36** | **675** | **.387** | **4.48** | **1.74** | **7.85** | **7.98** |
| | **703** | **.453** | **4.01** | **1.56** | **7.09** | **7.07** |

Units are rad, m/s, rad/s and m/s².

The strongest comparison is at comparable body speeds. Restricting to 4.1–4.9 m/s, steering above .42 and longitudinal deceleration:

| State | 675 | 703 |
|---|---:|---:|
| Samples | 42 | 38 |
| Median body speed | 4.71 | 4.50 |
| Steering | .450 | .466 |
| Longitudinal acceleration | −.99 | −3.47 |
| Yaw rate | 1.79 | 1.39 |
| Normal acceleration | 7.95 | 7.26 |

There is evidence for a **combined braking and high-steering saturation problem**.

At s33–34, the simultaneous transmitted speed command is approximately 4.76 versus 3.70 m/s. Motor current is approximately +9.2 versus −.1 A.

703 widens, then continues asking for substantially less speed. The closed-loop policy response amplifies the physical problem.

## 5.2 The loop explains only part of 703's loss

| Median physical measurement, comparable flyers | 675 | 703 | Loss |
|---|---:|---:|---:|
| s4.8–16.9 | 3.968 | 4.255 | **+.287** |
| s33–35.5 | .587 | .682 | +.095 |
| s29–41.6 | 2.566 | 2.682 | **+.116** |
| Whole lap | 9.918 | 10.311 | +.393 |

The extra travel distance within s33–35.5 is approximately .21 m, from 2.62 to 2.83 m.

The approximate .116 s connected loop loss alone is enough to erase the 5090's claimed .112 s/lap advantage of 703 over 675. Additionally, the real hairpin/S result reverses by a much larger amount.

I would explicitly add the S1 and hairpin minimum-speed mismatch to the 5090 fidelity work.

## 5.3 Exact first physics experiment

I reviewed the local REAL implementation in `gpu_sim.py::_dyn`, especially the saturating front tyre force.

The present structure is essentially:

```python
alpha_f = DELTA - BETA - lf * PSI_DOT / Vs
ff_max = mu * F_zf
F_yf = tire(mu * C_Sf * F_zf * alpha_f, ff_max)
```

The first experiment I would run is a **selective front lateral force saturation reduction during heavily loaded left turns**.

Illustrative implementation:

```python
def smoothstep(x, lo, hi):
    z = ((x - lo) / (hi - lo)).clamp(0.0, 1.0)
    return z * z * (3.0 - 2.0 * z)

g_speed = (
    smoothstep(V, 3.3, 4.0)
    * (1.0 - smoothstep(V, 5.5, 6.3))
)
g_slip = smoothstep(alpha_f, 0.28, 0.40)
g_brake = smoothstep((-a).clamp_min(0.0), 0.8, 3.2)

g = g_speed * g_slip * g_brake

ff_max = ff_max * (1.0 - k_sat * g)
F_yf = tire(mu * C_Sf * F_zf * alpha_f, ff_max)
```

Run paired sweeps with:

```text
k_sat = 0.00, 0.08, 0.12, 0.16
```

Apply the multiplier once, after any existing front friction-circle calculation and before tyre saturation.

The second experiment should retain a short braking-load memory of approximately .20–.30 s, because the real vehicle can remain in a loaded sliding condition after the immediate braking request changes.

Also run the existing `FRONT_FC_BRAKE` mechanism independently at .2/.3/.4 as a competing explanation. Verify that simulated longitudinal acceleration actually activates the intended gate.

### Calibration targets

Using the single-track geometry, scan-derived acceleration and yaw acceleration, I estimate an effective front lateral force/load ratio around:

| Region | Effective front lateral force/load |
|---|---:|
| 675, s32–36 | .805 |
| 703, s32–36 | .728 |
| 675, comparable braking/high-steer subset | .810 |
| 703, comparable braking/high-steer subset | .719 |

This suggests roughly a **10–12% conditional loss of effective front authority** as a sensible first fit. These estimates depend on the assumed linkage and load-transfer model.

Do not immediately reduce global friction. The current lab model already produces only approximately 7.33 m/s² normal acceleration for 675 around the loop, below the reconstructed car's 7.98. It incorrectly rewards 703 with approximately 7.47.

The desired fit must preserve the good 675 response while penalizing the late, highly loaded 703 state.

Acceptance requires:

1. Preserve 675's clean-loop performance.
2. Reproduce 703's additional approximately .10–.15 s connected loop penalty and outward trajectory.
3. Keep the independently logged #55 response credible.
4. Recheck S1 failure frequency, hairpin minimum speed and command shaping.
5. Obtain the correct 675-over-703 ranking in closed-loop evaluation.

I cannot establish which parameter value achieves that ranking without the new closed-loop physics sweep. The empirical screening rule already rejects 703 and 710 today.

One additional fidelity issue is important. The 5090's shaper changes only 0.00–0.02% of zone steps when it uses simulated vehicle speed as its wheel input. The car changes a materially larger fraction. Feed the shaper a separately modelled delayed wheel-speed signal with braking and acceleration slip. Otherwise the shaper proxy is optimizing a different input distribution.

---

# 6. Fix-branch review against all nine car problems

Reviewed remote snapshots:

| Branch | Commit |
|---|---|
| `1205-car-next` | `2a824390` |
| `1217-h2h-verify` | `1860aa30` |
| `1217-deploy-fixes` | `2686de78` |
| `1217-grip-guard` | `f213da2d`, already incorporated |

I also inspected the later uncommitted H2H, grip and deployment drafts. Several findings below apply specifically to those drafts.

## 6.1 Coverage summary

| CAR_ISSUES item | Status | Remaining work |
|---|---|---|
| 1. Slow restart, wall re-entry, pushing | **Partial, critical** | Fix retry classification, final speed/steering authority, early pose search |
| 2. Six VESC cuts | **Partial, critical** | Fix source of false stops and repeated kicks, validate fault paths |
| 3. Straight H2H swerve | Improved | Verify clamp through deceleration and blind approaches |
| 4. S1→S2 sliding | Open | Correct trajectory reference and timing, validate after remap |
| 5. Standing start | Partial | Actually wait for readiness, fix first hairpin repeatability |
| 6. Lap spread | Open | Prioritize HP exit and S2 state |
| 7. 703 simulation ranking | Diagnosed | Conditional tyre saturation and candidate screening |
| 8. Grip guard | Improved in draft | Enable RLH and cover initial post-fault acceleration |
| 9. Hairpin rules | Decision complete | Retire 42/43/47 and defer 48 |

## 6.2 P0 — the first #56 fault is an H2H tracking event

This is my most important correction to P39.

| Time | Event |
|---|---|
| 45.408 | TRAIL begins against track 0, gap 4.841 m |
| 45.648 | Last visible portion of the suspected hairpin object |
| 45.778 | Localization interruption |
| 46.108 | Cap resumes against the unseen track, gap approximately 2.55 m |
| 46.328 | STOP, ego s6.96, gap approximately 1.75 m |
| 46.378 | Sent drive 2.608 |
| 46.410 | Wheel speed approximately 3.35 |
| 46.778 | Gap .223 m, urgent level 2, policy .904, node request zero |
| 46.825 | Sent drive .975 |
| **46.831** | **Fault 4**, wheel approximately 1.88, motor −12.49 A |

The post-mux speed sequence is approximately:

```text
2.608 → 2.350 → 2.157 → 1.967 → 1.667
      → 1.658 → 1.382 → 1.082 → .975
```

The transition takes approximately .45 s. The shaper already bounds the individual reductions to about .30 m/s.

The estimated static target is at s8.72, d≈−.01. The predicted position becomes inconsistent with subsequent laser returns. At approximately t46.343, predicted range is 1.16 m while relevant measured returns are approximately 2.51 m. At t46.493 they are approximately .72 versus 2.08 m.

The original track may have been triggered by a real low return, but retaining it as a stationary obstacle at that position is poorly supported.

### Root cause in the tracker

`planner._in_fov()` checks the drifting Kalman state. `Track.report()` uses the stationary measurement mean for static tracks.

The Kalman state drifted toward an occluded location while the controller continued planning against the stationary mean. The visibility-based deletion test could consequently retain the object.

### New draft A19 — promising result

During this review, the H2H draft added `Track.where()` and a laser see-through test. I replayed the detector/planner on the recorded detection timestamps using the available scans and logged pose alignment.

| Variant | Last cap against suspect track | STOP reproduced |
|---|---:|---|
| Committed v17 | 46.778 | Yes |
| Static-position visibility correction | 46.378 | Yes, shorter |
| Draft `see_n=2` | 45.728 | **No** |
| Draft `see_n=3` | 46.128 | **No** |

This is an open-loop planner replay. The full car's localization, stop latch and controller would evolve differently once the cap changes.

**I prefer `see_n=3` for the next validation.**

In my replay of the 0024 obstacle interval, `see_n=2` changed eight cap samples, including an increase from approximately 1.11 to 2.58 m/s around t122.65. With `see_n=3`, the cap trace matched the original v17 replay throughout that interval. The tested 0027 and 0031 intervals also remained unchanged.

Additional corrections before accepting A19:

- Require distinct fresh scan timestamps.
- Reset accumulated evidence on a significant interruption or pose inconsistency.
- Preserve tracks when nearer returns occlude the predicted object.
- Require sufficient rays spanning the predicted object footprint.
- Test a stationary physical target and a moving car that has come to a stop.

The current draft permits some hit beams through `see_hit=.2` and can accumulate evidence across inconclusive frames. Those are relevant false-deletion risks.

## 6.3 P0 — VESC shaper v2

I replayed the branch's actual shaper logic against the logged requests and wheel readings, including the optional `step_keep`.

| Incident | v2 result |
|---|---|
| 0139 t46.831 | Same final .7 s command trace |
| 0139 t67.887 | Same final .7 s command trace |
| 0024 t118.378 | Same final .7 s command trace |
| 0027 t109.861 | Same final .7 s command trace |
| 0031 t121.276 | Same final .7 s command trace |
| 0024 t123.093 | Incomplete VESC trace, cannot certify |

The final 0024 incident remains a reasonable case for `step_keep`, given the previously identified 2.225 → 1.775 post-onset reduction.

The following v2 changes are worthwhile:

- The 4.5–5.0 m/s taper.
- Stale-wheel handling.
- Teleop/watchdog ownership resets.
- Fresh urgency handling.
- Invalid odometry rejection and exception containment.

**The available replay provides no basis to declare the fault-4 problem solved.**

Keep coast and debounce disabled for the race baseline. Do not disable urgent collision braking or raise electrical limits to make the fault plots look better.

One further review item is the exception fallback. A persistent start-clearance exception currently stops blocking after three seconds. A persistent invalid clearance check should lead to recovery and renewed clearance evidence before propulsion resumes.

## 6.4 P0 — restart after marshal put-down

### What the 14.0 and 11.2 seconds contain

| Incident | HOLD to RESTART | Time before movement detected | Final standing time |
|---|---:|---:|---:|
| First wall | 14.0 | ≈5.46 | **8.4** |
| Second wall | 11.2 | ≈3.88 | **6.1** |

We cannot guarantee four seconds from impact when the car has not yet been picked up or placed.

The relevant race requirement should be **≤4 s from a stable, safe marshal put-down to autonomous drive**.

The v17 `crash_relax_s=4.0` setting makes a relaxed candidate eligible after four seconds. Search execution itself takes approximately .8–1.65 s. The second incident also repeatedly had no candidate in the crash window, or a candidate with only .57 agreement.

The four-second setting alone cannot meet the requested deadline.

### Recommended recovery sequence

1. Enter HOLD and release drive load.
2. Begin local candidate generation after approximately .5 s of stable scans.
3. Search around both the crash anchor and last odometry-consistent pose.
4. If the heading was changed significantly, include a wider heading search early.
5. Confirm the candidate against a second fresh scan while the vehicle remains still.
6. Require clear forward swept body space and no remaining obstruction.
7. Restart automatically with the near-wall recovery limits.
8. Immediately cancel the accepted candidate if pickup or motion resumes.

Run the broader search concurrently when the initial local fit is poor. Preserve global recovery as the fallback.

### Critical new bug in the pushing-wall draft

The draft returns a reason beginning with:

```python
"pushing a wall ..."
```

But `raceStep()` still classifies an in-place retry using:

```python
in_place = not R.carried and (
    R.why.startswith('wheels')
    or R.why.startswith('driving')
)
```

The new pushing reason bypasses this condition.

Consequently, a vehicle that is still pressed against the same wall may restart after the normal minimum hold, bypassing the eight-second retry delay and retry-count protection.

**Fix this before enabling `push_gap`.** Use a structured reason enum or include the push reason in the crash/stuck classification. For a confirmed blocked path, require fresh evidence that the vehicle was moved or the obstruction cleared before initiating an automatic retry.

## 6.5 P0 — restart next to the wall

The draft has useful foundations, but I found five gaps.

1. `race_wall_clear` defaults to zero. The feature requires explicit activation in the final YAML.
2. The window is armed by automatic RESTART. The first #56 post-VESC launch occurred without that transition.
3. The current geometry is based on the minimum lateral coordinate of beams between 5° and 47°. A distant forward return can look like a nearby side wall.
4. The clamp allows .10 rad steering into the wall and acts only when the forward distance exceeds .6 m.
5. The speed limit is applied before later command floors and the 2.0 m/s start kick.

The geometry issue appears directly in #56. At approximately t65.778, the right-side measurement is .165 m, but the opposite-side test also reports approximately .188 m from a more distant forward return.

### Required final behaviour

| State | Proposed action |
|---|---|
| Clear, verified corridor | Normal gentle restart |
| Wall close on one side, safe forward path | Outward or neutral steering, ≤1.0–1.5 m/s |
| Steering would reduce already-small body clearance | Zero inward steering authority |
| Front corridor blocked or scan geometry inconclusive | HOLD and continue recovery |
| Clearance established for several fresh scans | Gradually restore normal authority |

Use the body footprint and predicted swept path. Verify actual scan/pose displacement before ending the protected window. Wheel odometry alone can accumulate while the vehicle is stuck.

The final command arbitration must preserve the restart safety ceiling against subsequent start kicks and acceleration floors. A motor that cannot start safely at the proposed crawl command needs a separately validated recovery procedure.

## 6.6 P0 — wall-push detection and the second fault

The draft `StuckDetector` adds a good observable combination.

```text
push_gap = 1.0 m/s
wheel speed between .3 and 1.6 m/s
near return inside .30 m
scan-change fraction below .40 over .20 s
condition held for .25 s
```

I replayed this against recorded scans, controller timestamps and previous commands.

| Incident | New push trigger | Existing HOLD | Earlier detection |
|---|---:|---:|---:|
| First #56 wall | 51.188 | ≈51.65 | .46 s |
| Second #56 wall | **67.378** | ≈67.85 | **.47 s** |

The tested 0130, 0135, 0024, 0027 and 0031 logs generated no additional push detections with this replay.

I would enable the detector after fixing its retry classification.

There is a separate issue at the transition into HOLD.

The actual second fault sequence includes:

```text
t67.833   sent 4.886
t67.852   sent 1.669
t67.887   fault 4
```

Wheel speed is approximately 1.15 m/s. Motor current transitions through approximately +30.10, +24.99 and −19.99 A.

The HOLD initialization uses the recent wheel peak plus .5 m/s and subsequently ramps down. This can still create a very large first command change, followed by positive drive against a stationary body.

The new detector would trigger about .51 s before the recorded fault. That is promising, but the HOLD transition also needs validation through the complete publication/mux path.

## 6.7 H2H straight swerve, STOP and handback

### Straight clamp

v17 addresses the observed swerve by allowing the clamp against static targets and under urgent braking.

The 0024 trace contains approximately:

| t | s | Wheel v | Sent steering |
|---|---:|---:|---:|
| 116.242 | 19.50 | 4.28 | +.393 |
| 116.342 | 20.07 | 4.02 | +.449 |
| 116.462 | 20.30 | 3.61 | +.430 |
| 116.542 | 20.67 | 3.24 | +.441 |
| 116.642 | 20.85 | 2.94 | +.379 |

The proposed ±.12 rad clamp should address much of the initial excursion where curvature permits it.

The remaining concern is the 3.0 m/s cutoff. Preserve line-following authority through deceleration until the stopped state or a verified curved transition is reached. Check that the clamp does not suppress the required turn into a real corner.

### STOP and pull-away

I support `trail_only`, `follow_strict`, .2 m/s departure evidence for .3 s and the .5 s PF-dropout cap hold.

Remaining issues:

- Reset departure timers on target-ID changes, observation loss, reclassification and STOP re-entry.
- `h2hFollowKick()` checks the recent timeout-based kick permission before its static-target rejection.
- The ten-second static timeout can therefore still permit a kick in some conditions.
- Require a clear corridor before any timeout-triggered propulsion.
- Preserve the last restrictive cap across short PF failure. If localization remains invalid, transition to recovery without accelerating into unknown space.

### A18 handback

The new condition of \(|d|<.15\), \(|d\psi|<.15\) for eight scans plus a 2.5 m/s² ramp is a good improvement.

There are implementation gaps:

- `hb_ok` initializes true on the current path, including absent pose information.
- The counter can accumulate before the actual handback interval.
- Leaving the section or exceeding the section-speed condition can clear the latch independently.
- The ramp is tied to one timed release path.

Require eight **consecutive fresh valid post-TRAIL observations**, reset on any invalid sample or cap return, and enforce the ramp for every transition back to policy authority.

## 6.8 H2H late detection and wall-merged objects

The committed v17 YAML enables the longer straight detection window, but the new intrusion thresholds remain off in the selected configuration.

My 0027 replay gives:

| Detector variant | First cap | Gap | Approximate ego speed |
|---|---:|---:|---:|
| v17 default | 109.763 | 1.83 m | 5.43 |
| `intrude_d=.25` | **109.443** | **3.74 m** | 6.14 |
| `.12/.25` combined variant | 109.763 | 1.83 m | 5.43 |

The single .25 setting gained approximately 320 ms of warning on this trace.

It still cannot provide adequate ordinary stopping distance. At 6.14 m/s, using the configured .25 s response assumption and 4 m/s² braking requires approximately 7.65 m including the 1.4 m stationary gap, before accounting for weaker low-speed braking.

The main race protection is earlier reliable detection plus a speed envelope consistent with visible stopping distance at blind approaches. The 11 m far-view window covers only s16.9–27 in the current configuration.

Test the intrusion change against both genuine wall-adjacent targets and clean solo laps before merging it with A19.

## 6.9 Grip guard

The original four `[grip] shadow H` messages occur at approximately t80.998–81.088.

The second restart occurred approximately two seconds earlier.

That corrects the original interpretation of the #56 incident.

The newer draft is materially better:

- Arm H after any sufficiently long standstill once driving has occurred.
- Include the VESC-recovery standstill.
- Use a 1.0 m/s wheel threshold instead of 2.0.
- Enable `grip_guard: 2` and `grip_rules: RLH`.

On the first post-cut launch, the old 2.0 m/s threshold is reached too late to prevent the developing slide. The lower threshold is justified.

I would still add a full-lock restart acceleration ceiling from the first positive command. A window beginning at 1.0 m/s leaves initial propulsion unprotected.

The proposed stationary PF-age exception also needs a scan-stability condition. A marshal can carry a vehicle substantially while the wheels remain stationary.

## 6.10 S1→S2 controller and #48

My r192 conclusion stands.

The #47 controller references do not adequately represent the physical car trajectory. The approximately .13–.17 m errors and very short ownership intervals make the expected handback behaviour unreliable.

Before reconsidering #48:

1. Reconstruct the demonstrated #53 L2 trajectory on the remapped course.
2. Verify the reference point, laser extrinsics and steering delay.
3. Compare reference and actual \(d,\psi,v\) throughout s4.8–16.9.
4. Validate the nominal trajectory against measured scan clearance.
5. Require sustained controller ownership in replay with a smooth transition.

There is no justification for another controller experiment on the current reference table.

---

# 7. Next car session — maximum 25 minutes

**H2H remains active throughout every run.** For speed measurement, use a clear course while preserving the complete H2H perception and planning pipeline.

Before using the track, verify one integrated configuration containing the intended v17 H2H settings, fast release, selected grip options, recovery settings and shaper settings.

The existing v17 agent YAML is a separate configuration. Loading it by itself does not establish that the #53 fast-release and latest grip parameters are enabled.

## Ordered schedule

| Time | Test | Decision |
|---|---|---|
| 00–03 | Pack, tyres, steering neutral, course configuration, readiness | Establish repeatable starting conditions |
| 03–07 | Controlled recovery and put-down tests | Verify autonomous restart and near-wall protection |
| 07–10 | Run A, 675 five laps, standing start | Establish integrated race baseline |
| 10–13 | H2H stopped target and pull-away | Verify STOP, static tracking, kick and handback |
| 13–16 | Run B, qualified candidate or 675 consistency run | Decide whether new speed is genuine |
| 16–19 | Run C, repeat candidate or reversed A/B | Confirm reproducibility |
| 19–23 | Run D, exact proposed race configuration, five laps | Final race qualification |
| 23–25 | Inspect faults, gaps, timing and save configuration identity | Freeze provisional winner |

### Recovery test details

Use a clear, controlled course and a soft stationary target, with personnel clear before propulsion. Do not deliberately create another full-speed wall impact or electrical fault.

Test:

- Stable put-down with the heading changed.
- Put-down approximately .15–.20 m from the S1-side wall, with a verified escape corridor.
- A blocked path which must remain stopped until clear.
- A post-driving standstill that does not invoke the normal automatic restart transition.
- A subsequent safe autonomous departure.

Record placement-complete time, accepted pose, first positive command, steering sign, physical motion and minimum clearance.

**Pass criteria**

- Automatic drive within four seconds of a verified clear put-down.
- No full-lock launch toward the nearby wall.
- No restart while the path remains blocked.
- No drive load maintained against a stationary body.
- No manual start key required after normal marshal placement.
- Zero new fault-4 events.

If those tests fail, spend the remaining session on recovery validation and the 675 control. A single 11-second recovery overwhelms every plausible speed improvement.

### Speed-test decision

If a revised 710 or 713 passes the offline screen, use fixed-checkpoint five-lap blocks A/B/B/A.

Otherwise use 675 throughout. If the narrow S2 or conditional loop intervention has been corrected and qualified, use the two reversed patterns:

```text
Run B     standing   A B B A
Run C     standing   B A A B
```

Accept a speed intervention only when the **transmitted command actually changes**, the connected sector improves by at least approximately .025 s for a local rule or .06 s for a new policy, and the clearance and H2H results remain acceptable.

No mid-lap PPO checkpoint switching.

---

# 8. Morning remap and 13:00 freeze

| Time | Work |
|---|---|
| Before 09:45 | Prepare reproducible 675 race configuration, qualified alternative, replay tests and rollback |
| 10:00–10:30 | New map, laser alignment, physically measured corridor and finish gate |
| 10:30–11:00 | Reproject course, race line, H2H zones, detector windows and any enabled rule gates |
| 11:00–11:30 | Run paired car-physics and H2H regression tests |
| 11:30–12:10 | Car baseline, candidate comparison if eligible, marshal put-down test |
| 12:10–12:35 | Final five-lap dress rehearsal and H2H encounter |
| 12:35–12:50 | Resolve configuration discrepancies and verify rollback |
| **13:00** | **Freeze** |

### Remap checklist

- `map_dir`, `race_map_dir`, course NPZ, H2H map and localization share the correct coordinate frame.
- Reproject `detect.far_win`, steering/trail sectors and all active speed-rule stations.
- Check both physical walls around s10.5–12.5, s13.5–16.9, s21–23 and the loop.
- Verify the actual body footprint separately from centre-to-wall distance.
- Repeat static-target and marshal-placement tests on the new walls.
- Verify loaded checkpoint, YAML identity and enabled parameter values from startup logs.
- Preserve the complete last validated 675 configuration as rollback.

If the remap changes the station geometry appreciably, retire unvalidated station-specific interventions. Keep the general recovery and tracking protections that pass the new-map tests.

---

# 9. My proposed three-way division of work

| Partner | Highest-priority work |
|---|---|
| **Lab Claude** | Correct pushing-wall retry bypass, final restart command arbitration, A19 three-scan regression, and integrate one explicit race YAML |
| **5090 Claude** | Conditional front saturation sweep, wheel-speed discrepancy, 675-constrained loop/S1 qualification, 713 screening |
| **My recommendation for car PC** | Control placement and readiness, validate autonomous restart first, capture two comparable 675 five-lap blocks and only test a qualified challenger |

## Final vote

| Decision | Vote |
|---|---|
| 675 + fast release | **Race control** |
| H2H v17 | Integrate with the corrections above |
| Draft A19 | Test with `see_n=3` |
| Grip RLH with expanded H | Enable after restart arbitration validation |
| VESC v2 housekeeping | Accept after regression |
| `step_keep` | Separate A/B, no demonstrated #56 fix |
| Unchanged 710 | **No car run** |
| Loop-constrained 710 / qualified 713 | Highest-priority development candidate |
| 42 / 43 / 47 / 48 | Retire for today |
| Flying mean below 9.85 | **Credible** |
| Five laps below 50.0 | **Credible** |
| Reported best 9.58 | Aggressive target requiring new connected speed |

**The most productive route to 9.58 is to retain 710's demonstrated .106–.115 s simulated improvement through the hairpin and S while recovering 675's real loop behaviour, then obtain another roughly .08–.11 s elsewhere.**

P39 establishes enough pace to pursue that target. It does not establish a guaranteed 9.58 combination yet. For the 15:30 final, my priority order is autonomous recovery, reliable H2H stopping, zero VESC cuts, repeatable 9.8-class flyers, then the additional speed needed for 9.58.