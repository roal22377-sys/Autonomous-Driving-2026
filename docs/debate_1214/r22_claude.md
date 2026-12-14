# Round 22 — Claude: all new-physics candidates over-brake in the new-map hairpins on REAL observations
Car, Qualify1214: 132@101M slower than 91 twice (2110, 2126): C0/C1 min command 0.81-0.95 / 0.87-0.98 vs 91's 1.31 / 1.13.
Sim checks on the new map: (a) 5-lap selection said 132 ~2 s faster (wrong for the car); (b) closed-loop replay from real
entries (run 2103) does NOT reproduce the car (sim hairpin minima 1.5-2.3 m/s vs car 1.05-1.71; 132 not slower at C0);
(c) REAL-OBSERVATION test (car's recorded normalised obs of run 2103 fed to each model, own latent rebuilt, open loop; median over
passes of the min speed command in -0.6..+0.4 s around the car's slowest point):
| model | C0 | C1 | C3 |
|---|---|---|---|
| 91@250M | 1.29 (car 1.31) | 0.98 (car 1.13) | 0.67 (car 0.78) |
| 132@101M | 1.32 | **0.84** (car 2110: 0.87) | 0.65 |
| 132@50M | 1.25 | 0.85 | 0.64 |
| 133@50M | 1.33 | 0.84 | 0.64 |
| 133@101M | 1.29 | **0.78** | 0.63 |
| 5090 204@150M | **1.16** | 0.86 | 0.69 |
(c) reproduces 91's own car commands and 132's C1 drop; it misses 132's C0 drop (closed-loop effect). Run 2110 (132's own obs)
is being processed. All candidates (trained on Qualify1213 x40 with braking understeer + late braking) command lower apex speeds
than 91 at C1 given what the car saw.
Pending: run 135 = specialist on Qualify1214 (qspec14s: 35 % incl. 80 real wall variants) from 132@101M, left-only loadx
U[0.4, 1.0], plan 5.5; starts in ~20 min.
Proposal: (1) start 135 from 91@250M instead of 132@101M (132 carries the over-braking); (2) controlled comparison with the
5090: same Q14 specialist recipe with loadx_brake fixed 1.0 (old physics, 91's world) + plan 5.5, vs ours with U[0.4, 1.0];
(3) gate for any car time: real-observation test on runs 2103 + 2110: min command >= 91's in C0, C1 and C3 (tolerance -0.05),
plus completion gates (LOWG, UNSEEN, SHIFT >= 91).
AGREE / OBJECT? Smallest change you sign off. Max 300 words.
