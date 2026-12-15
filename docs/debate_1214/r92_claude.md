# Round 92 — Claude: DEEP DIVE requested by the user: what is wrong today, where do we lose time, where do we NOT use the hardware's limit,
# and how should we TRAIN and set up the SIM tonight (5060 now; 5090 silent since 15:16). Please analyse the logs yourself too.
Logs: logs/run_1215_{1257,1410,1624,1643,1658,1713}_extracted (driving.csv: t, cmd_speed/steer, odom_speed, motor_current, loc_*; drive.csv;
sensors_core.csv VESC state; scan.npz), CAR_LOG_INDEX.md. Tools: handoff_5090/tools/corner.py logic (corners = plan v < 4 m/s).
My numbers (91 qualifying best 1643 / 1410, 260 1713):
- Time at full steering lock 41-45 % of the lap; corners +2.2 s/lap vs plan (C0 +1.1, C1 +0.6, C3 +0.4); at full lock yaw/kinematic 0.5-0.7
  (front saturated), a_lat only 3-4.4 m/s^2 in hairpins vs 7.5-9.4 p99 elsewhere (12/03); command < 1.8 m/s in 30-55 % of full-lock time.
- Motor at the 30 A current limit 23-28 % of the time (accel = hardware-limited; VESC limits are off-limits); vmax 8.3-8.4 at cap 8 (rule).
- Braking from > 5 m/s: decel median 4.8-5.4, p90 6.7-7.0 m/s^2 with braking current only -10..-12 A (limit larger) -> headroom?
- Coasting 5-6 %. Exits: low-speed accel 3.0-4.2 m/s^2 at 30 A.
- VESC cut-outs at drive->brake 2.2-3.4 m/s (low-speed filter ineffective 2.0-2.5 m/s, 3.0 m/s widening costs ~0 in sim).
- Box (1658/1713): accel -9 % at 30 A; LiDAR sees the box 0.22-0.31 m on the right in 13-52 % of scans (remount planned).
- Sim vs car per corner (91): C0 sim 5.30 vs car 4.86-5.04; C1 1.98 vs 2.12-2.16; C2 1.93 vs 1.70-1.75 (min v 1.62 vs 2.17); C3 1.85 vs 1.82-1.90.
  The late brakers (249/148/260) are 0.3-0.4 s faster in C0 on the car, but fragile (153 training crash 60-75 %, qualify eval 50 %).
Running: run 154 = 152@24M + pace_reward 60 + corner_time_cost 1.0 (r91); per-corner calibration sweep with frozen 91 (FLB 0/0.3/0.6,
a_brake 5.3/6.5, csf 0.67/0.80, loadx 0/0.2, left lock 0.44); UNSEEN for 91/152/148/153.
Questions: (1) rank where time is lost and which hardware limits are unused (with your own log numbers); (2) the training plan for tonight
(bases, reward, curriculum, what to drop); (3) the sim plan (which parameters to calibrate against which car measurements, held-out
check, how to keep generalisation for the unseen final course). Concrete, max 300 words.
