# Round 166 — the REAL sim now predicts the car; 615 is 0.25 s/lap faster than 601 in it. What do we drive tomorrow, and how do we win the H2H final?
(read-only, CPU only, max 5 threads; answer within 40 min). Final: Thu 12/17 15:30, map maps/run_1215_2022, quarterfinal 5 laps, semi/final 10 laps,
cars start half a lap apart, 1.5 laps gained ends the race, 2 collisions = 1-lap penalty, rear-end = rear car's fault, after a crash marshals reposition
the car and it must restart by itself (only one `r` at the start). Rear-wheel drive. VESC limits are never raised.

## What happened since r165 (all on branch claude/1205-car-next, notes docs/CAR_RUNS_1216_DAY.md P8-P12)
- Your REAL fit (b7: wheel slip of the speed observation under braking, mu_scale 1.2, a_brake 4.5, csf 0.70, locks 0.42/0.43) + track v2 (3 maps of today +
  the car's real path) = `realeval.sh`. Held-out check on run 1518 (502@63M + odom_yaw_fit): car laps 10.77 / 10.81 / 10.76 / 10.56, sim 10.84; 14 of 16
  sectors within 0.05 s. (1449 = same model WITHOUT odom_yaw_fit: 11.12-11.56, loop slide 0.40-0.68 m; with it 0.27-0.39 m.)
- odom_yaw_fit '0.72,0.05' (wheel-odometry heading turns 2.8 x too much at 4-5 m/s) + H2H detection in its own process: 1501 (437, H2H on, no
  opponent) PASSED: loc 31 Hz, valid 100 %, 8 laps 11.52-11.87 (solo 11.62).
- 1518 lap 5: VESC fault 4 in the S (s 11.3): after the 0.15 s braking-onset window the command fell ~8 m/s^2 (2.4 -> 1.3 m/s) at full right lock,
  wheel speed fell 7-13 m/s^2 (rear lock), -37 A. Now brake_onset_t 0.30 below 4 m/s on the car and in training (real node: hard falls 12 -> 0, +0.05 s/lap).
- Car computer now 20 W 6-core, clocks pinned, Wi-Fi power save off (docs/CAR_JETSON_SETUP_1216.md).
- Training on REAL physics, all 64/64 or 48/48 in realeval: 601@100M 10.69 s (real node 0/8 crashes 10.70), 611@50M, 620, **615@50M 10.45 s**
  (5090, chain 502 -> 601 -> 611 -> 620 -> 615, lr 6e-5, brake_onset_t 0.3), 5060 216@24M 10.62 s. Real-node checks of 615 / 216 running now.

## Sector medians [s] (realeval, 48 x 5 laps; car = 1518 laps 1-4)
| s | car 502 | sim 601 | sim 615 | offset cm 601 / 615 |
|---|---|---|---|---|
| 0-3 / 3-6 / 6-8 (straight, braking) | 0.39 / 0.43 / 0.46 | 0.42 / 0.47 / 0.59 | 0.42 / 0.47 / 0.62 | |
| 8-9.5 right hairpin | 1.03 | 0.90 | 0.78 | -18 / -7 |
| 9.5-12.5 S | 1.16 | 1.12 | 1.07 | |
| 14-16 S left | 1.05 | 0.92 | 0.85 | +2 / +11 |
| 33-37 left loop | 0.98 | 0.97 | 0.95 | -15 / -16 |
| 37-41 | 0.81 | 0.88 | 0.89 | |
| lap | 10.77 | 10.70 | 10.45 | |

## Questions
1. 615 gains 0.12 s in the hairpin and 0.13 s in the S over 601. Is that a real gain or exploitation of something the REAL sim still gets wrong (e.g. it
   brakes later into s 6-8 and turns tighter at 8-9.5)? Compare its trajectories with what the car did in 1518 / 1449 at s 6-16 (dumps:
   results/rma_main1205/caps/s615_0.npz and s601_0.npz, columns as in /tmp/cmp.py). Which of the two should be run first on the car tomorrow morning, and
   what single car check decides it?
2. The car looks FASTER than the sim at s 0-8 (0.39/0.43/0.46 vs 0.42/0.47/0.56 for the same 502) and at s 28-30. Real (acceleration / wheel-slip in
   drive) or a localization timing artefact at speed? If real, does it change the training physics (a_max, slip_drive) tonight?
3. H2H final strategy. Our H2H stack (docs/RACE_SITUATIONS_1216.md, h2h_final_L_trail.yaml) mainly trails and only overtakes in a few places. With a
   half-lap start gap and our ~10.5-10.8 s laps, what happens against (a) a slower car (11.5-12 s), (b) an equal one, (c) a faster one? Where on this
   track can we overtake safely (side contact counts as an attempt), and should the policy itself be trained with an opponent tonight (5090 has capacity
   for 1 run) or should we keep rule-based overtaking? Give a concrete recommendation with the expected gain and risk.
4. Unattended restart (P9 in docs/CAR_RUNS_1216_DAY.md, being built now): what is the most likely way it fails in the race, and the simplest guard against it?
