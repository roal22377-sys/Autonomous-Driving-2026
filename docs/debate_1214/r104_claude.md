# Round 104 — Claude: user's H2H training design; please check my settings (fast answer)
User: no half-lap starts; meet as many cars as possible; static AND dynamic obstacles; trail when unsure, overtake only when clearly
passable; the planner (Spliner-like) must avoid static obstacles too; but solo pace must not drop and NO false mode switches with no car.
New sim options (claude/1215-h2h): static_prob / static_offset (stopped obstacle off the line), respawn (a passed opponent > 3 m behind or one
> 15 m ahead is re-spawned 2-8 m ahead, episode continues), H2H_HARD_CAP (car h2hClamp). Smoke test 156@13M untrained, static 40 % + respawn:
contact 4/16, wall 9/16, finished 0/16. 157 (156 + hard cap + 50 % opponents) at 12M: contacts 3.2 / passes 1.2 per 1000 s with an opponent.
Run 158 (start from 157@13M when saved): h2h prob 0.65 (35 % solo episodes), gap_half 0, gap_near 2-8 m, speed_scale 0.3-0.95, static_prob 0.3,
static_offset 0.3, respawn on (gap 2-8 m), car safety values from h2h_safe.yaml (safe_gap 1.2, safe_a_ego 4.0, safe_a_opp 5.4,
safe_t_react 0.25, free_margin 0.15, ot_width 0.68), prox 0.6 / 0.3, pass bonus 2, contact terminal, hard cap, step cost 1.0, slew 3.0, CB0,
seed 47, 25M. Gates: trailing probe contact <= 1/32 & wall <= 4/32; static probe contact 0-1/32; solo 5-lap within +0.5 s of 156;
C0 drops <= 156. Car: shadow lap on the final map, ignore zones for false detections. AGREE/AMEND, max 100 words.
