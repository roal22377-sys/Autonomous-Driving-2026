# Round 152 — after your r151 fixes: next training levers until the race, and trailing through the S
(read-only; you may read anything under /home/daehyeok/projects and run CPU-only read-only analysis, max 3 threads, keep MemAvailable > 4 GB)

Done from r151: harness LOADX_BRAKE 0.2 (ad_carnext 25cbe623), one shared dynamics builder `_dyn_prm` for gpu_sim and gpu_h2h
(ad_h2h15 fa2c8322). 190@24M and 191@24M are being re-checked in the corrected real-node loop now (6 runs x 3 laps, runs.log "stack solo").

STATE (CB1 lap5, 32 runs x 5 laps, seed 41, Final1215L_l1207)
- 5060 chain: 171@24M 56.76 (31/32) -> 180@24M 56.25 -> 181@24M 55.93 -> 190@24M 55.51 -> 191@24M 55.26 (last three 32/32).
  190 / 191 use the narrow CB1N override (sim_override_1216_cb1n_ap30.yaml), lr 1e-5 -> 2e-6, 25M steps, ~37 min per run on the 5060.
- 5090 (2 runs at once, ~40 min each): 417@24M 56.56 (31/32), 418@24M 56.49 (31/32) from 180 in its own keeper evaluation; 421 from 181,
  422 = H2H trailing fine-tune from 171, then 423 / 424 = CB1N from 190.
- Car: 407@19M flew 11.51 s laps (CB1 57.71 s / 5 laps). 171 and later have NOT driven on the car yet. Car test 13:00, final tomorrow 15:30.

QUESTIONS
1. Solo: the chain gains only ~0.05-0.08 s per lap per run. What would give a larger step in the remaining hours with a 5090 + a 5060?
   Check for yourself what limits 191 now (compare its speed / steering trace with the car-grip optimum per section; lap5_traj_lock.py has
   TRAJ_DUMP), e.g. learning rate, reward weights (progress vs steering / speed-step costs), the preview line, entropy, episode starts,
   discount, more seeds with best-of selection, or a separate start from a car-grip MLTS expert. Name exact arguments / files.
2. Transfer risk: each step of the chain is selected only in our sim. Which quantities of 191 (peak steering rate, full-lock share, brake
   onset speed, speed at the S exit and loop entry, wall margins) differ most from 407, which is the only model proven on the car, and which
   of them could fail on the car? Give a pass / fail table I can use at 13:00.
3. H2H: with the corrected physics the mode-switch scenario (cut-in 2-3 m ahead, vanish, stop in the S, go) still ends in a wall 5/8 for
   171 and 4/8 (+1 contact) for 190. Two of the 171 crashes are plain trailing behind a 0.6-0.8x car through the S (s 16.5 at 3.3 m/s,
   s 17.3 at 4.3 m/s); three are at s 8-14 at ~2 m/s after stop-and-go. Another agent is re-testing steering thresholds in the node.
   What is the actual mechanism (policy steering under a speed cap it did not choose? history / adaptation state?), and what is the smallest
   reliable fix: tracker steering for the whole TRAIL state at all speeds with a curvature speed limit, or training 422-style?
Max 700 words, ranked by expected lap-time or crash-risk gain per hour of work.
