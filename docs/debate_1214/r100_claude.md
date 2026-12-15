# Round 100 — Claude: FINAL-MAP FINE-TUNE PLAN to use the hardware to its limit (user: "only winnable at the hardware limit"; the map comes
# tonight; overfit to it is OK). Please give the concrete plan.
1) CB0-calibrated sim, Qualify1214_l1207, 32 trials, same seeds, 5 laps (C0 drops = fault proxy):
| model | 5-lap | C0 drops |   | model | 5-lap | C0 drops |
| 153@13M (ours: 148 + step cost + along PF + slew 3.0) | 75.37 | 20 % | | 226@100M (5090) | 76.23 | 35 % |
| 148@24M (ours: 249 + step cost 1.0) | 75.43 | 39 % | | 238@100M | 76.84 | 50 % |
| 264@24M (5090) | 75.52 | 31 % | | 212@100M | 77.31 (32/32) | 17 % |
| 260@13M (5090; car 1713: 0 faults, 15.50/15.63) | 75.62 | 52 % | | 154@13M (91 fam. + pace 60) | 78.04 | 0 % |
| 247@75M / 249@49M | 75.62 / 75.65 | 36 / 69 % | | 326 / 91 / 155@24M (91 in CB0) / 92 | 78.55 / 78.80 / 78.95 / 79.13 | 0 % |
=> the late-braker family is ~3.3 s / 5 laps faster; training-volume is not the difference (our 153 / 148 match the 5090's best); retraining 91
in CB0 did not speed it up (155: 78.95).
2) VESC-guard cost (paired, CB0, 5 laps; 91 / 148 / 260): slew_low_v 3.0 only +0.05 / +0.17 / +0.13; + onset 2.0 m/s^2 0.2 s +0.20 / +0.83 / +0.79;
+ min(v, prev cmd) +0.26 / +1.85 / +1.42; all +0.98 / +2.60 / +2.19; slew 3.0 + mild onset 4.0 m/s^2 0.15 s (< 4 m/s) -0.02 / +0.39 / +0.33.
Car configs now: *_sv3 (slew 3.0 only), *_vg (slew 3.0 + mild onset), *_lf16vg (91 + floor 1.6 + mild guard).
3) Hardware use (1643): full lock 44 % of the lap, current limit 24 %, vmax at cap 8, braking median 4.9 p90 6.7 m/s^2.
Plan to agree: when NAME is mapped -> race_day.py (line wall margin 0.35 or 0.30 = the user's rule limit?) -> final_specialist.py (100 %
course family) -> fine-tune arms on the 5060 (+ 5090 if confirmed): A 153@13M, B 264@24M, C 260@13M (car-proven), all with step cost 1.0 +
slew_low_v 3.0 in training (+ mild onset?), pace_reward 40 vs 60; 25M each, CB0 on the final line from the grid, >= 31/32, C0 drops <=
parent; car A/B 12/16. Max 220 words: arms, reward, line margin, guard in training, steps, selection, car order.
