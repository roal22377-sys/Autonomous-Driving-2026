# Round 192 — Keep #53, fix the H2H behavior, retire #47

**My race choice remains #53, 675 + fast release + the existing VESC shaper.** Keep H2H active and enforce genuine trail-only behavior. I would spend the remaining development time on obstacle handling, electrical reliability and autonomous recovery.

The P38 logs change four conclusions from the earlier rounds.

1. **The best flying performance is genuine.** The reported 9.86 lap measures approximately **9.940 s** between interpolated physical gates. The following lap actually has the better hairpin + S, at **3.925 s**.
2. **The shaper is a plausible contributor to S2 time loss, but the evidence does not establish it as the primary cause of sliding.** Most of the problematic hairpin trajectory develops before the shaper intervenes.
3. **The four new faults do not share the claimed +30 → −13 A sequence.** Only one had ≥25 A within the preceding 100 ms. One was already braking for approximately 0.55 s. Another bypassed the shaper because the wheel speed exceeded 4.5 m/s.
4. **The 0024 swerve was not the cached TRAIL spline.** The log conclusively excludes that explanation for this particular event. The steering problem persists even with `path=0`.

I also found a serious #47 issue beyond the reference mismatch. Its scan alignment consumes enough control-computer time to degrade the driving of the ordinary policy even after the controller has handed back.

---

# A. Lap time and physical sectors

## A1. Measurement method

I reconstructed all eight relevant runs, including 2347 and 2350 as additional unshaped comparison data.

- Closed `Final1216L_l1207.npz` raceline, length 47.705 m.
- Motion-compensated raw scan registration against `maps/run_1216_1335/map.pgm`.
- Approximately 100 ms relative scan-to-scan point-to-line constraints.
- Robust trajectory smoothing with wheel-motion and localization priors.
- Continuous cubic projection and the −0.04 m vehicle-reference correction from r188.
- Interpolated gate crossings.
- Body yaw rate from reconstructed scan headings. `/odom` angular velocity is unsuitable for measuring actual cornering response.
- Wheel speed from VESC ERPM divided by 2975.

The reconstruction is independent of the published lap splitter. Individual short sectors have uncertainty of several tens of milliseconds. The repeated 2312 F1–F4 zone mean is 4.112 s, versus 4.116 s in r190. The corresponding 2344 ABBA mean is 4.038 versus 4.032 s.

For the controller and shaper analysis, I used the actual P38 car code at `366e7f22`. The shared repository advanced during this analysis.

## A2. Every complete solo lap

All times in seconds. The first sector of a standing lap starts at the first positive post-mux command. Other laps start at the interpolated s0 crossing.

| Run / lap | Arm | 0–4.8 | 4.8–8.6 | 8.6–11 | S1 | S2 | Zone | 16.9–29 | 29–37.7 | 37.7–41.6 | Finish | Lap |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2312 L1 | Standing | 1.736 | 1.009 | .990 | .820 | 1.099 | 3.919 | 1.805 | 1.765 | .846 | .912 | 10.981 |
| 2312 L2 | Base | .666 | 1.090 | 1.004 | .808 | 1.275 | 4.177 | 1.782 | 1.805 | .838 | .906 | 10.174 |
| 2312 L3 | Base | .658 | 1.066 | 1.028 | .831 | 1.157 | 4.081 | 1.830 | 1.798 | .812 | .906 | 10.086 |
| 2312 L4 | Base | .666 | 1.078 | .971 | .870 | 1.176 | 4.095 | 1.823 | 1.855 | .781 | .909 | 10.128 |
| 2312 L5 | Base | .681 | 1.163 | .905 | .809 | 1.218 | 4.095 | 1.817 | 1.861 | .775 | .923 | 10.152 |
| 2312 L6 | Base | .653 | 1.165 | 1.107 | .823 | 1.174 | 4.269 | 1.836 | 1.842 | .832 | .932 | 10.363 |
| 2312 L7 | Base | .674 | 1.093 | 1.000 | .843 | 1.266 | 4.202 | 1.794 | 1.904 | .773 | .954 | 10.301 |
| 2344 L1 | Base | .663 | 1.020 | 1.034 | .841 | 1.232 | 4.127 | 2.070 | 2.133 | .912 | .900 | 10.805 |
| 2344 L2 | OFF | .686 | 1.089 | .928 | .855 | 1.136 | 4.009 | 1.783 | 1.763 | .841 | .916 | 9.997 |
| 2344 L3 | ON | .670 | .991 | 1.032 | .852 | 1.157 | 4.032 | 1.798 | 1.783 | .816 | .906 | 10.005 |
| 2344 L4 | ON | .686 | 1.063 | .995 | .792 | 1.204 | 4.053 | 1.798 | 1.803 | .816 | .910 | 10.066 |
| 2344 L5 | OFF | .675 | 1.098 | .975 | .802 | 1.184 | 4.060 | 1.791 | 1.791 | .807 | .911 | 10.035 |
| 2344 L6 | Base | .694 | 1.043 | .987 | .807 | 1.162 | 3.999 | 1.794 | 1.814 | .799 | .919 | 10.019 |
| **0024 L1** | Standing | 1.848 | .923 | 1.638 | 1.328 | 1.352 | 5.241 | 1.785 | 1.765 | .827 | .904 | 12.370 |
| **0024 L2** | 53 | .685 | 1.020 | 1.020 | .805 | **1.124** | **3.970** | 1.826 | 1.758 | .823 | .880 | **9.940** |
| **0024 L3** | 53 | .720 | .992 | .973 | .841 | **1.120** | **3.925** | 1.833 | 1.765 | .826 | .894 | **9.963** |
| 0024 L4 | 53 | .699 | 1.051 | 1.061 | .798 | 1.284 | 4.194 | 1.780 | 1.773 | .825 | .889 | 10.159 |
| 0024 L5 | 53 | .670 | 1.097 | 1.272 | .718 | 1.147 | 4.233 | 1.817 | 1.765 | .854 | .906 | 10.246 |
| 0027 L1 | Standing | 1.667 | .991 | 1.037 | .825 | 1.055 | 3.908 | 1.917 | 1.874 | .784 | .950 | 11.100 |
| 0027 L2 | H OFF | .639 | 1.080 | 1.791 | 1.135 | 1.594 | **5.600** | 1.710 | 1.822 | .812 | .910 | 11.492 |
| 0027 L3 | H ON | .728 | 1.089 | 1.005 | .841 | 1.178 | 4.112 | 1.816 | 1.802 | .825 | .902 | 10.185 |
| 0027 L4 | H ON | .700 | 1.035 | 1.123 | .936 | 1.317 | 4.411 | 1.786 | 1.822 | .794 | .893 | 10.406 |
| 0027 L5 | H OFF | .691 | 1.113 | 1.102 | .827 | 1.356 | 4.398 | 1.773 | 1.806 | .818 | .904 | 10.390 |
| 0027 L6 | Base* | .708 | 1.094 | 1.082 | .795 | 1.346 | 4.318 | 1.780 | 1.870 | .774 | 1.058 | 10.509 |
| 0031 L1 | V OFF | .684 | 1.079 | 1.078 | .833 | 1.138 | 4.128 | 1.797 | 1.756 | .871 | .888 | 10.124 |
| 0031 L2 | V ON | .716 | 1.032 | 1.093 | .881 | 1.208 | 4.215 | 1.803 | 1.797 | .818 | .890 | 10.239 |
| 0031 L3 | V ON | .691 | 1.046 | 1.217 | .839 | 1.394 | 4.497 | 1.760 | 1.798 | .823 | .890 | 10.460 |
| 0031 L4 | V OFF | .692 | 1.077 | 1.274 | .737 | 1.337 | 4.425 | 1.770 | 1.841 | .811 | .883 | 10.422 |

S1 is s11–13.5. S2 is s13.5–16.9. The connected zone is s4.8–16.9.

\* 0027 L6 is solo through the entire connected zone, but the obstacle intervention starts during its last corner. Its lap time is contaminated.

2344 starts at s23.83 and 0031 starts at s15.35. Their initial partial traversals take 5.323 and 6.460 s respectively before reaching s0.

### A timing correction worth keeping for race day

I reproduced the published 0024 lap times exactly using the `driving.csv` segmentation method.

| Lap | First retained sample | Last retained sample | Published | Physical gates |
|---|---:|---:|---:|---:|
| L2 | 70.402 | 80.262 | 9.860 | 9.940 |
| L3 | 80.291 | 90.232 | 9.940 | 9.963 |
| L4 | 90.252 | 100.422 | 10.170 | 10.159 |
| L5 | 100.442 | 110.662 | 10.220 | 10.246 |

The L2 physical crossings are approximately 70.317 and 80.257. The old splitter starts measuring this lap roughly 85 ms late.

**0024 is still the fastest demonstrated flying run.** For optimization, use 9.94 as the reference.

## A3. Did H or V work?

### #42 — H

The actual hairpin rule log confirms substantial activation.

- L3 changed 28 steps, maximum +0.20 m/s.
- L4 changed 18 steps, maximum +0.20 m/s.
- No changes in the other laps.

| Measurement | ON L3/L4 | OFF L2/L5 | Later unchanged L5/L6 |
|---|---:|---:|---:|
| Hairpin entry | 1.062 | 1.096 | 1.104 |
| Hairpin exit | 1.064 | 1.447 | 1.092 |
| S1 | .889 | .981 | .811 |
| S2 | 1.248 | 1.475 | 1.351 |
| Zone | **4.262** | 4.999 | 4.358 |
| Wheel at s8.6 | 2.078 | 1.955 | 1.885 |
| Lateral offset at s8.6 | +.098 | −.229 | +.039 |

The nominal ABBA result is dominated by the invalid comparison lap L2.

During its connected zone:

- Control frequency fell to **20.0 Hz**.
- Publication interval p95 reached **100 ms**.
- There were **49 intervals above 50 ms**.
- The reconstructed lateral error reached approximately −0.55 m around the hairpin exit.

The healthy flying laps operate around 40 Hz.

Comparing H against the later unchanged laps suggests a possible 70 ms hairpin gain and 96 ms zone gain. However, the advantage is concentrated in L3, and the later comparison is confounded by the run-order deterioration seen across all three configurations.

**Verdict:** H has some supporting evidence for the intended apex effect. It has insufficient evidence for promotion to the race configuration.

### #43 — V

V activated on 46 and 38 steps respectively, with adjustments reaching +0.25 m/s.

| Measurement | OFF L1/L4 | ON L2/L3 | ON − OFF |
|---|---:|---:|---:|
| Hairpin entry | 1.078 | 1.039 | −39 ms |
| Hairpin exit | 1.176 | 1.155 | −21 ms |
| S1 | .785 | .860 | +75 ms |
| S2 | 1.238 | 1.301 | +63 ms |
| **Zone** | **4.277** | **4.356** | **+79 ms** |
| Lap | 10.273 | 10.349 | +76 ms |
| Wheel at s8.6 | 1.897 | 2.146 | +.249 m/s |

V successfully carries more wheel speed through the hairpin apex. It gives away the benefit through the connected S.

**Retire V for today's race.** This is precisely why the acceptance test in r187 included the downstream sector.

## A4. Why #53 was faster

For #42 I exclude the severely delayed L2. The last sector of L6 remains contaminated, so its whole-lap mean is less useful.

| Flying measurement | 2344 ABBA | #53 | #42 | #43 |
|---|---:|---:|---:|---:|
| Hairpin entry | 1.060 | **1.040** | 1.083 | 1.059 |
| Hairpin exit | .982 | 1.082 | 1.078 | 1.166 |
| S1 | .825 | **.790** | .850 | .822 |
| S2 | 1.170 | **1.169** | 1.299 | 1.270 |
| **Zone** | 4.038 | **4.080** | 4.310 | 4.316 |
| Long straight | 1.792 | 1.814 | 1.789 | 1.783 |
| Loaded voltage s20–29 | 16.329 | 16.299 | 16.164 | 16.049 |
| Mean wheel s20–29 | 7.85 | 7.85 | 7.89 | 7.84 |
| Motor current s16.9–20 | 29.97 | 29.96 | 29.97 | 29.98 |
| Zone control frequency | 39.7 | 39.9 | 39.8 | 39.7 Hz |

The entire #53 versus #43 flying-lap difference is approximately accounted for by the connected zone.

Battery voltage may affect the motor response during transient braking, and pack condition remains important. The straight acceleration and terminal speeds provide little support for a simple battery-power explanation.

There is also a very consistent run-order effect.

| Run | First two healthy flying zones | Following two |
|---|---:|---:|
| #53 | 3.947 | 4.214 |
| #42 | 4.262 | 4.358 |
| #43 | 4.172 | 4.461 |

The car's cornering performance changes during each run. The available logs cannot separate tyre temperature, surface condition, motor response, adaptation history and trajectory-dependent behavior.

### What made the 9.86 lap?

Compare the first two #53 flying laps with the last two.

| Measurement | Early | Late |
|---|---:|---:|
| Hairpin entry | 1.006 | 1.074 |
| Hairpin exit | .996 | 1.167 |
| S1 | .823 | .758 |
| S2 | 1.122 | 1.215 |
| Connected zone | **3.947** | **4.214** |
| Offset at s8.6 | +.105 m | −.016 m |
| Body yaw rate at s13.5 | +1.96 | +1.63 rad/s |
| Zone path length | 11.52 | 11.82 m |
| Mean zone body speed | 2.92 | 2.80 m/s |

The early laps combine a good inside hairpin trajectory, little time spent near minimum speed, and a strong S2 yaw reversal.

L2 also gains through the loop and finish. L3 gives back approximately 35 ms before entering the hairpin, explaining why its better connected zone does not win the lap.

**The most useful new demonstration for the 5090 is 0024 L3, especially s4.8–16.9.**

## A5. Standing-start comparison

Five actual revolutions, measured from the first positive post-mux command to the fifth return to the same station:

| Run | Starting station | Five revolutions |
|---|---:|---:|
| 2312 | .75 | **51.616** |
| 2344 | 23.83 | 52.097 |
| 0024 | .50 | 52.747 |
| 0027 | 1.05 | 53.722 |
| 0031 | 15.35 | 52.350 |
| 0034 | .56 | 55.874 |

Different starting positions and the disturbed first laps limit this comparison.

An important correction to the interpretation of 0024 L1: the wheels-up checks do not explain all of its lost time. The connected zone alone took 5.241 s, with a maximum publication interval of 188 ms. Raw LiDAR reaches the modeled footprint around s7.7–8.0 before the first hairpin shaper intervention.

Keep fast release. The actual handover result remains valuable. We still need a clean, properly placed five-lap #53 demonstration.

---

# B. Is the shaper responsible for the x≈15 sliding?

## B1. Verification of the intervention count

I matched each shaper timestamp to its localization scan, applied the reference correction, selected s4.8–16.9 and required an empty `h2h_cap`.

| Run | Eligible commands | Raised | Fraction | Mean increase when raised | Maximum |
|---|---:|---:|---:|---:|---:|
| 0024 | 944 | 86 | **9.1%** | .123 | .512 |
| 0027 | 943 | 108 | **11.5%** | .139 | .925 |
| 0031 | 953 | 90 | **9.4%** | .120 | .292 |
| 0034 | 793 | 134 | **16.9%** | .236 | .896 |

Your quick count is substantially correct. The large maximum increases are mostly associated with the disturbed early laps and #47.

For a cleaner comparison, I selected the twelve healthy, complete flying-zone traversals of #53, #42 and #43, excluding 0027 L2. I assigned each command to the reconstructed vehicle station at publication.

| Physical station | Commands | Raised | Sum of increases |
|---|---:|---:|---:|
| 4.8–10.5 | 977 | **0** | 0 |
| 10.5–11 | 58 | 1 | .003 |
| 11–12.5 | 228 | **103** | 15.579 |
| 12.5–13.5 | 163 | 0 | 0 |
| 13.5–14 | 78 | 13 | 1.012 |
| 14–15.5 | 330 | **85** | 6.558 |
| 15.5–16.9 | 189 | 0 | 0 |
| **Total** | **2,023** | **202** | **23.152** |

Mean increase on affected commands is .115 m/s, maximum .350 m/s.

This is the strongest evidence against blaming all of the hairpin sliding on the shaper. On those twelve passes it is essentially inactive until S1.

The shaper changes **45% of the commands in s11–12.5**. A downstream effect on S2 remains very plausible.

## B2. Vehicle traces with and without shaping

P37 below includes 15 complete flying passes from 2344, 2347 and 2350, excluding the initially disturbed 2344 lap, the fault lap, and the compromised final 2350 flying pass.

The clearance estimate uses robust adjacent raw LiDAR returns against the r188 oriented footprint. It is a separate measurement from center-to-wall map distance.

| Measurement | P37 unshaped | P38 healthy #53/#42/#43 | #47 |
|---|---:|---:|---:|
| Zone time | 4.090 | 4.236 | 4.812 |
| Wheel at S1 entry | 3.188 | 3.051 | 3.116 |
| Estimated body speed at S1 entry | 3.564 | 3.413 | 3.382 |
| Lateral error at S1 entry | −.177 | −.209 | −.031 |
| Yaw rate at S1 entry | −2.38 | −2.33 | −2.43 |
| Minimum S1-area clearance | .137 | .141 | .237 |
| Wheel at S2 entry | 3.046 | 2.994 | 3.062 |
| Body speed at S2 entry | 3.006 | 2.980 | 3.003 |
| Lateral error at S2 entry | +.055 | +.031 | −.094 |
| Yaw rate at S2 entry | +1.79 | +1.74 | +1.55 |
| Minimum S2 clearance | .229 | .239 | .244 |
| Maximum absolute zone lateral error | .192 | .227 | .414 |
| S2 time | 1.198 | 1.246 | 1.449 |

The P38 car is arriving at both S gates at slightly lower wheel speed. Its S1 lateral trajectory is displaced roughly 3 cm farther right. Its S2 rotation is weaker.

The high-speed sliding explanation alone does not fit the aggregate results. The observed trajectory and yaw response matter at least as much.

### Matched loaded-voltage comparison

| Unshaped → shaped | Loaded voltage | Zone | Change |
|---|---|---|---:|
| 2344 → 0024 | 16.329 → 16.299 | 4.038 → 4.080 | +42 ms |
| 2347 → 0027 | 16.171 → 16.164 | 4.106 → 4.310 | +204 ms |
| 2350 → 0031 | 16.033 → 16.049 | 4.140 → 4.316 | +176 ms |

There is a real P38 degradation at comparable loaded voltage. The rule changes, tyre condition and run order remain confounders.

## B3. Per-lap evidence

I define the integrated shaper increase as

\[
J_{\rm shape}=\sum_i (v_{\rm sent,i}-v_{\rm req,i})_+\,\Delta t_{\rm pub,i}.
\]

This has units of metres, representing integrated additional speed command. It is not measured additional travel distance.

| Run / lap | Zone | Raised | \(J_{\rm shape}\) | Max \(|d|\) | Min clearance | S2 entry yaw | Wheel s15 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0024 L2 | 3.970 | 8.2% | .025 | .226 | .128 | 1.95 | 2.48 |
| 0024 L3 | 3.925 | 10.9% | .042 | .206 | .179 | 1.96 | 2.47 |
| 0024 L4 | 4.194 | 10.1% | .039 | .253 | .120 | 1.61 | 2.26 |
| 0024 L5 | 4.233 | 6.5% | .042 | .281 | .108 | 1.66 | 2.36 |
| 0027 L2 | 5.600 | 17.0% | .330 | .546 | .213 | 1.72 | 2.40 |
| 0027 L3 | 4.112 | 9.8% | .030 | .213 | .159 | 1.89 | 2.31 |
| 0027 L4 | 4.411 | 9.7% | .045 | .146 | .186 | 1.74 | 1.93 |
| 0027 L5 | 4.398 | 12.6% | .079 | .200 | .153 | 1.59 | 1.87 |
| 0027 L6 | 4.318 | 11.6% | .073 | .259 | .115 | 1.57 | 1.81 |
| 0031 L1 | 4.128 | 9.1% | .054 | .197 | .148 | 1.98 | 2.40 |
| 0031 L2 | 4.215 | 9.0% | .023 | .199 | .159 | 1.86 | 2.07 |
| 0031 L3 | 4.497 | 11.8% | .072 | .247 | .125 | 1.57 | 1.68 |
| 0031 L4 | 4.425 | 10.2% | .064 | .295 | .112 | 1.48 | 2.07 |

Pearson correlations on the twelve healthy passes:

| Quantity versus \(J_{\rm shape}\) | Correlation |
|---|---:|
| Zone time | **+.68** |
| S2 time | **+.73** |
| S1 time | −.20 |
| Wheel speed at S1 entry | **+.73** |
| Yaw rate at S2 entry | **−.67** |
| Minimum wheel speed in S2 | **−.73** |
| Maximum absolute lateral error | +.24 |
| Minimum clearance | −.27 |
| Estimated p95 absolute body sideslip angle | −.60 |

After subtracting each run's mean, the correlation with zone time is still +.57.

There is another useful result:

- Increases between s11 and 13.5 correlate with S2 time at **+.70**.
- Increases after s13.5 correlate with S2 time at **−.01**.

The hypothesis worth testing is that **the shaper changes the S1 braking sequence, which changes the state entering the steering reversal**. The S2 interventions themselves have little statistical association with S2 time.

However, higher S1 entry speed already predicts more shaper activity. The policy requests stronger braking precisely when it finds itself in a difficult state. This reverse causality prevents assigning the measured loss to the shaper.

The sideslip estimate is reconstructed velocity direction minus vehicle heading. It has appreciable estimation uncertainty. It does not support a simple claim that larger shaper interventions cause more physical sliding.

## B4. Shaper parameter replay

I extracted the actual P38 `vescShape()` implementation and replayed the recorded requests, wheel observations and scan times. The default replay matches the logged output within .01 m/s on 2,018 of the 2,023 healthy zone commands. Five discrepancies come from reconstructed controller state around an onset re-arm.

For this comparison, count material interventions above .01 m/s.

| Setting | Material raises | Sum of increases | Samples with wheel−cmd > .9 | Samples ≥1.0 |
|---|---:|---:|---:|---:|
| Default .7 / .30 s | 196 | 23.75 | 87 | 46 |
| `on_err=.8` | **90** | 8.54 | 90 | 46 |
| `on_err=.9` | 34 | 2.56 | 117 | 49 |
| `on_t=.20` | 85 | 6.82 | 110 | 55 |
| `on_t=.15` | 18 | 1.42 | 127 | 62 |
| `on_t=.10` | 3 | .25 | 127 | 62 |
| `vmax=3.0` | 91 | 8.15 | 117 | 57 |
| `vmax=2.5` | 0 | .02 | 127 | 62 |
| `rate_low=6` | 126 | 15.22 | 98 | 50 |

The short onset timer effectively removes most of the shaper's contribution to solo braking. That is also the region where the historical electrical evidence argues for retaining protection.

**If the lab PC wants one lighter solo setting to test, use `on_err=.80`, with the other parameters unchanged.**

It cuts approximately 54% of the material interventions and 64% of the integrated command increases in this replay. It preserves the .30 m/s onset-step limit and adds no samples above 1.0 m/s deficit in this dataset.

I would limit that experiment to ordinary solo driving, with no recent H2H cap, STOP, restart, stale odometry or recovery.

**I would still freeze at .70 unless the .80 experiment actually improves the car result.** There is no demonstrated solo time benefit from weakening the protection yet.

---

# C. The four VESC cuts

## C1. Exact reconstruction

I used motor telemetry timestamps and actual post-mux `/ackermann_cmd` publication times. Agent and H2H rows were joined through the scan timestamp in `/drive`.

Motor telemetry has a median sampling interval of approximately 20.5 ms.

### Summary

| Event | Last four motor-current samples, A | Simultaneous wheel speeds, m/s | Time since last ≥25 A |
|---|---|---|---:|
| 0024 118.378 | +29.84, +30.24, +13.61, **−12.79** | 1.06, 1.08, .72, .58 | 42 ms |
| 0024 123.093 | +1.90, +1.12, +3.67, **−13.19** | 3.07, 3.07, 2.94, 2.78 | 401 ms |
| 0027 109.861 | +5.64, +10.97, +15.79, **−3.56** | 5.52, 4.70, 3.86, 3.21 | 504 ms |
| 0031 121.276 | −4.47, −5.17, +.11, **−18.01** | 1.69, 1.62, 1.40, 1.42 | 645 ms |

All four remain in fault 4 for 3.02–3.04 seconds.

The recorded motor current is sampled telemetry. The instantaneous electrical transient that tripped the protection is unavailable in these CSVs.

### Fault 1 — 0024, t118.378

This is primarily a **false restart into an occupied forward corridor**.

| Publication t | Opponent ID | Gap | Cap | Wheel used by node | Request | Sent |
|---|---:|---:|---:|---:|---:|---:|
| 117.641 | 17 | 1.746 | 0 | 0 | 0 | 0 |
| 117.677 | 17 | 1.860 | 1.072 | 0 | 0 | 0 |
| 117.756 | 17 | 1.887 | 0 | 0 | 0 | 0 |
| 117.958 | 17 | 1.890 | .300 | 0 | 0 | 0 |
| 117.993 | 17 | 1.874 | 1.095 | 0 | 0 | 0 |
| 118.077 | 17 | 1.852 | 1.059 | 0 | 0 | 0 |
| **118.112** | **18** | **2.231** | **1.606** | 0 | **2.000** | **2.000** |
| 118.278 | 18 | 2.208 | 1.576 | .272 | 2.000 | 2.000 |
| 118.328 | 18 | 2.173 | 1.531 | .947 | .608 | .947 |
| 118.359 | 18 | 2.173 | 1.531 | .947 | .630 | .847 |

The most important detail is the **change from track 17 to track 18**.

The standing-gap minimum was approximately 1.746 m. The new reported gap of 2.231 m exceeds that minimum by .485 m. The node's `h2h_stop_leave_d` threshold is .4 m.

The agent log explicitly records:

> standing hold released after 0.4 s (it moves away)

The same entry identifies the target as static and reports −.18 m/s.

The node then allows the 2 m/s start kick above the cap. The wheel reading remains at .272 for two publications, with an odometry age reaching 101 ms. Steering is −.499 throughout the kick.

At t118.328, the shaper actually commands **exactly the reported wheel speed**. The motor nevertheless faults 50 ms later.

This is unusually direct evidence against relying on `cmd = wheel` as an electrical coast command.

**Fix the false departure detection and kick permission first.** That removes the entire initiating drive pulse from this event.

### Fault 2 — 0024, t123.093

This is a shaper transition problem during sustained following deceleration.

The shaper CSV ends at publication t122.882. I reconstructed the remaining sequence from `ctl`, `/drive`, post-mux commands and the actual shaper code. The replay reproduces the published sequence.

| Publication t | Wheel | Request | Sent | Brake age | Stage |
|---|---:|---:|---:|---:|---|
| 122.712 | 2.630 | 2.525 | 2.525 | .000 | Onset |
| 122.820 | 2.819 | 2.225 | 2.225 | .100 | Onset |
| 122.856 | 2.975 | 2.075 | 2.225 | .150 | Onset limit |
| 122.965 | 3.055 | 1.717 | 2.225 | .247 | Onset limit |
| 122.995 | 3.088 | 1.585 | 2.225 | .280 | Onset limit |
| 123.029 | 3.088 | 1.505 | 2.225 | ≈.300 | Onset limit |
| **123.055** | **3.068** | **1.305** | **1.775** | **.350** | **Mid** |
| **123.074** | **3.068** | **1.082** | **1.505** | **.380** | **Mid** |

Two defects combine:

1. `min(base, wheel - on_err)` leaves the command at 2.225 even as wheel speed increases. The effective deficit reaches .863 m/s during the nominal .7 onset protection.
2. Once the onset timer expires, the 9 m/s² mid-speed rate permits a .45 m/s step, followed by .27 m/s. The .30-per-message protection has ended.

The first command after the plateau is particularly concerning.

There is also an opponent ID change, 19 → 20 at t122.627, while the speed estimate falls from approximately 1.99 to 1.23 m/s.

The controller has accumulated a substantial difference between requested and transmitted speed. It then catches up abruptly while the gap is shrinking.

### Fault 3 — 0027, t109.861

This is a late obstacle-detection and high-speed brake-demand problem.

| Publication t | State | Gap | Node wheel | Post-mux command |
|---|---|---:|---:|---:|
| 109.700 | GB, tentative track 9 | ≈2.31 | 5.532 | 4.981 |
| 109.749 | GB | — | 5.350 | 5.282 |
| **109.793** | **TRAIL** | **1.822** | **5.428** | **1.009** |
| 109.826 | TRAIL STOP | 1.814 | 5.428 | .829 |
| 109.848 | TRAIL STOP | 1.455 | 4.698 | .559 |
| 109.861 | Fault | — | — | — |

The first confirmed opponent was at 1.822 m. A tentative detection was already available 93 ms earlier.

The actual initiating command step is **5.282 → 1.009**, a 4.273 m/s reduction.

The shaper's `stage` column is empty throughout these three braking commands. The node wheel speed exceeds `vesc_shape_vmax=4.5`.

At 5.43 m/s, braking at 4 m/s² requires roughly 3.69 m even with zero reaction delay. Adding .25 s reaction time gives about 5.04 m before any desired final separation.

There is no physically credible way to guarantee stopping behind a stationary target first confirmed at 1.82 m using the configured braking model.

A .3 s coast would consume another 1.63 m at the initial speed.

**This case requires earlier recognition, earlier speed management or a visibility-based approach-speed ceiling.** A low-speed shaper cannot resolve it.

### Fault 4 — 0031, t121.276

This is a failure during an established braking maneuver.

| Publication t | Wheel | Request | Sent | Brake age | Stage |
|---|---:|---:|---:|---:|---|
| 120.891 | 2.847 | 1.810 | 1.847 | .179 | Urgent |
| 120.980 | 2.657 | 1.600 | 1.657 | .249 | Urgent |
| 121.018 | 2.546 | 1.447 | 1.546 | .300 | Urgent |
| 121.079 | 2.308 | .921 | 1.308 | .349 | Urgent |
| 121.164 | 1.998 | .621 | 1.008 | .449 | Urgent |
| 121.199 | 1.998 | .611 | .998 | .479 | Urgent |
| 121.238 | 1.678 | .539 | .698 | .529 | Urgent |
| 121.269 | 1.678 | .569 | .638 | .549 | Low |

The current is already negative through most of the preceding .4 s.

The target ID changed from 7 to 15 at t120.634. Track 15 became invisible around t121.079. Its predicted gap subsequently fell to approximately 1.37 m.

The shaper is spending much of the maneuver at approximately 1 m/s below the node wheel reading. It reaches the .30 step limit repeatedly.

This event directly falsifies the hypothesis that preventing the first drive-to-brake reversal is sufficient.

---

## C2. All 12/16 and 12/17 faults

I scanned all 45 extracted 12/16 motor logs and the four P38 motor logs. There are **38 distinct fault-4 onsets** across 18 runs.

For classification, `T` means a TRAIL observation within the preceding .30 s, including mixed STOP and policy cases. `P` means no such observation. A few early runs have invalid localization and no usable H2H mode, so this is an encounter classification, with some source attribution uncertainty.

| Run | Fault times | T | P |
|---|---|---:|---:|
| 0107 | 101.497 | 0 | 1 |
| 0127 | 58.216, 65.599, 76.817, 101.698, 116.539, 134.677 | 0 | 6 |
| 0134 | 103.136, 160.805, 169.060, 189.013, 201.765, 212.282 | 5 | 1 |
| 1342 | 146.720 | 0 | 1 |
| 1458 | 45.475 | 0 | 1 |
| 1518 | 161.455 | 0 | 1 |
| 1714 | 95.753 | 1 | 0 |
| 1718 | 90.864, 130.307 | 1 | 1 |
| 1802 | 66.521 | 0 | 1 |
| 1940 | 467.792, 493.109 | 2 | 0 |
| 2002 | 198.640 | 1 | 0 |
| 2018 | 124.066 | 1 | 0 |
| 2046 | 198.232, 208.572, 213.308, 218.517 | 4 | 0 |
| 2204 | 56.066, 105.625, 119.264, 124.128, 142.808 | 5 | 0 |
| 2347 | 55.441 | 0 | 1 |
| 0024 | 118.378, 123.093 | 2 | 0 |
| 0027 | 109.861 | 1 | 0 |
| 0031 | 121.276 | 1 | 0 |
| **Total** | | **24** | **14** |

The 2018 event includes a brief TRAIL clamp immediately before the GB return. The 2204 first fault includes a lower policy request during a TRAIL encounter, as established in r186.

### Wheel-speed distribution

| Wheel speed at first fault sample | Faults |
|---|---:|
| 0–1 m/s | 5 |
| 1–2 | 9 |
| 2–3 | **22** |
| 3–4 | 1 |
| 4–5 | 1 |
| ≥5 | 0 |

36/38 appear below 3 m/s at the fault sample. However, **eight have wheel speeds above 4 m/s during the preceding .30 s**.

A speed-window rule must account for a brake that starts at higher speed and continues through the low-speed region.

### Current evidence

| Measurement | Faults satisfying it |
|---|---:|
| Immediately preceding current positive | 20/38 |
| Immediately preceding current ≥10 A | 5/38 |
| Immediately preceding current ≥25 A | **1/38** |
| At least one ≥25 A sample in preceding 100 ms | **3/38** |
| At least one ≥25 A sample in preceding 300 ms | 7/38 |
| At least one braking sample below −2 A in preceding 100 ms | **24/38** |

The median immediately preceding current is −1.98 A for the P group and +1.87 A for the T group.

A positive-current prerequisite would leave a substantial number of historical faults outside the intended protection.

### Depth below the wheel is still important

For each eligible motor sample, I found the maximum positive deficit between the most recent available sensor wheel speed and the post-mux command, considering commands 15–100 ms before that sample.

I compared all 38 fault onsets with the corresponding nonfault telemetry opportunities across the same logs.

| Maximum preceding deficit | Eligible telemetry samples | Faults | Faults per 10,000 samples |
|---|---:|---:|---:|
| <.05 m/s | 63,742 | 3 | .47 |
| .05–.30 | 18,201 | 2 | 1.10 |
| .30–.70 | 27,694 | 2 | .72 |
| .70–1.00 | 14,383 | 14 | **9.73** |
| 1.00–1.50 | 5,168 | 10 | **19.35** |
| 1.50–2.00 | 513 | 6 | **116.96** |
| ≥2.00 | 399 | 1 | 25.06 |

Eligible samples have a previously healthy controller, preceding wheel speed .15–5 m/s and a sensor interval below 65 ms. These are overlapping telemetry opportunities, so the rates should not be interpreted as independent brake-event probabilities.

The association becomes stronger when recent drive current is included.

| Deficit | Peak preceding 100 ms current | Faults / samples | Per 10,000 |
|---|---|---:|---:|
| <.70 | <10 A | 4 / 39,728 | 1.01 |
| <.70 | ≥10 A | 3 / 69,909 | .43 |
| ≥.70 | <10 A | 23 / 19,763 | 11.64 |
| ≥.70 | ≥10 A | 8 / 700 | **114.29** |

**My diagnosis is a combination of low-speed electrical vulnerability, braking demand and recent motor state.** A substantial deficit after recent drive current is particularly dangerous. Current reversal alone is an incomplete explanation.

There are also two instructive counterexamples:

- **1940 t493.109:** +29.69 → −7.06 A while the last command is still 3.411 m/s, above a wheel speed near 2.25 m/s.
- **2046 t218.517:** a 2.0 m/s restart kick ends at .96 m/s while the wheel speed is still below that command. Fault follows anyway.

The controller's internal state and motor response matter. The existing repository's `vesc/README.md` also documents historical bench faults with small direct braking-current commands.

Do not change the VESC protection limits.

## C3. Testing the proposed coast interval

I tested the following candidate against the recorded post-mux stream:

- Latest motor observation no older than 60 ms.
- Wheel speed .15–4 m/s.
- Requested command below wheel speed by more than .05 m/s.
- A prior qualifying positive-current sample.
- On entry, command wheel speed for \(X\) seconds while the braking request persists.
- Subsequently limit the downward command ramp to 3 m/s², bounded by the observed wheel speed and the requested speed.
- Reset when the braking request ends.

The replay counts a fault as **intercepted** if a command changes by more than .001 m/s between 100 and 15 ms before the fault.

This is deliberately generous. Intercepting a command does not establish that the electrical fault would disappear.

| Current qualification | X | Faults intercepted | Healthy solo zone commands changed |
|---|---:|---:|---:|
| ≥10 A in prior .10 s | 0 | 21/38 | 364/2,023 |
| Same | .05 s | 22/38 | 435/2,023 |
| Same | .10 s | 22/38 | 447/2,023 |
| Same | .30 s | 22/38 | 477/2,023 |
| Any positive in prior .30 s | 0 | 32/38 | 663/2,023 |
| Same | .05 s | **33/38** | **748/2,023** |
| Same | .10 s | 33/38 | 760/2,023 |
| Same | .30 s | 33/38 | 800/2,023 |

The broader .05 s candidate triggers 43 times across the twelve healthy solo passes. It changes 37% of the zone commands and acts on every lap.

Increasing X to .30 s provides no additional coverage under this metric.

### Individual recent-fault replay

Broad qualification, X=.05 s and 3 m/s² following ramp:

| Fault | Recorded commands in assessment window | Replay |
|---|---|---|
| 2204 56.066 | 2.010 | 2.928 |
| 2204 105.625 | 1.362 → .462 | 2.125 → 1.817 |
| 2204 119.264 | 1.047 → .807 | 1.116 → .988 |
| 2204 124.128 | 1.652 → .954 | 2.903 → 2.702 |
| 2204 142.808 | .700 → .611 | .700 → .670 |
| 2347 55.441 | 3.102 → 2.382 | 3.102 → 3.126 |
| 0024 118.378 | 2.000 → .947 → .847 | 2.000 → 1.058 → .847 |
| 0024 123.093 | 2.225 → 1.775 → 1.505 | 2.225 → 2.144 → 2.090 |
| 0027 109.861 | 1.009 → .829 | **Unchanged** |
| 0031 121.276 | .998 → .698 | 1.511 → 1.400 |

The five missed historical events are:

- 0134 t160.805
- 1940 t493.109
- 2018 t124.066
- 2046 t218.517
- 0027 t109.861

Expanding the assessment window to 250 ms captures the 0134 event. The other four remain.

The #42 event only becomes eligible for the low-speed rule approximately **13 ms before the first fault record**, which is too late to rely upon.

### Does commanding wheel speed produce zero current?

I checked 2,300 low-speed post-mux commands within .05 m/s of the latest sensor wheel speed, with a subsequent valid current observation 20–45 ms later and no intervening command.

| Current measurement | Value |
|---|---:|
| 10th percentile | +1.55 A |
| Median | **+6.27 A** |
| 90th percentile | +18.05 A |
| Fraction within ±2 A | **11.4%** |

The speed request and actual motor current can remain substantially different because of control dynamics, sampling and prior motor state.

**There is no defensible positive X that I can recommend as an all-fault solution. My race setting for the additional coast delay is X=0.**

The proposed broad coast rule would additionally increase stopping distance in precisely the situations where the car already detects an obstacle too late.

The existing `agent_node.py` also has no direct motor-current subscriber in the P38 build. Implementing current-qualified protection would require an additional reliable and timestamped telemetry input.

## C4. Minimal shaper change worth testing

I would address the timer-expiry discontinuity before attempting a new current-based controller.

In `vescShape`, retain the .30 m/s per-message step constraint after the onset period, in the ordinary mid/low braking branch.

Conceptually:

```python
lim = base - rate * dt if rate > 0 else -1e9

# Keep the step bound after onset expires.
lim = max(lim, base - 0.30)

if onset:
    lim = max(lim, min(base, wheel - 0.70))
```

Keep the existing independently assessed emergency path and crawl handling. A real deployment must also avoid sustaining a positive command from stale wheel data.

On the reconstructed second 0024 fault:

| t | Original | Persistent .30 step |
|---|---:|---:|
| 123.029 | 2.225 | 2.225 |
| 123.055 | 1.775 | **1.925** |
| 123.074 | 1.505 | **1.655** |
| 123.099 | 1.445 | 1.595 |

This modification changes **zero of the 2,023 healthy solo-zone commands** in the direct A/B code replay.

It addresses a specific failure mechanism with little demonstrated solo cost. It does not resolve the other three P38 events, and it must pass an obstacle stopping-distance test before promotion.

---

# D. Why #47 failed

## D1. Actual controller participation

The `[hsc] pass` counter is unreliable as a physical lap counter. The station sometimes jumps backward across the window boundary and creates multiple short or zero-duration passes on one lap.

Grouping by actual physical traversal gives:

| 0034 lap | Controller steps | Main handback | Reconstructed zone |
|---|---:|---|---:|
| L1 | 0 | Standing | 5.037 |
| L2 | 5 | Stale scan, 61 ms | 4.836 |
| L3 | 10 | s7.19, ed −.17 m | 4.720 |
| L4 | **0** | Entry rejected | 4.766 |
| L5 | 10 | s7.09, ed −.13 m | 5.001 |
| L6 | 1 | Station 4.48 → 4.34, ed −.15 m | 4.737 |

The subsequent partial lap includes additional one-step and eight-step engagements and a 68 ms stale-scan handback.

The complete flying laps contain approximately 558 zone publications. Only **26 controller steps** occurred across them, all near the beginning of the hairpin.

The controller never drove the intended connected S1/S2 maneuver.

## D2. The major computational problem

`hscPose()` is still called in `trackPreview()` throughout its localization window, including after a handback. It constructs and aligns a dense scan against the map every time the localization input is valid.

The latch in `hscStep()` prevents additional controller output. It does not stop this expensive alignment work.

Measured steady-state timing:

| Measurement | #53 zone | #47 zone | #47 outside zone, s20–40 |
|---|---:|---:|---:|
| Median publication interval | 24.5 ms | **41.9 ms** | 24.2 ms |
| Median scan age | 15.7 | **48.0** | 16.1 |
| Scan age p95 | 24.0 | **72.7** | 25.8 |
| Median odometry age | 21.1 | **55.7** | 21.3 |
| Median preview computation | 2.2 | **22.0** | 2.4 |
| Preview computation p95 | 4.2 | **40.9** | 5.5 |
| Median callback duration | 14.8 | **36.0** | 14.8 |
| Policy computation | 8.2 | 9.1 | 8.2 |
| Control frequency | 39.9 Hz | **23.2 Hz** | ≈40 Hz |

This is a large, localized computational regression.

The #47 policy continues to drive with the degraded callback frequency after handback. That explains how a controller active for only a handful of steps can damage the rest of the lap.

At 5 m/s, an extra 32 ms of observation age represents 16 cm of travel.

The 60 ms stale-scan abort is functioning as intended. Raising it would conceal the timing problem.

## D3. Is the table in the wrong coordinate frame?

I compared the actual #47 YAML against Table C in r188.

- All 78 rows match.
- All seven fields match numerically.
- The same closed raceline is used.
- The implementation uses a .13 m physical laser offset.
- It applies the −.04 m correction once after reconstructing `base_link`.

The frame convention is correct.

I replayed the node's actual `Detector._align`, `hscLine` and `hscProject` on 0034 and 2312 scans. I also compared the results with the independent reconstructed trajectory.

### Actual trajectory relative to C

Median lateral error in metres, actual minus table:

| Station | 2312 flying | 0024 flying | 0034 flying |
|---|---:|---:|---:|
| 4.4 | −.040 | +.027 | +.006 |
| 5.4 | −.008 | +.015 | −.001 |
| 6.6 | −.068 | −.006 | **−.118** |
| 7.1 | −.068 | −.012 | **−.164** |
| 8.6 | −.033 | −.026 | **−.308** |
| 11.0 | −.034 | −.094 | +.065 |
| 13.5 | −.067 | −.023 | **−.146** |
| 14.5 | −.150 | −.162 | **−.352** |

The 0034 car starts quite close to the table laterally. The disagreement grows during turn-in.

At s6.6 the reconstructed median heading error relative to C is approximately:

- 2312: −3.4°
- 0024: −1.5°
- 0034: **−7.8°**

At s7.1 the 0034 heading error reaches about −9.3°.

This is genuine trajectory divergence during the turn.

There is also a systematic mismatch between the optimized table and the ordinary production-policy S2 line. Even the good 0024 laps are approximately 16 cm to the right of C at s14.5. C deliberately requests a different line there.

### Magnitude of the reference-point correction

Reprojecting with and without the −.04 m longitudinal correction:

| Region | Median change in lateral error | p95 change |
|---|---:|---:|
| 2312 s4–7.3 | .001 m | .004 m |
| 0034 s4–7.3 | .002 m | .005 m |
| 0034 s7.3–9.5 | .005 m | .024 m |
| 0034 s10–13.5 | .003 m | .008 m |

The correction can change heading error by roughly 1–3° in tightly curved parts because the tangent is evaluated at a different station.

It cannot explain the 13–17 cm lateral aborts at the hairpin entry.

### Localization and map effects

The controller's propagated station relative to the independently reconstructed body station shows:

| Region | 2312 median station error | 0034 median station error |
|---|---:|---:|
| s4–6.2 | −.145 m | −.128 m |
| s6.2–7.3 | −.059 m | **−.200 m** |
| s7.3–9.5 | −.051 m | −.047 m |
| s10–13.5 | −.043 m | −.049 m |

For 0034 s4–6.2, the approximate 5th–95th percentile station-error range is **−.56 to +.25 m**.

There are spatially varying alignment errors of several centimetres, especially near S1. I found no evidence for a single rigid map translation that would correct the whole trajectory.

One clear example is physical lap 4, where the reconstructed entry remains near the target while the propagated controller estimates jump from different sides of the entry envelope. The node even logs a backward station jump during L6.

That points to noisy station estimation, timing and continuous-reference disagreement.

## D4. Would unmodified 2312 have passed the controller's gates?

Using the actual Table C, scan alignment and approximate command-time propagation on the six complete 2312 flying laps:

| 2312 lap | Entry eligibility | First geometric abort station |
|---|---|---:|
| L2 | No | — |
| L3 | Yes | 10.16 |
| L4 | Yes | 10.03 |
| L5 | Yes | 6.65 |
| L6 | Yes | 6.91 |
| L7 | No | — |

This is an open-loop tracking-error replay. The recorded 2312 trajectory was generated by 675, so the controller might change its future trajectory if allowed to drive.

Nevertheless, **zero of six existing good policy trajectories satisfy the entire C envelope**.

Using the smoother reconstructed trajectory instead of the online-like alignment still yields no complete eligible traversal. Several reach s12 before departing the envelope, demonstrating that localization error is only part of the problem.

## D5. An additional controller inconsistency

The code clips estimated yaw rate to:

\[
|r| \leq \frac{7}{v}.
\]

It then computes feedback error against the full, unclipped Table C yaw-rate reference.

At the table's nominal speed:

| s | Reference speed | Reference yaw rate | Estimator maximum |
|---|---:|---:|---:|
| 5.8 | 5.27 | 1.69 | 1.33 |
| 6.0 | 5.04 | 1.87 | 1.39 |
| 6.6 | 4.26 | 2.10 | 1.64 |
| 7.0 | 3.72 | 2.41 | 1.88 |
| 16.0 | 3.34 | 2.88 | 2.10 |

Sixteen of the 78 table knots demand a yaw rate above that estimator limit at nominal reference speed.

Even a perfectly tracking car can produce a nonzero feedback error because of this inconsistency. In the first two commissioning passes, the speed command is also multiplied by .85 while the yaw-rate reference is retained.

That deserves correction in a future controller revision.

## D6. A near-contact missed by the controller summaries

Physical lap 4, with **zero active controller steps**, is particularly concerning.

At t92.95–93.15:

- Reconstructed station s8.38–8.57.
- Lateral offset reaches about −.90 m, with increased reconstruction uncertainty near the wall.
- Wheel speed falls from 2.45 to 1.89 m/s.
- The robust raw front-right footprint gap reaches approximately **1.3 cm**.
- Multiple adjacent beams return 17–20 cm from the laser.

The first shaper increase during that hairpin occurs at t93.099, only +.030 m/s, after the closest approach has already begun.

I cannot establish physical contact from the logs alone. This is a serious near-contact signature.

The reported .25–.27 m controller clearance is the minimum during controller engagement. It excludes the remainder of the failed traversal.

**Drop #47 and #48 from today's car schedule.** Do not widen the abort thresholds.

Future work should address the synchronous alignment cost, station continuity, estimator/reference consistency and a measured commissioning trajectory. Table C can remain a research target.

---

# E. The 0024 swerve toward the wall

## E1. The cached spline hypothesis is disproved for this incident

Between t115.564 and 117.51:

- 62 H2H CSV rows.
- 59 valid rows.
- **59/59 valid rows have `path=0`.**
- Three invalid localization rows.
- **Zero changes to the first twelve geometric preview features** between `feat_before` and `feat_after`.

The first actual `path=1` in the entire 0024 run occurs at **t119.726**, after the car stopped and after the first electrical fault.

The r191 cached-spline defect is real. It occurs 103 times later in this run, and also appears in the #42 corner-fault encounter. It did not initiate this swerve.

## E2. What actually happened

| Publication t | Ego s | Ego d | Wheel | Gap | Cap | Path | Steering |
|---|---:|---:|---:|---:|---:|---:|---:|
| 115.529 | 16.47 | +.096 | 4.79 | — | — | 0 | −.356 |
| 115.564 | 16.76 | +.108 | 4.51 | 5.93 | 4.85 | 0 | +.204 |
| 115.827 | 17.79 | +.436 | 4.40 | 4.85 | 4.06 | 0 | −.128 |
| 116.079 | 18.78 | +.393 | 4.30 | 4.14 | 3.66 | 0 | −.036 |
| 116.117 | 19.06 | +.373 | 4.31 | — | — | 0 | +.071 |
| 116.148 | 19.06 | +.373 | 4.31 | 3.92 | 3.46 | 0 | +.210 |
| 116.251 | 19.50 | +.223 | 4.28 | 3.24 | 2.67 | 0 | **+.418** |
| 116.413 | 20.07 | +.127 | 4.02 | 2.70 | 2.14 | 0 | **+.421** |
| 116.597 | 20.67 | +.066 | 3.24 | 2.13 | 1.47 | 0 | **+.491** |
| 116.719 | 21.04 | +.151 | 2.70 | 1.75 | 0 | 0 | −.115 |
| 116.810 | 21.49 | +.342 | 2.27 | 1.32 | 0 | 0 | −.500 |
| 116.891 | 21.64 | +.502 | 1.77 | 1.17 | 0 | 0 | −.500 |
| 117.142 | 21.59 | +.705 | .37 | — | — | 0 | −.500 |
| 117.250 | 21.54 | +.807 | 0 | — | — | 0 | 0 |

The candidate spline repeatedly reports `side=-1`, `spl_valid=0`, `reason=bounds`.

The policy's speed-preview features change dramatically. At t116.251 the original five speed features are approximately:

```text
6.589  7.786  8.000  6.517  4.088
```

After H2H modification:

```text
2.665  2.665  2.665  2.665  2.665
```

At t116.597, all five become 1.472.

The actual geometric features remain unchanged. The policy also sees the obstacle through LiDAR.

### Why the straight steering protection failed

The P38 configuration leaves a gap between its two steering strategies.

- The sector-wide TRAIL Stanley controller is configured for `0:19,24:48`.
- At s19–24 the ordinary slow TRAIL controller begins blending below 3 m/s and reaches full weight below 2.5 m/s.
- The straight steering clamp requires a sufficiently fast-moving opponent and no urgent braking.
- During t116.251–116.597 the opponent velocity is approximately .29 → .04 m/s.
- Urgency is 2 throughout the large positive steering sequence.

Consequently, the steering clamp is ineligible and the slow tracker has not yet taken over.

The car spends roughly .35 s at +.42 to +.49 rad while decelerating. The later full-right correction arrives after substantial leftward yaw has accumulated.

This is consistent with the policy responding to the obstacle and changed speed features, followed by late tracker takeover. A counterfactual policy inference replay would be required to isolate which policy input caused the initial steering decision.

## E3. The physical wall margin was much worse than .35 m

At t117.25, the raw scan has:

- Approximately .11 m directly forward.
- Approximately .09–.10 m over a broad front-left angular interval.
- A reconstructed heading error around +.88 rad, approximately 50°.

These returns intersect the nominal r188 front footprint. The quoted .35 m wall distance should not be used as physical body clearance.

The car appears to be facing very close to the wall when the standing-hold logic later authorizes the 2 m/s kick.

This connects the swerve directly to the first fault.

## E4. Recommended H2H changes

In priority order:

1. **Enforce `path=None` for trail-only operation**, including cached and frozen plans. This remains necessary for other encounters.
2. **Close the s19–24 lateral-control gap.** Test continuous race-line tracking during a confirmed straight obstacle approach, including static obstacles. Blend before large steering has developed.
3. Preserve an independently validated emergency response when a straight-line stop is physically impossible. The previous simulation evidence already warns that indiscriminately clamping every urgent maneuver can increase contact.
4. **Keep a conservative forward-motion envelope through brief invalid localization and target dropouts.** The GB/invalid/TRAIl changes at t116.097–116.251 deserve explicit replay.
5. Reset departure evidence on target-ID changes. A new target's gap cannot be directly compared with the previous target's minimum standing gap.
6. Require fresh, consistent evidence of available forward space before allowing a kick. Check the immediate raw forward footprint even when a mapped wall explains those LiDAR returns.

For the standing-release test, I would require at least several independent, fresh detections spanning approximately .2–.3 s before accepting an apparent departure. The exact persistence should be validated against genuine moving-leader restarts.

---

# F. Ranked race-day actions

## F1. My recommended frozen configuration

| Item | Race choice |
|---|---|
| Base model | **675** |
| Run | **#53** |
| Fast release | ON |
| H2H | ACTIVE |
| Overtaking | Disabled, including cached-path use |
| Hairpin H / V | OFF |
| HSC C / B | OFF |
| S2 speed floor and lead | OFF |
| Grip guard | Shadow until #55 demonstrates benefit |
| Existing brake-onset guard | Keep |
| Final VESC shaper | **ON** |
| Additional coast interval | **0 s** |
| Electrical protection limits | Unchanged |

My explicit shaper settings for the race with the currently demonstrated evidence:

```yaml
vesc_shape: true
vesc_shape_vmax: 4.5
vesc_shape_on_err: 0.70
vesc_shape_on_t: 0.30
vesc_shape_on_rate: 0.0
vesc_shape_step: 0.30
vesc_shape_rate_mid: 9.0
vesc_shape_low_v: 3.0
vesc_shape_rate_low: 3.0
vesc_shape_dt_max: 0.05
vesc_shape_urg_err: 1.0
vesc_shape_crawl_v: 1.0
vesc_shape_crawl_rate: 2.0
vesc_shape_crawl_hold: 0.4
```

This is a risk-based choice. The existing shaper has demonstrated fast solo laps and addresses a genuine historical electrical risk. The P38 H2H failures remain unresolved with these settings alone.

The persistent .30 step change is my first shaper implementation candidate, conditional on successful stopping tests. The .80 solo onset-error setting is the second, conditional on a controlled pace comparison.

## F2. Next car turn

### 1. Repeat #53 with a clean standing start

Fresh pack, straight placement, stable localization and control timing before release.

Require:

- Five actual revolutions without intervention.
- No wall contact.
- No fault 4.
- Healthy zone control frequency near 40 Hz.
- No sustained control collapse similar to 0027 L2.
- Record both raw minimum clearance and the physical sector table.

The first two demonstrated #53 flying laps already provide enough speed to justify this priority.

### 2. Test #55 against #53

The grip guard is more relevant to the demonstrated solo failure mechanisms than another speed floor.

Check where the shadow guard would act before enabling it. In particular, distinguish the inside-wall S1 failure discussed in r190 from outward sliding after a delayed turn-in.

Reject active deployment if it introduces additional low-speed re-braking or degrades the S1-to-S2 reversal.

### 3. Test autonomous marshal recovery early

The race has no manual restart after a marshal placement.

Test at least:

- One ordinary replacement near the starting straight.
- One replacement in the loop.
- One second consecutive replacement.
- One replacement after an H2H stop.
- A legitimate stopped car being moved while the agent already believes it is stationary.

Require automatic reacquisition and movement after the car is safely returned to the ground. Confirm the watchdog actually reports race mode.

### 4. H2H verification immediately after the revised build is available

Use an appropriate test obstacle or a controlled second car, with people outside the vehicle path.

| Test | Critical acceptance criterion |
|---|---|
| Static object on s18–24 | No uncontrolled leftward steering or wall approach |
| Static object held in place | No false restart kick despite ID changes |
| Moving leader slowing to a stop | Zero electrical cuts and adequate stopping clearance |
| Slow stop-and-go following | No repeated 2 m/s kicks through a restrictive cap |
| Last-corner appearance | Earlier recognition or sufficiently conservative approach speed |
| Leader briefly disappears | No immediate unrestricted acceleration |
| Marshal replacement after an encounter | Autonomous departure without stale opponent state |

Run the follower for multiple stop-and-go cycles. A single successful stop is insufficient evidence.

### 5. Only then consider a lighter solo shaper

If healthy #53 passes still show repeatable poor S2 recovery, compare `.70` and `.80` with the same pack condition and a balanced in-run sequence.

Measure:

- S1 entry speed and yaw.
- Yaw reversal station.
- S2 minimum speed.
- s11–16.9 and s4.8–16.9 time.
- Minimum raw footprint clearance.
- Wheel-command deficit distribution.
- Faults.

I would require at least a repeatable 40–50 ms connected-zone gain without reduced clearance before accepting an electrical-risk trade.

## F3. After the 10:00 remap

Revalidate the actual deployed course, localization map, H2H corridor and race recovery map together. Reproject any station-specific guard windows.

The r188 Table C disagreement is another reason to avoid carrying tightly fitted controllers through a remap without recommissioning.

Do the first full five-lap run and at least one marshal-recovery verification on the new map well before 13:00.

## F4. Instructions to the RTX 5090 agent

The most useful additional work is a replay comparison of three cases.

**Case 1 — Fast versus slow solo S2**

Use 0024 L2/L3 as positive examples and 0027 L4/L5, 0031 L3/L4 as weaker-response examples. Compare measured steering reversal, yaw buildup, s14–15.5 minimum speed and shaper state.

**Case 2 — The actual swerve**

Initialize before t115.5 and reproduce the recorded target, localization dropouts and policy inputs. Compare:

- Actual behavior.
- Trail-only path suppression.
- Continuous straight TRAIL tracking.
- Frozen geometric preview with recorded speed-feature changes.
- Recorded LiDAR with unchanged speed-preview features.

The first two should be identical before the incident if the replay is faithful. That is an excellent regression test for the simulator.

**Case 3 — Electrical replay**

Replay all four P38 command sequences and the 38 historical pre-fault windows. A simulator without an identified electrical model should report command changes, wheel deficits, current-proxy exposure and stopping distance separately. It cannot certify elimination of ABS-over-current faults.

---

# Final judgment

The car has demonstrated enough raw flying speed. The remaining opportunity is repeatability.

The fastest two #53 flying laps average 9.952 s on physical gates. Even retaining that pace for four flying laps saves roughly one second against the weaker P38 configurations. One electrical cut costs approximately three seconds of motor availability. A collision and marshal placement can cost considerably more.

My priorities before freeze are therefore:

1. **Eliminate the false restart and obstacle-induced swerve.**
2. **Demonstrate autonomous marshal recovery.**
3. **Verify slow following and stopping without electrical cuts.**
4. **Establish a clean five-lap #53 result on the remapped course.**
5. Optimize the solo shaper only if the preceding tests leave enough time.

The evidence supports retaining #53 and dropping #47/#48. It does not support a blanket 0.3-second coast, disabling solo electrical protection, or attributing the 0024 swerve to the cached spline.

All analysis was read-only. The parameter comparisons are recorded-input replays, and the trajectory estimates carry scan-registration uncertainty. No hardware fault-prevention claim has been validated on the car.