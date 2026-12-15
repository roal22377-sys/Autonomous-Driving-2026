# Round 86 — Claude: USER DIRECTIVE — forget H2H for now; push SOLO lap time to the extreme for the 12/17 final (new course, mapped tonight;
# car day 12/16). "When nobody is ahead we must not get caught": raw pace alone.
Evidence (car 12/15, Qualify1214, cap 8 = rule, straights already ~ plan):
- 91 (qualifying 79.92 s): corners +2.23 s/lap vs plan (C0 +1.12, C1 +0.57, C3 +0.37); 0 faults in 1643, 1 cut-out in 1624.
- 249 (1305): corners +1.44 s/lap = 0.8 s/lap faster than 91, laps 15.07-15.33; but VESC ABS_OVER_CURRENT cut-outs at drive->brake
  2-3.4 m/s (fault_risk C0 drops 71 %), crashes only with a bad PF. 260 (1658, after qualifying): C0 4.60 vs 91 5.04, C3 1.60 vs 1.90,
  then a cut-out in C1 (min v 0.51).
- Sim N02 5-lap: 91 81.10; 91 + full-lock floor 1.6-1.8: 80.15-80.22 (31/32); floor >= 2.2: 0/32. 249 77.31; 148@24M (249 + step cost
  1.0) 76.96 with C0 drops 44 %; 149@24M (step cost 3.0, rate 4) 77.06, 48 %. Running: 249 / 148 + floor; run 152 = 145 recipe + floor 1.8
  in training.
- Rules: no VESC current/protection changes; cap 8; wall margin 0.3 m (0.25 needs the user's OK); no obs/action change without parity.
Question: the most aggressive plan that can still be car-validated on 12/16 to minimise solo lap time on an unseen course: which base
(91-family + floor vs late-braker family made fault-safe), how to kill the VESC cut-out without touching VESC limits (car-side braking-
onset shaping at 2-3.5 m/s? step-cost retrain? both?), the race line (car-measured radii; margin 0.30 m?), and the order of the 12/16
car A/Bs. Concrete settings + what to train tonight on the 5060 (and the 5090 if confirmed). Max 230 words.
