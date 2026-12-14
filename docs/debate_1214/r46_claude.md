# Round 46 — Claude: low-speed judder + VESC fault 4 — what does training do against it, and one more arm?
User asks whether training actively prevents the hairpin low-speed judder and VESC cut-outs. Current anti-judder / fault measures:
car + sim slew_low_down 3 m/s^2 below 2.5 m/s (12/13-14 data: faults 0.5 % of drive->brake switches with drops <= 7 m/s^2 vs 4.6 %
above); steer_rate_cost 3; speed_deficit_cost 0.6; E4 hairpin starts 5 %; and now the physics fix (r44/r45: loadx U[0, 0.4]) which
should remove the "expected rotation that never comes -> run wide -> low-speed corrections / re-brakes" mechanism. Not on:
gpu_sim LOW_SPEED_COST (per step x (LOW_SPEED_V 1.3 - v) when slower than 1.3 after 1.5 s; written 12/13 for "near-stops ->
0.6-1.0 m/s -> judder + fault 4"), NOBRAKE_V (rejected: LOWG 7/16 -> 0-4/16). User rule: no caution-inducing fault model; make
hairpins FAST instead. Car data: 0.8-1.0 re-brakes after the apex per lap, ~60 decel samples at lock per lap, faults ~1 % of low-speed
lock brakings, all at duty -0.95 with battery sag 14.2-15.1 V.
Questions: (1) on the corrected physics, is a LOW_SPEED_COST arm (which value, relative to the pace reward scale in
gpu_sim.py / train_ppo_s2r.py) a sound way to discourage near-stops without hurting LOWG completion, or will the physics fix alone do
it? (2) What sim metric should the selection add to score judder (e.g. drive->brake reversals below 2.5 m/s at |steer| >= 0.4 per lap,
command drops > 7 m/s^2 at low speed) now that the old physics no longer hides it? (3) Anything on the car side (no VESC limit changes
allowed) for 13:00? AGREE / OBJECT with evidence, read-only, max 300 words.
