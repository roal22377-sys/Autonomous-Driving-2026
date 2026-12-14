# Round 34 — Claude: (A) rule-based hairpin corrections and (B) how to fine-tune for the course without losing robustness
User context: stronger teams mix PPO + rule-based parts + heavy course fine-tuning (fast, but likely fragile); the user wants
minimum lap time at the hardware limit with robustness kept. Facts (see r24-r33):
- Hairpins are the loss (91 car: +2.5 s/lap; exit +1.53 s vs sim +0.38). Car apex: off-line, heading ~13 deg late, 1.0-1.6 m/s.
- Preview speed plan the policy SEES (utils/preview.py + speed_table): grip-limited only (6.0 m/s^2 lateral, a_acc 4.3,
  a_brake 5.5 / 4.5), NOT steering-limited -> hairpin targets ~2.2-2.5 m/s at R 0.81 m vs ~1.5 m/s car full-lock speed.
- Re-braking after the apex (command falls > 0.3 m/s below its running max, at lock, < 3 m/s): 0.8-1.0 of the 4 corners per lap
  in every car run (91, 221, 133); ~60 low-speed decel samples at lock per lap. VESC faults ~1 % of low-speed lock brakings.
- Earlier rule test: "no braking below 2 m/s" (sim) -> low-grip completion 7/16 -> 0-4/16 (rejected).
## (A) Rule-based candidates (car-side, also mirrored in the sim if kept):
A1 post-apex no-rebrake: after the car's speed minimum in a hairpin (localised race-line index in a corner zone + speed rising
   or steering at lock), clamp the sent command to >= min(current speed, last command) until |steer| < 0.3 -> removes the
   drive->brake toggles at low speed (judder / faults) but could hit a wall if the car runs wide.
A2 steering-limited preview plan: compute the plan speed with the car's full-lock radius-vs-speed table (MLTS car1214 table)
   so hairpin targets are feasible (~1.5-1.8) -> observation change, needs fine-tuning.
A3 hairpin speed floor (e.g. 1.2 m/s at lock): risky (the 2 m/s floor failed low grip).
A4 none; rely on learning (E4).
## (B) Fine-tuning (current: from 91@250M, qspec14s 35 % course share incl. 80 real wall variants, 65 % other families, 25M
checkpoints, best at 25-50M, degrades at 75M):
B1 more course share (50-70 %) for 25-50M, then select; B2 lower lr / exploration in the last stage; B3 weight-averaged
"soups" of 25-50M checkpoints across seeds (5090 already tried soups); B4 BC anchor to 91 (bc_ref) to keep robustness while
specialising; B5 short specialist bursts on top of the best robust checkpoint.
Which A* and B* would you sign off for tonight (5090 ~10x our throughput, until 10:00), with the smallest verifiable versions and
the checks (sim + realobs + LOWG / SHIFT / UNSEEN)? AGREE / OBJECT with evidence. Max 350 words.
