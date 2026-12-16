# Round 164 — REAL CAR: 437 laps 11.3-11.9 s, our car-fit simulation says 10.2 s. Where is the physics still wrong?
(read-only, CPU only, max 5 threads; answer within 40 min). New logs: logs/run_1216_1335_extracted (437, 10 clean laps, VESC guard, no H2H), 1331 (437), 1320 / 1328 (407);
notes docs/CAR_RUNS_1216_DAY.md. Rear-wheel drive. The comparison script is /tmp/cmp.py (median of 8 real laps vs careval of the same model).
| s | car-sim [s] | offset car / sim [cm, + left] |
| 8-9.5 right hairpin | +0.66 | -57 / +3 | vmin 1.45 / 1.93, full lock on both
| 33-37 left loop | +0.28 | -30 / -2 |
| 14-16 S left | +0.20 | -43 / -9 |
| 44.5-47.7 | +0.14 | |
Full-lock radius (path fit, 0.45 s): 2.0-2.5 m/s 0.88 m on both; 2.5-3.0 m/s car 1.47 m, sim 1.10 m. Entry: the car is already slower at s 3-6 (4.6 vs 5.6 min).
1. From the raw scans of 1335 (your scan-pair motion estimate of r161): lateral acceleration limit vs speed, left and right, with and without braking; combined
   braking + cornering at s 6-9.5; was the driving limit yaw response, front grip, or the low-speed VESC guard (slew 3.0 m/s^2 below 3 m/s cuts / delays commands)?
2. The parameter set (mu_scale x 0.75, csf_scale x 4.718, csr_scale x 5.456, yaw_inertia x 0.0471, delay, a_brake, locks, drag) that reproduces 1335 in CLOSED LOOP
   with 437: section times within 0.05 s and offsets within 10 cm. I run a 16-point grid in parallel (results/rma_main1205/refit/*.txt).
3. What should the policy do differently in those three corners on the REAL grip: earlier braking, later apex, other line? Expected lap with the right physics?
Max 600 words.
