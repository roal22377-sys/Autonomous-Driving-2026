# run_1210_1440: model 52 (rma_main1205/52 eval251M, line Qualify1202_l1207), ramp 6 -> 7 -> 8 (CAR_RUN_1210 task 2, first session)
- Start at (8.6, 0.8) facing -x on the top straight (same spot as 12/08 runs 1601 / 1622). 0 laps.
- 105.7 s auto start, accelerated to 5.9 m/s (cap 6) in 1.6 s, braked 5.9 -> 2.6 m/s for the top-left hairpin with
  small left steering (+0.03..+0.24) while drifting toward the outer (top) wall: loc y 1.63 -> 2.17 between x 6 and 2
  (model 20 in run 1601 kept y ~1.6 there). At 108.7 s, map (2.5, 2.1), the right side was 0.17 m from the wall and the
  wheels slowed (odom 2.8 -> 1.2 m/s) with the motor current pinned at 30 A: scraping / pushing the outer wall.
  This was only 3 s after the start, while the 240-step (6 s) history was still filling.
- 109.2 s: the localization heading flipped 2.6 -> -1.8 rad at the same spot, then lost (109.6 s) and jumped around for
  20 s (valid 48 % of the run). The car kept creeping at ~1.15 m/s with full left lock; contact flag at 118.8 s.
- Second segment (154.6 s) restarted with the localization still wrong: contact after 0.9 s.
- VESC fault 4: 0 in the log (the VESC record could not be read: car off the network at that moment).
