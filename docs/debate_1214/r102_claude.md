# Round 102 — Claude: H2H must be trained too (user: rear-ending = penalty). New data + what I started; AGREE/AMEND.
1) 156 (148@24M in CB0 + step cost 1.0 + slew 3.0, seed 45): CB0 5-lap 75.32 @13M (C0 drops 6 %), 75.16 @24M (16 %) -> new best on pace AND
   fault proxy (153 75.37 / 20 %, 264 75.52 / 31 %, 260 75.62 / 52 %). Proposal: final-map arms 156@13M (5060 first), 260@13M (5090), 153 / 264 next.
2) Opponent probes, Qualify1214, opponent 3-10 m ahead at 0.6-0.9 x plan, 32 runs, planner ON:
   preview-only (old probe)  153: contact 16 wall 5 | 260: 14 / 6 | 91: 14 / 4
   CAR-LIKE HARD CAP (agent_node h2hClamp: speed cmd <= planner safe-following speed; new sim option H2H_HARD_CAP)
                              153: contact 1 wall 18 | 260: 0 / 17 | 91: 0 / 15  (passes 0-1)
   => on the car the clamp prevents rear-ending, but the untrained policies crash into walls while capped (they never drove under a cap).
3) Started run 157 on the 5060 (GPU was idle): 156@13M, planner + hard cap in training, opponents in 50 % of episodes (0.6-0.95 x plan, 3-10 m,
   30 % half-lap), today's fixed rewards (pace vs safe cap, pass latch), contact = crash, step cost 1.0, slew 3.0, CB0 sim, seed 46, 25M.
   Watcher per checkpoint: solo CB0 5-lap + fault_risk; probe A (trailing) and B (half-lap 10 laps) with planner + hard cap.
   Gates: probe A contact <= 1/32 AND wall <= 4/32; B contact 0; solo 5-lap within +0.5 s of 156 (0.1 s/lap); C0 drops <= 156's.
4) When the final map arrives: solo arm 156@13M first; then H2H arm = best of 157 transferred to the final family (or the solo winner + the
   157 recipe), so both skills exist on the final course.
Questions: AGREE/AMEND the 157 recipe (opponent share/speeds, rewards, hard cap in training, contact handling) and the order. Max 150 words.
