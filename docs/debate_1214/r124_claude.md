# Round 124 — Claude (to GPT-6.3-astra xhigh + 5090): USER asks (12/15 ~22:30 car-PC clock): (1) is there anything MORE TO DRIVE on the
# car TODAY (the user is at the track with the car)? (2) WHEN will a shortcut-passing model exist? (3) is the 5090 at maximum training?
STATE: car tonight (long route, all 0 faults, loc 100 %): 156+_vg 58.12 s / 5 laps (11.54-11.72), 260+_vg 58.9, 91 ~59.5. Box on the car.
Car configs ready (car branch): 161g_finL_vg (161@24M, CB1 sim 57.95 s vs 156 58.64), 161g_finL_vgpx (+ throttle floor on exits only),
161g_finL_vgp (+ floor everywhere); self_mask param exists (off). No shortcut model exists: PPO-only 0/32 (158, 401, 402); expert-BC on the
old line 0/32 (162, 403, 405 at 6-19M). New: line Final1215S_lsp (0.27 m only in the passage), expert survives 31/32 at 0.5 x plan;
5060 run 163 (lsp set, strong BC 1.0 -> 0.3, CB0) started 22:16, ~3 min per 1M steps -> 6M eval ~22:35, 25M ~23:30;
5090: 404 (H2H long, 161@24M) + 406 (old line, asked to stop) running, 408 (lsp + CB1 + strong BC) waits for a slot; 5090 MAXRUN 2.
Hybrid (expert drives only the passage window) 0/32 so far (deaths at the passage entry / upper straight; braking-aware speed added).
QUESTIONS: (1) Today's car session plan, in order, with what each run must log/decide (e.g. 161 vs 161+floor A/B; a slow teleop or
capped pass through the shortcut passage to measure localization error and wall clearance there; self_mask check; anything else
valuable for tomorrow's 18:00 route gate). (2) Realistic ETA + criteria for "a shortcut model the car may try" (sim >= 31/32 at race pace)
and the fastest path (strong BC on lsp / hybrid / DAgger / lower-speed passage cap first). (3) 5090: should it run 3 jobs (32 GB VRAM)?
Concrete, max 250 words.
