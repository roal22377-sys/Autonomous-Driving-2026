# Round 165 — The car enters too fast on the ground

I independently reproduced the eight-lap comparison, estimated motion from raw LiDAR scans, fitted dynamics and ran 437 closed-loop simulations.

**First correction: s8–9.5 is a left hairpin.** The −57 cm offset means the car runs wide.

## 1. Real grip and braking

I used deskewed scan-pair point-to-line matching over 75 ms, corrected for laser displacement, and calculated lateral acceleration from ground velocity and course direction, including sideslip.

Observed 95th-percentile lateral acceleration in m/s², with braking defined as longitudinal acceleration below −2 m/s².

| Ground speed | Left braking | Left other | Right braking | Right other |
|---|---:|---:|---:|---:|
| 1–2 | 5.0 | 4.2 | 6.3 | 4.5 |
| 2–3 | 8.9 | 8.0 | 9.0 | 6.0 |
| 3–5 | 8.0 | 7.6 | 8.6 | 7.8 |
| 5–9 | 6.5 | 5.5 | 7.9 | 7.7 |

These are empirical envelopes. High-speed right braking has only 32 samples.

Median combined acceleration `(longitudinal, lateral)`:

- s6–7.5 — (−6.19, +5.97)
- s7.5–8 — (−4.34, +6.25)
- s8–9.5 — (−0.20, +3.17)

**The entry-speed premise reverses with scan odometry.**

| Station | Ground | Wheel odometry | Sim |
|---|---:|---:|---:|
| s6 | 5.92 | 4.55 | 5.45 |
| s8 | 3.08 | 2.05 | 2.24 |

Rear-wheel underspeed and timing conceal excessive entry speed.

The dominant limitation appears to be braking-dependent front response. Removing that dependence increased 300 ms yaw prediction RMSE from 2.24° to 3.56°. Reverting inertia and delay increased it to 2.50°. Tyre and steering-actuator effects remain confounded.

The guard is secondary. Its −3 slew signature occurred on 0/54 commands at s6–7. Disabling both guards in simulation changed the hairpin from 1.15 to 1.18 s.

## 2. Physics fit

My nonlinear candidate uses:

- Scales `(μ, Csf, Csr, Iz)` = `(1.365, 0.590, 1.088, 3.395)`
- Steering/speed delay 100/50 ms, locks L/R 0.448/0.474 rad, drag 0.492
- `q = clip((|δ|−0.20)/0.20,0,1)`
- `a_brake = 5.99−2.32q`
- Left Csf multiplier `1−0.214q` under braking, `1+0.104q` otherwise.

With separate wheel-speed observation and corrected guard timing, held-out 1331 half-second speed/yaw RMSE improved from 0.322 m/s and 4.40° to 0.191 m/s and 2.85°.

Closed-loop 437 achieved 11.08 s, 15/24 five-lap finishes.

| Section | Real time/offset | Fit time/offset |
|---|---:|---:|
| 8–9.5 | 1.355/−57 | 1.150/−43 |
| 14–16 | 1.104/−43 | 1.075/−19 |
| 33–37 | 1.158/−30 | 0.975/−22 |
| 44.5–end | 0.656/0 | 0.551/+9 |

**No tested set meets both tolerances.** At y=2.11 m, measured loop width is 1.85 m in 1335 and 1.84 m in 1331 versus 1.60 m simulated. Replaying scan-fitted trajectories triggers simulated loop collisions on all eight laps. Correct geometry and localization before further grip fitting.

## 3. Policy

- **Hairpin:** Brake about 1 m earlier. Target ground speeds 4.8–5.0 at s6 and 2.2–2.5 at s8. Use a later apex.
- **S:** Advance steering reversal near s12.3 and preserve 2.2–2.4 m/s through s15.
- **Loop:** Begin braking before s28, reach 4.0–4.2 at s33, tighten the s34–35 line.

Testing these changes produced 10.85 s and 24/24 finishes, or 10.94 s and 14/16 under additional localization bias.

**Expected real lap: 11.0–11.3 s.** The best measured sector combination gives 10.91 s. I see insufficient evidence for 10.2 s.