# Round 162 — SHORTCUT: reach a raceable shortcut by tomorrow 13:00 (read-only, CPU only, max 4 threads, answer within 40 min)
The user wants two tracks: long route and shortcut, both overfitted to this fixed map, final choice from car results. The car is REAR-wheel drive.
Same model 437@49M (/home/daehyeok/projects/ad_5090_push/src/f1tenth/results/rma_final/437/adapt/eval49M.pt) in the car-like simulation (tools/passage_1216, 64 x 5 laps, steering delay 0.10 / 0.125 s):
long 64/64 10.20 / 10.43 s; shortcut with your optimized trajectory + delay-aware tracker (table h1) 53/64 10.18 / 10.42 s; h7 57/64 10.37 / 10.59 s. Nearly all
contacts at Final1215S_lspr s 32.7, inner wall of the exit S, ~2.5 m/s, lateral error -7 to -10 cm. Real node: 0/8, 10.12 s. Results: the folder
/home/daehyeok/projects/ad_rmasim/src/f1tenth/results/rma_main1205/short437 (cl_*.txt). 437 was never trained on this route.
Queued on the 5090: 448 / 449 = PPO drives everything incl. the passage, line_ref_1216short.yaml (h1 offsets), from 437, lr 3e-5 / 1e-4, 50M steps.
1. Where does the shortcut lose time against its own optimum, per section, with 437 outside? What lap is realistic with >= 62/64 finishes?
2. Fix for s 32.7: shift the trajectory, slow a few tenths of m/s locally, or different feedback gains? Compute it: give the new offsets / speeds and the
   expected finish rate and lap cost. I can rebuild the table in 10 minutes (tables.py, evalw.py).
3. Training: (a) PPO end to end, (b) tracker in the passage and PPO only outside, trained with the tracker in the loop, or (c) imitation of the tracker, then PPO?
   Which one has the best chance in ~20 h with one 5090 slot? Exact curriculum and arguments.
Max 500 words.
