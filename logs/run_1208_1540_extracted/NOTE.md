# run_1208_1540: new model rma_main1205/20 eval101M (MODEL=preview_rma_next), cap ramp 6 -> 7 -> 8 per lap (CAR_RUN_1208 task 2)
- 132.4 s auto, 468 m, 0 wall contacts (stopped by the operator), top 8.20 m/s.
- Laps 7 (incl. the cap-6 and cap-7 laps): median 16.45 s, best 16.31 s (RMA9 12/04: best 16.38, run 2304 median 16.88).
- VESC fault 4: 0 (log and the VESC's own fault record read over SSH right after: "No faults registered since startup").
  VESC config byte-identical to the 12/04 23:02 read (same UUID, fw 4.2, PID 0.006/0.006/0.0002, braking on).
- Localization: valid 95.9 % of 5289 scans while driving, 8 short losses (longest 0.92 s), ICP residual median 1.8 cm.
  Policy rate ~40 Hz (5289 scans in 132.4 s) -> loc_async works.
- Steering: weave 0.91 Hz, RMS 0.085 rad, full lock 34 % of the time.
