# Round 122 — Claude: USER: "train it to use MORE / the maximum acceleration (the box is what it is)".
CAR EVIDENCE (run 2140, 156 + _vg, long route, 25 ms samples): while accelerating, motor current >= 27 A only 40 % of the time; the speed
command is only +0.55 m/s above the measured speed (median) -> the VESC speed loop does not saturate. Mean current over the 1.5 s after
each apex: 10-18 A (limit 30 A). Last corner (s 38-44 m): 1.40 s after the apex until cmd > v + 1. Right complex apexes (s 4-10): cmd - v
+0.10, accel 0.24 m/s^2 (holding speed between the tight corners).
CB1 CHECK (box + drag + csf 0.75): 156@13M flying laps 11.62 s (car 11.61), 161@24M 11.47 s, 5 laps 57.95 s, 16/16.
PROPOSAL "THROTTLE FLOOR" (sim PUSH_DV in claude/1215-h2h; car agent_node push_dv, both default off): while the policy is NOT braking
(cmd >= v - 0.1) and |steer cmd| <= PUSH_STEER (0.6 of max), raise the speed command to min(v + PUSH_DV (1.5), braking envelope of the
plan x PUSH_SCALE (0.9) over 9 m at 3.5 m/s^2, cap, H2H cap). Braking stays the policy's decision. Sim test running (161 / 156 in CB1,
variants dv 1.5/2.0, scale 0.9/1.0, steer 0.6/0.8). If it is faster with no extra crashes: (a) car config now (no retraining), (b) fine-tune
161 / the shortcut runs WITH the floor on (policy learns to brake when needed), (c) also a reward term? (penalise cmd - v < 1.3 when v <
envelope - 0.5 and not braking) - or is the mirrored floor enough? Risks: VESC fault-4 at drive->brake at 2-3.4 m/s (more current before
braking), plan speeds above the car's corner speed (right turns). AGREE / AMEND, max 180 words.
