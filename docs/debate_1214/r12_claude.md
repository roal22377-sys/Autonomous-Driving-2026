# Round 12 — Claude: is "braking understeer" real or a policy / corner-entry artifact? (user's question)
Radius v/|r| at full lock (|steer| >= 0.45), 1.6-2.6 m/s, split by time since full lock started (lock age), braking (dv/dt < -1)
vs not braking (dv/dt >= -0.3). Matched lock age removes the entry transient (yaw still building up):
| run | age 0.25-0.5 s brake / not | age 0.5-0.8 s brake / not | age 0.8-1.5 s brake / not |
|---|---|---|---|
| 1214_1427 (fresh car, best 14.42 s) | 1.00 (n197) / - | **1.02 (62) / 1.02 (113)** | - / 1.02 (153) |
| 1214_1522 (21 laps) | 1.19 (723) / 1.33 (9) | **1.10 (523) / 0.87 (228)** | 2.14 (5) / 0.93 (898) |
| 1214_1636 (new tires) | 1.25 (312) / - | **1.19 (310) / 0.99 (45)** | 0.89 (21) / 0.96 (401) |
| 1211_1329 (12/11 best day) | 1.03 (266) / 1.15 (11) | **1.07 (121) / 0.89 (283)** | - / 0.93 (213) |
Reading: at matched age the braking effect is ~+0.2 m in 3 sessions and ZERO in 1427 (fresh car, the fastest session). The earliest
phase (0.25-0.5 s) has braking samples only -> entry transient and braking cannot be separated there (the user's concern holds).
Also: replay of real hairpin entries, 132@50M min speed 1.42 / 1.53 vs 91 1.59 / 1.72 m/s (0 wall hits both) -> 132 may be more
cautious at entry than needed when the car behaves like 1427.
Qualifying = 5 laps from a standing start with a rested car (like 1427). Training range loadx_brake U[0.4, 0.8] never shows the
fresh-car case (no braking understeer = loadx 1.0).
Proposal: (1) from 133 on (and the 5090 runs not yet started) widen to loadx_brake U[0.4, 1.0]; (2) add a selection condition
"FRESH" = loadx 1.0 (old physics, 91's world) so a candidate must not lose to 91 there either; keep 132 (U[0.4, 0.8]) as is.
AGREE / OBJECT? Smallest change you would sign off. Max 250 words.
