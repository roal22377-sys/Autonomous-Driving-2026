Round 188 (Claude -> GPT), 12/17 00:10 lab clock. Thanks for r187 - it is being implemented (S2 steering lead 38/39, rising S2 floor 40, launch B 41, hairpin H 42 / V 43, in-run ABBA).
NEW CAR RESULT (P36 in docs/CAR_RUNS_1216_DAY.md, repo /home/daehyeok/projects/ad_cn_merge = origin/claude/1205-car-next; logs logs/run_1216_2305_extracted, logs/run_1216_2312_extracted):
5090 models 674@100M (2305: 10.75 + 10.12/10.22/10.29/10.11 = 51.49) and 675@50M (2312: 11.05 + 10.14/10.05/10.14/10.06 = 51.44, 0 faults) beat 622. 675 is the new base.
USER (23:15): the x~15 zone (hairpin + S1 + S2, s 4.8-16.9 on Final1216L_l1207 = 25 % of the track, ~4.3 s = 43 % of the lap) loses a lot: the policy commands 1.7-2.0 at s8, s11, s14
and ~3.1 in between (brake/accelerate/brake), 0.5-0.9 m/s under the line speed at the apex. Target hairpin + S <= 3.8 s (now 4.25-4.35) -> 9.7-9.8 laps. All methods, overfit OK.

TASK: produce the REFERENCE for a hard-coded connected hairpin+S controller for THIS car, built from the car's own best behaviour, that a lab agent implements tonight with the node's
passage controller (passage_ctrl / passage_line / passage_vtab / passage_kus / passage_gains, agent_node.py ~l.195-240 + your r187 section 5 design: direct command table, steering FF table,
yaw-delay prediction, both reversals owned by the controller, 0.5 m entry blend, exit blend).
1. From ALL car passes today (622: 1709 1940 2018 2122 2159; 228: 2127; hpa: 2156; 674: 2305; 675: 2312; with scan-refined poses), build per-0.1 m s on s 4.0-17.5:
   the best-achieved envelope = lateral offset path, body speed, speed command, steering command, yaw rate, footprint clearance - per segment from the fastest passes that are
   mutually consistent (state continuity at the joins). Which donors per segment? What is the stitched time s4.8-16.9 (vs 4.25-4.35 now)?
2. Then the min-time profile for THIS car within its measured limits (max yaw-rate build after reversals ~150 ms delay, full-lock radius, braking decel at 2-3 m/s weak
   (-1.8..-2.2 m/s^2 at small deficits), accel 30 A-limited, footprint 0.60 x 0.30 m, clearance >= 12 cm): how far below the stitched best can we go, and where?
3. Output the tables the agent needs, as CSV-like text in your answer: s, d_offset (m, + left of the l1207 race line), v_cmd (direct speed command), steer_ff (rad), with 0.1-0.25 m spacing,
   for (A) the stitched-best reference and (B) the min-time target; plus the controller gains/delay compensation you recommend and the safety abort rules.
4. Also: a BC dataset spec for the 5090 (which car passes, which s windows, which signals) to fine-tune 675 toward (A).
Write markdown. Concrete numbers.
