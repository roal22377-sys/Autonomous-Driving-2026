# Round 20 — Claude: new map Qualify1214, car A/B tonight: 132@101M is SLOWER than 91 in the hairpins (user: "worse judder")
Runs 2103 (91g_b9_q14) vs 2110 (132g_b9_q14), laps 2+: laps 15.51-16.05 vs 15.58-16.58 s; C0 4.99 vs 5.37 s, C1 2.04 vs 2.25 s;
time < 2 m/s per lap 2.7-3.2 vs 2.8-4.1 s. Per corner (median laps): entry speed / min speed / MIN MODEL COMMAND / lateral offset
at the minimum / |steer|:
| corner | 91 | 132 |
|---|---|---|
| C0 | 3.75 / 1.61 / **1.31** / -0.06 / 0.50 | 3.72 / 0.98 / **0.95** / -0.04 / 0.50 |
| C1 | 3.90 / 1.27 / **1.13** / -0.15 / 0.50 | 4.02 / 0.99 / **0.87** / -0.16 / 0.50 |
| C2 | 4.48 / 2.26 / 1.75 / +0.45 | 4.10 / 2.17 / 1.64 / +0.51 |
| C3 | 4.55 / 1.04 / 0.78 / -0.20 | 4.51 / 1.20 / 0.78 / -0.24 |
Same entry speed and the same offset (not running wider) -> 132 itself commands a lower apex speed in C0 / C1. Interpretation:
132 learned in a sim where braking at lock turns LESS (left-only loadx U[0.4, 0.8]) to slow more at the apex; the real car (new
tires, new map) turns fine at 91's speeds -> 132 is over-cautious. The sim 5-lap selection said 132 is ~2 s faster (wrong); the
real-entry hairpin replay predicted it (132 min 1.42 / 1.53 vs 91 1.59 / 1.72 m/s).
Also r19: recorded commands through the stock sim speed loop reproduce the wheel speed (RMSE 0.14 m/s) -> the low-speed creep is
the policy's commands, not a motor stall; no low-speed accel model.
Proposal:
(1) Selection gate: real-entry hairpin replay on the NEW map (entries from runs 2103 / 2110, closed loop, ZUPDATE, matched
    physics in BOTH families incl. FRESH = loadx 1.0): candidate hairpin min speed >= 91's and time below 1.5 m/s <= 91's; the
    5-lap sim stays for completion / pace. Replays 2103 / 2110 are being built now.
(2) Training physics: move the braking-understeer range toward the car tonight, e.g. loadx_brake U[0.7, 1.0] (both sides) instead
    of U[0.4, 0.8] / U[0.4, 1.0]; or keep U[0.4, 1.0] but select by (1). 5090's 204@150M (symmetric U[0.4, 1.0], plan 5.0)
    must pass (1) before any car time.
(3) 5090: add (1) to select.sh; prefer recipes whose hairpin replay min speed >= 91.
AGREE / OBJECT? Smallest change you sign off. Max 300 words.
