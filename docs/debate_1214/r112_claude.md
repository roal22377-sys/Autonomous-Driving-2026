# Round 112 — Claude: URGENT. The SHORTCUT is not learnable as set up; also the user asks whether to MIX BC (behaviour cloning) again.
Facts:
- Route still right: MLTS with car-realistic limits (kmax L 1.05 / R 1.0, a_lat 4.4 / 5.5, 0.30 m): shortcut 11.18 / 10.32 s vs long 12.10 / 11.12 s.
- Run 158 (156@13M on the shortcut family, CB0, 100 % course family, spawns = random centreline points + 20 % approach starts before tight
  corners at 0.6-1.0 x plan speed): crash 99 %, laps per episode 0.02-0.03 from iteration 1 to 9M; lap check 0/32.
- Frozen 156 on the shortcut (eval mode, random spawns, 250 steps): 22/32 die, mean 12.7 m before death; with a speed cap 2.5 / 1.6 m/s still
  21-22/32 die. Death spots: inside the 0.5-0.7 m passage at v = 0 (spawned there and dead at the first step: footprint vs walls, wobbly
  centreline heading), at the passage ENTRY (1.5, 5.2) at 1.6 m/s (90-degree LEFT turn from a 1.4 m corridor into the 0.6 m passage; needs
  R ~0.8 m, the car's limit), and in the right complex (14.5-15.3, 2.9-6.9). Long route: 0/32 die. The mapping drive did go through the
  passage at <= 1.5 m/s (keyboard), so it is physically possible slowly.
Options: (A) speed-cap curriculum: speed_limit uncapped_prob 0.5, caps U[1.5, 4] for the rest -> the policy experiences surviving passages,
then learns to brake when uncapped; (B) BC toward an expert (the IL expert / MLTS line follower) with the car-realistic MLTS line (a_lat 4.4:
its plan slows to ~1.8 m/s at the passage) annealed over 5-10M; (C) spawns: none where the corridor half width < 0.35 m, approach starts
only at <= 0.6 x plan in the passage turns; (D) train on the a_lat-4.4 MLTS line so the preview's speed plan cues the slowdown;
(E) give up the shortcut (long route learnable today, ~0.9 s/lap slower).
Question: which combination makes the shortcut learnable by tomorrow morning with high confidence, BC yes/no and how (weight, anneal,
expert), and what to tell the 5090 (its runs 401/402 on the same set will hit the same wall). Max 200 words, concrete settings.
