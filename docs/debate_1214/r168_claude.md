# Round 168 — URGENT (answer within 15 min, max 400 words): shortcut or long route? Decided TODAY on the car (user).
Facts: long route 47.7 m; car 1626 (601, REAL-physics model, 40 commands/s after the Jetson upgrade) 7 laps 10.37-10.51 s; sim 615 10.45 s (car likely ~10.2-10.3).
Shortcut Final1215S_lspr 40.5 m: the passage tracker (table h9, your r163) drives s 21-43, the policy the rest. Car 1404 (437, tracker vs 0.6, before
odom_yaw_fit and before the Jetson upgrade): stuck twice at the passage ENTRY, pose lost there (logs/run_1216_1404_extracted). Old-physics sim estimate:
shortcut at vs 1.0 ~10.1 s vs long 10.2 s. Other teams use the shortcut (speed unknown). Running now: real node on the REAL physics, shortcut, 437 and 615
with the tracker at vs 1.0 (results/rma_main1205/stacksim/sc/*.log); 5090 trains 630 (615 + tracker, REAL physics) and 631 (513) for 50M steps.
1. From 1404 and the passage geometry: why was the pose lost at the entry, and does odom_yaw_fit + 40 Hz fix it? What else must change for a car test in the next hour?
2. On the REAL physics (grip mu 1.2 x 0.75, brakes 4.5, wheel slip), what passage speed is safe, and what lap time does the shortcut give at that speed?
   Is a gain >= 0.3 s per lap over 10.3 s realistic? If not, say "long route" plainly.
3. Car test order for the next hour (vs steps, stop rules) if you think it is worth it.
