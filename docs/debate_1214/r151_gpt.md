# Round 151 — Root cause confirmed

**The closed-loop harness uses different braking physics.** I reproduced the crashes and eliminated them through in-memory parameter corrections, retaining the actual agent node, asynchronous PF and VESC guards.

### 1. Two simulator discrepancies

**P0 — Braking load transfer is five times too strong.**

- [watch171.sh:11](/home/daehyeok/projects/ad_rmasim/src/f1tenth/results/rma_main1205/watch171.sh#L11) and `watch190.sh:11` explicitly set `LOADX_BRAKE=0.2`, `LOADX_ACC=1`, `LOADX_LEFT_ONLY=0`.
- [agent_sim_h2h.py:97–98](/home/daehyeok/projects/ad_carnext/tools/agent_sim_h2h.py#L97) supplies only corner drag and start clearance. Consequently, `gpu_sim.py:575` defaults to **1.0**.
- All four 5060 checkpoints trained with braking load transfer randomized over **[0, 0.4]**. The harness operates far outside training.

**P0 — Missing rear friction circle.**

[gpu_h2h.py:415](/home/daehyeok/projects/ad_h2h15/src/f1tenth/utils/gpu_h2h.py#L415) independently constructs the dynamics parameters, omitting `fc_b`, `fc_d`, `loadx_b`, `fcf_b` and `lowv_scale` supplied by `gpu_sim.py:1412–1414`. Thus CB1’s rear friction coefficients 0.4/0.5 are silently ignored. Restoring them alone still produces crashes.

### 2. Controlled reproduction

I ran CPU simulations with the actual checkpoints, seed 41, 32 starts each, synthetic observations, no PF, and rear friction disabled to isolate load transfer. First-entry crashes within ten seconds were:

| Model | Loadx 1.0 | Loadx 0.2 |
|---|---:|---:|
| 407 | 0/32 | 0/32 |
| 171 | 3/32 | 0/32 |
| 180 | 9/32 | 0/32 |
| 181 | 11/32 | 0/32 |
| 190 | 12/32 | 0/32 |

For 181 at s=31 m, median yaw rate changes from 0.97 to 1.75 rad/s and normalized steering from +0.50 to −0.14. Excess braking-induced rotation forces countersteering. Continued optimization progressively exposes this sensitivity. CB1N alone cannot explain it because 181 already fails.

**Actual async-node reproduction, seed 41, one run each:**

| Model | Original physics | Both corrections |
|---|---|---|
| 181 | Crash s=32.0, 4.24 m/s | 5 laps, 55.95 s |
| 190 | Crash s=32.0, 4.23 m/s | 5 laps, 55.47 s |

Both corrected runs achieved 100% localization validity and zero H2H cap time. Seed 1 also cleared the corner with loadx correction alone.

### 3. Remaining pipeline differences

The 88-bin pooling, normalization files (identical hashes), 132 observations, 12-command history, 50-step adaptation history, 25 ms timestep, steering gains, linkage and six-step steering delay agree.

Differences remain in scan resampling, synthetic versus PF localization, speed noise, and braking guards. `lap5` uses a 2.5 m/s low-speed threshold without onset limiting. `_vg` uses 3.0 and onset 4.0/0.15 s below 4 m/s. These are secondary here.

### 4. Decision

**13:00 — Start with guarded 407, then 171, then guarded 181 and 190 after corrected multi-seed validation.** Watch the S-exit, where 407 previously scraped in run 0115.

Immediately share the physics parameter builder between both simulators, explicitly set loadx 0.2, reproduce node guard ordering, and evaluate every checkpoint through paired five-lap PF runs. Retain training loadx randomization and add measured PF errors. Also correct the harness’s `laps + 1` counting for comparisons.

All tests were read-only, using in-memory harness adaptations and a numerically checked accelerated raycaster. No physical-car validation or repository edits.