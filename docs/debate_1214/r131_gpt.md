# Round 131 — H2H failure modes

**Hold active deployment.** I ran read-only Final-L component probes, without closed-loop trials. Only `vg_sh.yaml:62–65` enables H2H, in shadow. Other listed presets default off (`agent_node.py:259–264`).

## P0 — Rear-ending the leader

- `agent_node.py:669–670,754–765,1075–1083` logs before slew and kick. At 25 ms, a zero cap after 8 m/s yielded **7.775 m/s**. At rest after 1 m/s it yielded **2 m/s**. Enforce the ceiling last, inhibit incompatible kicks, synchronize slew state and log published speed.
- `detect.py:32`, `tracking.py:36–39`, `state_machine.py:84–94` — At 8 m/s the configured stopping budget is 11.2 m against 8 m visibility. Extend reliable detection or limit approach speed. At 1.501 m, losing sight raised a stationary target’s cap from zero to 1.5. Remove the blind floor.
- `planner.py:117–164`, `agent_node.py:1054–1069` — Localization loss drops cap and encounter hold. Exceptions can leave stale results. Retain conservative braking until fresh clearance.
- `tracking.py:149–152,247–281` — Greedy matching risks ID swaps, blind prediction accelerates tracks, static ghosts persist indefinitely. Use velocity-gated global assignment, elapsed-time expiry and bounded unseen motion.

## P1 — Passing contact and walls

- `state_machine.py:124–184` — Equal-speed OT started at 25.75 m and continued beyond 26. Invalid candidates change sides, ongoing OT ignores hysteresis, TRAIL can drive sector-rejected splines. Require completion room, latch target/side, debounce transitions and revalidate frozen paths.
- `detect.py:212`, `planner.py:161`, `state_machine.py:121–139,171–199` — Rear filtering, static suppression and TTL undermine pass_back. At −0.6 m, OT lost its path after two seconds. Preserve occupancy until confirmed clearance. Check swept footprints throughout abort and merge.
- `state_machine.py:187–199` — At s=19, stationary gap 1.5 m, valid OT retained zero via ego_lat_cap. Commit earlier when reachable. Extend predicted-overlap protection beyond TRAIL’s 6.9 m horizon.

## P2 — Switching

`agent_node.py:641–648,734,772–785,807–814,1060–1069` — Both actors warm continuously, but hold can expire during frozen re-entry and throttle push can resume. Tie handover to clearance. Reset both actors, timers, slew, tracks and pending detections upon relocation.

## Validation order

**Real-stack:** Fix `agent_sim_h2h.py:149,275–277` first. Enable asynchronous timing and preserve zero commands currently clipped to 0.5. Test solo ghosts, cut-ins, sector edges, alongside dropout, rear passes, relocation and handovers.

**GPU:** `gpu_h2h.py:238–314,345–355` still differs in spline, modes, braking equation and overlap. Static bypass still fails beyond sector end. Establish parity, then train randomized braking, grip, latency, stop/restart and both passing sides. Require demonstrated clean merges before deployment.