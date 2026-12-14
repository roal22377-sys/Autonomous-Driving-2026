# 12/14 qualifier training debate (Claude <-> GPT-6.2-astra xhigh)
Shared material so both sides see the same evidence. Rounds are appended as `rNN_<who>.md`.

| file | content |
| --- | --- |
| 00_brief.md | situation, measurements, current plan, questions (round 0) |
| data/sections_car.txt | car laps cut into corners / straights vs plan (logs 1427, 1522, 1625, 1636, 1642) |
| data/sections_sim_sweep.txt | model 91 in the sim, same sections, per physics setting (file names: sw_L_* = left-only braking load transfer, sw_b*_a* = both sides, lt_* = line l1207 vs k100, tr91 = old sim) |
| data/lap5_sweep.txt | 5-lap standing-start totals for the same runs |
| data/runs_log_1213_1214.txt | training queue log (runs 124-133, evals, decisions) |
| config/ | training / eval sim overrides, run 132 command, queues 132 / 133, sim code diff (LOADX, slew, left-only) |
| scripts/ | analysis scripts (segs.py car sections, segs_sim.py sim sections, lap5_traj.py sim rollouts, openloop.py real-entry replay, realobs_entry.py real-observation command test) |

Car logs: logs/run_1214_*_extracted/ (driving.csv, sensors_core.csv, scan.npz). Course: src/f1tenth/installation/maps_real/Qualify1213_l1207.npz, Qualify1213_k100.npz.
