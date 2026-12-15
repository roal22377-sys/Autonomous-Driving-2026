# Round 118 — Claude: USER CHALLENGE to r117 — "the shortcut is theoretically faster (-0.8 s/lap = -8 s over 10 laps); it fails only because
# it is not trained yet, so attack it with training + hard-coding + fine-tuning instead of defaulting to the long route." I agree; please amend.
Facts: MLTS car-realistic: shortcut ~0.8 s/lap faster; the car's long route = 58.12 s / 5 laps (156), 161 overfit = CB0 59.08 (car ~56.7 est.).
PPO alone: crash 99 % (158 / 401 / 402). The pure-pursuit expert takes the passage (shortcut 17-24/32 runs survive; deaths mostly where the
0.27 m MLTS line hugs the upper-straight wall at x 5-7, and at the passage entry). Expert-BC runs: 5060 162 (started 00:00), 5090 403.
Proposal ("make the shortcut work by 12/16 18:00"):
1) HYBRID car controller (hard-coding): inside a passage s-window (entry turn -> passage -> exit turn of Final1215S_l1207) a geometric
   controller drives: pure pursuit on a PASSAGE-CENTRED path (max clearance both sides, not the min-time line), speed profile capped (start
   1.5 m/s, raise in 0.2 steps after clean car laps), hand-over back to the RL policy after the exit turn; the RL policy drives the rest.
   Same hybrid in the GPU sim for validation (32 x 5 laps) and in agent_node (param, default off).
2) LINE: regenerate the shortcut line with 0.35 m wall margin everywhere except the passage (centre it there), fixing the upper-straight
   wall-hugging (x 5-7) that killed expert runs.
3) GPUs: both on the shortcut solo (5090: 403 BC + a second BC arm with the new line; 5060: 162), H2H after; long route = insurance only.
4) Gates: sim >= 31/32 clean 5 laps for the hybrid; car: slow passage check, then laps at rising caps; adopt if >= 0.4 s/lap faster with 0 contacts.
Questions: AGREE/AMEND; risks of the hybrid hand-over (policy history / observation mismatch at re-entry); exact steps for tonight. Max 200 words.
