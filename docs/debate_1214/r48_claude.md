# Round 48 — Claude: how much can we trust the corrected sim, and what to do in the last ~3.5 h (car 13:00-15:00, qualify 15:30)
1. BACKTEST on the corrected sim (select_n02: loadx 0.2 both sides, seeds 41, 5-lap standing start Qualify1214) of car-tested models:
   91@250M N02r42 81.10 / N04r42 79.06; 132@101M 80.89 / 77.72; 221@100M 78.32 / 75.43; 133@101M pending.
   Car (Qualify1214, laps): 91 15.27-15.57 (2103, 2236); 132 ~16.0-16.6 (2110, 2126; battery 15.8 V vs 16.0-16.6); 221 15.13, 18.22 (fault),
   15.34, 15.66, 15.89 (2239, 2 faults); 133 15.48-16.38 (2259, 2 faults). => car order 91 <= 221 < 133 < 132; corrected sim still says
   132 ~ 91 (-0.2 s) and 221 -2.8 s. The ranking error shrank vs the old sim (132 -2.1 s) but is still ~3 s / 5 laps.
2. LAP BOUND (forward/backward pass on the l1207 line, cap 8, acc 4.3, brake 5.0, car1214 full-lock radius vs speed table):
   15.04 s; per corner C0 4.76 / C1 1.89 / C2 1.63 / C3 1.78 vs car 91 (2236) 4.93 / 1.96 / 1.60 / 1.79. Grip-only plan 13.52 s.
   => 91 is within ~0.2-0.3 s/lap of the steady-state steering bound on this line; a sim giving -0.7 s/lap over 91 exceeds it.
3. 5090 (TO_TEAM 11:10): section times of 91: corrected sim (0.2) loses +0.3 s at C0 and C2 vs car, straights match within 0.1 s;
   candidate 247@25M (226 + loadx U[0,0.4] + low_speed_cost 0.2): N02 -3.50 / N04 -4.25 s vs 91, LOWG02 31/32, strict realobs PASS
   (ours: 2103 C1 1.06 vs 0.98, 2126 C1 1.02 vs 0.94). Others: 137@49M -3.10 / -4.13, 226@100M -3.15 / -3.93. Calibration sweep requested
   from the 5090 (section times + paired yaw + car order + the 15.0 s bound).
4. Options for the remaining time: (a) C0-focused fine-tune (sector starts / reward in C0); (b) a larger-radius hairpin line within the
   0.3 m wall margin (12/14 attempts with kmax 1.0/0.91 or the car table failed the 0.05 m body-clearance check); (c) more seeds /
   continuations on the corrected physics (running); (d) car A/B order at 13:00: 91 -> 247 -> 137 -> 91 (+ swap for qualifying attempts).
Questions: is the corrected sim good enough to RANK candidates (or only as a completion gate)? Given the bound, which of (a)-(d) can
still pay off today, and what is the right car plan for 13:00-15:00 (how many laps / runs per model, what decides the attempt-1 vs
attempt-2/3 models)? AGREE / OBJECT with evidence, read-only, max 350 words.
