# Round 159 — Independent verification

**Train from 188. Drive 407 first at 13:00. Use CARN for training and retain CB2 as a separate evaluation.**

## 1. Inertia and delay

I independently reconstructed trajectories from raw scans, commands and odometry. I fitted 512 windows from 2140/2237/2345 and tested 339 windows from 0029/0115.

| Model | Held-out 0.3 s yaw RMSE |
|---|---:|
| CB1 | 4.75° |
| CB2, four-tick delay | 4.46° |
| Refit, inertia fixed ×1 | 4.07° |
| Refit, inertia fixed ×3.4 | 3.55° |
| Unconstrained refit | 3.48° |

At μ=1.05, my fit gives **×4.23 inertia (0.199 kg·m²), 107.6 ms delay**, steering rate 4.37, Csf 3.76, Csr 6.53. At μ=0.75, inertia falls to ×3.33 and delay rises to 113.7 ms.

High confidence that effective inertia is substantially larger. Moderate confidence in its precise magnitude because tyre stiffness, friction and actuator dynamics compensate for each other.

Starting from CARFIT, reverting steering rate to 2.65 worsens RMSE from 3.55° to 3.83°, reverting Csr to 5.456 gives 3.80°. Reducing left gain to 1.05 gives 3.52°. Keep the fitted rate and rear stiffness together. Left gain 1.089 is weakly identified.

## 2. Recomputed periodic optimum

40 Hz periodic multiple shooting, fractional 110 ms delay, original guards, independently replayed with full rectangular clearance checks.

**Recommended flying lap 10.225 s**, limiting |β|≤0.20 rad. Minimum clearances globally/S-exit/37.5–41 are 15.02/20.06/20.02 cm.

Unrestricted optimization reaches 9.950 s with 38.5° sideslip. I would exclude this trajectory from teaching.

| Sector (m) | 193@13M CB2 | Optimum |
|---|---:|---:|
| 0–6 | .918 | .829 |
| 6–9.5 | 1.350 | 1.286 |
| 9.5–12.5 | 1.185 | 1.048 |
| 12.5–16 | 1.515 | 1.300 |
| 16–28 | 1.796 | 1.802 |
| 28–33 | .874 | .801 |
| 33–37 | 1.049 | .926 |
| 37–41 | .960 | 1.046 |
| 41–47.705 | 1.297 | 1.188 |
| **Lap** | **10.942** | **10.225** |

Complete integer offsets, centimetres, positive left.

```text
 0–7    -8 -5 -4 -6 -7 -8 -8 -11
 8–15  -13  9  3 -13 -12 -4 11 11
16–23    5  3  5  4  2 -1 -4 -4
24–31   -3 -3 -5 -4  1  7 10 10
32–39    3 -5  1 15 16  2 -17 -19
40–47   -6  0 -5 -2 -2 -6 -10 -10
```

The material r157 change is s38–42. At s39, target −19 cm versus previous −10 and policy +0.4.

Changing tyres and servo to CARFIT while retaining ×3.4/110 ms yields **9.375 s**. Teacher geometry is calibration-sensitive.

## 3. Training

Use CARN with these ranges/nominals.

| Parameter | Range | Nominal |
|---|---|---:|
| Inertia × | 3.0–4.6 | 3.904 |
| Delay ms | 95–120 | 107 |
| μ scale | 1.33–1.47 | 1.40 |
| Csf scale | .66–.75 | .7024 |
| Csr scale | 1.06–1.26 | 1.1607 |

Keep CARN gains, locks and rate 3.618. Set `hard_prob=0`, `proc_noise=0.05,0.01,0.03,0.10,0.20`.

I counted 1,721 missed commands in 14,926 moving ticks (11.53%), only one consecutive pair. Use hold probability .13 after delivery, zero after a hold. **Freeze φ history too.** Reserve 17% IID for stress testing.

## 4. Decisions

My independent five-lap CARFIT simulations with matched starts and frozen history gave:

| Model | Finished | Median s37.5–41 left gap |
|---|---:|---:|
| 407 | 15/16 | 16.3 cm |
| 188 | 15/16 | 7.3 cm |
| 192 | 10/16 | 6.6 cm |
| 193 | 6/16 | 5.4 cm |

**5060:** 188@24M, `lr=lr_max=1e-5`, `lr_min=2e-6`, 25M steps, evaluate halfway.

**13:00:** 407@19M `_vg`, guarded solo long route first. Watch S exit, s1 and s39.