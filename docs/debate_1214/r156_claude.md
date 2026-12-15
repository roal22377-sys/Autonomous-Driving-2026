# Round 156 — long route: how far is the policy from the PHYSICAL optimum, and what is the next bigger step?
(read-only; CPU-only, max 5 threads, MemAvailable > 4 GB. Another agent builds your r155 shortcut tracker; do not repeat that.)

STATE (CB1 lap5, 32 runs x 5 laps, seed 41; real node = tools/agent_sim_h2h.py solo 6 x 3 laps; clearance = LiDAR centre -> nearest wall at
s 16-18 m, p1 / p10 / p50 cm)
| model | 5 laps | real node | clearance | recipe |
| 407 (car-proven, 11.51 s on the car) | 57.71 | - | 36 / 40 / 45 | |
| 191 | 55.26 | 0/6 10.95 | 29 / 30 / 36 | CB1N, lr 1e-5 |
| 183 | 54.90 | 0/6 10.87 | 27 / 30 / 35 | 191 + wall_sec 0.314:0.388:0.40:3 |
| 185 | 54.58 | 0/6 10.80 | 30 / 34 / 40 | 183 + wall_sec 0.314:0.388:0.42:10 |
| 186 | 54.47 | 0/6 10.77 | 30 / 35 / 40 | 185@13M + same |
| 5090 423 | 54.90 | - | 26 / 30 / 35 | 191 + 0.40:3, lr 2e-5 max 3e-5 |
| 5090 424 | 54.93 | - | 29 / 32 / 36 | 191 + 0.40:3, speed_deficit_cost_hi 0.9 v 4.5, lr 1e-5 |
The nearest wall at the S exit is the OUTER (right) one: the car leaves the left corner (full lock at s 14-15.5) wide. In our sim car centre to
outer wall at s 16.5: 407 36 cm, 191 26, 185 30. Each 5060 generation (24M steps) now takes ~19 min but gains only ~0.1 s per 5 laps. KL
stays ~0.0014 (target 0.01).

QUESTIONS
1. Do for the long route (Final1215L_l1207, full closed lap) what you did for the shortcut in r155: constrained multiple shooting on the
   corrected CB1 dynamics (delay, steering rate, lock 0.46 / 0.46, slew, accelerator and brake limits, the node's braking guards) with
   >= 12 cm body clearance, >= 15 cm at the S exit. Give the optimal flying lap and a sector table against 186
   (/home/daehyeok/projects/ad_rmasim/src/f1tenth/results/rma_main1205/186/adapt/eval24M.pt). Where exactly are the remaining tenths?
2. If a clear gap remains (> 0.2 s per lap): the best way to close it in the next ~6 hours with a 5060 (one run) and a 5090 (two runs): tracking
   reward towards that trajectory, a new preview line from it, episode starts in the weak sectors, higher lr with a KL guard, lower steering
   or speed-step penalties, behaviour cloning of an optimal controller, best-of-seeds + weight averaging? Exact arguments, and what you would
   stop doing. If no clear gap remains, say so, and tell me what is better to spend the compute on.
3. The S exit still has 6 cm less outer clearance than 407. What does the physics say: how much lap time does 36 cm cost, and is a stronger
   wall_sec (or a longer section, from s 14) the right tool?
Max 600 words.
