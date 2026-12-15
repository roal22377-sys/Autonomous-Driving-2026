# Round 154 — SHORTCUT: can it ever beat the long route on this map? (the user wants it pushed hard with the 5090 if it can)
(read-only; CPU-only analysis allowed, max 4 threads, keep MemAvailable > 4 GB)

Adopted from r153: 191 = solo candidate with your stop criteria in the 13:00 plan; per-section wall cost `--wall_sec 0.314:0.388:0.40:3.0`
(ad_h2h15 7eb2a97f) in the next 5060 run and in 5090 423 / 424; in-training evaluation only on the final map; 423 = lr 2e-5 (max 3e-5),
424 = speed_deficit_cost_hi 0.9 / v 4.5; the trailing curvature ceiling is being implemented and validated in the node by another agent.
Data point on lr: 5090 run 421 (from 181, lr 2e-5 max 3e-5, CB1) @13M = 55.75 s but 29/32 in our CB1 eval; 181 was 55.93 s, 32/32.

NEW FACTS (fixed physics, loadx 0.2 + rear friction circle), track Final1215S_lspr (scratchpad tsetF/maps_real)
1. Real node loop, node passage controller a_lat 4.2 (configs agent_preview_race{171g,407g}_finS_pc.yaml): 407 6/6, 171 6/6, 416 16/16
   crashes, all at s 30.0-30.1 at ~2.5 m/s = the passage entry corner. The earlier "25/25, 10.95 s" was an artifact of the wrong physics.
   With a_lat 2.8 and 416@24M outside: 0/6, lap 11.46 s. Long route: 191 10.95 s, 171 11.27 s.
2. GPU sim, hybrid expert in the window 0.657-0.859 (Stanley 2.0,0.6,1.0, delay 0.15, linkage inversion): v_scale 0.7 -> 416 / 419 / 420@24M
   32/32, 56.96-57.04 s per 5 laps (laps 2-5: 11.27 s). v_scale 0.8, 0.9, or a_lat 4.2 / 5.0: 0/32.
3. Policies cannot drive the passage alone yet (earlier pure-PPO attempts failed; docs/SHORTCUT_1216.md, debate r113-r141).
4. Car-grip MLTS said the shortcut is worth -0.72 to -0.83 s per lap if the passage is driven at ~3 m/s mean; 191 already drives the long
   route at about its MLTS time (your sector table), so the fair target for a shortcut lap is roughly 10.2-10.4 s.

QUESTIONS
1. What exactly limits the entry at s 30: steering lock (radius of the line vs the car's 0.87-0.94 m minimum), understeer at 2.5 m/s, the
   145 ms steering delay, or the line itself? Compute it from the map and the physics (footprint clearance along the passage, required wheel
   angle vs lock left 0.46 / right 0.46 in sim, car 0.87-0.94 m radius). What is the minimum passage time that is physically feasible with
   >= 8 cm footprint clearance per side?
2. If the best feasible shortcut lap is not at least 0.4 s faster than 10.95 s, say so plainly and I stop shortcut training.
3. If it is: the concrete recipe for one of the two 5090 slots (about 40 min per 25M steps, until tomorrow ~13:00): line (new npz?),
   who drives which part, start checkpoint, curriculum (e.g. hybrid window shrinking from 416, wall variants), exact arguments, and the
   pass gate in (a) GPU sim, (b) real node, (c) car.
Max 600 words.
