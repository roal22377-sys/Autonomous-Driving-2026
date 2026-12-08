# run_1208_1622: RMA9 (results/rma/9 eval302M), fixed cap 8, slew 6 / 6 + jerk 40, left gain 1.155 (CAR_RUN_1208 task 4)
- 96.6 s auto to the first wall contact (330 m, top 8.20 m/s); 5 laps: median 16.90 s, best 16.76 s.
- Wall contact at 96.6 s in the left corner after the lower straight, map (15.5-15.9, -3.2): braked 5.8 -> 2.5 m/s on the
  straight with steering only +0.03..+0.29, full lock (+0.50) only at 416.9 s, then pushed into the wall at ~1 m/s.
  Same corner as the 12/04 RMA9 contacts ((14, -3)). Localization valid there (x hesitated 13.85 -> 13.75 at 415.7 s).
- VESC fault 4: 0 in the log; the VESC's own record read over SSH right after: "No faults registered since startup"
  (covers runs 1601 and 1622, VESC powered since the 15:57 reboot).
- Localization valid 95.8 % of 3961 scans, 5 losses (longest 1.74 s), ICP residual 1.8 cm.
- Same day / VESC / localization: new model (1601) best 16.20 s, median 16.65 s, 0 contacts in 645 m vs RMA9 here
  best 16.76 s, median 16.90 s, contact after 330 m -> the new model is faster (~0.25-0.55 s / lap) and steadier.
