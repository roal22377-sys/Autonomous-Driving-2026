# Round 138 — EVERYTHING ON THE TABLE (user 12/16 ~02:00: "there are a LOT of problems — race line, hairpin speed, crashes, VESC cut-outs,
# H2H, solo driving. All three of you: use EVERY method — training, hard-coding, fine-tuning, BC, PPO, rule-based (the map is fixed) —
# robustness no longer matters, only winning on this map. Decide and put it into training.") Race Thu 15:30; car tests Wed day.
EVIDENCE (car runs 12/16 01:00-01:45, docs/CAR_RUNS_1216_EARLY.md; logs/run_1216_01*):
P1 LINE INFEASIBLE: last left corner of the S-complex (s 14-16 of Final1215L_l1207) has radius 0.83 m (kmax_left 1.16) but the car's
   measured left full-lock radius is 0.87 (light) / 0.89 (accelerating >25 A) / 0.94 m (braking) -> 407_vg scraped the outer wall there
   (run 0115 lap 4); earlier runs: full lock 80 % + 0.74-0.98 m wide at S3. k95 line (R 0.99 m): user still "uneasy" in that corner.
   User suspects the line is why hairpins are slow (the car cannot follow it, so it slows). CB1 sim with k95: neutral (58.13 vs 57.95).
   Generating now: MLTS long lines with kmax L/R 1.0/1.0 at a_lat 7 and 5.5, and 0.95/0.95 (clearance 0.30).
P2 VESC FAULT 4 (ABS_OVER_CURRENT, -123 A, 17.4 V): 407_ngm (no guard) 1 fault in 5 laps; 407_vg run 2345 1 fault; box ACTIVE test at
   3 m/s: 7 faults (no guard), 6 faults (guard ON). Cause in H2H: the trailing cap toggles 0 <-> 1.8-2.0 m/s every 0.1 s (stop/go),
   45 one-step drops > 0.8 m/s, and agent_node skips the low-speed slew guard while h2h is busy; at a 3 m/s lap cap the car lives in the
   fault band 2.2-3.4 m/s with full lock + sharp decel. VESC limits must NOT be changed (rule).
P3 LOCALIZATION: valid 98-100 % solo, but 32-67 % in the H2H ACTIVE box runs (89 % in shadow 0002). Not caused by the box (valid 100 %
   while trailing within 3 m). /drive stays 40 Hz. Car detection 7.4 ms median / 20 p90 / 60 max (PC 0.25 ms); the detector runs IN THE
   LOCALIZATION THREAD after each PF step; ACTIVE also runs the encounter model (404) every scan (both actors warm). Suspect CPU/GIL
   starvation of the PF. Detection cost on PC: light 0.66x full, align off 0.45x, ultra (n_theta 12, no align, view 6) 0.42x.
P4 LOW-SPEED DRIVING: policies cannot steer below ~2.5 m/s (5090 F5; trained with caps 4-8) -> at a 3 m/s cap steering sign changes
   per metre doubled, full lock 42 %. Real-stack fix for trailing: h2h_trail_pp_below 2.0 (Stanley) -> wall 10/10 -> 0/10 (sim);
   5090 413 trains caps 1-8 m/s.
P5 SOLO PACE: 407 car 11.51 s; CB1 sim reproduces sections within +-0.06 s; 407 speeds up when the sim has more grip (11.10 at csf 0.85)
   -> policy uses the available grip; S-complex hairpins are steering-lock limited; floor x1.0 in the loop crashes in CB1. New sim
   candidates 176/177@24M (CB1 57.36 / 57.42 vs 407 57.71).
P6 SHORTCUT: real-stack passage controller 6/6 crash at the entry (debugging in progress); GPU-sim hybrid passes only with <= 2-3 cm pose
   error; car pose error 4.4 / 9.4 cm.
ASK (each: decision + method + owner GPU/PC + test gate): (1) line: which kmax / a_lat / clearance, how to choose (sim + car), and
re-train/fine-tune on it? (2) VESC: concrete software fixes (guard under H2H, stop/go hysteresis, cap fall, avoid the 2.2-3.4 band,
regen-friendly braking profile) without touching VESC limits. (3) localization under H2H: move detection to its own thread / rate /
ultra config / drop the encounter model? (4) training plan for the next ~30 h for both GPUs (solo first): which base (177/176/407),
which sim (CB1 narrow), which line, BC from what, PPO settings, low-speed curriculum, H2H trailing; (5) rule-based pieces to adopt for
race day (Stanley in trailing, section floors, passage controller) and what to drop. Max 450 words.
