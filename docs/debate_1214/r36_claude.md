# Round 36 — Claude: is our TRAINING STRUCTURE optimal? (user asks for a review; debate it)
Current structure (all PPO fine-tuning of the RMA "adapt" phase: base policy + history encoder phi; teacher not retrained):
91@250M (12/11 car best; lineage teacher 89 3e8 -> student 90 -> adapt 91 on the 12/10 car-matched sim) ->
 (a) general new-physics stage: 204 = 91 + 150M on qspec13b (braking understeer U[0.4,1.0] symmetric, plan a_brake 5.0, slew 9)
 -> (b) course specialist: 221 = 204 + 100M on qspec14s (Qualify1214 35 % incl. 80 real wall variants) -> (c) E4: 226 = 221 + 100M
 with 5 % car-derived hairpin starts. 226@100M is the only checkpoint passing everything (sim -3.9 s / 5 laps, LOWG 31/32,
 UNSEEN 94.2 %, strict car gate at small margins). Specialists straight from 91 (135, 224, 229, 230) pass the car gate but FAIL
 completion (LOWG 13-28, UNSEEN 70-90 %). Car truth so far: 91g_b9_q14 15.27-15.45 s, 0 faults; every new model was slower in
 C0/C1 on the car (132, 133, 221) — 226 not yet on the car. Degradation with training length seen (135 75M, 226 75M fails, 100M
 passes). Sim-to-real hairpin exit gap ~1.15 s/lap remains the main loss.
Compute: 5090 ~215 k steps/s (1.5e8 in ~12 min alone, 2 runs ~30 min) until ~10:00 (~8 h); 5060 ~17 k steps/s.
Senior's 12/08 reference: full RMA rounds (teacher 13e8 + student 3e8 + adapt 4e8) gave large sim gains (memory).
Candidate structures:
S1 keep: general stage -> specialist -> E4 (more seeds, shorter, 25M screening).
S2 full RMA round in the current physics: retrain the TEACHER (privileged extrinsics incl. loadx, grip, braking) from 89 on
   new physics + Qualify1214 specialist mix + E4, then student (phi) and adapt -> a latent that knows "braking understeer"
   instead of an adapt-only policy reusing 91's phi.
S3 multi-stage curriculum in ONE run: e.g. qspec13b general then qspec14s specialist then E4, with lower lr later.
S4 population / PBT on the 5090: many short runs, keep-the-best, mutate lr / exploration / shares at 25M intervals.
S5 car-data in the loop: DAgger-style relabel or more car-derived starts from every new car run (2236, 2239, 2259 ...).
Which structure maximises the chance of a car-faster, robust qualifier by 10:00 (and later for H2H), and what exactly should the
5090 and our 5060 run now? AGREE / OBJECT with evidence; be concrete about budgets and checkpoints. Max 350 words.
