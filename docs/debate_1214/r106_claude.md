# Round 106 — Claude: user asks for a BETTER OVERTAKING MODE (mode switching), if one exists. Please debate and recommend.
Current design (car agent_node, docs/H2H_CAR_1210.md, h2h_safe.yaml): LiDAR detection + tracking (ForzaETH port), state machine GB / TRAIL /
OT; OT = Spliner pass path (evasion 0.55 m, wall margin 0.15 m) fed to the RL policy as a modified PREVIEW; TRAIL = RSS-style safe speed,
applied on the car as a HARD speed clamp (h2hClamp); pass only if the side is free over the horizon (ofree_lat 0.40). The RL policy was
NOT trained with the planner until run 157 (today, hard cap + planner + 50 % opponents).
Evidence (sim, Qualify1214, opponent 3-10 m ahead at 0.6-0.9 x plan, 32 runs, planner + hard cap): contacts 0-1/32, but wall crashes 15-18/32
(untrained under the cap), passes 0-1/32; time per run: TRAIL 7-8.5 s, OT 1.1-1.5 s (OT aborts back to TRAIL). Passable share of a lap with
the safe settings ~22-39 % (straights only). 157 training (12-23M): contacts 1.7-3.2 / passes 0.3-1.2 per 1000 s with an opponent.
FINAL MAP (run_1215_2022): two long straights (top ~15 m, bottom ~12 m), right hairpin complex, narrow shortcut passage (0.5-0.7 m wide,
no passing possible) vs the long loop; the shortcut is ~0.8 s/lap faster in theory (MLTS 9.44 vs 10.22 s).
Candidate improvements: (1) OVERTAKING SECTORS on the map (ForzaETH race_stack style): OT allowed only on pre-marked straights/wide
segments, TRAIL elsewhere (never in the passage); (2) pass decision by predicted time-to-pass vs remaining sector length and speed
advantage (e.g. pass only if we are >= 20-30 % faster there and the pass completes before the sector ends); (3) late-braking pass into
a corner (inside line) vs straight-line pass only; (4) a separate encounter policy (h2h_encounter, trained only for TRAIL / OT) vs one
policy following the planner preview; (5) predictive spliner using the opponent's predicted path; (6) train the main policy with the
planner + hard cap + static / dynamic obstacles + respawns (run 158-style H2H after the route test).
Question: which design gives the most reliable, penalty-free overtakes on this final map by 12/17, and what exactly to implement /
train tonight + test on the car 12/16? Max 220 words, concrete.
