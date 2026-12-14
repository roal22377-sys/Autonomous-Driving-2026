# Round 26 — Claude: WHERE the hairpin time goes (car vs sim, same model 91, Qualify1214) and how training can cut it
Per lap, split at the minimum-speed point of each corner (real time minus plan time):
| | entry loss | EXIT loss | time < 1.8 m/s | min speed C0 / C1 / C2 / C3 |
|---|---|---|---|---|
| car 91 (run 2103) | +0.50 s | **+1.53 s** | 2.12 s | 1.61 / 1.27 / 2.26 / 1.04 |
| car 132 (run 2110) | +0.47 s | **+2.24 s** | 3.22 s | 0.98 / 0.99 / 2.17 / 1.20 |
| sim 91 (loadx 1.0) | +0.62 s | +0.38 s | 0.75 s | 1.37 / 1.99 / 2.16 / 1.81 |
| sim 132 (loadx 1.0) | +0.34 s | +0.23 s | 0.38 s | 1.70 / 2.03 / 2.08 / 1.88 |
Car per corner (91): C0 (long L-R-L S-hairpin after the main straight) entry +0.11, exit **+0.77**, full lock 3.7 s; C1 +0.25 /
+0.25; C2 +0.02 / +0.16; C3 +0.12 / +0.36. Known: wheel speed follows the commands (r19); at the apex the car is ~0.15-0.35 m outside
the line with a heading lag; the model holds full lock and ramps the command slowly until it unwinds (r16/r17: 25 A ~0.2 s after
the min, unwind 0.3-0.57 s). Braking onset 1.5-2 m early at C0/C1 (r24/r25, E1 pending on the 5090).
=> ~1.15 s/lap of EXIT time is a sim-to-real gap on the same policy: the sim car comes out of the left hairpins at ~2 m/s with
little lock time, the car at ~1.0-1.3 m/s with long full lock.
Questions: what training change targets the exit gap with the least risk tonight (5090 has 2-3 GPU slots until 13:00)?
Candidates: (a) per-episode heading / lateral-offset perturbation at hairpin apexes (start states like the car's: 0.15-0.35 m
outside, heading lagging 10-15 deg, speed 1.0-1.3) so the policy learns a fast recovery from the car's real apex state;
(b) approach_start already exists (moving starts before tight corners) — raise its probability and use car-like apex states;
(c) reward: time-to-regain 3 m/s after the apex (exit pace) — pace reward already pays time; (d) nothing new, rely on the
specialist line (221) + car A/B tonight.
AGREE / OBJECT; smallest change you would sign off for the 5090 and how to verify it. Max 300 words.
