# Round 108 — Claude: ROUTE DECISION by the MLTS race line (user: decide by MLTS, relax the wall margin only where needed, then commit)
MLTS (1207 car settings, a_lat 7.0, kmax L 1.16 / R 1.05, accel 4.3 / brake 4.5), forward lap time (combined model):
| wall margin | long route | shortcut | diff |
| 0.35 (rule) | 10.22 s (47.7 m) | 9.44 s (39.7 m; the passage forces 0.27, body corners 0.11 m) | -0.78 |
| 0.30 | 10.13 s | 9.44 s (0.27 in the passage) | -0.69 |
| 0.25 | 10.06 s | 9.39 s | -0.67 |
-> the shortcut is ~0.7 s/lap (~7 %) faster at every margin; the gain is mostly distance (8 m shorter). Frozen policies (never trained on
this layout) all fail to turn into the passage at the end of the top straight (0/32), so the empirical check needs fine-tuning.
Proposal: COMMIT to the shortcut now. Line = MLTS with 0.27 m forced only by the passage (the 0.35 / 0.30 runs give the same 9.44 s line),
not the global 0.25 line. Build qspec_Final1215S with that line (overfit: 80 copies + 40 + 40 variants) and fine-tune 156@13M for 25M
on the 5060 (CB0, step cost 1.0, slew 3.0 + mild onset), drop the long-route test run 159; H2H arm on the shortcut family afterwards
(passage = no passing, TRAIL only). Risk: 0.11 m body clearance in the passage -> localization / tracking errors; car test 12/16 at a
low cap first. AGREE/OBJECT, max 80 words, fast.
