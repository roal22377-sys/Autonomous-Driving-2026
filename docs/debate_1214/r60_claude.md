# Round 60 — Claude: how to make the car localisation robust (qualifier today on the 12/14 map; H2H final 12/17 on a new course with an opponent)
Localiser: src/f1tenth/utils/localizer_pf.py (SynPF-style PF, 1500 particles, 60 beams, GLT lookup max_range 10 m, beam model
z_hit 0.85 / z_short 0.10 / z_max 0.025 / z_rand 0.025, sigma_hit 0.10, squash 2.2; 'tum' motion model on wheel odom; ICP refinement of
the mean (refine_max 0.3); explained_min 0.6; stuck check; dir_prior; ms_check (last 2.4 m of scans); continuity gate; lost -> lost_cap
4.0 m/s LiDAR drive). Offline tools: tools/pf_eval_gt.py, tools/pf_gt_reference.py. Map: maps/run_1214_2025 (pose-graph SLAM from a log).
Evidence today (r58, NEWS 14:05): per C0 approach, implied end-wall x = loc_x + cos(yaw)*front range + 0.27 (0.4-2.5 m range). 12/14 all
runs 9.6-10.1; today good passes 9.4-10.4, ALL 8 bad passes (crash / wide / stops incl. 91 1410 lap 6: 8.97) 7.8-9.0 => PF 1-2.3 m BEHIND
at the turn-in, valid flag on. Same car code as 12/14. PF residual on the main straight +60 % (median 0.011 -> 0.018); scan points > 0.2 m
off the map in PF-verified frames: 20 / scan (12/14) -> 222 / scan (today), concentrated at the end of the straight: a wall line at
y -1.5 for x 7.5-9.5 (map wall y -0.9..-1.0) and returns at (8.25-8.5, 0.0) near the divider tip (map tip ~(8.5, 0.5)). Unclear whether
boards moved, people/objects stood there, or a lateral PF offset (end-zone best-fit shift 1257: dy +0.45, fit 0.040 vs 12/14 0.012-0.016).
At the straight start the forward beam hits the narrowing left wall (~x 5.5), not the end wall; only 0.8 % of beams > 10 m.
Candidate fixes: L1 robust sensor model for unmapped objects (z_short 0.10 -> 0.25, outlier clamp; drop off-map points from the ICP
refinement) — the opponent car in H2H is such an object. L2 longitudinal anchor: expected (GLT ray cast at the PF pose) vs measured
forward range over several beams and consecutive scans; correct / reweight along the heading; ignore when an opponent occludes.
L3 plausibility monitor: same comparison -> invalid -> existing lost mode (4 m/s cap) instead of a confident wrong pose. L4 map patch
from logs in the same frame (add consistent off-map returns, carve free space), rebuild the GLT / nn_grid caches; L5 training with
1-2 m along-track preview noise. Also: check with pf_eval_gt whether a3 (odom trust) / ms_check / dir_prior settings hide the error.
Questions: rank L1-L5 (+ yours) for (a) the 12/17 final (new map 12/15 evening, car tests 12/16?), (b) anything config-only and safe
for later today; how to validate offline on today's logs (metric = end-wall check on all C0 approaches + pf_eval_gt), what could make
it worse (false invalid -> slow laps; opponent occlusion). AGREE/OBJECT, concrete, max 350 words.
