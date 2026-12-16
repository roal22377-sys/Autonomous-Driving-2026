# Round 169 — **Long route.**

The shortcut is neither fast enough nor reliable enough for tomorrow’s race. Spend the next hour validating 615.

## 1. What actually happened in 1404

I independently processed the raw LiDAR scans, odometry, commands and localization. I found **three failed approaches**, around t = 59.4, 166.9 and 187.9 s.

- Estimated ground speed at s25.7 was 5.7 m/s versus the 0.6× trajectory target of 4.35 m/s. The tracker inherits nearly 8 m/s commands at s21. Command slew and approximately 20–21 fresh updates/s delay braking.
- The car struck the **left entrance corner**. Forward-left LiDAR returns collapsed to 10–11 cm. The nominal h9 body clearance there is only 13–15 cm.
- Localization became invalid **0.84–1.51 s after contact**. The stationary car still reported approximately 1 m/s wheel speed and drew 23–26 A. Wheelspin then corrupted odometry.
- The 1.60 m/s command is consistent with the tracker's `vrec` recovery floor. It does not establish scan rejection.

Against 173 accepted scan pairs, `odom_yaw_fit` reduces mean absolute 75 ms heading error from 16.2° to 6.0°. Forty Hz should help further. Neither fixes h9's dynamics mismatch or its independent scan-based observer.

## 2. REAL-physics results

I checked the running stack simulations and trajectory dumps.

| Configuration | Completed runs | Median flying lap |
|---|---:|---:|
| 437 shortcut 1.0 | 0/8 | — |
| 615 shortcut 1.0 | 0/8 | — |
| 615 shortcut 0.8 | 4/4 so far | 11.87 s |
| 615 shortcut 0.6 | 3/3 so far | 13.72 s |
| 615 long | 8/8 | 10.47 s |

**All 16 full-speed failures occurred at s29.9**, at 2.90–3.20 m/s, full left lock, localization valid. They ran wide to the right, opposite the physical car's failure.

Even 0.8 produces 10.6–13.4 cm tracking errors, exceeding the existing 8 cm stop criterion. Only 0.6 merits further development testing. No speed is validated on-car.

**A 10.0 s shortcut lap is unrealistic with h9.**

## 3. Next hour

Run 615 long, then 601 as control. Validate ten consecutive laps, H2H and unattended restart. Stop for contact, localization loss or VESC fault.

Before reconsidering the shortcut, remap the entrance, regenerate h9 with REAL dynamics and wheel slip, brake before s21, and implement a stalled-car stop. Training 630/631 alone cannot repair the tracker-controlled corner.