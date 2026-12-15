# Round 150 — URGENT before the 13:00 car test: SIM-TO-STACK GAP. Investigate deeply (you may use many tokens; read-only, run any
# read-only analysis you like).
FACT: in the CB1 GPU-sim evaluation (handoff_5090/tools/lap5_traj_lock.py from /home/daehyeok/projects/ad_h2h15/src/f1tenth, 32 runs x 5
laps, CB1_p50.yaml + CORNER_DRAG=1, SLEW_LOW_DOWN=3) the 5060 chain improves: 171@24M 56.76 s 31/32 -> 180@24M 56.25 32/32 -> 181@24M
55.93 32/32 -> 190@24M (narrow CB1N sim) 55.51 32/32. But in the REAL-STACK closed loop (tools/agent_sim_h2h.py --scenario solo, the real
agent_node with PF localization on maps/run_1215_2022 + the same GPU sim physics, track Final1215L_l1207) the solo results are:
171: 0/6 crashes (lap med 11.02); 181: 6/6 crash at s 31.9-32.1 (left loop entry) at 3.6-4.2 m/s; 190: 6/6 (5/6 with brake_onset_rate 0);
407 earlier: 0 crashes. (180 / 172 running now.) The car itself ran 407 fine (11.51 s) and never crashed at s 32.
TASK: find the root cause of the discrepancy (what does the closed loop feed the policy or apply that lap5 does not: observation
construction (LiDAR downsampling / normalization / preview features from the PF pose vs the sim's synthetic loc noise / speed input /
action history), timing (async loc, 40 Hz vs dt), node speed pipeline (slew, onset, kick, steer map / servo calibration / cmd gain /
side gains), sim settings differences in agent_sim_h2h.py vs lap5 (override file, CORNER_DRAG, loadx, slew, steering delay, linkage),
and why only the newer checkpoints (trained longer / on CB1N) fail at the left-loop entry. Propose (1) which model to drive at 13:00,
(2) how to make the GPU training / evaluation match the stack so the chain stops learning stack-fragile behaviour (e.g. evaluate every
checkpoint in the closed loop, train with the node's exact pipeline features). Files: tools/agent_sim_h2h.py, tools/agent_replay.py,
src/f1tenth_ros/f1tenth_stack/f1tenth_stack/agent_node.py, src/f1tenth/utils/{observation,preview,localizer}.py,
/home/daehyeok/projects/ad_h2h15/src/f1tenth/utils/gpu_sim.py, /home/daehyeok/projects/ad_h2h15/handoff_5090/tools/lap5_traj_lock.py,
configs: src/f1tenth_ros/f1tenth_stack/config/agent_preview_race181g_finL_vg.yaml, /home/daehyeok/projects/ad_rmasim/src/f1tenth/results/
rma_main1205/cal/cfg/CB1_p50.yaml, /home/daehyeok/projects/ad_h2h15/src/f1tenth/configs/task/sim_override_1216_cb1*_ap30.yaml. Max 600 words.
