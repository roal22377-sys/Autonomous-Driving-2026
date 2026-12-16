# Round 199 — why do sim lap-time gains not transfer to the car, and what do we do in the last ~7 h (driving ends ~13:30, training stops 14:00)?
Repo /home/daehyeok/projects/ad_cn_merge (car-next). Car logs: logs/run_1217_*_extracted (0130/0236/0454 = 675-based builds 53/65; 0352 = 730; 0458 = 738; 0534 = 66 (675, CPU-stalled)).
5090 results: /home/daehyeok/projects/ad_5090_push/handoff_5090/RESULTS_5090.md (TO_TEAM 06:15 table: REAL_p50 sim 675 52.27 / 738 50.39 / 755 51.74 / 753 50.94 5-lap).
Fact: in the sim 738 is ~0.38 s/lap faster than 675 on flying laps; on the car its flying laps were 10.12-10.40 vs 675 9.89-10.13 (not faster), with a loop-inside crash.
The 5090 job-1 physics fit found no single knob that reproduces the car hairpin (sim faster at the apex, slower elsewhere; loop lateral accel sim 7.33 vs car 7.98).
User is frustrated: the 5090 trains all night but no model is faster on the car. Goal best lap 9.58, 5 laps < 50 s (car best 50.21, best lap 9.76).
Questions (concrete, numbers from the logs where you can):
1. Sector-by-sector, where does 738's sim advantage disappear on the car (compare car 0458/0352 vs 0236/0454 by sector, and against the sim sector times if you can derive them)? Is it the policy (different commands) or the car response (same commands, different result)?
2. Given that, which sim-ranking metric would have predicted the car order (675 >= 738)? Propose a cheap "car-likeness" filter the 5090 can apply to every checkpoint today (e.g. command/steer profile distance to car-proven 675 in sectors where the sim is known wrong; penalise lap-time gains that come from the hairpin apex speed the car cannot do).
3. What gives the best expected car lap-time gain by 13:30, ranked: (a) car-test 755 (675 + 738 hairpin BC) / 753 (safe 7xx) now, (b) node-side per-sector speed/steer overrides on the fixed final map (allowed by the user), (c) consistency (start delay, CPU, fresh packs), (d) anything else. Give the order of the remaining car slots.
Write in English, max ~800 words.
