## R180 verdict — partially confirmed

**The speed-response mismatch is real. Excessive cornering drag alone does not explain it.**

The original comparison mixes car wheel odometry with simulated body speed. I independently estimated body speed using LiDAR scan-to-scan ICP across all three runs, excluding the fault interval.

| Median acceleration, m/s² | Car odom | Car LiDAR | Sim body |
|---|---:|---:|---:|
| Full lock, error ±0.3 | +0.35 | −0.64 | −0.63 |
| Full lock, error +0.3–1.0 | +3.35 | +2.80 | +1.96 |
| Hairpin deficit 0.5–1.0 | −4.94 | −4.15 | −3.69 |

Each column uses its own speed for binning. LiDAR timing uncertainty of ±15 ms moves the first result between −0.21 and −1.01.

- Sim uses clipped proportional control, gain 3.9/s, nominal delay 25 ms, no integral or derivative. Actual median drag in the near-zero-error lock bin is **0.24 m/s²**.
- VESC uses PID 0.006/0.006/0.00015. Measured command-to-current lag is 13–17 ms. Lag correction reduces car near-zero-error acceleration to +0.10.
- The simulator's braking-slip observation model substantially distorts the comparison.

## Experimental fit

Fitted 1709/1742, checked 1802. Mean absolute error across nine populated wheel-acceleration bins improved **1.49 → 0.40 m/s²**. LiDAR body acceleration error improved 0.88 → 0.64. Removing drag alone worsened body error to 1.19.

| `sim2real` parameter | Fixed value |
|---|---:|
| speed_gain | 4.94 |
| speed_delay | 0.025 |
| a_max | 2.97 |
| a_brake | 7.41 |
| slip_brake | 0.017 |
| slip_drive | 0.011 |

**Training:** `--set corner_drag=0.0 sim_override=/tmp/r180fit/train.yaml`

**Real node:** `SIM_CFG=/tmp/r180fit/node.yaml R180_DRAG=0 python /tmp/r180fit/node_sim.py --phys car` with existing 622 arguments.

The original harness hard-codes drag. Both temporary YAMLs include ranges and nominals. These are effective low-speed fits, unsuitable as established physical limits.

## PPO recommendation

**Test a short continuation, with modest expectations.** Two paired CPU seeds with frozen 622 improved sector full-lock braking-share agreement from 9% to 52% (car 53%), while sector time changed **4.55 → 4.59 s**. Across 18 car laps, minimum apex speed strongly predicted sector time (Spearman −0.87), entry speed weakly (−0.15).

Fault reduction remains unproven. The sole fault followed a 1.77 m/s command drop in 0.30 s. Retain abrupt-braking penalties and guards.

[Fit results]( /tmp/r180fit/1802_bins.csv) · [Paired runs](/tmp/r180fit/paired.csv). No repository edits.
