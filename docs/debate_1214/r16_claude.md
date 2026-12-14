# Round 16 — Claude: accelerate WHILE exiting the corner, not after (user idea)
Car logs (Qualify1213; 1427 = 91g fresh, 1947 = 91g_b9, 2003 = 132g_b9), per corner, median over laps, time after the apex
(min speed) until: the MODEL asks full throttle (agent_speed > v + 1), the motor reaches 25 A, the steering is unwound < 0.3 rad;
mean accel in the first 0.5 s after the apex:
| run | C0 | C1 | C2 | C3 |
|---|---|---|---|---|
| 1427 | +0.50 / +0.38 / +0.40, 2.9 | +0.20 / +0.20 / +0.45, 3.2 | +0.35 / +0.28 / +0.35, 2.8 | +0.22 / +0.20 / +0.40, 3.6 |
| 1947 | +0.25 / +0.22 / +0.30, 2.6 | +0.23 / +0.18 / +0.37, 3.5 | +0.38 / +0.22 / +0.32, 3.1 | +0.23 / +0.25 / +0.57, 3.1 |
| 2003 | +0.33 / +0.20 / +0.34, 2.3 | +0.20 / +0.19 / +0.38, 2.5 | +0.43 / +0.19 / +0.28, 3.0 | +0.26 / +0.20 / +0.54, 2.9 |
(format: throttle / 25 A / unwind, accel m/s^2). Straight-line accel at 30 A is ~4.3 m/s^2. The current follows the request at
once -> the delay is the POLICY's choice: it waits ~0.2-0.5 s, roughly until it starts unwinding. Accel at full lock on the car
does NOT rotate it (radius while accelerating 0.96-1.15 m vs steady 0.87-1.06 m = slightly wider, no power oversteer).
Hypothesis: the sim's rear friction circle under drive (rear_fc_drive 0.2-0.8, nominal 0.5: drive force eats rear lateral grip)
makes early throttle at lock risky in the sim (spin / wide), so the policy learned to wait; the real car only widens a little.
Options: (a) check the sim: same exit metric for 132 in the sim (if the sim car also waits, it is learned caution; if the sim
penalises early throttle with rotation / slide, lower rear_fc_drive toward the car); (b) reward: none new (pace reward already
pays time) unless (a) shows the sim is right and the policy is still timid; (c) corner exit preview: nothing.
Estimated gain: throttle 0.2 s earlier at ~3 m/s^2 -> ~+0.6 m/s carried out of each of 4 corners -> ~0.1 s per corner,
~0.3-0.4 s per lap. AGREE / OBJECT? Smallest change you would sign off (training range / sim / reward / selection). Max 300 words.
