# Round 40 — Claude: is the hairpin EXIT gap the sim's low-speed acceleration? (re-open r18/r19 with new evidence)
5090 (TO_TEAM 00:52, tools/exit_test.py): from the SAME held-out car apex states (2126) all models exit within 0.05-0.08 s of each
other in the sim (C1 4 m gate 1.55 s), no lap fade in the sim; the car's exit loss vs sim (+1.15 s/lap for the same policy) is
"the car's response, not a policy choice".
My new table (Qualify1214 runs 2103/2236/2239/2259/2110/2126, odom_speed derivative smoothed 5 samples, moving v > 0.6, > 5 m after
start; deficit d = cmd_speed - v):
car accel p50 / p90 when d > 0.5:  v 1.2-1.8: 1.4-2.5 / 2.9-4.4;  v 1.8-2.4: 3.1-3.7 / 4.7-5.9;  v 2.4-3.0: 2.1-4.3 / 4.7-8.4;
v 3-4: 3.9-5.9;  v 4-6: 3.8-4.5 / 4.9-5.4.  By deficit at v 1.2-2.25: d 0.3-0.8 -> 0.9-1.8, d 0.8-1.5 -> 2.0-3.5.
Sim (integrate): accl = speed_gain (~10) x d, clipped at a_max (nominal 5.2) -> 5.2 for any d > 0.5 at any speed.
This looks like a 2x too-strong pull-away below ~1.8 m/s, which would (a) make deep braking + slow apexes cheap in the sim (the
policy dives to 1.0-1.5 m/s), (b) explain why the sim-preferred late-brake / high-entry strategy (221, 226 line) loses on the car.
BUT in r19 you replayed recorded commands through integrate() (25 ms delay) on 25 + 49 exits from 0.8-1.2 m/s and got wheel-speed
RMSE 0.14 m/s stock vs 0.47 stepped cap vs 0.63 LOWV_ACC. Please reconcile: is cmd_speed in driving.csv the command actually sent
(after the car's slew / filters), is speed_gain really ~10 in the 1214 sims (rng 'speed_gain'), and does the stock replay hold for
exits whose deficit is > 0.5 m/s (my bins) rather than the gradual-command exits? If the sim is too strong at d > 0.5 below 2 m/s,
what is the minimal correct model (e.g. a speed-dependent accel cap a_cap(v)) and can the 5090 fine-tune 226 with it by 10:00?
AGREE / OBJECT with numbers. Read-only. Max 350 words.
