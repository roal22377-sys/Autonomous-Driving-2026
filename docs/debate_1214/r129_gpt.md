## Round 129

**Q1. Commit to long-route `156_vg`, throttle floor off. Release 408’s GPU slot.**

Even combining hard-coded centering, steering-delay compensation, BC and PPO, my Wednesday 18:00 forecast is repeatable simulated passage at 1.5 m/s, experimental 2.0–2.2, unproven car reliability. Hybrid results are 16/16 at 1.5 and 0/16 at 2.0. Localization jitter consumes nearly half the lateral clearance.

Break-even requires approximately 2.9 m/s. At 3.2, ten laps save 2.3 seconds. Assuming independent 4% restart-causing collision probability per passage, expected losses reach 2.68 seconds including penalties. The theoretical advantage remains real but inaccessible before race day.

**Q2. Keep both VESC guards.**

Acceleration and high-speed braking remain unaffected. Combined simulated cost is 0.33–0.39 seconds per five laps for late brakers. One fault causes approximately one second of coasting.

Wednesday, compare onset durations 0.15/0.10/0.15 seconds over matched-voltage five-lap blocks. Retain low-speed slew. Measure sector gains and current reversals. Abort on fault 4. Active H2H caps and TRAIL/OT bypass both guards, requiring separate testing.

**Q3. H2H priorities**

- **Phantom braking.** RSS operates even in GB. At 8 m behind a 4 m/s opponent, 7.2 m/s is justified. Evaluate against ground-truth path conflict and RSS. Reject optimistic speed priors. Keep `safe_a_ego=4`. Stationary stopping from 8 m/s requires 11.2 m including margins, exceeding detection range.
- **Switching.** Add exit hysteresis, preserve warm policy histories, retain conservative braking during localization loss, and enforce caps after slew/start-kick.
- **TRAIL.** Train capped cornering and stationary-obstacle recovery. 404’s five wall crashes and 18 static contacts disqualify it.
- **OT.** Disable pending demonstrated passes. Require swept clearance through reentry, side locking and safe aborts. Validate everything through the actual LiDAR stack.

**Q4. Through Thursday morning**

CB1 plus drag, 80% exact/20% shifted maps. Pure PPO, BC zero, no DAgger without a superior teacher.

- 5060 — 175–177, three seeds ×25M, 30% S approaches.
- 5090 — 156 solo fine-tuning and 409 H2H, initially 60% static/40% dynamic opponents.

Allocate two-thirds of slots to solo because most racing is uncontested.