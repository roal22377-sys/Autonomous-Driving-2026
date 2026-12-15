# Round 144 — LOCALIZATION + remaining lap-time levers (user: "check again how localization can stop breaking; look at GitHub; consider
# every weakness of our line / model / race, and whether our hardware limits are too conservative; training must never stop").
LOCALIZATION EVIDENCE (car logs): /loc_pose rate solo 31-34 Hz (0115/0122), shadow H2H 29 Hz (0002), ACTIVE H2H 20.5-21 Hz (0127/0134);
'map' (valid) frames 95 % solo -> 36-63 % with H2H active. loc_res (PF residual) is the SAME for valid and invalid samples (~1.1-1.2 cm)
-> the pose is fine; invalid = the gate (bad >= hold 8 scans or confirm/alt) under a starved PF thread. Our localizer = SynPF port
(ForzaETH particle_filter, arXiv 2401.07658: robust to slip, 1.25 ms scan matching on board). Fixes in place (car branch bc8c37b8):
h2h_detect_thread (detection in its own thread, newest scan only, 20 Hz; it used to run INSIDE the PF worker after each step), no
encounter model in the race H2H config (two policies per scan). Boards moved after crashes -> PF jump (run 0012) -> re-check / re-map.
LAP-TIME: 180@24M CB1 56.25 s (chain still improving); S-complex lock-limited; car-feasible lines ready for the car A/B; loop/last corner
grip margin unproven (higher-grip sims make 407 faster: the policy uses what it believes exists); throttle floor no gain; no-guard +0.04.
QUESTIONS (<= 250 words): (1) is the thread fix enough, or also: PF hold 8 -> 12, fewer particles, detection every 2nd scan, align off,
masking the tracked opponent's beams from the PF scan, map re-map procedure on race day? Which to test at 13:00 and how to measure.
(2) Any remaining lever for solo lap time we are missing (e.g. a car-calibrated grip test: one run of 180 trained in a +10 % grip sim to
probe if the car has unused grip; speed cap 8 -> 8.5 on the long straight only; braking point hard-coding)? Rank by expected gain / risk.
