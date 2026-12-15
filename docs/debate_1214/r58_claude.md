# Round 58 — Claude: today's car problems, where the lap is lost, where the sim differs from the car -> how to fix (for 12/17 H2H + tonight)
Evidence (car branch logs/run_1215_*, CAR_LOG_INDEX.md; 5090 RESULTS_5090.md TO_TEAM 13:40 / 13:50; NEWS_5090.md 14:05):
P1 LOCALISATION (new today): per C0 approach, implied end-wall x = loc_x + cos(yaw)*LiDAR front range (+0.27 m) at 0.4-2.5 m range.
  12/14 every run (91/132/133/221): 9.6-10.1. Today good passes 9.4-10.4; ALL 7 bad passes (1311 crash, 1320/1349 stops, 1346 wide)
  7.8-8.2 => PF ~2 m BEHIND the real position at the turn-in (1311: wall 0.77 m ahead, PF thought 2.7 m). Same car code as 12/14; PF
  residual on the main straight +60 % (median 0.011 -> 0.018, p90 0.015 -> 0.029), elsewhere ~same => environment on the straight differs
  from the 12/14 map (people/objects/boards?). 91 brakes ~2 m earlier (onset x 0.7 vs 2.6-2.7 for 249/247) and absorbs it; 133 braked late
  on 12/14 (good PF) without crashing. Bodies: odom speed = LiDAR closing speed (no wheel slide).
P2 VESC FAULTS (ABS_OVER_CURRENT, -164 A, duty -0.95): speed-command steps > 1 m/s in 0.2 s at 2.5 < v < 3.5 m/s (above slew_low_v 2.5)
  on the C0 entry. 5090 fault_risk sim diagnostic: 91 0 % (car 0 faults), 247 26 % (car 4 faults), 249 71 % (fault + crash), every
  249-line / CAL fine-tune 39-89 %. The CAL physics fine-tunes (260-265) kept the step. 91 + CAL (145@13M) kept 0 %.
P3 PACE: 91 today 15.55/15.56/16.12/16.30/15.89 (12/14 15.27-15.62). Plan (grip-only MLTS) 13.55/lap; car loses ~2.2 s/lap, all in the
  hairpins (C0 +1.04, C1 +0.69, C2 +0.13, C3 +0.33; straights within 0.1 s). Hairpin min speeds C0 1.0, C1 1.2, C3 1.4 m/s; ~5.0-6.1 s/lap
  below 2.5 m/s. Lap fade today: time < 2.5 m/s 5.03 -> 5.54 -> 5.59 -> 5.65 -> 6.12 s (laps 1-5), commanded slow speed 2.02-2.06 ->
  1.95 in laps 3-4 (12/14: flat 2.03-2.11); battery 16.38 -> 16.29 (no sag). Other teams run 14.x with fast hairpins.
P4 SIM vs CAR: (a) N02 had the right sign for 249 vs 91 on the first car run, CAL (right lock 0.46 + front friction circle under braking)
  had it wrong; on the fresh-battery retry 249 = 91 (63.29 vs 63.53 s for 4 laps). (b) CAL still 0.7-1.1 s/lap slow for 91; corrected
  sim loses in the slow long-lock part of C0 / C2 (low-speed lock radius / lateral grip). (c) The sim has no PF error, no VESC current
  limit / fault, no command-step sensitivity. (d) realobs (recorded car observations) has been the best car-pace predictor.
Candidate fixes (please rank, add, object): F1 PF on straights: end-wall forward-range x-constraint / less odom trust / re-map before the
  final; train with 1-2 m longitudinal preview-position noise on straights. F2 training cost on the speed-command step above slew_low_v
  (and/or car slew_low_v 3.0). F3 hairpin speed: what actually limits 1.0-1.4 m/s at lock on the car (lock radius 0.86-1.0 m measured,
  front grip ~0.67), and what training / line change raises it without P1/P2 risk (later, gentler braking finished before lock; line
  radius). F4 lap fade (RMA latent drift? tyre?) — how to test from logs. F5 which sim (N02 / CAL / realobs / fault_risk) gates what.
Constraints: no VESC current/protection changes; wall margin 0.3 m; H2H final 12/17 on a new course (map 12/15 evening), both GPUs on H2H
from 15:30; qualifying 15:30 today with 91. AGREE/OBJECT, concrete, max 350 words.
