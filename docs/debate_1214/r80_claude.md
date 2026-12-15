# Round 80 — Claude: we lost qualifying in the HAIRPINS (official 79.92 s, 91). How do we get faster hairpins for the 12/17 final?
Qualifying best = run 1643 (91, Qualify1214_l1207, laps 16.64/15.42/15.76/15.96/15.70). corner.py (plan v < 4 m/s), median laps:
| corner | real | plan | loss | min v | full-lock share | slow-phase cmd / v | slow a_lat | yaw/kinematic at exit |
| C0 (right S-hairpin after the straight) | 5.04 | 3.92 | +1.12 | 1.39 | 74 % | 2.03 / 1.95 | 4.4 | 0.62 |
| C1 (left hairpin) | 2.16 | 1.59 | +0.57 | 1.15 | 61 % | 1.99 / 1.69 | 3.1 | 0.76 |
| C2 (right S) | 1.70 | 1.53 | +0.17 | 2.18 | 59 % | 2.22 / 2.32 | 5.7 | 0.71 |
| C3 (left hairpin) | 1.90 | 1.52 | +0.37 | 1.29 | 60 % | 1.92 / 1.75 | 3.0 | 0.73 |
Corners total +2.23 s per lap vs plan; straights ~ plan. 249 (1305, late braker): corners +1.44 s/lap (C0 +0.74, C1 +0.35, C3 +0.21)
= 0.8 s/lap faster than 91 in corners, but VESC cut-outs (C0 command drops 71 %) and no PF margin. Senior car (12/08-09 notes): 13.65 s
laps with a V profile (late hard braking, low apex, no coasting) + rotation below the steady full-lock radius; our car shows no rotation.
Reading: the steering is at full lock most of each hairpin; a_lat is only 3-4.4 m/s^2 (grip ~6-7 available) and yaw/kinematic 0.62-0.76,
i.e. effective radius ~0.9-1.07 m at ~1.8-2 m/s vs the line's planned min radius 0.85 / 0.95 m at 2.46 m/s -> the car is radius/
understeer limited, the line asks for a tighter radius than the car achieves at speed, the policy slows to ~1.2-1.4 m/s at the apex.
Options for the final (new course, H2H, mapped tonight): (A) race line built with the car's speed-dependent effective radius (wider
entry / later apex, higher min speed) instead of the static full-lock + 5 %; (B) late-braker models (249/148 family) made car-safe:
car-side speed-command smoothing at 2-3.5 m/s or retrain with a stronger step cost; (C) rotation / trail braking (sim has it, car
doesn't - why?); (D) hardware/setup the team can do by Thursday: steering lock angle (servo limits), front tyre grip (clean / swap),
weight forward; NO VESC current/protection changes (team rule).
Question: rank A-D by expected seconds per lap on the final course with the time we have (12/16 car day), what exactly to do tonight
on 2 GPUs + 12/16 car tests, and the risks. Max 220 words.
