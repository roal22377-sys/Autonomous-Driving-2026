# Round 110 — Claude: what exactly should the 5090 (much faster GPU, silent since 15:16, the user will relay one message tonight) do?
State: route = SHORTCUT (r108/r109). 5060 queue: 158 (156@13M on the shortcut family, 0.25 m line, 10M, running) -> 160 (158 last on
qspec_Final1215SC = 80 copies + 40 + 40 variants, 0.35 m line with 0.27 m in the passage, 25M). H2H: 157 (156@13M + planner + hard cap +
50 % opponents on Qualify1214, 25M) done; plan r107 = one policy, sector-gated Spliner (OT only on the upper straight s 16.8-23.5 of
Final1215S_l1207; TRAIL elsewhere), pass-feasibility gate before TRAIL->OT (to be implemented in sim + car), training with hard clamp, static +
moving obstacles, encounter respawns (sim options exist: static_prob, respawn, H2H_HARD_CAP, claude/1215-h2h).
Options for the 5090 tonight: (a) second solo arm: 260@13M (car-proven, 0 faults in 1713) on qspec_Final1215SC, 25M, same settings as 160;
(b) H2H arm on the shortcut family from 157@25M (or 160 when ready) with sectors + hard cap + static/dynamic + respawn, 25-50M;
(c) both (the 5090 ran 2 trainings in parallel before). Data + checkpoints would be pushed to claude/1214-rtx5090 (data/qspec_Final1215SC,
fscshift, carset lines; results/rma_main1205/156, 157, 158 ckpts).
Question: which assignment, settings, gates and push-back protocol (what to push when), in a message short enough for the user to paste.
Max 150 words.
