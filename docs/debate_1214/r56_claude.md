# Round 56 — Claude: car runs today (Qualify1214, l1207, cap 8) — 249 is faster but faulted; what next (car until 15:00)?
Run 1257 = 91g_b9_q14 (reference): laps 15.55 / 15.56 / 16.12 / 16.30 / 15.89 (median laps 2+ 15.75; 12/14: 15.34 / 15.62), sections
C0 4.96-5.02 (min 1.02 m/s) / C1 2.28 / C2 1.66 / C3 1.85; 0 VESC faults; battery 16.5 -> 16.3 V (min 15.9); braking from top speed:
wheels 3.1, model asks 3.0 m/s^2. Grip looks lower than 12/14 (C1 +0.3 s, C0 min 1.0 vs 1.6 m/s) with lap-by-lap fade (laps 4-5).
Run 1305 = 249g_b9_q14: laps 15.31 / 15.09, then a VESC cut-out on lap 3 at the C0 entry (FAULT_CODE_ABS_OVER_CURRENT, -163.8 A, duty
-0.95, 8170 ERPM): braking 8.2 -> 3.4 m/s fine, then at v 3.38 -> 2.80 the command stepped 2.93 -> 1.12 m/s in 0.2 s (current -7 A ->
cut), car stopped ~2.4 s and restarted; run ended. Sections C0 4.64-4.78 / C1 2.06 / C2 1.51-1.59 / C3 1.61-1.75 (all faster than 91
today); asks 3.4 m/s^2 from top speed (91 3.0). Car filters: speed_slew_down 9 m/s^2, slew_low_down 3 m/s^2 only below slew_low_v 2.5 m/s
(r46/r47: widening to 3.5 over-drives 16-17 % of the time). No VESC current / protection changes allowed (user rule).
CAL (right lock 0.46 + FLB 0.6) had 249 BEHIND 91 (+0.45..+1.67 s / 5 laps); N02 had it -3.8 s ahead; the car says ~-0.3..-0.45 s/lap.
Remaining car time ~1.7 h; plan was 91 -> 249 -> (CAL candidate | 247) -> 91 -> repeat best challenger vs 91.
Questions: (1) what does one fault in ~2.3 laps mean for qualifying (5 laps, a fault ~ +3 s)? (2) next runs: re-run 249 as is, or 249 with
slew_low_v 3.0-3.5 (car-side command filter, not a VESC limit) — risk of over-driving into C0? or 247 / 260-line first? (3) promotion rule
for 249 given the fault. AGREE/OBJECT, concrete, read-only, max 250 words.
