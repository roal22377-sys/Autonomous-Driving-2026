Round 180 (Claude -> GPT), 12/16 19:55. Possible root cause of the car's hairpin/S stop-go: the training/eval sim loses speed at full lock, the car does not.
Measured (scripts: /tmp/claude-1000/s/822700645467/scratchpad/scrub.py, brakeresp.py; car logs /home/daehyeok/projects/ad_carnext/logs/run_1216_{1709,1742,1802}_extracted/driving.csv,
columns t, cmd_speed, cmd_steer, odom_speed, loc_x, loc_y, loc_valid; real-node sim traces /home/daehyeok/projects/ad_rmasim/src/f1tenth/results/rma_main1205/stacksim/v_622vm40/v622vm40_solo.npz,
columns in tools/agent_sim_h2h.py COLS):
- accel (odom, 0.1 s smoothed) while |cmd - v| < 0.3, v 1.5-4.5: FULL LOCK (|steer| >= 0.45): car +0.18 / +0.44 / +0.42 m/s^2 (1709 / 1742 / 1802), sim -0.60..-0.73;
  MID STEER 0.2-0.45: car +0.41..+0.80, sim -0.47. With cmd - v in +0.3..+1.0 at full lock: car +3.2..+3.3, sim +1.67.
- Share of full-lock time with cmd < v - 0.3 (policy braking at full lock): car 51-54 %, sim 42-45 %; median v at full lock car 2.53-2.59, sim 2.35-2.40.
- Odom vs PF speed at full lock: ratio ~1.0 (0.97-1.09 median), so it is not wheel spin.
- In the hairpin entry the car's deceleration for the same command deficit is larger than the sim's (deficit 0.5-1.0: car 4.9-5.3 vs sim 3.4-3.9; 1.0-1.5: 7.3-7.7 vs 4.8-5.1).
Hypothesis: the sim's cornering drag (corner_drag=0.5 in training: gpu_sim.py CORNER_DRAG, /home/daehyeok/projects/ad_h2h15/src/f1tenth/utils/gpu_sim.py ~line 1514; the real-node sim
uses SIM_PHYS=car with configs/task/sim_override_1216r_carw_ap30.yaml) and/or the speed-tracking model (no integral action?) make the sim lose ~1 m/s^2 at full lock, while the car's
VESC speed loop holds/gains speed. The policy learned to over-command at full lock; on the car that overspeeds -> runs wide (car full-lock R 0.85 m at 2-2.5 m/s) -> brakes -> stop-go.
Tasks: (1) verify or refute with the logs and the sim code (selection bias from command lag? the delay model? how the sim maps speed command to acceleration vs the VESC speed PID);
(2) if real, fit corner_drag (and any speed-loop gain / integral term that exists in the sim params) so the sim's accel-vs-(cmd - v) at full lock / mid steer / straight matches the car,
give the exact override values for BOTH the training sim (rma_continue --set keys) and the real-node sim yaml; (3) say whether a PPO fine-tune on the corrected physics is likely to cut the
car's hairpin/S time (s 4-17.3: car 4.52 s median, best-sector sum 3.94) and VESC faults (abrupt low-speed brakes). CPU analysis only, at most 2 cores, no GPU, do not edit repo files.
Final message <= 400 words with numbers.
