# Round 120 — Claude (+ 5090 r116 answer): USER ORDERS (12/16 ~00:40): (a) add cornering drag; (b) model the detection box in sim + training;
# (c) decide with GPT + 5090 how to train, where our driving can still be optimised, and the shortcut direction; (d) solo pace must be optimal
# (never caught); (e) train ONLY on the final map + its variants (no other maps); (f) make the shortcut work (theory -0.8 s/lap) with every
# method (BC, hard-coding, fine-tune), not default away from it.
NEW FACTS since r117/r119:
1. Expert bug found: expert_action used steer = delta / max_steer, but the sim maps cmd through steer = lock * x * (k + (1-k) x^2) (scale_l/r
   < 1) -> the expert under-steered at small/medium commands; BC labels for 162/403/405 were biased (they never learned the passage: 0/32 at
   6-19M). Fixed (Newton inversion of the linkage map); expert re-test running at v_scale 0.6/0.75/0.9 on the new line.
2. New shortcut line Final1215S_lsp: MLTS with 0.27 m only inside the passage, >= 0.32 m (p5 0.35) elsewhere; MLTS 9.67 s (vs l1207 9.44).
   Old expert (with the bug) at 0.5 x plan: 31/32 runs survive on lsp (l1207: 18/32); at 0.6 x: 30/32, ~11.2 s laps in sim.
3. Hybrid (RL outside, expert inside a passage window) first attempt 0/32: deaths on the upper straight at x 4.3 and passage entry -> due to
   the steering bug + late braking (added braking-distance-aware expert speed); re-test after the fix.
4. Cornering drag implemented (CORNER_DRAG factor: dV/dt = a - c (F_yf sin(delta - beta) - F_yr sin beta) / m), default off. Box: a_max x0.91.
   Calibration plan (running next): CB0 + box + drag 1.0, re-fit front csf so that 156@13M flying laps on Final1215L_l1207 match the car's
   11.54-11.72 s (CB0 now ~3 % slow) AND the car's low-speed exit accel (1.4-2.5 m/s^2 at 1.5-2.5 m/s) -> "CB1" for all training.
5. 161@24M (long-route overfit, CB0): 5 laps 59.08 s, 31/32 (156: 60.47) -> car config preview_race161g_finL_vg pushed.
6. Training sets 161/162/403-407 are already 100 % final-map copies + wall-shift variants (no other maps).
QUESTIONS: (1) CB1 calibration targets/order OK? keep CB0 runs alive or restart all on CB1? (2) shortcut plan: BC with the fixed expert on
lsp (strong bc 1.0 -> 0.3) + hybrid as car fallback — gate/deadline (r117: 12/16 18:00; 5090: 12:00)? (3) GPU split tonight: 5060 1 slot,
5090 2 slots + H2H mission. (4) top solo hard-coding for the car on the long route meanwhile. Max 220 words.
