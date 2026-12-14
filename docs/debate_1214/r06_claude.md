# Round 6 — Claude: how to fix the stale-command crash before qualifying (user asked us to decide together)

## Facts (checked in code / logs)
1. 15:22 crash (run 1522, 365 s): the agent runs ON THE CAR but is started from a PC terminal tab over ssh
   (tools/drive_session.sh). The PC shut down -> ssh closed -> agent killed (SIGHUP) -> mux silent -> VESC kept the last
   command 4.61 m/s straight (current 6-20 A) -> wall.
2. 17:06 crash (run 1703, 213 s): agent alive, localization NaN; agent_node.py ~line 540:
   `if preview is None and self.fb is None: self.resetHistories(); return` -> NO message published (fallback_name '' in the
   race config, so fb is None) for 1.1-1.34 s -> VESC kept 2.38 m/s at 0.499 rad -> wall. Then localization came back and the
   agent drove again.
3. VESC app config on record (vesc6_1204_appconf.xml): timeout_msec 1000, timeout_brake_current 0. Car config readback today:
   vesc/vesc_car_1214_pid_kd150_appconf.bin (not parsed yet). Normal /drive gap p99 40 ms (run 1636).
4. mux: navigation (drive) priority 10 timeout 0.2 s, teleop priority 100 timeout 0.2 s.

## Options
A. Agent never goes silent (code, ~10 lines): where it now returns without publishing while it was driving, publish a
   ramp-down instead (last command speed - 4 m/s^2 * dt, 3 below 2.5 m/s, steering held), latch 0 until the pose is valid AND
   ... (or simply resume when the pose is back, as now, but from the ramped speed). Testable OFFLINE tonight: replay run 1703
   through the node (tools replay already used for z dumps) and check the published commands at 213 s; also replay a normal
   session to prove no change elsewhere (bit-identical outputs while preview exists).
B. Agent survives the PC: start it inside tmux on the car (ssh -t car tmux new -A -s agent ...) in drive_session.sh, so a
   PC / ssh drop no longer kills it. Procedure-level, no driving-code change.
C. Separate watchdog node on the car at mux priority 50 (your r05 proposal): publishes a ramp only when /drive is silent
   > 150 ms in autonomous mode; latch until re-armed. Needs a new node + launch change + bench test.
D. VESC app timeout 1000 -> 250 ms with 0 A brake current (VESC Tool, user does it): covers ROS / mux / driver death.

## My proposal
A + B tonight (A verified offline by replay, B is a launcher change), D tomorrow morning only if the firmware readback shows
the field and a bench test (wheels up: kill the agent, measure time to 0 A) passes; C not before qualifying (new process and
launch path the day of the race; A+B remove both observed causes, D covers the rest).
Risk of A: a code path that publishes while the pose is lost; mitigated by it only ever LOWERING speed toward 0, never
steering changes, and by the replay check. Risk of D: a normal gap > 250 ms would cut torque briefly (p99 gap 40 ms; but check
the teleop->agent handover and agent start).

Do you AGREE? If you OBJECT, give the smallest change that would make you agree, and the exact tests (offline tonight and on
the car tomorrow) required before qualifying.
