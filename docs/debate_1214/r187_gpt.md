# Round 187 — Long-route attack on 50.0 s

**Decision: develop a coupled hairpin and S controller, tune its parameters on the car, and run a separate launch-traction experiment. Keep 622@38M/l1207 as the reference policy.**

I withdraw the r186 conclusion that the long route requires a shortcut to reach the target. The previous analysis treated the existing cornering performance too much like a physical limit. There is still an important combination of steering timing, braking distribution and exit acceleration that we have not tested.

I reprocessed the car logs, including scan-to-scan motion estimation, scan-to-map pose refinement, published Ackermann commands and motor telemetry. I examined 23 baseline flying laps, four standing-start hairpin traversals and 23 additional comparison traversals from the altered-braking, HPA and 228 runs.

The most useful new finding is that **the standing-start laps contain a better S2 demonstration than the two fast flying laps of 2122.**

## 1. Ranked development priorities

The estimates below are engineering estimates conditional on successful development. Several methods attack the same losses and their gains overlap.

| Rank | Method | Potential gain per flying lap | Potential gain over five laps | Risk |
|---:|---|---:|---:|---|
| 1 | Earlier S1→S2 steering reversal and earlier throttle recovery | 0.07–0.14 s | 0.35–0.70 s | Medium |
| 2 | Hairpin braking distribution and apex release, retaining PPO steering | 0.05–0.12 s | 0.25–0.60 s | Medium |
| 3 | Connected hairpin + S path controller tuned on the car | 0.12–0.25 s | 0.60–1.25 s | High |
| 4 | Launch placement, traction and standing-start approach | — | 0.10–0.25 s once | Medium |
| 5 | V-profile rotation beyond the current driving envelope | 0–0.10 s additional | 0–0.50 s | High |
| 6 | 674/675 or targeted PPO continuation | 0–0.06 s | 0–0.30 s | Medium |
| 7 | Car-based iterative learning | Improves the above methods | No separate credit | Medium |

The existing `s2_trim` is a useful first experiment. I would go beyond it tonight.

### The timing budget

Use this as the **development target**, with simultaneous measurements of all sectors.

| Sector | 622 typical, reprocessed | 2122 F1/F2 average | Development target |
|---|---:|---:|---:|
| s4–9.2 | 1.486 | 1.401 | **1.34** |
| s9.2–11 | 0.715 | 0.721 | **0.67** |
| s11–13.5 | 0.956 | 0.933 | **0.90** |
| s13.5–29 | 3.034 | 2.991 | **2.87** |
| **Contiguous s4–29** | **6.163** | **6.046** | **5.78** |
| s29–next s4 | 4.117 | 4.148 | **4.07** |
| **Flying lap target** | | | **9.85** |

Sector medians do not sum exactly. These targets allocate the required improvement, and have not yet been demonstrated together.

The principal measurement during development should be **s4–29**, because the fast S2 exit must survive the subsequent straight.

---

# 2. Can this car rotate under trail braking?

## 2.1 The answer from the actual scans

I calculated

\[
k_{\mathrm{yaw}}=\frac{|r_{\mathrm{scan}}|}{v_{\mathrm{body,scan}}}
\]

The proposed 0.78 m threshold corresponds to

\[
k_{\mathrm{yaw}}>1.282\ \mathrm{m^{-1}}.
\]

I estimated relative body movement by registering raw LiDAR scans approximately 100 ms apart, correcting for the LiDAR position and scan motion. I also checked the result against derivatives of independently map-refined poses.

For the following table, full lock means a published left steering command above 0.45 rad sustained for approximately 150 ms. Braking means measured motor current below −3 A.

### Hairpin, s6.2–9.7

| Condition | Accepted scan windows | Windows exceeding 1/0.78 |
|---|---:|---:|
| 622 baseline, full lock, body speed >1.0 | 868 | 30 |
| 622 baseline, full lock, braking | 448 | **1** |
| 622 baseline, full lock, braking, body speed ≥1.5 | 425 | **0** |
| Other comparison runs, full lock, braking, body speed ≥1.5 | 324 | **0** |
| 2122 F1/F2, full lock, any current | 73 | **0** |

The scan windows overlap, so these are measurement counts rather than independent statistical trials.

The single baseline braking exceedance occurred in **1709 F6 at s9.08**, at approximately 1.00 m/s body speed. That lap took 6.39 s through s4–29.

There are genuine examples of tighter instantaneous rotation in the other runs. For example, 1802 F2 reached approximately 1.41 m⁻¹ around s9.0 under braking. The car was travelling at only 1.02 m/s and approximately 38 cm outside the reference line.

That is an important distinction. **The car can produce a tight yaw-to-speed ratio, but the existing examples achieve it at a substantial speed cost.**

Also, yaw rate divided by speed measures body rotation. During a sideslip transient, the geometric curvature of the trajectory additionally depends on the rate of change of sideslip.

## 2.2 What happens when the motor re-brakes at full lock?

I aligned 18 identifiable hairpin re-braking events by the first two consecutive scan samples with motor current below −3 A after the secondary speed-command peak.

| Relative time | Position s | Motor current | Body speed | Body yaw rate |
|---:|---:|---:|---:|---:|
| −100 ms | 8.10 | −0.3 A | 2.50 | 1.88 |
| 0 | 8.36 | −4.1 A | 2.47 | 1.85 |
| +50 ms | 8.48 | −5.1 A | 2.29 | 1.84 |
| +100 ms | 8.61 | −5.7 A | 2.09 | 1.86 |
| +150 ms | 8.74 | −6.3 A | 2.02 | 1.87 |
| +250 ms | 8.96 | −6.0 A | 1.72 | 1.78 |

The median paired change in yaw rate over the first 150 ms was **−0.09 rad/s**.

After motor braking ends, yaw remains around 1.7–1.8 rad/s while acceleration begins.

The car is tightening its turn mainly by losing speed. There is little evidence of a useful yaw impulse from the present re-brake.

### Why the senior team's method is still worth testing

Our rear-only motor braking can reduce the rear tires' available lateral force under combined loading. The longitudinal load transfer can simultaneously increase front normal load. Both effects can contribute to rotation.

The timing matters. By the present secondary braking event, the front wheels have already been saturated for a considerable time.

The alternative experiment should move the braking demand into the period when steering and yaw are building, then release it as the required heading is established. This is consistent with the general mechanism studied in [trail-braking cornering research](https://www.sciencedirect.com/science/article/pii/S0947358008707751).

**The experiment is worthwhile. Deliberately inducing a rear-wheel lock is unnecessary and would be a poor first test.**

## 2.3 Hairpin experiment H — reproduce the useful part of 2122

This is my first hairpin candidate.

Keep PPO steering, the original main braking point and the normal action history. Add a bounded speed-command correction using the following linearly interpolated table.

| Course s | Additional speed request, m/s |
|---:|---:|
| 7.15 | 0 |
| 7.45 | +0.08 |
| 7.75 | +0.16 |
| 8.00 | +0.20 |
| 8.30 | +0.18 |
| 8.60 | +0.14 |
| 8.90 | +0.05 |
| 9.15 | 0 |

Only apply while:

- PPO is steering left above 0.42 rad.
- Wheel speed is between 1.8 and 3.4 m/s.
- The car is within 0.12 m of the reference line and within 18° of the reference heading.
- Localization and scan timing are healthy.
- No H2H, stopping, restart or recovery controller is intervening.

Suppress the correction if the car is already faster than the good trajectory by 0.15 m/s, or is drifting outward.

My fixed-log command check produced the following approximate median requests after a simplified slew and onset calculation.

| Position | Original | H candidate | 2122 reference |
|---|---:|---:|---:|
| s7.5 | 2.20 | 2.37 | — |
| s8.0 | 2.30 | 2.51 | 2.76 |
| s8.6 | 1.78 | 1.97 | 2.15 |
| s9.2 | 1.85 | 1.85 | 1.71 |
| s10.0 | 3.53 | 3.54 | 3.42 |

This is intentionally a partial correction. It preserves the policy's authority to release braking and reverse steering.

**Expected gain:** 0.04–0.09 s/lap, 0.20–0.45 s/race.

**Keep:** s4–11 improves by ≥0.04 s, s4–29 improves by ≥0.04 s, and minimum clearance remains satisfactory.

**Abort:** the car reaches s8 with wheel speed above 2.95 m/s while deviating outward, the exit command at s10 falls below 3.1, the car develops a deeper second trough, or any electrical fault occurs.

## 2.4 Hairpin experiment V — one continuous braking event

Build this as a separate candidate.

Use PPO steering and a spatial speed-command target.

| s | Target command, m/s |
|---:|---:|
| 6.20 | 3.80 |
| 6.70 | 3.35 |
| 7.20 | 2.77 |
| 7.55 | 2.55 |
| 8.00 | 2.33 |
| 8.35 | 2.05 |
| 8.65 | 1.80 |
| **8.95** | **1.60** |
| 9.20 | 2.05 |
| 9.45 | 2.65 |
| 9.70 | 3.25 |
| 10.10 | 3.45 |

These are **speed commands**, not predicted body speeds.

Implement a bounded blend.

```python
w = interp(s, [6.2, 6.7, 9.45, 9.85],
              [0.0, 1.0, 1.0, 0.0])

u_candidate = u_policy + w * clip(
    u_table(s) - u_policy, -0.25, +0.25
)
```

Apply the existing speed, low-speed braking, onset, final-step and collision constraints afterward.

This creates a controlled test of the V profile without commanding an abrupt new brake pulse. The bounded version may still retain a small secondary peak. Measure the transmitted command to determine whether the intended profile was actually achieved.

Start with release at s8.95. Test **s8.85 and s9.05** only after the first result.

The important outcomes are:

1. Negative motor current overlaps the initial steering and yaw build.
2. The secondary command recovery in s7.5–8.5 is reduced.
3. The minimum body speed remains around 1.5–1.8 m/s.
4. Motor braking ends around s9.0–9.15.
5. Acceleration resumes immediately, reaching approximately 3.2–3.5 m/s command by s9.7–10.

### Rotation acceptance criterion

At a matched entry pose and body speed, require either:

- An additional **≥0.20 rad/s of useful left yaw for 100 ms**, with maintained or improved clearance.
- At least **3° more accumulated useful heading** by s8.6, allowing an earlier steering release.

Additionally require s4–11 to improve by ≥0.05 s and s4–29 by ≥0.04 s.

A smaller calculated radius accompanied by a slower exit fails the test.

**Expected gain:** 0–0.12 s/lap, 0–0.60 s/race. High uncertainty.

I would test H before V. The existing car evidence supports H more directly.

---

# 3. The line — exactly where to change it

## 3.1 Locate the lost time

Using common physical gates on `Final1216L_l1207.npz`, I obtained these timings.

| Sector | 2122 average | 2159 median | 622 pooled median |
|---|---:|---:|---:|
| 4–6.7 | 0.484 | 0.489 | 0.504 |
| 6.7–7.6 | 0.282 | 0.288 | 0.278 |
| 7.6–8.6 | 0.370 | 0.389 | 0.378 |
| **8.6–9.2** | **0.265** | **0.331** | **0.312** |
| 9.2–11 | 0.721 | 0.721 | 0.715 |
| 11–13.5 | 0.933 | 0.980 | 0.956 |
| 13.5–14.25 | 0.236 | 0.244 | 0.235 |
| **14.25–15.5** | **0.510** | **0.600** | **0.577** |
| 15.5–29 | 2.244 | 2.236 | 2.222 |
| **4–29** | **6.046** | **6.239** | **6.163** |

The exact s17.3 split differs by several hundredths from r186 because of the scan registration and timing method. The more reliable s4–29 result agrees closely.

**Two short intervals, s8.6–9.2 and s14.25–15.5, explain most of the actionable difference.**

## 3.2 Hairpin entry and apex

| Measurement | 2122 | 2159 |
|---|---:|---:|
| Wheel speed at s4 | 6.10 | 6.09 |
| First command crossing below 6 | s3.30 | s3.51 |
| First steering >0.45 rad | s6.26 | s6.29 |
| Lateral offset at s6.7 | −8.7 cm | −9.5 cm |
| Closest passage to inside hairpin wall | s8.79 | s8.73 |
| Wheel speed near that inside passage | 2.30 | 1.96 |
| Minimum speed command location | s9.12 | s8.86 |
| Wheel-speed minimum | 1.82 | 1.67 |

The apparent 7.0 versus 6.1 m/s entry difference mixes body-speed and wheel-speed measurements. From physical gate spacing, s4 body speed is approximately 6.8–7.1 m/s across the fast and ordinary flying approaches.

There is no large entry-speed advantage to recover simply by raising the s4 wheel-speed target.

My geometry recommendation is:

- Retain the main brake point initially.
- Preserve the approximately 8–10 cm outside setup around s6.7.
- Carry a little more speed between s7.5 and s8.8.
- Target the inside-wall passage around **s8.75–8.85**.
- Allow the speed minimum to occur slightly later, followed by immediate acceleration.

I would test a 3–5 cm wider entry only after H and V establish whether lateral clearance or longitudinal control is the limiting factor.

## 3.3 Hairpin exit — anticipate the slow right-yaw response

The steering reversal is critical.

| Measurement | 2122 | 2159 | HPA 2156 |
|---|---:|---:|---:|
| Steering crosses zero | 9.62 | 9.58 | **9.77** |
| Body yaw crosses zero | 9.94 | 9.93 | **10.19** |
| Steering-zero to yaw-zero | 147 ms | 151 ms | 171 ms |
| Yaw rate at s10 | −0.27 | −0.38 | **+0.95** |
| Yaw rate at s10.4 | −1.61 | −1.66 | **−1.16** |
| s9.2–11 time | 0.721 | 0.721 | **0.847** |

My short-window scan matching gives a somewhat stronger right-yaw estimate than the earlier −1.1 rad/s figure, depending on the exact gate and averaging method. The measured delay and the HPA comparison are clear.

**The HPA experiment delayed the steering reversal and lost approximately 0.13 s on the connected exit.**

This is why its faster apex did not improve the lap.

For the first hairpin controller:

- Preserve a steering zero crossing of **s9.55–9.63**.
- Target body yaw zero by **s9.90–10.00**.
- Require right yaw below −1.3 rad/s by s10.4.
- Reject a controller that remains in left yaw beyond s10.1.

Do not advance the first reversal indiscriminately. The worst baseline example, 1709 F6, already passed the S1 inside wall with only approximately 3.5–4.3 cm estimated clearance.

---

# 4. S2 — the strongest opportunity

## 4.1 New finding from the standing-start laps

The four s0 standing-start traversals deserve special attention.

| Run | Steering zero into S2 | Heading error at s14 | Minimum S2 wheel speed | Recovery to command 2.5, from s13.5 | s13.5–29 |
|---|---:|---:|---:|---:|---:|
| 1709 standing | 12.37 | +5.5° | 2.26 | 0.432 | 2.900 |
| 1940 standing | 12.27 | +6.0° | 2.33 | 0.380 | **2.888** |
| 2018 standing | 12.34 | +7.3° | 2.41 | 0.404 | **2.881** |
| 2159 standing | 12.31 | +5.2° | 2.24 | 0.454 | 2.936 |
| 2122 flying | 12.36 | +3.8° | 2.22 | 0.456 | 2.991 |
| 622 flying median | 12.40 | +1.3° | 2.03 | 0.567 | 3.034 |
| 2159 flying median | 12.42 | +0.2° | 1.98 | 0.643 | 3.085 |

**All four standing-start laps achieved a faster s13.5–29 than either of the fast 2122 flying laps.**

Across the 23 flying laps, after subtracting each run's mean, I obtained:

| Variable | Correlation with s13.5–29 time |
|---|---:|
| Heading error at s13.5 | **−0.90** |
| Heading error at s14 | **−0.87** |
| Time until speed command recovers to 2.5 | **+0.96** |
| Position of S2 steering zero crossing | +0.45 |

The heading relationship remains strong when each run is excluded in turn.

These are observational correlations. They identify a good experiment, while the car A/B comparison will establish causality.

### The line I want

- Get slightly farther right through S1 before reversing.
- Begin the left steering transition earlier.
- Target approximately **+12–16° heading error at s13.5**.
- Target **+4–6° at s14**.
- Arrive at the S2 trough with enough rotation to begin accelerating around s14.25–14.35.

Use **1940 standing L1** as the initial S2 geometry donor. Its connected s11–29 time was 3.841 s, with approximately 18 cm minimum estimated S1 footprint clearance.

The unusually fast S2 of 2018 standing L1 came after a slow S1. Avoid transferring that trade-off.

## 4.2 Experiment S1 — advance the steering reversal

This is my highest-priority new node modification.

Use a small steering-command lead when the policy is transitioning from right to left.

```python
w = interp(s, [11.90, 12.15, 12.65, 12.90],
              [0.0, 1.0, 1.0, 0.0])

rate = max(0.0, (delta0 - delta_70ms_ago) / 0.070)

delta = clip(
    delta0 + w * min(0.09, lead_s * rate),
    -0.499, +0.499
)
```

Here `delta0` and the history are physical steering requests in radians. Use the unmodified policy history for the derivative so the correction does not amplify itself.

Test these settings.

| Arm | Lead | Median steering zero in fixed-log check |
|---|---:|---:|
| A | 0 ms | s12.404 |
| B | **15 ms** | **s12.361** |
| C | 25 ms | s12.337 |

At 15 ms, the median measured displacement of the zero crossing was 5 cm, close to the 2122 difference.

Require valid pose, ABS lateral error ≤0.12 m, speed 1.9–3.2 m/s and healthy current S1 clearance. Keep the original steering if the car is already substantially ahead of the desired heading.

**Expected gain:** 0.03–0.08 s/lap, 0.15–0.40 s/race.

**Keep:** s11–29 improves by ≥0.04 s, s4–29 improves, s14 heading moves toward +4–6°, and no new wall excursion appears.

**Abort:** s14 heading exceeds +9°, minimum measured clearance falls below 10 cm, or the S1 or S2 connected time deteriorates by ≥0.08 s twice.

## 4.3 Experiment S2 — stronger recovery assistance

Yes, a stronger experiment is justified. The 2.2 m/s target should be applied to the **observed wheel-speed trough**.

A command floor of 2.2 m/s would be substantially more aggressive than the successful demonstration. The fast 2122 minimum command was approximately 1.78 m/s.

Test three versions.

| Arm | Speed rule |
|---|---|
| A | Original PPO |
| B | Existing run 32, floor 1.75, maximum correction +0.15 |
| C | Rising floor below, maximum correction +0.25 |

### Candidate C

| s | Conditional command floor |
|---:|---:|
| 14.15 | 1.75 |
| 14.25 | 1.80 |
| 14.35 | 1.85 |
| 14.60 | 2.15 |
| 14.85 | 2.55 |
| 15.05 | 2.80 |

```python
du = clip(floor_table(s) - u_guarded, 0.0, 0.25)
u_candidate = u_guarded + du
```

Use the existing trim conditions with the following additions:

- Latch the eligibility from a scan-aligned s14 heading between +2° and +8°.
- Require lateral error within ±0.12 m.
- Left steering >0.45 rad.
- Wheel speed between 1.90 and 2.65 m/s.
- No recent trailing, speed cap, holds or recovery.
- Taper the correction at the existing 1.5 m/s² when leaving the window.
- Preserve the final acceleration slew and transmitted-action history.

If the car enters with poor heading, leave the policy in control.

In a simplified fixed-log check excluding the heading latch, candidate B would have materially changed commands on 18/23 flying laps. Candidate C would have changed 22/23. This demonstrates that C has adequate authority to affect the experiment.

**Expected gain:** B 0.01–0.04 s/lap. C 0.03–0.08 s/lap. The combined steering and recovery target is 0.07–0.14 s/lap.

**Keep C:** minimum wheel speed 2.15–2.35, recovery to 2.5 command within 0.48 s, s13.5–29 ≥0.04 s faster than B, and no worse clearance at s15–17.

**Abort:** any renewed pronounced braking after the correction, minimum clearance below 10 cm, or displacement outward by more than 8 cm relative to the paired control.

---

# 5. Hard-coded passage controller for the complete combination

I would build this tonight as the higher-upside alternative to the PPO corrections.

The present HPA implementation contains three avoidable problems:

1. It holds an almost constant apex command through the hairpin.
2. Its exit table restricts the acceleration recovery.
3. It hands steering back during the first reversal, when the actual car has about 150 ms of yaw-response delay.

The new controller should own **both reversals**.

## 5.1 Generate the reference trajectory from measured car paths

Use these donor sections.

| Region | Reference |
|---|---|
| s4–9.2 | Scan-refined 2122 F1/F2 |
| s9.2–11 | 2122 F2, checked against 1940 |
| s11–12.5 | 1940 standing and 2122 F1 |
| s12.5–16 | 1940 standing L1 |
| s16–18 | Best connected acceleration exit retaining clearance |

Generate a smooth path on the final registered map. Fit lateral offsets at approximately 0.1 m spacing, with continuity in heading and curvature. Reject any discontinuity introduced by combining donors.

Validate against the complete oriented 0.60 × 0.30 m footprint.

Use at least 15 cm nominal modeled clearance for the initial candidate, and measure raw LiDAR clearance on the car.

## 5.2 Controller settings

Initial experimental configuration:

```yaml
passage_ctrl: '6.2:17.8:1.0'
passage_pre: 0.0
passage_align: true
passage_hist: true
passage_h2h: false
passage_blend: 1.2
passage_gains: '2.0,0.8,0.13,0.035'
passage_kus: 0.015
passage_eyhold: 0.10
```

Add a separate 0.5 m entry blend and the following changes to `agent_node.py`.

- Use a measured steering feed-forward table, with heading, lateral error and yaw-rate feedback.
- Account for the effective steering delay through prediction.
- Refer the FF table to the measured command stations. Avoid compensating the same delay twice.
- Keep the original PPO running in the background.
- Use coherent station coordinates for the physical course and new tracked path.
- Fall back to the existing safe controller on invalid alignment, stale motion estimates or H2H intervention.

The existing `passage_vtab` uses `minimum()` against a speed envelope. It cannot directly implement the desired rising command profile. Add a dedicated direct-command table mode, with the normal downstream protections retained.

### Initial steering feed-forward

These are approximate physical command references for the two reversals.

| s | Steering, rad |
|---:|---:|
| 8.80 | +0.49 |
| 9.20 | +0.49 |
| 9.40 | +0.35 |
| 9.60 | 0.00 |
| 9.85 | −0.35 |
| 10.20 | −0.49 |
| 11.80 | −0.49 |
| 12.05 | −0.42 |
| 12.25 | −0.12 |
| **12.35** | **0.00** |
| 12.60 | +0.25 |
| 12.85 | +0.45 |
| 13.10–15.45 | +0.49 |

Beyond s15.45 derive the steering from the selected exit demonstration and measured pose. A fixed full-lock duration there can easily spoil acceleration.

Use the H or V hairpin speed profile and the successful S2 recovery profile. Preserve a minimum commanded exit speed around 3.3–3.5 at s10 under normal aligned conditions.

**Expected gain:** 0.12–0.25 s/lap against typical 622 if the full combination succeeds. This includes gains already credited to H and S2.

**Car acceptance:** first two safe traversals with clearance above 12 cm, then four flying laps. Require median s4–29 improvement ≥0.10 s over the accepted PPO-based setup to justify the additional controller complexity.

---

# 6. Car-in-the-loop tuning and automatic learning

The simulator should screen candidates for crashes, guard interactions and sensitivity to pose errors. The car should rank their speed.

## 6.1 Tune only four parameters

| Parameter | Range | First setting | Objective |
|---|---|---|---|
| S2 steering lead | 0–25 ms | 15 ms | Heading at s14 |
| S2 correction authority | 0–0.25 m/s | 0.15 | Earlier recovery |
| Hairpin approach correction | 0–0.25 m/s | 0.15–0.20 | Speed at s8.6 |
| V-profile release position | 8.85–9.05 m | 8.95 | Rotation and exit |

Keep the full-path controller's gains fixed initially.

### Search order

1. Steering lead.
2. S2 correction authority.
3. Hairpin approach correction.
4. H versus V profile and release position.

Only after these comparisons should the full controller be given an additional tuning slot.

## 6.2 A/B protocol

Use a node-side experimental selector that changes the active parameter set at a fixed gate on the straight.

For each five-lap run:

| Lap | Setting |
|---|---|
| L1 | Standing start, separately scored |
| L2 | A |
| L3 | B |
| L4 | B |
| L5 | A |

Next run reverse the order to BAAB.

This gives four flying laps per arm across two sets, balancing the effects of warming, changing grip and voltage.

- Use one policy and one braking build throughout each comparison.
- Match starting pack voltage as closely as possible.
- Never switch controllers inside the hairpin.
- Retain RMA history and record the transmitted action.
- Exclude an interrupted lap from the pace statistics, but record the interruption as a reliability failure.
- Do not spend another whole set driving plain 622 without an experiment.

**Provisional promotion:** median paired improvement ≥0.04 s/lap and at least three of four paired wins.

**Final promotion:** two uninterrupted five-lap sets with an overall improvement ≥0.15 s, no worsening of the slowest lap beyond 0.05 s, no contact and no electrical fault.

## 6.3 Automatic ILC

Yes, the node can adjust lap to lap. I would implement **bounded, state-based iterative learning** for development.

Do not let a single slow sector time automatically increase the speed command. An under-rotated car can become slower when commanded faster.

Example S2 update:

```python
if clean_lap and clearance_min >= 0.15:
    if heading14 < 2.0:
        lead_ms += 5
    elif heading14 > 7.0:
        lead_ms -= 5
    elif vmin_s2 < 2.15 and recovery_time > 0.50:
        s2_dv += 0.05
    elif outward_error > 0.05:
        s2_dv -= 0.05

lead_ms = clip(lead_ms, 0, 25)
s2_dv = clip(s2_dv, 0.0, 0.25)
```

For the hairpin, advance the release by 5 cm if heading is established, the apex trough is too deep and acceleration is late. Delay release by 5 cm only when insufficient rotation is confirmed.

Update one parameter per eligible lap. Roll back on a ≥0.08 s connected-sector regression or a clearance warning.

**Freeze the learned values before the race.** The competition should use the validated deterministic configuration.

---

# 7. Launch — reduce the actual standing-start loss

## 7.1 The traction problem is real enough to test

Across seven launches, my additional scan-registration calculation gave approximately:

| Time from first positive Ackermann command | Wheel speed | Scan body speed | Motor current |
|---:|---:|---:|---:|
| 0.10 s | 0.69 | 0.19 | 30.0 A |
| 0.20 s | 1.06 | 0.38 | 30.1 A |
| 0.30 s | 1.27 | 0.56 | 30.2 A |
| 0.40 s | 1.46 | 0.79 | 29.9 A |
| 0.50 s | 1.69 | 1.01 | 29.9 A |
| 0.70 s | 2.09 | 1.51 | 29.9 A |
| 1.00 s | 2.76 | 2.40 | 30.0 A |

The integrated wheel travel is approximately 0.54 m in the first 0.5 s. The independently measured body travel is approximately 0.22–0.29 m.

Some of the disagreement could be low-speed ERPM estimation error. A side-on high-frame-rate video with a visible tire mark would help distinguish it from actual wheelspin.

## 7.2 The existing run 34 is probably too weak

I inspected the in-progress `ad_cn_s2` worktree. Its launch experiment holds the speed ceiling at 2.0 for 0.20 s, then increases at 6.0 m/s².

Against the measured baseline:

| Time | Run 34 ceiling | Observed wheel speed | Remaining speed deficit |
|---:|---:|---:|---:|
| 0.20 | 2.00 | 1.06 | 0.94 |
| 0.30 | 2.60 | 1.27 | 1.33 |
| 0.40 | 3.20 | 1.46 | 1.74 |
| 0.50 | 3.80 | 1.69 | 2.11 |

The speed controller may continue producing approximately 30 A throughout. Run 34 should be treated as a diagnostic.

**A successful traction experiment must visibly change the initial current or wheel/body-speed relationship.**

## 7.3 Launch B — model-based slip-margin ceiling

Retain the existing motor-start kick. Then use a more restrictive ceiling.

```python
# t starts at the first actual positive launch command.
v_body_est = 3.0 * max(t - 0.12, 0.0)

v_ceiling = max(
    2.0 - 2.0 * max(t - 0.10, 0.0),
    v_body_est + 0.45,
    v_wheel + 0.12,
)

v_ceiling = rate_limit(
    v_ceiling, previous_ceiling,
    up=6.0, down=2.0, dt=dt
)

u = min(u_policy, v_ceiling)
```

After 0.60 s, raise the ceiling at +6 m/s² until the original command is recovered.

The wheel-speed term protects against commanding unintended braking while the launch experiment is active.

My fixed-log calculation gives:

| Time | Proposed ceiling | Wheel speed |
|---:|---:|---:|
| 0.10 | 2.00 | 0.69 |
| 0.20 | 1.80 | 1.06 |
| 0.30 | 1.60 | 1.27 |
| 0.35 | 1.50 | 1.34 |
| 0.40 | 1.58 | 1.46 |
| 0.50 | 1.81 | 1.69 |
| 0.60 | 2.14 | 1.88 |
| 0.80 | 3.34 | 2.30 |

This is a better experiment for determining whether reduced wheelspin improves actual acceleration. It may also reduce useful wheel torque too much.

Use the first standing launch only, on an empty straight with valid localization, retaining every existing start gate and motor protection. Disable the experiment during holds, replacements and recoveries.

### Launch C — measured body-speed feedback

If B improves the physical split, replace the simple acceleration model with a validated scan-motion velocity observer.

- Estimate longitudinal motion over 100–150 ms.
- Predict forward for the observer delay.
- Require satisfactory alignment quality.
- Test slip margins of 0.35, 0.45 and 0.60 m/s.
- Fall back to the validated launch profile if the measurement is stale.

Avoid directly differentiating successive raw PF positions. Launch displacement is too small relative to pose jitter.

### Duty control

Skip direct duty control tonight.

The current `vesc.yaml` sets both duty-cycle limits to zero, and the Ackermann interface publishes motor speed. Duty control would require a different validated command path and a reliable transition back to speed control. The firmware also implements separate [duty and RPM control modes](https://github.com/vedderb/bldc/blob/master/motor/mc_interface.c).

Keep every VESC current and protection limit unchanged.

### Car test

Alternate three starts per arm, A/B/A/B/A/B, at one marked legal start.

Measure:

- First positive command to 2 m.
- First positive command to 4 m.
- Wheel and physical travel at 0.5 s.
- Motor current and duty over the first second.
- Time through the first corner exit.

**Keep:** physical 4 m split improves by ≥0.05 s, first corner exit improves, and all launches are reliable.

**Abort:** any hesitation, unintended braking, oscillation, loss of steering control or electrical fault.

Expected gain from traction control alone is **0–0.12 s once**.

## 7.4 Starting position and the first corner

The measured s0 launches commonly began with 10–17° of heading error. Correct that first.

If the race permits choosing the position, my initial preference is the **s0-side start**, precisely aligned to the registered reference tangent. It offers a shorter distance to the first natural braking zone.

The logged launch penalties at the first downstream gate were approximately:

| Run | Starting region | Standing penalty |
|---|---|---:|
| 1709 | s0 | 1.16 |
| 1940 | s0 | 1.17 |
| 2018 | s0 | 1.25 |
| 2159 | s0.9 | 1.17 |
| 2122 | s23.4 | 1.22 |
| 2156 | s23.6 | 1.34 |

These runs differ in initial alignment and car configuration. Confirm the position choice with matched starts if the rules allow it.

At the s0 start, target:

- Placement within ±3 cm and ±2°.
- Normal closed-loop steering throughout launch.
- Wheel speed around **5.7–6.0 at s4**.
- Wheel speed around **3.5–3.7 at s7**.
- Preserve the successful standing-start S2 trajectory.

The four standing traversals already reached a median 3.59 m/s at s7, almost identical to the flying median of 3.58.

I would not impose the flying-lap brake profile on the standing approach before the car reaches s6.2.

**Expected combined launch gain:** 0.10–0.25 s once, including placement and traction. The remaining first-lap improvement must come from the connected cornering changes.

---

# 8. 5090 — one targeted training experiment

674@100M and 675@50M are already available as runs 36 and 37 in the latest lab checkout I inspected. Test them tonight.

For the next training slot I would start a **622-derived connected-corner fine-tune**.

### Training objective

Use the measured fast trajectories as soft references to guide the policy toward useful states.

| Reward or penalty | Proposed setting |
|---|---|
| Contiguous elapsed-time cost | s4–29, weight 1.5× normal |
| S2 exit-time cost | Additional 0.5× over s13.5–22 |
| Heading reference at s14 | Target +4.5°, tolerance ±2.5° |
| Hairpin steering reversal | s9.58 ±0.12 m |
| S2 steering reversal | s12.35 ±0.10 m |
| S2 command recovery | Reach 2.5 within 0.48 s of s13.5 |
| Footprint clearance penalty | Below 0.15 m |
| Low-speed abrupt braking | Preserve existing fault-avoidance cost |
| Apex-speed reward | Off |
| Direct reward for yaw exceeding \(v/0.78\) | Off |

Normalize auxiliary terms so that missing one heading or reversal target costs at most approximately 0.02–0.04 s equivalent. Actual elapsed time, completion and wall clearance should dominate.

Do not reward a high yaw-to-speed ratio directly. The 1709 and 1802 examples show how the policy could obtain it by slowing excessively.

### Training and screening

- Initialize from 622@38M.
- Keep the original l1207 preview.
- Randomize steering response, braking gain, localization timing and grip.
- Include the r185 revised slow-steering branch.
- Include standing starts and different RMA adaptation histories.
- Save 10M, 25M and 50M checkpoints.
- Screen with at least 64 five-lap evaluations and eight actual-node runs.
- Reject candidates with worse completion, clearance or fault exposure.
- Send **one** new checkpoint to the car if it demonstrates improved connected cornering across multiple physics branches.

The car decides whether the training worked.

Expected additional gain is **0–0.30 s/race**. I would allocate more immediate effort to the car-testable controller changes.

---

# 9. Implementation instructions for the lab PC

The relevant integration points are in `src/f1tenth_ros/f1tenth_stack/f1tenth_stack/agent_node.py`.

| Work | Integration |
|---|---|
| Steering lead | Before the steering transformation and servo clipping around the existing `raw_steer` block |
| H/V speed profile | After speed unnormalization, before H2H and braking constraints |
| S2 rising floor | Extend the in-progress `s2Trim()` implementation |
| Launch B | Extend `launchCeiling()`, retaining the start gate and kick |
| Full controller | Existing `passage_ctrl` block, with a separate direct-command table |
| Learning | Update parameters at a fixed straight gate, outside the controlled sector |
| History | Record final transmitted steering and speed, respecting hold-history freezing |

The current `ad_cn_s2` worktree already contains uncommitted implementations of runs 32, 33 and 34. Extend those changes instead of creating another independent set of launch and trim logic.

For every experimental rule:

- Default off.
- Disable immediately on H2H intervention, recovery, localization failure or stale measurements.
- Use scan age and control interval ≤60 ms for assistance that raises speed.
- Respect the final motor-command shaping and emergency stopping priority.
- Preserve the existing +6/−9 speed slew, low-speed −3 limit and applicable onset protection.
- Log the original action, candidate action, final transmitted action, intervention reason and candidate identifier.

The brake-fault and publication-gap fixes remain mandatory parallel work. I found no justification for weakening them to achieve rotation.

---

# 10. ONE execution plan

## Tonight — lab PC

Assign the work in this order.

| Owner | Deliverable |
|---|---|
| Safety | Finish the all-source brake shaping, replay all five 2204 faults, check publication gaps |
| Cornering | Implement 15/25 ms steering lead, H profile, V profile and rising S2 floor as independently selectable options |
| Launch | Finish run 34, implement Launch B and record physical launch splits |
| Analysis/controller | Extract 1940 standing and 2122 paths, produce the coupled passage controller and automatic A/B report |

The first deliverable for the car should be **steering lead with the normal 622 speed policy**. It isolates the highest-value new hypothesis.

## Tonight — 5090

1. Preserve the delivered 674 and 675 checkpoints.
2. Start the connected-corner PPO continuation from 622.
3. Produce one screened checkpoint and the per-sector, clearance and braking reports by morning.
4. Use the simulator to reject unsafe controller candidates.

## Tonight — car

Use the already available runs while new builds are prepared.

| Order | Test | Laps |
|---:|---|---:|
| 1 | Run 36, 674@100M | 5 |
| 2 | Run 37, 675@50M | 5 |
| 3 | Original versus 15 ms S2 steering lead | 5, ABBA |
| 4 | Run 32 versus rising S2 recovery | 5, BAAB |
| 5 | Original versus hairpin H | 5, ABBA |
| 6 | Launch A versus B | 3 starts each |
| 7 | Hairpin H versus V, if the brake build is ready | 5 |

Use one of the first two sets for a half-lap start check. Compare their flying laps separately because their starting positions differ.

If the turn is short, prioritize the first available S2 steering experiment, H and the launch comparison. Skip the full passage controller until its clearance checks pass.

## Tomorrow — 10:00–13:00 lab clock

| Time | Work |
|---|---|
| 10:00–10:20 | Register final map, physical gates, starting positions and donor trajectories. Confirm the latest safety build. |
| 10:20–10:40 | Repeat tonight's winning steering and S2 comparisons with reversed A/B order. |
| 10:40–11:00 | Hairpin H versus V. Select the release position from measured rotation and connected exit. |
| 11:00–11:20 | Coupled passage controller, two cautious validation traversals followed by a timed set if clean. |
| 11:20–11:40 | Tune the winning controller using the bounded four-parameter procedure. Test the PPO challenger only if it earned the slot. |
| 11:40–12:00 | Final launch A/B, combine accepted launch and cornering changes, measure two five-lap totals. |
| 12:00–12:20 | Controlled recovery, stopping and replacement validation. Keep people outside the driving path. |
| 12:20–12:45 | Three uninterrupted five-lap race rehearsals with fixed parameters. |
| 12:45–13:00 | Freeze checkpoint, map, parameters, executable build and rollback configuration. |

## 11. Expected progression toward 50.0 s

The following is a planning budget using an 11.10 + 4 × 10.20 reference. It separates the cornering improvements shared across laps from the once-per-race launch improvement.

| Development result | Lap 1 | Flying | Five laps |
|---|---:|---:|---:|
| Reference | 11.10 | 10.20 | 51.90 |
| Repeatable good hairpin and S2 | 10.95 | 10.05 | 51.15 |
| Earlier rotation and connected exits | 10.85 | 9.95 | 50.65 |
| Successful car-tuned combination | 10.75 | 9.85 | 50.15 |
| Launch improvement of another 0.15 s | **10.60** | **9.85** | **50.00** |

This is a target allocation, not a measured forecast. My working estimate for a successful first controller iteration is approximately **50.6–51.2 s**, with the remaining development focused on the release timing and linked S transitions.

**My recommendation for the next build is 622 + 15 ms S2 steering lead, followed by the rising S2 recovery floor, then the hairpin H/V comparison.** The highest-value demonstration to reproduce is the 2122 hairpin together with the 1940 standing-start S2 exit. Neither has yet been combined and tuned on the car.

All measurements and command checks here were performed read-only against the available logs and source. The proposed controller changes, training and hardware tests remain to be executed. I could not save `docs/debate_1214/r187_gpt.md` directly because this session has read-only filesystem access.