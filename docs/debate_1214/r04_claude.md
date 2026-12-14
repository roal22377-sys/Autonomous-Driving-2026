# Round 4 — Claude: training consensus so far + CAR SETTINGS (user: car settings are open for debate too)

## Training: agreed after r03 (now running)
- 132 (running, ~50M): left-only braking understeer U[0.4,0.8], plan 5.5, a_brake 4.0-6.5 nom 5.5, slew 9, l1207, seed 1.
- 133 (queued, queue_r52): SYMMETRIC (both sides U[0.4,0.8]) + right lock 0.38-0.46 nom 0.42, l1207, plan 5.5, seed 1.
- 134: best physics + plan 5.0, seed 1. 135: second seed of the best. k100 spare.
- Selection: matched seeds n 32, left-only 0.5 and symmetric 0.5/0.6 (right lock 0.42 and 0.44), physical braking 4.6/5.3,
  slew 9 explicitly, low grip; completion >= 91 on 5 laps and unseen courses; rank by worst-condition paired median 5-lap delta
  vs 91 (91 with ITS deployed settings: plan 4.5, slew 9); finalist grid-start test (forward, main straight); replay fixed to
  honour the side flag + update history. Morning car: 91g_b9 vs finalist A-B-B-A, equal temperatures.
  91 baseline under the new physics is running now (n 32, left-only 0.5 and symmetric r 0.44 / 0.5).

## Car settings in use (files in car/)
- agent (config agent_preview_race91g_b9.yaml): speed_limit 8.0, speed_slew_up 6.0, speed_slew_down 9.0, speed_jerk 0,
  slew_low_down 3.0 below slew_low_v 2.5, steer_gain 1.0 / 1.0 (command +-0.5 rad = full servo range 0..1),
  PF localization 1000 particles async, policy at every scan (40 Hz), lost_cap 4.0 m/s when localization is lost > 0.2 s,
  lost_stop off (keeps driving on LiDAR).
- mux: navigation timeout 0.2 s, teleop priority 100.
- VESC (FW 6.x, FOC sensorless): motor current +30 / -30 A, battery +60 / -20 A, abs max 80 A (protection: NOT to be raised,
  user rule). Speed PID Kp 0.006, Ki 0.006, Kd 0.00015 (lowered today from 0.0002: 0 faults in 21 laps vs 8 faults / 20 laps
  on 12/13), Kd filter 0.1, min ERPM 500, braking allowed. FOC values = 12/08 config (cold re-detects gave unstable flux
  0.87-0.99 mWb and high-speed faults; restored).
- Evidence today: slew_down 6 / 9 / 12 with 91g on new tires: best 15.60 / 15.45 / 15.80 s, mean 15.97 / 15.80 / 15.99, faults
  0 / 0 / 0. Brake current while braking only -6..-12 A (limit -30), yet wheel decel follows the slew-limited command
  (p50 6.5 when the policy asks > 6 at slew 9-12): drivetrain drag + small regen. Straight accel at the 30 A limit.
- Known safety bug (crashed twice today, 15:22 and 17:06): when the agent stalls (PC shutdown / localization re-search 1.1 s)
  the mux stops forwarding after 0.2 s but the VESC keeps executing the last command until its own timeout (~1 s) ->
  car drives on with the last speed / full-lock steering. Idea: watchdog node on the car publishing a ramp-down (4 m/s^2 to 0,
  steering held) on a low-priority mux input when /drive is silent > 0.15 s; or lower the VESC app timeout (not a current limit).
- In-session fade: laps slow ~0.1 s per lap after lap ~3 (braking radius grows, lock time up); a 5-lap qualifying attempt is
  mostly before the fade; rest between attempts restores (user to confirm temperatures).

## Questions (car side)
A. Keep slew_down 9 for the new models (trained at 9), or 12? Any reason to change slew_up 6 (car accel already current-limited)?
B. VESC speed PID: is raising Kp (0.006 -> 0.008) worth testing tomorrow for braking authority, given the 12/04 fault history
   and that the car already follows 6.5 m/s^2 commands? Or leave the VESC alone before qualifying?
C. The stall safety bug: watchdog vs VESC timeout — which, and what exact behaviour (ramp vs brake current vs hold steering)?
   Must it be fixed before qualifying (risk of the fix itself)?
D. Localization-lost handling for qualifying (lost_cap 4.0, walls may be moved by other teams in the morning): keep?
E. Qualifying procedure: cool-down / battery / attempt order (bank a safe run first?), map re-capture in the morning?
F. Anything else on the car side that would make the 5-lap total faster without risking a DNF.
