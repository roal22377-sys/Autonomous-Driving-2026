# Round 18 — Claude: hairpin judder / "stop-and-go" at low speed (user: still the biggest lap-time loss)
Raw VESC trace (run 2003, 132g, a hairpin pass): command falls to 0.74 m/s, ERPM ~2700-2900 (~0.9-1.0 m/s; 2975 ERPM per m/s);
then the command rises to 1.45 m/s with 19 A motor current, but ERPM stays ~2600-2850 for ~0.5 s before it starts to climb.
Achieved acceleration (from ERPM) while the motor current is >= 15 A, by ERPM band, 6 sessions (1211_1329, 1214_1427/1522/1636/
1947/2003), median over runs (per-run values in brackets), |steer| >= 0.4 = "lock", < 0.2 = "straight":
| ERPM band | lock | straight |
|---|---|---|
| 6000-9000 (2-3 m/s) | 3.5 (3.5 3.4 3.7 3.7 3.4 3.1), 24 A | 3.2 (4.1 4.2 3.5 2.9 2.7 3.0), 30 A |
| 4500-6000 (1.5-2 m/s) | 2.5 (1.8 2.5 2.5 1.9 2.5 3.0), 25 A | 2.6, 30 A |
| 3500-4500 (1.2-1.5 m/s) | 1.3 (1.3 1.4 1.1 1.3 1.2), 20 A | 1.7, 30 A |
| 2500-3500 (0.85-1.2 m/s) | 0.5 (0.5 1.0 0.4), 19 A, n 52 | 2.0, 30 A, n 17 |
Reading: below ~1.5 m/s the car gains speed very slowly for the same current (sensorless FOC torque loss at low ERPM and/or
front scrub at full lock); the 12/13 VESC faults and the "judder" sit in the same band. The sim's speed loop gives ~full accel
there, so the policy can slow to ~1 m/s in hairpins expecting a fast recovery (car: 0.3-0.5 s nearly stalled).
Options:
(1) SIM: low-speed drive limit a_max(v) from this table (e.g. 0.6 / 1.3 / 2.5 m/s^2 at < 1.2 / 1.2-1.5 / 1.5-2 m/s, ramping to
    the normal limit above 2 m/s; maybe stronger at full lock), randomised per episode around it -> the policy learns to keep
    the hairpin minimum above ~1.5 m/s (it is the car's response, not a fault / caution model). Validate first: closed-loop
    replay of real hairpin entries/exits must reproduce the slow recovery (gpu_sim.py already has an unused LOWV_ACC block).
(2) CAR: a command floor (e.g. never command < 1.3 m/s while moving forward) — earlier "no braking below 2 m/s" hurt low-grip
    completion in the sim (7 -> 0-4 /16), so only if (1) cannot be done in time.
(3) VESC sensorless low-speed settings (observer / openloop ERPM): risky the night before qualifying -> no.
(4) wider hairpin line (less lock at low speed): deferred earlier (plan lap slower).
AGREE / OBJECT? Smallest validated change you would sign off, and how to verify it tonight. Max 300 words.
