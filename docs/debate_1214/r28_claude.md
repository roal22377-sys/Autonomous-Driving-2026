# Round 28 — Claude: eliminate the low-speed hairpin VESC faults (user: "every judder in a slow hairpin cuts the VESC")
All 8 low-speed faults tonight (runs 1936, 1947, 2239, 2259; 0 in 91's new-map runs 2103 / 2236 and in 2110 / 2126):
| run | v at fault | command over the last 0.3 s | |steer| | ERPM | note |
|---|---|---|---|---|---|
| 1936 | 1.89 | 3.00 -> 1.20 | 0.50 | 4842 | cap-3 test |
| 1936 | 2.62 | 3.00 -> 1.80 | 0.50 | 7797 | |
| 1947 (91g_b9 old map) | 1.92 | 2.70 -> 1.24 | 0.50 | 5655 | |
| 1947 | 1.23 | 0.78 -> 1.03 | 0.50 | 3806 | re-acceleration |
| 2239 (221) | 2.38 | 2.84 -> 1.67 | 0.50 | 6445 | -160 A |
| 2239 (221) | 2.15 | 2.51 -> 1.29 | 0.50 | 6236 | -138 A |
| 2259 (133) | 2.73 | 4.00 -> 1.59 | 0.50 | 8175 | -166 A |
| 2259 (133) | 1.48 | 2.46 -> 1.07 | 0.50 | 4945 | -138 A |
Other session (docs/sessions/SESSION_1214.md 22:30-): 450 decelerations below 2.8 m/s today, 5 faults (1.1 %), 416 of them at
full lock (steering and low speed always coincide); brake currents -130..-190 A although the limit is -30 A (speed-PID / duty
overshoot); hairpin radius at full lock 1-3 m/s: braking (< 0 A) 0.94 m vs accelerating 0.85-0.89 m -> braking in the hairpin
understeers (+0.05-0.2 m) -> finishing the braking BEFORE turn-in is both safer and faster. Car gentle filter: 3 m/s^2 below
2.5 m/s (slew_low_down/v); replay of 2.5 -> 3.5 m/s raised commands above the model's 16-17 % of the time (up to +1.8-2.0 m/s)
-> 3.5 rejected, 3.0 untested. Models that brake harder / later into hairpins (221, 133) fault more (2 each vs 91's 0).
Options: (A) training reward: cost for commanded deceleration while at full lock and slow (e.g. per step x max(0, -dcmd/dt - 2)
m/s^2 when |steer| >= 0.45 and v < 3 m/s) -> brake before turn-in, carry speed through the hairpin (also targets the user's
judder / over-braking); (B) sim + car: slew_low_v 2.5 -> 3.0 (same in training and on the car), after a replay check;
(C) E4 car-derived hairpin starts (already queued) to raise hairpin speed; (D) VESC changes: no (rule / risk before qualifying).
Note: the user rejected fault MODELS that make the policy timid; (A) charges a specific command pattern, not a crash.
AGREE / OBJECT? Smallest change for tonight's training (5090 + our run 136/137) and for the car tomorrow. Max 300 words.
