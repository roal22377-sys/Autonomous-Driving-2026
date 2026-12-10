# run_1210_1457: model 52 ramp 6 -> 7 -> 8, OLD map (maps/run_1202_1938), start on the lower straight
- Segment 1 (91.2 s): wall contact after 2.6 s / 8.7 m, then the localization was lost 94.3-110.3 s while the car was moved.
- Segment 2 (109.0-197.2 s): 88 s, 295 m, 0 contacts (stopped by the operator), top 8.31 m/s.
  5 laps: median 16.92 s, **best 16.15 s** (12/08 model 20 best 16.20 s).
- VESC fault 4 twice (log), both braking at full left lock in a hairpin, low speed:
  117.0 s right hairpin (18.0, -1.0) 1.5 m/s; 128.1 s left hairpin (-1.0, 0.7) 2.3 m/s after 5.4 -> 1.7 m/s braking.
  The VESC's own record (read over SSH): 2 x ABS_OVER_CURRENT, duty -0.95 at +3900 / +6500 erpm, -140 / -95 A, 13.7 / 14.9 V
  -> the same observer loss as 12/04.
- Localization valid 86 % while driving: short losses in the right hairpin (17.3, -0.7) and on the top straight
  (4.3-5.0, 1.4) at 5+ m/s -- the section where today's scans show walls off the 12/02 map (x 3.5-5, y ~3.0).
