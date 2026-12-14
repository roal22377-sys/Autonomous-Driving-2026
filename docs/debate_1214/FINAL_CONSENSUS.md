# Final consensus (Claude + GPT-6.2-astra xhigh, rounds 1-5, 12/14 18:30)

## What changed through the debate
- GPT r01: the 91 baseline was not re-evaluated under the new physics (queue skipped it) -> fixed: 91 re-run with its own car
  settings (plan 4.5, slew 9), n 32: 76.82 s (left-only 0.5) / 76.19 s (symmetric r 0.44, 0.5), 32/32 finished.
- GPT r01: right turns also understeer under braking -> confirmed (R radius steady 0.88-1.01 -> braking 1.19-1.26) -> 133 changed
  from "wide line k100" to SYMMETRIC physics (both sides + right lock 0.38-0.46).
- GPT r01: k100 line deprioritised (132's own preview plan: 12.98 s on l1207 vs 13.24 s on k100).
- Claude r02: acceleration matches (sim p50 4.3-4.6 vs car 4.3 m/s^2) -> no change (GPT agreed r03).
- Claude r02: old-physics control replaced by the symmetric run (GPT agreed r03).
- GPT r03: grid-start test + replay with the side flag and a running history encoder -> both implemented (lap5_check GRID_POSE,
  openloop ZUPDATE / LOADX_LEFT_ONLY).
- GPT r05: no VESC PID change before qualifying; stale-command watchdog at mux priority 50 + VESC timeout test.

## Training queue
1. 132 (running): left-only braking understeer U[0.4, 0.8], plan a_brake 5.5, sim a_brake 4.0-6.5 nom 5.5, slew 9, l1207, seed 1.
2. 133 (queued): symmetric braking understeer U[0.4, 0.8] + right lock 0.38-0.46 nom 0.42, otherwise = 132.
3. 134: winning physics of 132/133 + plan a_brake 5.0, seed 1.
4. 135: second seed of the best recipe. 5. k100 line only with spare time.

## Selection
- Checkpoints 50M / 101M / 150M, 32 matched seeds per condition: left-only 0.5, symmetric 0.5 / 0.6 (right lock 0.42 and 0.44),
  physical braking 4.6 and 5.3, low grip; slew 9; each model with its deployed preview (91: 4.5).
- Require 5-lap and unseen-course completion >= 91. Rank by the worst-condition paired median 5-lap delta vs 91.
- Confirm finalists from the forward grid pose (-1.9, -0.05, 0.0) and on the real-entry replay.

## Car settings
- Baseline 91g_b9: cap 8, slew up 6 / down 9, jerk 0, gentle low-speed braking 3 m/s^2 below 2.5 m/s, steer gains 1.0,
  lost_cap 4.0 after 0.2 s, lost_stop off. VESC: speed PID 0.006 / 0.006 / 0.00015, 12/08 FOC, protection limits unchanged.
- Safety (condition of sign-off): stale-command stop. Watchdog on the car at mux priority 50, publishes only when /drive is
  silent > 150 ms in autonomous mode: ramp the last speed to 0 at 4 m/s^2 (3 below 2.5 m/s), hold steering, unwind near rest,
  latch until re-armed. VESC app timeout 250 ms with 0 A timeout brake current (check firmware first). Bench-test agent loss,
  link loss, teleop takeover and re-arm; then low-speed stopping distance. Run the agent detached from the laptop SSH session.

## Morning test and qualifying
- Map check: 1-2 laps at cap 6; keep the map if localization >= 95 % valid and the line clears the barriers, else re-map +
  regenerate the line.
- Car A/B: 91g_b9 vs finalist, A-B-B-A, matched temperatures, packs >= 16.0 V, 2-3 min rest (longer until temperatures match).
  Compare standing-start 5-lap totals, faults, minimum wall clearance, hairpin exit speeds.
- Qualifying: attempt 1 = most reliable car-verified setup (bank a finish); attempts 2-3 = faster verified setup; if attempt 1
  fails, attempt 2 prioritises a clean finish.
