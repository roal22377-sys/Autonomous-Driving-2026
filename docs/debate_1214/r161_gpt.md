# Round 161 — Test 407 → 198

**198 shows no extreme-drift exploit. Its main unvalidated advantage is braking while cornering.** I reproduced 64/64 finishes and 10.269 s flying laps using the supplied evaluator settings.

## 1. Where I distrust 198

I independently reconstructed motion from LiDAR scan pairs across the five logs, excluding the scrape and stopping laps. I compared 25 real flying laps against 256 simulated flying laps using matched 150 ms motion estimates.

| Section (m) | Measurement | Car p95 | 198 p95 |
|---|---|---:|---:|
| 6–7.5 | Deceleration, m/s² | 4.82 | **7.15** |
| 6–7.5 | Yaw rate, rad/s | 2.01 | 2.33 |
| 9.5–12.5 | Yaw rate, rad/s | 2.69 | 2.50 |
| 16–19 | Yaw rate, rad/s | 0.75 | **1.73** |
| 30–33 | Absolute sideslip | 4.74° | **7.75°** |
| 30–33 | Lateral acceleration, m/s² | 7.75 | **9.24** |
| 33–37.5 | Absolute sideslip | 3.94° | 5.89° |
| 37.5–41 | Speed, m/s | 4.57 | 5.06 |
| 41–47.7 | Lateral acceleration, m/s² | 8.90 | 8.19 |

**Highest concern is s6–7.5.** Simultaneous deceleration above 5 and lateral acceleration above 7 m/s² persisted for three consecutive samples in 254/256 simulated laps and 0/25 real laps. Replaying identical states without `CORNER_DRAG` removes a median 1.65 m/s² of deceleration there.

Maximum simulated sideslip was 10.12°. Steering reversal magnitude is broadly supported, although the final reversal happens earlier and faster, s40.31 at 4.69 m/s versus s40.83 at 4.04.

## 2. Model and cap

196 shares the braking dependency. With actual `_vg` braking settings, isolated command losses and frozen adaptation history, both finished 23/24 four-lap trials. Fifth-percentile body clearance at s37.5–41 favored 198, **12.6 versus 9.3 cm**, although s6–9.5 favored 196, 8.4 versus 6.7 cm.

Use 6 m/s for commissioning only. Both policies trained with randomized caps in 20% of episodes. A cap changes the preview and driving line. For 198, fifth-percentile s28–33 clearance at caps 5/6/8 was **9.9/10.6/18.1 cm**.

## 3. First ten laps

Run five each on identical `_vg` settings. Record raw scans, odometry, `/drive`, `/ackermann_cmd`, localization, motor current, voltage, faults and command timestamps.

Refit **braking limit, cornering drag and effective grip** in that order. Separate straight braking from combined braking using LiDAR ground speed. Validate on held-out laps using 300 ms speed, yaw and lateral prediction errors.

Retain all existing stop rules. Read-only, CPU-only analysis.