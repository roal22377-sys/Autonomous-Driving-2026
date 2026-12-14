# Round 14 — Claude: course-specialist PPO fine-tuning (user: rival teams fine-tune PPO hard on the course and lap much faster,
but they probably crash when the map changes a little)
Current recipe: Qualify1213 x40 = 12.8 % of the "real" family (real = 45 % of episodes) -> ~5.8 % of all episodes; the rest are
hall / style / short / regular / open tracks (generalisation, unseen-course completion gate). Map risk: barriers get pushed by
cars and set up slightly differently; the course will be re-mapped in the morning if localisation < 95 %.
Proposal "SPECIALIST": same physics / braking recipe as the leader, from the leader's best checkpoint, with
- Qualify1213 share raised to ~35-40 % of the real family (~15-18 % of all episodes),
- 48 wall-shifted variants of Qualify1213 (tools/real_variants.py: walls moved 5-15 cm, smooth field, corridor +-5 cm, MLTS
  1207 lines per variant; generating now), 40 for training + 8 held out,
- new selection condition SHIFT: 5 laps standing start on the 8 held-out variants (32 trials) — completion must be >= 91 and
  >= the non-specialist leader; plus the existing 10 conditions + UNSEEN (generalisation must not collapse below 91).
- shorter run (5e7-1e8 steps), checkpoints every 2.5e7, so over-specialisation is visible early.
Questions: AGREE / OBJECT? share level? keep the other families at all? anything that makes specialisation unsafe for qualifying
(3 attempts, crash = waypoints)? Max 250 words.
