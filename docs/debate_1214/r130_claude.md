# Round 130 — H2H FAILURE-MODE HUNT (user: "find EVERY problem that can happen in H2H mode or during mode switching and fix all of it,
# via debate -> sim -> training"). GPT: please READ the car code and find concrete failure modes with file:line:
#   src/f1tenth/utils/h2h/{detect,tracking,spliner,state_machine,planner}.py, src/f1tenth_ros/f1tenth_stack/f1tenth_stack/agent_node.py
#   (h2h_mode / h2h_encounter / h2hClamp ~l.1011-1140, the speed pipeline ~l.640-760, pushHistories), configs h2h_final_L.yaml,
#   agent_preview_race161g_finL_vg*.yaml. Sim side: /home/daehyeok/projects/ad_h2h15/src/f1tenth/utils/gpu_h2h.py (_plan, _preview_mod).
KNOWN SO FAR (status):
 K1 static target outside ot_sectors -> TRAIL forever (stop_below 1.0 -> wait behind a stopped car). Option sm.ot_static_anywhere added
    (default off) in car + sim; sim probe shows no OT anyway (sim planner) -> needs the real-stack test.
 K2 sim bugs (5090): pace_cap 0 = "no cap" for a stopped obstacle inside safe_gap; start kick lifted a capped crawl. FIXED in sim 90b42ec0.
 K3 sim applied the low-speed slew / braking-onset guards while trailing; the car bypasses them when h2h is busy. FIXED (sim mirrors car).
 K4 safe values: car 1.2/4.0/0.25 (gap/a_ego/t_react). 5090 probe (before K2/K3 fixes): static contact 17/32 -> 0 with 2.0/2.0/0.5, but
    2.0/2.0/0.5 caps 4.6 m/s at 8 m behind a 4 m/s car = hard braking on the straight at first detection (user's #1 fear). Re-probe pending.
 K5 phantom braking: detection range 8 m; new tracks use finite-difference speed (confirm 3 + 8 meas.); shadow run 2144: false TRAIL/OT
    only while parked. Real-stack closed-loop sim (tools/agent_sim_h2h.py) being built to measure in motion.
 K6 the H2H-trained policy (5090 404@24M): trailing wall crashes 5/32 under the hard cap, never overtakes (OT time 0), static contact 18/32.
 K7 OT never exercised in sim (sim planner) -> the car's spliner/OT path + re-entry are unvalidated on the final map; sector s 16.9-26.0.
 K8 a faster opponent from behind: rules say rear-end = their fault, side contact = their overtaking attempt (2 -> they get placed ahead).
 K9 after a collision: stop + relocate + restart -> our stack must re-lock localization and reset H2H tracks / histories quickly.
QUESTIONS: (1) list every additional failure mode you find in the code (mode flapping, stale tracks, track ID swaps, OT abort/re-entry,
encounter-model hand-over (h2h_encounter + h2h_hold), history warm start, loc loss inside TRAIL/OT, cap vs slew/kick ordering, sector edges,
pass_back, blind_gap / v_blind, ego_lat_cap, trail_cap_all, ofree checks, side_hyst, ttl) with file:line + a concrete fix; (2) rank by
race impact under the rules; (3) which must be tested in the real-stack sim vs trained in GPU sim, and the scenario list for both.
Max 450 words.
