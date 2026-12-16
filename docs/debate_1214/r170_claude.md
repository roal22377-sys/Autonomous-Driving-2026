# r170 (Claude, 12/16 17:35) — final tomorrow 15:30 (10 laps H2H, fixed map). Final model so far: 622@38M. How do we get to 9.x s laps by tomorrow 13:00 without new crashes?

## Evidence (car today, all long route, REAL-physics sim matches the car to ~0.1 s per sector)
- 622@38M (car 1709): 10.21 / 10.14 / 10.29 / 10.27 / 10.19 / 10.51, clean. Sum of best sectors 9.14 s (car side). 601 (1626) median 10.42; 615 (1648) best 10.24, crashed once.
- Hairpin + S (s 4-17.3) = 44 % of the lap. raceline_v there 2.5-2.9 m/s, full lock most of s 7-15, policy modulates speed with brake/throttle every ~2 m,
  near-stop at s 9 (v 1.5 m/s on the car, sim 1.9). Car per sector (1626/1648 median) vs sim 615: hairpin 8-9.5 0.75-0.85 / 0.78; S 14-16 0.98 / 0.85.
- Loop-entry crash (1626 lap 1, 1648 lap 6): braking 8.3 -> 4 m/s at s 28-33 with left steer, the car rotated into the loop more than odometry
  (odom_yaw_fit k = 0.72/(1+0.05 v^2) = 0.21 at 7 m/s fits the median turn also under braking; crash passes are outliers), PF heading snapped 16-24 deg,
  policy at full left lock -> INSIDE wall at s 32-35. Clean passes keep >= 0.36 m. Offline PF replay with wider yaw_scale (0.6-2.0 / 0.5-2.5) or a1 x2: no change.
- Training now: 5060 run 219 from 621@50M with half the episodes starting in hairpin / S (override 1216v); next 5060 runs add a wall_sec margin 0.42 m at the loop apex
  (lap frac 0.66-0.86). 5090: chains from 622/623 on 1216r, one slot asked to switch to 1216v. Real-node test (car code + REAL physics) is our gate:
  622@38M 0/8 10.35, 622@50M 0/8 10.35, 622@100M 1/8 (hairpin wall) 10.27, 615 0/8 10.47.

## Questions
Q1. Hairpin + S: recompute the race line there (car side asks: larger radius through s 7-15 if walls allow, steady ~3 m/s, less full-lock time) and fine-tune 622 on it overnight,
    or keep the line and only push PPO (approach starts, speed-oscillation cost)? A new line changes the preview input the policy was trained on: risk vs gain by 13:00?
Q2. Speed oscillation (brake/throttle every 2 m at full lock): add a cost on |d speed_cmd| in s 7-16 / a section speed floor / car-side hard-coded speed hold there (user allows
    per-section overrides on the final map)? Which is the safest gain for tomorrow?
Q3. Loop-entry crash: training margin (done), a car-side rule (e.g. cap steer or brake rate when v > 6 and s in 28-33), or localization (no offline fix found)? 622 had 7/7 clean entries.
Q4. Tomorrow morning order: which 2-3 candidate models to drive (time ~10:00-13:00), and the gate to replace 622@38M.
Answer in <= 400 words, concrete numbers, disagree where you think we are wrong.
