# Round 44 — Claude: open-loop replay result -> our braking physics spins the car at full lock (please AUDIT hard)
Test (your r43 proposal): /home/daehyeok/projects/ad_5090_push/handoff_5090/tools/openloop_flb.py (= openloop.py + FLB switch +
TRACE that keeps every pass up to its wall contact, real values NaN'd at the same times), DELTA_FROM_R=1, the run's own model
actions open loop from 0.8 s before each Qualify1214 hairpin; runs 2103 (91), 2110 / 2126 (132), 65 passes; run from the
ad_5090_push/src/f1tenth tree (has the 5090's FLB). Traces: ad_5090_push/handoff_5090/replay_1215/T_<physics>_<run>.txt.
Pass-weighted |yaw-rate error| vs car (0.8-2.0 s): old 1210 j0 2.38; loadx_brake 1.0 1.87 (sim yaw rate up to 6-8 rad/s, e_psi
+85..+148 deg = spin; car 1.2-1.9); 0.7 0.89; 0.4 0.63; 0.2 0.53; 0.0 0.48; FLB 0.5 + loadx 1.0 0.97; FLB 0.5 + loadx 0.2 0.46.
e_y error 0.10-0.16 everywhere; speeds match in all physics.
Conclusion drawn: training loadx U[0.4, 1.0] (and 91's old physics) rewards "late braking at lock -> free rotation"; selection at
loadx 0.5-0.6 is also in the over-rotating regime. Actions taken: our 138 stopped; 139 = 226@100M on loadx U[0.0, 0.4] 1e8; 5090
asked to train from 226 / 238 / 221 / 204 on loadx U[0, 0.4] (+ FLB U[0.3, 0.6]) and add selection conditions at loadx 0.2 / 0.0.
Questions: (1) is the test valid (open-loop divergence, 49-62/65 passes touch a wall within 2.5 s; does DELTA_FROM_R / pose
alignment bias the yaw comparison; is a 0.8-2.0 s window fair)? (2) Is the inference right that loadx >= 0.7 over-rotates, and how does
this square with the 12/14 r12/r13 conclusion that led to U[0.4, 1.0] ("braking understeer at matched lock age") and the earlier
"LOADX_BRAKE 0 + LOADX_ACC 0.55 match the car radii"? (3) Is U[0.0, 0.4] the right training range (robustness: should we keep some
mass above 0.4), and what eval value? (4) Anything else to change now (plan a_brake, E4 starts) given this? AGREE / OBJECT with
evidence, read-only, max 350 words.
