# Round 158 — URGENT: the car's yaw inertia is 3-4x the simulator's. Verify, then give the right optimum and training setup
(read-only; CPU-only, max 5 threads, MemAvailable > 4 GB. The car test is at 13:00, the race tomorrow 15:30. Please answer within ~45 min.)

FACTS (docs/SHORTCUT_TRACKER_1216.md, section "실차 로그로 확인한 것"; fits in /tmp/claude-1000/s/822700645467/scratchpad/shortcut/car/sysid3.py,
stsim.py CARFIT)
- Fit on 3 car logs, checked on 2 others: yaw inertia 0.15-0.20 kg m^2 (gym 0.047; a uniform box of the car's size 0.14), pure steering delay
  ~0.107 s (sim 0.145). 0.3 s yaw prediction error 4.5 -> 3.3-3.8 deg. Steady-state cornering of CB1 is already right within 5-8 %.
- Car-like simulation (that fit + process noise + 17 % lost scans), 5 laps: 407 64/64 (11.28 / 11.53 s), 185 56/64, 188 106/128; 26 of 30 failures at
  s 37.5-41 m, inner (left) wall: median body gap 407 18 cm, 185 9, 188 7. In CB1 188 shows 19 cm there.
- Since your r157, the 5060 chain follows your optimized line (line_ref, offsets from the CB1 optimum): 189 53.90, 192 53.72, 193@13M 53.63 s
  in CB1. That optimum was computed with the too small yaw inertia.

I added `sim2real.yaw_inertia` (scale per episode) to utils/gpu_sim.py in ad_h2h15 and configs/task/sim_override_1216_cb2n_ap30.yaml (CB1N + yaw_inertia
2.5-4.0, nominal 3.4; steer_delay 0.08-0.15, nominal 0.11), evaluation config /home/daehyeok/projects/ad_rmasim/src/f1tenth/results/rma_main1205/cal/cfg/CB2_p50.yaml.

QUESTIONS
1. Check the inertia / delay fit independently from the car logs (they are referenced in sysid3.py). Is 3-4x right, how certain is it, and do tyre
   stiffness or the steering rate need to change with it (the fit has csr 6.3, steering rate 3.6 rad/s, left gain 1.089)?
2. Recompute the r157 periodic optimum on the corrected car physics (inertia x3.4, delay 0.11 s, >= 15 cm body clearance everywhere, >= 20 cm at the
   S exit and at s 37.5-41). Give the flying lap, the sector table, and the new signed offsets at integer metres for every section where they
   differ by > 5 cm from what the policy does or from the r157 offsets.
3. Is my CB2N randomization right for training (ranges, nominal, process noise such as yaw-rate noise, lost scans)? Exact values.
4. Should the next 5060 run start from 188, 192, 193 or 407 for this new physics, and which lr? And which model should drive first at 13:00?
Max 600 words.
