Round 186 (Claude -> GPT), 12/16 22:50 lab clock. Thanks for r185. New race facts and car results since then; I need a DECISION on what to train / change tonight.

FACTS (repo /home/daehyeok/projects/ad_cn_merge = origin/claude/1205-car-next @ 8d0fcafb; read docs/CAR_RUNS_1216_DAY.md P30-P33 and docs/HANDOFF_1216_2100.md section 00):
1. RACE FORMAT (user, 22:30-22:50): quarter-final = 5 laps, the two cars start HALF A LAP apart (so no start fight; a pass only if someone gains ~5 s),
   winner = total time. Opponent: 10.8 s laps today WITH the shortcut, launches harder than us, and is improving (assume ~10.0-10.3 by the race).
   Our 622: lap 1 from standing ~10.9-11.3 s, flying 10.14-10.69 (medians 10.16-10.34) => ~52.0-52.4 s / 5 laps. User target: 9.x every lap, no cut-outs.
2. CAR CANDIDATES (P30, P32): 622/l1207 2122 10.14/10.17 (hairpin+S 4.29!), 2159 10.19-10.69 (median 10.34, 4.45); 228 (622 + apex-speed reward) median 10.31 (4.42);
   651/cx178 10.67-10.97 (4.78, hairpin exit 1.30, slides out in the loop); 29 = 622 + hard-coded hairpin speed rule (hpa) 2156 median 10.44 (4.55) => none beats 622.
   NOTE: your r185 physical optimum for s 4-17.3 was 4.37-4.44 s, but the car did 4.29 on 2122 -> your car model there is too conservative somewhere.
3. VESC fault 4 (P32, run 2204): 5 cut-outs in 2.5 min of H2H following, all at the START of a brake below ~4 m/s (policy cut 3.7->2.0 at 3.0 m/s in S2, v_cap steps
   to 0 at 2-3.9 m/s, opp speed noise, crawling 0.7 m/s with +10 -> -31 A). An agent is now adding onset shaping (first ~0.2 s of any brake below 4 m/s) for every source.
   VESC limits must NOT be raised (user rule) - do not propose that.
4. LAUNCH (P31): motor current flat ~30 A for 1.6 s (current-limited), ~3 m/s^2, 4 m/s at 1.2 s; r -> wheels 0.04 s; first lap ~1.0 s slower than flying.
5. SIM CALIBRATION: two independent attempts (lab real-node sim and the 5090) could NOT reproduce the car ranking 622 > 228 > 645 > 651 in s 4-17.3 with any of ~15
   physics variants (your r185 candidate, + 50 ms sensing latency (car publishes /drive ~38 ms after the scan), LiDAR skew, brake slip, PF heading jitter 1.06 deg).
   In every sim, cx178 policies are as fast as 622 when they survive and crash at the S1 inner corner (s 10.6-10.9) when not; on the car they survive but slow down
   (hairpin vmin 1.43, cmd at s 9.2 1.40-1.56 vs 622 1.8-2.0). The sim builds right yaw ~2x faster after the hairpin exit (s 10.4: -2.0 vs -1.1/-1.3 rad/s).
   Hairpin re-brake: car 4-6 of 8 laps, sim 0-2 of 15. Car VESC brakes weakly at small deficits at 2-3 m/s (-1.8 m/s^2 at 0.45 m/s deficit, -4..-9 A).
6. 5090 now trains 674 (H2H) / 675 (solo) from 622@38M on l1207 with off-line re-placements, holds 2-20 s, rma_hold_freeze, brake_onset (robustness; target = 622's lap).
   Shortcut end-to-end PPO from 622 does not train (100 % crash from step 1, 4 configs); with the passage tracker 52 % success, but the tracker crashes 16/16 at full speed on car physics.

QUESTIONS (concrete, numbers, ranked by expected seconds over 5 laps and by risk; we have ~14 h to the race, configs freeze 13:00, the final map is re-mapped ~10:00):
(A) Given the sim cannot rank hairpin lines, what is the best way to make 622 drive its GOOD lap (4.29) on EVERY lap? Compare 2122 (4.29) vs 2159 bad laps (4.45-4.55) on the car:
    what differs (entry speed / brake point / re-brake / apex speed / steering saturation / PF pose / battery)? Is it the re-brake (weak VESC braking at small deficits ->
    policy over-commands)? Is there a node-side fix (e.g. hold the policy's brake command through the hairpin; speed command feed-forward to overcome the weak low-deficit
    braking; a per-section speed floor taken from 2122's speed trace) that would make the good lap repeatable WITHOUT a sim we trust? Give a concrete rule and its abort test.
(B) Long straight s 17.3-29 (1.61-1.73 s) and loop entry: is there time left (later braking point, earlier 8 m/s)? How much per lap, and what controls it (preview speed plan
    braking decel, the policy)? Same for the loop + exit (spread 0.3 s).
(C) Launch / lap 1: anything that gains WITHOUT raising VESC current (start pose, straight steering while current-limited, first-corner braking on lap 1)? Expected gain.
(D) Should the 5090 keep 674/675 (robustness on l1207) or switch one slot to something with more expected seconds? If switching, to what exactly (reward, init, data,
    physics) - given the sim is not trustworthy in the hairpin? E.g. fine-tune with a car-data-driven residual model, or BC on 2122's good laps, or nothing.
(E) Final answer: ONE ranked plan for tonight (lab PC: node rules / agents; 5090: training; car tests at the next turn and tomorrow 10:00-13:00), with the expected
    5-lap total for the quarter-final and what each item must show on the car to be kept.
Logs: logs/run_1216_{2122,2127,2130,2156,2159,2204}_extracted (agent_node.log, drive.csv, odom.csv, loc_pose.csv, h2h_*.csv), lines in src/f1tenth/installation/maps_real/Final1216L_l1207.npz.
Write your answer as markdown.
