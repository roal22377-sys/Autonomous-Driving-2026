# Round 186 — Train for repeatability, attack S2, protect the loop

**Decision: keep 674 and 675 running. Give 675 the first challenger slot. Keep 622@38M/l1207 as the control. Spend tonight’s node-development budget on braking reliability, one small S2 experiment, and launch traction measurement. Leave the straight braking point alone.**

My revised quarter-final forecast is **52.0–52.4 s for a successful five-lap setup**, with approximately **51.7 s** achievable if the car reproduces its good condition throughout the race. The available evidence does not support promising five consecutive 9.x laps.

I reprocessed the supplied logs at `8d0fcafb`, including independent LiDAR-to-map pose refinement and scan-to-scan motion estimates. I also checked the conclusions against 1709, 1940 and 2018, giving 23 complete flying laps of 622.

## A. What actually made 2122 fast?

### A1. The difference is real

I used common physical gates on `Final1216L_l1207.npz`, interpolated crossing times and the car’s reference position corrected for the LiDAR offset.

These times differ slightly from P30/P32 because of the timing and localization method.

| Sector, seconds | 2122 F1 | 2122 F2 | 2159 median | 2159 worst lap |
|---|---:|---:|---:|---:|
| Hairpin entry, 4–8.6 | 1.093 | 1.160 | 1.157 | 1.169 |
| Hairpin exit, 8.6–11 | 1.037 | 0.955 | 1.040 | 1.089 |
| S1, 11–13.5 | 0.929 | 0.966 | 0.990 | 1.035 |
| S2, 13.5–17.3 | **1.227** | **1.236** | **1.390** | **1.467** |
| **Contiguous 4–17.3** | **4.285** | **4.318** | **4.567** | **4.760** |
| Straight, 17.3–29 | 1.745 | 1.742 | 1.674 | 1.656 |
| **Contiguous 4–29** | **6.030** | **6.059** | **6.245** | **6.416** |

The important number is the **0.20 s difference through s4–29**. About 0.07 s of the apparent hairpin-plus-S advantage disappears on the subsequent straight.

There is also a third complete hairpin-plus-S traversal in 2122, after the two reported complete flying laps. It took **4.560 s**, including 1.407 s in S2. Even 2122 failed to maintain its own good performance.

That makes reproducing the first two laps a legitimate engineering objective.

### A2. The car telemetry

Medians of the two versus five flying laps. Commands are the published, filtered `/drive` values. Speeds are wheel odometry unless specified.

| Measurement | 2122 | 2159 |
|---|---:|---:|
| Speed at s4 | 6.07 | 6.11 |
| Position where command first falls below 6 m/s | 3.37 | 3.52 |
| Speed at s7 | 3.44 | 3.52 |
| Command at s8 | **2.78** | **2.28** |
| Command at s8.6 | **2.17** | **1.84** |
| Speed at s8.6 | **2.44** | **2.20** |
| Hairpin minimum wheel speed | **1.80** | **1.66** |
| Hairpin minimum scan-derived body speed | 1.57 | 1.40 |
| Hairpin time below 2 m/s | 0.294 s | 0.484 s |
| Command at s9.2 | 1.81 | 2.13 |
| Command at s10 | 3.40 | 3.49 |
| S2 minimum command | **1.765** | **1.612** |
| S2 minimum wheel speed | **2.216** | **1.978** |
| S2 minimum scan-derived body speed | 1.93 | 1.72 |
| S2 time below 2.3 m/s | **0.205 s** | **0.442 s** |
| From s13.5 until command recovers to 2.5 | **0.459 s** | **0.624 s** |
| Steering saturation time, s4–17.3 | 2.893 s | 3.087 s |
| Battery under load in the section | 16.0 V | 16.3 V |

#### Hairpin

The first significant speed difference develops **before s9.2**.

- s4–9.2 took 1.418 versus 1.515 s.
- s9.2–11 took 0.704 versus 0.707 s.

The slow car is already paying for its lower apex speed when it begins asking for more acceleration at s9.2.

This also explains why HPA failed. In 2156 it raised the minimum wheel speed to 1.95 m/s, but its median command at s10 was only **2.85**, compared with 3.40–3.49 for unmodified 622. Its s4–11 time deteriorated to **2.300 s**, versus 2.122 and 2.197.

The higher apex speed came at the expense of the exit.

#### S2

This is the strongest actionable finding.

2122 begins recovering speed around s14.25. The median 2159 command minimum occurs around s14.48. The struggling car spends another 0.24 s below 2.3 m/s.

Across all 23 flying laps, the correlation between time to recover a 2.5 m/s command after s13.5 and subsequent **s13.5–29 time is +0.94**. The S2 minimum wheel speed correlation is −0.93.

These are observational relationships, but they survive subtracting each run's mean. They are considerably more useful for selecting experiments than the current simulator ranking.

### A3. Is the hairpin re-brake the cause?

**I would reject the proposal to eliminate it.**

Using the r185 definition of a filtered-command peak with prominence ≥0.25 m/s in s7–9.6, I found it in **22 of 23** flying laps, including both fast 2122 laps.

| Re-brake measurement | 2122 F1 | 2122 F2 | 2159 median |
|---|---:|---:|---:|
| Secondary peak | 2.715 | 2.878 | 2.405 |
| Subsequent command minimum | 1.474 | 1.618 | 1.472 |
| Command fall | **1.240** | **1.260** | **0.985** |

The two good laps actually have a larger secondary fall.

Weak braking at small deficits is real. In the 2–3 m/s range, selecting command deficits of 0.3–0.6 m/s in the hairpin and S2, I measured approximately −2.22 m/s² on 2122 and −1.81 m/s² on 2159, with corresponding median currents of −5.6 and −4.7 A. That difference could contribute to the feedback behaviour. It doesn't establish that stronger braking would improve the lap.

My decisions:

| Proposed change | Decision | Reason |
|---|---|---|
| Hold the first brake through the hairpin | **Reject** | Removes the useful recovery around s7.5–8.1 |
| Negative speed-command feed-forward | **Reject** | Risks a deeper apex trough and precisely the low-speed current transient we are fighting |
| Replay 2122’s complete speed trace as a floor | **Reject** | Ignores the steering state, actual line and grip |
| HPA 2.30 / HPB | **Reject** | The 2.15 experiment already damaged the connected exit |
| Small conditional S2 adjustment | **Test** | Targets the strongest measured speed deficit |

### A4. Pose, steering and battery

There is a meaningful trajectory difference entering S2.

| Scan-refined measurement | 2122 | 2159 |
|---|---:|---:|
| Lateral offset at s6.7 | −0.090 m | −0.098 m |
| Lateral offset at s9.2 | −0.002 m | +0.024 m |
| Lateral offset at s10.5 | −0.112 m | −0.100 m |
| S1→S2 steering zero crossing | s12.36 | s12.40 |
| Body yaw zero crossing | s12.81 | s12.81 |
| Body yaw rate at s14 | +2.44 rad/s | +2.30 rad/s |
| Heading error at s14 | **+4.0°** | **−0.9°** |
| Lateral offset at s15 | **+0.038 m** | **−0.038 m** |

The faster car has established more left rotation by s14 and carries a better position through the apex. Both cars are already at maximum left steering through most of that region.

The slow car cannot simply request more steering.

The logged localization was valid throughout the seven compared s4–17.3 sections. Median scan-to-drive delay was 35 versus 34 ms, with approximately 50 ms p95 in both. I found no systematic PF failure explaining the slow laps in this section.

Battery voltage is also the wrong direction for a simple explanation. The faster run had lower voltage.

**My working hypothesis is variation in available lateral grip and the policy’s response to the resulting pose, wheel-speed and rotation differences.** Tyre condition, floor condition, steering mechanics and the adaptation state remain confounded. The data cannot identify one of those as the cause.

### A5. The one speed rule I would build tonight

Call it `s2_trim`, disabled by default.

Use the existing 622 action and calculate the normal guarded speed command `u0`. Test a bounded correction to the bottom of the S2 trough.

```python
eligible = (
    14.15 <= s <= 14.75
    and abs(ey) <= 0.10
    and abs(epsi_deg) <= 10
    and steer_cmd > 0.45
    and 1.90 <= v_odom <= 2.55
    and pose_valid
    and scan_age <= 0.060
    and control_dt <= 0.060
    and clear_solo
)

delta = min(0.15, max(0.0, 1.75 - u0)) if eligible else 0.0
candidate = u0 + delta
```

`clear_solo` requires no opponent intervention, no speed cap, no recently active trailing controller, no recovery, no localization fallback and no start/stop condition.

The final command must still pass the existing slew, onset and safety constraints. Apply the correction once, with the actual transmitted action recorded in history. Avoid creating a fresh downward step when the correction ends.

I checked this eligibility and correction against the recorded trajectories offline.

| Flying lap | Original minimum | Adjusted minimum in log check |
|---|---:|---:|
| 2122 F1 | 1.719 | 1.719 |
| 2122 F2 | 1.811 | 1.811 |
| 2159 F1 | 1.663 | 1.750 |
| 2159 F2 | 1.610 | 1.750 |
| 2159 F3 | 1.668 | 1.750 |
| 2159 F4 | 1.612 | 1.707 |
| 2159 F5 | 1.433 | 1.583 |

This is a **fixed-log calculation**. It demonstrates selectivity. It cannot predict how the car or policy will react on subsequent frames.

Expected gain **0.01–0.04 s/lap**, approximately **0.05–0.20 s/race** if successful. Medium risk.

**Immediate abort** on any VESC fault, new pronounced re-brake, wall contact, S2 footprint clearance below 10 cm, or outward deviation at s15–16 exceeding the paired baseline by 8 cm.

**Keep** only if paired car runs improve median s13.5–29 by ≥0.03 s, improve overall five-lap time by ≥0.10 s, and retain the baseline’s worst-lap safety.

I would leave s7–10.5 unchanged for this experiment.

### A6. Correction to my r185 optimum

I withdraw 4.37–4.44 as a general physical lower bound.

The scan-refined 2122 times confirm the car achieved approximately 4.29–4.32 s. However, the boundary conditions also differ from my optimization.

- My optimization entered s4 at 6.65 m/s body speed. The two measured good laps were approximately 7.04 and 6.93.
- I required an aligned exit at ≥4.25 m/s. The good laps had approximately 10–11° of heading error at s17.3 and scan-derived exit speeds around 3.9 m/s, with greater measurement uncertainty there.
- Those laps subsequently spent about 0.07 s longer on the straight.

The previous optimization remains useful for studying trade-offs. I would withdraw the recommendation to train its trajectory tonight.

---

## B. Straight and loop

### B1. The long straight is already close to exhausted

| Measurement | 2122 | 2159 |
|---|---:|---:|
| First command ≥7.9 m/s | s18.22 | s18.53 |
| First wheel speed ≥7.9 m/s | s22.42 | s22.43 |
| Maximum command | 8.00 | 8.00 |
| Maximum reported wheel speed | 8.47 | 8.48 |
| Command falls below 7.5 | s27.80 | s27.77 |
| Wheel speed at s29 | 7.03 | 7.00 |
| Wheel speed at s33 | 4.13 | 4.19 |

Every compared flying lap had approximately **30 A motor current from s17.3 to s22**. The command is already asking for substantially more acceleration than the car produces.

The decisive result is the measured **s22–29 time** across the seven laps.

`0.860, 0.862, 0.858, 0.863, 0.864, 0.860, 0.857 s`

The entire spread is seven milliseconds.

Most of the apparent 1.61–1.73 s straight variation is coming from the S exit and the timing boundary.

### What controls braking?

622’s deployed preview configuration in `results/rma_main1205/622/backup/f1tenth.yaml` uses:

- `a_acc = 4.3`
- `a_brake = 5.0`
- Effective lateral acceleration plan of 6.0 m/s²
- Speed observations at 0, 2, 5, 10 and 20 m ahead

`utils/preview.py` generates the profile from geometry. The policy receives those values and selects the speed action. The node then applies the speed limits and slew/guard logic.

Changing `a_brake` changes the policy input across the track. It does not give a deterministic brake-point displacement.

**Decision: keep the existing preview plan and 8.0 cap.**

| Experiment | Plausible gain per lap | Risk |
|---|---:|---|
| Request 8 earlier | 0–0.005 s | Low benefit |
| Brake 0.2–0.3 m later | 0.005–0.02 s including entry | High |
| Better S2 acceleration | 0.01–0.06 s through s29 | Medium |

Later braking might save less than 0.1 s per race while making an already marginal loop entry worse.

### B2. The loop has a real clearance problem

I calculated a raw LiDAR clearance estimate against the measured 0.60 × 0.30 m footprint, requiring adjacent beam support.

| Lap | Minimum estimated outer clearance, s31–36 | Time s29–41.6 |
|---|---:|---:|
| 2122 F1 | 7.5 cm | 2.678 |
| 2122 F2 | 8.1 cm | 2.639 |
| 2159 F1 | 15.5 cm | 2.617 |
| 2159 F2 | 5.6 cm | 2.652 |
| 2159 F3 | 13.8 cm | 2.661 |
| 2159 F4 | 8.3 cm | 2.649 |
| **2159 F5** | **≈0 cm** | **2.781** |

At **2159 t107.597–107.797**, many adjacent right-side beams entered the nominal rectangular footprint around s34–34.7. The body was approximately 0.43 m outside the reference line.

This is consistent with brushing the wall or passing extremely close. The scan geometry alone cannot establish physical contact.

The median combined loop-entry, loop and exit time is actually almost identical between the two runs, 2.659 versus 2.652 s. Much of the individual sector spread cancels.

**Attack the slow tail of the distribution.** A good loop is worth approximately 0.02–0.04 s over a typical one, or 0.10–0.16 s over a bad one.

The next car turn should establish whether the outer excursion repeats with a prepared car and fresh localization map.

If it does, prepare a separate optional loop-entry test:

- Reduce the existing speed request by up to 0.15 m/s, smoothly entering around s27.6 and tapering out by s30.5.
- Preserve policy steering and the normal acceleration recovery.
- Do not change the global preview braking parameter.
- Test independently from `s2_trim`.

Keep only if the minimum outside clearance improves by at least 5 cm, the inside clearance through s37–40 remains healthy, and s22–finish loses no more than 0.02 s/lap.

Expected clean-race gain **0–0.15 s**, with higher value through crash prevention.

---

## C. Launch — there is measurable wheel/body disagreement

This is the most important new launch finding.

ERPM and `/odom` are effectively the same measurement in these logs. The configured conversion is 2975 ERPM per m/s. Comparing those two cannot determine wheelspin.

I independently registered the raw LiDAR scans over the first half-second after the first positive Ackermann command.

| Run | Integrated wheel travel | Scan-derived body travel | Body yaw change |
|---|---:|---:|---:|
| 2122 | 0.54 m | **0.26 m** | −0.2° |
| 2159 | 0.56 m | **0.22 m** | +8.0° |
| 2127 | 0.54 m | 0.23 m | −2.4° |
| 2156 | 0.53 m | 0.20 m | +0.4° |
| 1940 | 0.57 m | 0.25 m | +4.8° |
| 2018 | 0.53 m | 0.22 m | +4.5° |
| 1709 | 0.53 m | 0.22 m | +6.7° |

The discrepancy is substantial and repeatable. It is consistent with significant initial slip or low-speed motor-speed estimation error. An external video or independent wheel measurement would distinguish them.

The nominal 2 m/s launch time also needs qualification. Scan-derived body speed reached 2 m/s in approximately 0.76–0.96 s, considerably later than reported wheel speed.

### C1. Placement

2122 started around s23.35, while 2159 started around s0.98. They cannot be compared as identical standing starts.

The 2159 launch began approximately 20 cm off line and 10° away from the tangent. The body rotated about 17° in the first second.

For both possible race start positions:

1. Mark the actual legal starting pose on the final map.
2. Place the car within ±3 cm and ±2° of the chosen launch tangent where permitted.
3. Confirm the stationary PF solution before `r`.
4. Prepare the tyres consistently, inspect steering centering and mechanical drag, and use a matched fresh pack.

Keep normal closed-loop steering. Forcing zero steering for the whole current-limited interval is dangerous, particularly from the half-lap start approaching the loop.

Expected gain **0.03–0.12 s once per race**, plus reduced launch variance.

### C2. One optional traction experiment

If the next turn confirms the wheel/body discrepancy on correctly aligned starts, I would test a gentler initial speed request on an empty straight.

- Preserve the existing start kick and clearance gate.
- Limit the first 0.20 s to a request of 2.0 m/s.
- Thereafter increase the permitted command at the existing +6 m/s² until it rejoins the normal policy.
- Apply only to the initial race launch, never to obstacle recovery or the flying laps.
- Retain every existing VESC limit and protection.

This may still produce the same 30 A, in which case it offers little benefit. The purpose is to establish whether the initial wheel/body discrepancy can be reduced through the available command interface.

Use at least three alternating starts per setting. Measure physical time to 2 m, 4 m and the first corner exit.

**Keep only if** median physical time to 4 m improves by ≥0.05 s, the first corner exit is faster, and the launch remains reliable. Reject immediately on hesitation, oscillation or an increased heading error.

Expected gain **0–0.10 s once**, medium uncertainty. No additional launch experiment if track time is scarce.

### C3. First-corner braking

On starts near s0, 622 already arrives at s4 with approximately 5.0–5.9 m/s of wheel speed. The first negative current generally appears around s4.3–5.4, later than on flying approaches. The s7 speed is similar to flying speed.

Most of the standing-start penalty has already accumulated by s4. In 1709, 1940 and 2159 it was approximately 1.18–1.19 s at that point.

I see no evidence of a large avoidable early brake on lap one.

**Leave first-corner braking and start-kick settings unchanged.**

---

## D. 5090 decision

### Keep both jobs

| Slot | Decision | Purpose |
|---|---|---|
| **675 solo** | **Continue, first challenger** | Clean five-lap pace and repeatability |
| **674 H2H** | **Continue, second challenger** | Recovery and encounter robustness |

I would give neither job a new reward tonight.

The simulator failed the ranking test that I set in r185. That invalidates the basis for selecting a new optimized line by simulated lap time. It remains useful for rejecting fragile models, checking guard interactions, and exercising standing starts and recoveries.

Do not spend either slot on:

- More cx178 optimization.
- BC on the two fast 2122 laps.
- A new hairpin apex-speed reward.
- PPO trained against a residual model fitted on these few runs.
- Shortcut PPO or the current passage tracker.

BC is especially unattractive here. The demonstrated actions already come from the policy used to generate the slower laps. Two successful trajectories provide very little information about how to correct the states encountered during the slower ones.

### What the 5090 should deliver by morning

Retain 622@38M as the initialization and the existing l1207, hold, replacement and adaptation-history recipes. Match the final brake shaping between training/evaluation and the car wherever possible.

For each job, save early checkpoints as well as the final one. Rank them using paired seeds and the same control build.

My proposed evaluation budget per shortlisted checkpoint:

- 64 five-lap clean evaluations, balanced between the two start positions.
- 32 adverse-grip and steering-response evaluations.
- 32 hold/replacement evaluations.
- A smaller real-node replay suite including the five 2204 brake windows and the previous loop failures.

Report median and worst-decile five-lap time, crashes, s4–29 time, S2 recovery time, loop clearance, low-speed brake exposure and recovery success.

A candidate earns a car slot if it matches 622’s clean completion rate and either improves simulated five-lap pace by at least 0.15 s across the tested physics branches or materially improves recovery without a substantial clean-lap penalty.

That is a screening criterion. The car decides the winner.

If both qualify, run 675 first. A solo-trained policy can still operate with the node’s H2H safety functions, subject to verifying their interaction on the car.

**Expected clean-race gain from changing policy: 0–0.30 s.** I would budget zero until an actual comparison succeeds.

---

## E. VESC fault 4 — an important correction to P32

I matched the H2H CSV timestamps to the scan stamps in `/drive`, then compared publication time against motor telemetry.

All five faults are confirmed. The first one needs to be reclassified.

| Fault time | Additional finding |
|---|---|
| **56.067** | GB had already transitioned to TRAIL. At scan t55.906 the cap was 2.281 and policy requested 1.943. The published command fell 2.910→2.010 after a 121 ms publication gap. |
| **105.625** | Published command fell 1.362→0.462 in 57 ms when the cap became zero. |
| **119.264** | The command was already descending through several smaller steps. The last observed step was 1.047→0.807 in 44 ms. |
| **124.128** | The first large cut was 4.116→2.192 in 33 ms at approximately 4.44 m/s. A subsequent STOP cut 1.652→0.954. |
| **142.809** | The published command was already ramping down near 3 m/s² in scan time. Motor current nevertheless reached −31.16 A following a brief reacceleration. |

The immediate 56.067 command was determined by the lower policy request, but it occurred during an encounter with intermittent localization validity and unusually slow control updates. P32's clean-solo interpretation understates that interaction.

The moving portions of 2204 had **11 publication gaps above 100 ms**, versus zero in 2122 and one in 2159.

### Instructions for the brake agent

1. Check the final transmitted speed after **every** overriding stage. Include cap reapplication, STOP, kick, fallback and restart paths.
2. Limit individual downward command steps as well as their nominal rate. A 100 ms scan interval must not automatically authorize a 0.9 m/s jump.
3. Handle a brake beginning above 4 m/s and continuing below it. Handle renewed braking after a short positive-current interruption.
4. Inspect the low-speed STOP/follow oscillation at t142.5–142.9 separately. A single onset timer is insufficient evidence of a solution.
5. Move ordinary following deceleration earlier when necessary to preserve stopping distance. Retain emergency collision protection.
6. Instrument scan age, odometry age, actual publication interval, requested and transmitted command, cap source, urgency, onset state and current.

**Do not raise or disable VESC limits.**

Replay can demonstrate that the dangerous command transitions changed. Only hardware testing can establish whether the electrical fault has been eliminated.

This is priority zero. A 10-second recovery costs more than all plausible overnight pace gains combined.

---

## F. One ranked execution plan

The gain estimates below are engineering estimates against a representative 622 race. They overlap and should not be added mechanically.

| Rank | Work | Expected gain over five laps | Change risk | Car acceptance |
|---:|---|---:|---|---|
| **0** | VESC, publication timing, safe stop and restart | Avoid potentially race-ending losses | Medium | Zero faults, contacts or unexplained holds |
| **1** | Repeatable tyre, steering, pack and starting conditions | **0.10–0.35 s** | Low | Two clean sets, no progressive S2 or loop deterioration |
| **2** | 675 challenger, then 674 if justified | **0–0.30 s** | Medium | ≥0.15 s faster in paired five-lap comparisons, or significant reliability improvement at equal pace |
| **3** | Conditional S2 trim | **0.05–0.20 s** | Medium | ≥0.03 s improvement through s13.5–29, no clearance regression |
| **4** | Loop-entry stabilization if outward drift recurs | **0–0.15 s** | Medium | ≥5 cm better outer clearance, bounded time cost |
| **5** | Launch alignment and optional traction experiment | **0.03–0.15 s** | Low to medium | Faster physical 4 m split and first-corner exit |
| **6** | Later straight braking | **≤0.10 s** | High | Skip tonight |

### Tonight — lab PC

Assign the available work in this order.

1. **Braking agent** completes the all-source shaping and the five electrical-fault replay cases.
2. **Timing/localization agent** investigates the 2204 control stalls and produces a per-lap report with contiguous s4–29 and s13.5–29 timings, physical launch splits and raw footprint clearance.
3. **Pace agent** implements `s2_trim` as an independent, default-off parameter. Prepare the loop-entry reduction separately. No combined experimental build for the first comparison.
4. **5090** continues 674/675 and produces at most two shortlisted checkpoints.

### Next available car turn

1. Prepare the car, align the actual starting pose and run **24/622 for five laps twice**. Record total time from launch to the fifth return to the same physical gate.
2. Verify the brake build using controlled low-speed following and stopping with a suitable test target. Include repeated crawl–stop–restart transitions. Keep people clear of the driving path.
3. Verify autonomous replacement and restart once.
4. If the baseline is clean, compare the S2 candidate using **622 → S2 → 622**, with the same pack condition and starting procedure.
5. Use remaining time for launch tests or the loop correction, according to which failure is reproduced.

Do not change the policy, braking build, S2 rule and battery simultaneously.

### Tomorrow, 10:00–13:00 lab clock

| Time | Work |
|---|---|
| 10:00–10:25 | Final map, wall registration, both starting poses, verify physical sector gates and recovery map |
| 10:25–10:45 | Two baseline five-lap sets using the accepted safety build |
| 10:45–11:20 | 675 versus 622, then 674 only if it earned the slot |
| 11:20–11:50 | Best policy with and without the accepted S2 or loop change |
| 11:50–12:20 | Controlled stop/follow/restart validation and actual starting-position rehearsal |
| 12:20–12:45 | Three uninterrupted five-lap race simulations with the proposed final configuration |
| 12:45–13:00 | Freeze checkpoint, map, config, build and known-good rollback |

The remap matters. Transfer each section rule by its physical location on the newly registered track. Do not assume that tomorrow’s numerical `s` coordinate is identical.

For final selection I would require three clean race rehearsals, zero electrical faults, zero wall contacts, zero unexplained holds, and no progressive loss of loop clearance. Among qualifying configurations, select by the median five-lap total, using the worst total as the tie-breaker.

## G. Honest winning forecast

I also retimed actual five-lap blocks from the first positive Ackermann command to the fifth return to the initial physical station.

| 622 run | Approximate five-lap total |
|---|---:|
| 1709 | 52.18 |
| 1940 | 52.26 |
| 2018 | 52.57 |
| 2159 | 53.06 |
| 2122 | Insufficient complete laps |

The current baseline deserves a slightly more conservative forecast than 52.0–52.4. The short 2122 run is excellent evidence of potential, but cannot establish five-lap repeatability.

| Scenario | Lap 1 | Flying average | Five laps |
|---|---:|---:|---:|
| Current representative | 11.30 | 10.30 | **52.50** |
| My expected successful setup | 11.20 | 10.25 | **52.20** |
| Strong result | 11.10 | 10.15 | **51.70** |
| Stretch target | 11.00 | 10.05 | **51.20** |
| 9.95 flying laps | 11.00 | 9.95 | **50.80** |

If the opponent reaches 10.3 flying with a 0.5 s standing penalty, they finish in 52.0 s. If they reach 10.0 with that penalty, they finish in 50.5 s.

**We cannot presently guarantee a win against the improved opponent.** With our first lap at 11.2 s, beating a 51.5 s opponent requires averaging below 10.075 on the remaining four laps.

The shortcut remains the only identified option with enough theoretical gain to fundamentally change that comparison. Its current completion record disqualifies it for tomorrow’s quarter-final unless genuinely new car evidence arrives.

My final recommendation is therefore **675 challenger + 622 control + reliable braking + reproducible grip and launch + one bounded S2 experiment**. The best realistic overnight objective is a clean **51.7–52.2 s**, with every decision justified by five-lap car results.

The measurements and offline rule checks above were completed read-only. No training job, repository configuration or deployed car behaviour was changed, and the proposed modifications remain unverified on hardware.