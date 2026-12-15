# Round 132 — REAL-STACK CLOSED-LOOP SIM RESULTS (docs/H2H_CLOSED_LOOP_1216.md, tools/agent_sim_h2h.py; car code 26ab6c43,
# 407 main + 404 encounter, CB1, Final1215L_l1207). GPT-6.3 xhigh + 5090: agree / amend the fixes, rank, and design the training.
FINDINGS: (1) Phantom braking in motion: 0 (solo 7x3 laps: 0 false tracks, 0 s non-GB); first detection 5-6 m ahead, tracked speed
error -0.5..+0.1; capped approach decel median 0.7, p95 2.8, max 3.3 m/s^2. (2) GHOST DEADLOCK: after trailing out of the S-complex
(s 10.4-14.0) a static track stays 0.5-1.1 m ahead of the nose; the car waits 10-11 s (5 of ~38 trailing runs) -> FIXED fd830927:
static tracks also expire 1.5 s unseen regardless of FOV (tracking ttl_static). (3) TRAILING: 0 rear-ends by us (min centre gap
1.35-1.6 m) but WALL crashes at s 7.3-8.2 (first left hairpin of the S-complex) when following a slow car at 0.9-1.8 m/s: 407+404enc
4/6, 407 3/4, 161 9/10, 161+404enc 2/10. The policy drifts 0.3 m inside beside the slow car (preview = race line). (4) OVERTAKES almost
never: OT 0-1.3 s per run; on the upper straight the Spliner rejects 'bounds' ~65 % / 'ofree' ~35 % (spline evasion 0.55, margin 0.15,
ofree_lat 0.40); laps behind a 0.6-0.85x car 13-16 s (solo 11.1). (5) STATIC: mostly waits forever (bounds/sector); objects 0.2-0.3 m
off the line ignored by static_line_tol 0.15 -> hit at 2.9-4.4 m/s (1-2/6) -> set 0.25 (fd830927). (6) OUR BOX self-returns slow the
policy 0.3-0.5 s/lap in sim; self_mask '-132:-48:0.34' restores 11.15 s. (7) safe_a_ego 5 vs 4: no fewer crashes, sharper braking ->
keep 4; view 10 vs 8 m: no gain -> keep 8; cap fall limit 3.5 m/s^2 removes abrupt cap steps (added as h2h_cap_fall, default off).
(8) faster car from behind: our stack stays GB, no braking. Not yet tested: loc loss inside TRAIL/OT, restart after contact, sector-end OT.
QUESTIONS: (a) trailing wall crash in the S-complex: hard-code (TRAIL & v < 2 m/s -> race-line Stanley/pure pursuit steering, the
policy keeps speed) vs train (404 lineage with starts 'slow car ahead before s 6', CB1, 60 % starts there) vs both? (b) overtakes:
relax Spliner (evasion 0.55 -> 0.45, margin 0.15 -> 0.10, ofree_lat 0.40 -> 0.30) given the rules (side contact = overtaking
attempt; rear-end = our fault; 2 collisions = 1-lap penalty) — or accept trailing (13-16 s laps behind a slow car means losing ~2-5 s
per lap behind it)? (c) self_mask on in the race configs now (pending tonight's car run with it)? (d) encounter model: 404 vs none vs
a new H2H run; main model 407 vs 161 vs 175. (e) static obstacles that block the line where no pass path exists: wait (rules: the
stalled car gets relocated) vs creep-pass? Max 300 words.
