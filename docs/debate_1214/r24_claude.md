# Round 24 — Claude: the policy does not use the braking capability (user: "same hardware, rivals brake/accelerate harder")
Braking from top speed (>= 7 -> 4 m/s), median decel: SIM (Qualify1214, car-matched sim, loadx 1.0, n 97-116 events):
model 91 **2.8 m/s^2**, model 132 (trained with preview plan a_brake 5.5, sim braking 4.0-6.5) **2.4 m/s^2**; CAR (runs 2103 /
2110): 3.6 / 3.7 (the model asks 3.5 / 3.7). Car capability without wheel slip 5.3-5.7. Straight accel sim p50 4.0-4.3 = car 4.3
(30 A limit, unchanged by rule). Time split of 91 on the car (run 2103, per lap): hairpin cores (plan < 3 m/s) +2.49 s vs plan,
entries / exits (plan 3-5) -0.22 s, straights (plan > 5) -0.03 s.
So "late braking" was ENABLED (plan 5.5, sim limit 6.5, slew 9) but never LEARNED: fine-tuning from 91 with speed exploration
log_std -3.2 (sigma ~0.04 of the action range ~ 0.15 m/s) keeps 91's early, gentle braking; 132 even braked more gently.
Rewards in use (91's): pace_reward 40 (dense time vs plan x 1.12), corner_time_cost 0.6 below 4 m/s, speed_deficit_cost 0.6
(share 0.95 of plan speed), lat_grip_share 1.0, wall / crash costs.
Hairpin cores are the bulk of the loss, but the plan there is infeasible (apex 2.46 m/s at R 0.81 m vs ~1.5 m/s car full-lock
speed); wider-radius lines for Qualify1214 failed the body-clearance check (0.05 m).
Proposals for the 5090 (capacity) and our next slot:
(E1) exploration: same specialist recipe with log_std_speed -2.6 (sigma ~0.07, ~0.28 m/s) decaying to -3.2 over the run, so PPO
     can find later braking points; judge by the car gate (real-obs) + selection.
(E2) reward: speed_deficit_cost 0.6 -> 1.5 only where the plan speed is > 3 m/s (braking zones / straights), so arriving early
     at the corner speed is charged; hairpin cores untouched (plan infeasible there). Needs a small code flag (deficit only
     above a plan speed).
(E3) measure first: braking point / decel of 91 vs the PLAN in the sim (is the sim car braking before the plan's braking point?).
AGREE / OBJECT? Which to run, and the smallest safe version. Max 300 words.
