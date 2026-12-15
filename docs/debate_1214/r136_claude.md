# Round 136 — QUICK REVIEW of tonight's car run list (docs/CAR_RUN_1216_NEXT.md). The user is at the car now: answer in <= 150 words,
# concrete edits only (order, configs, values, stop rules).
List: 1 407_ng (no VESC guard) | 2 407_ngm (+ self_mask -132:-48:0.34) | 1/2 repeated | 3 407_ngm_f095 (section floor 0.95 x plan braking
envelope in s 30-44: loop + last corner; CB1 sim: x0.9 15/16 no change, x1.0 0/16 loop outer wall at 3.8 m/s) | 4 407 on k95 line |
5 407_ngm + light H2H shadow (trail only, n_theta 30, align 2 iters / stride 8) for CPU load.
Your r135 said keep _vg (fault 4 at s~14.2 in run 2345) and floor 0.85 -> 0.90. User asked for no guard (161_ng: 0 faults, -0.04 s/lap).
New from the 5090: the policy cannot steer below ~2.5 m/s (trained with caps 4-8 m/s) -> irrelevant for solo runs, relevant for H2H.
Car vs CB1 per section for 407: within +-0.06 s everywhere (lap 11.48 vs 11.35).
Questions: keep _ng in 1-3 or switch to _vg? floor 0.95 or 0.90 first? anything to add/remove?
