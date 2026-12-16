# Round 171 — Keep 622@38M, fix reliability first

**9.x is a stretch goal.** I reprocessed 1709. The six flying laps have a median s4–17.3 time of 4.46 s, best 4.33 s. Combining the fastest contiguous hairpin/S with the fastest contiguous remainder gives **10.08 s**. The 9.14 s sector sum substantially overstates recoverable time.

## Q1. Keep the existing preview

Solving the REAL simulator’s steady-state equations at full left lock gives:

| Speed | Required radius |
|---|---:|
| 2.0 m/s | 0.99 m |
| 2.5 m/s | 1.13 m |
| 3.0 m/s | 1.37 m |

The current line has approximately 0.86 m radii at both left apexes.

Across 24 complete 622@38M simulated flying laps, the fastest versus slowest six hairpin/S traversals took **4.47 versus 4.61 s**, covering 13.07 versus 13.23 m. Both spent 79% of s7–16 near full lock, with virtually identical cumulative speed-command variation.

Continue 1216v PPO. Optimize a new trajectory only as a signed lateral reward target, preserving the preview.

## Q2. Preserve speed modulation

Reject the floor and fixed hold. Keep the existing asymmetric speed-step penalty. Test extending its lower threshold from 2.5 to 1.8 m/s in one branch.

**New P0:** 1718 recorded two VESC fault-4 events. The second followed a 2.34→1.36 m/s command drop in 50 ms. The H2H cap overrides slew protection. Test earlier anticipatory trailing braking and the 5.5 m/s onset guard while preserving emergency stopping authority.

## Q3. Localization deserves another look

I independently matched timestamp-aligned scans against Final1216L. When localization reported s28, the two crash approaches were actually near **s25.71 and s25.65**.

At s27.5–28.5, flagging one-second PF progress exceeding integrated wheel travel by >1 m detected both crashes and only 1/47 other approaches across seven runs.

Every-scan replay missed this discrepancy. Investigate asynchronous timing and inject +2 m longitudinal errors during evaluation. Keep the 0.42 m margin. Avoid steering overrides.

## Q4. Morning order

1. Guarded 622@38M.
2. Best overnight 1216v checkpoint.
3. 622@50M if needed.

Require 0/16 matched real-node failures, ≥0.15 s median improvement over five paired car laps, then ten clean race-mode laps including trailing, zero faults/contact/localization loss, and unattended restart within five seconds of placement.

Reject 100M. Freeze by 13:00.
