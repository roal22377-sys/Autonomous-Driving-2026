# Round 153 — Prioritize S-exit stability, then accelerate PPO

**191 is the solo candidate.** The corrected `runs.log` now confirms 191 and 190 both passed 6/6 real-node runs, with median laps of 10.95 and 11.00 seconds respectively.

## 1. Highest priority — Curvature-limited trailing

I reproduced the S-exit failure in CPU simulations with a virtual 0.6–0.8× leader, exact localization, the car’s following-distance equation and corrected CB1 physics. No opponent detection noise was necessary.

**Paired trials, 171 and 190 combined, 32 starts per scenario.** Results are wall crashes.

| Steering and speed control | Moving leader | Stop/restart |
|---|---:|---:|
| Current Stanley below 2.5 | 10/32 | 9/32 |
| Feed executed actions into adaptation history | 6/32 | 8/32 |
| Stanley throughout S | 29/32 | 24/32 |
| Current Stanley + curvature ceiling | **0/32** | **0/32** |
| Stanley throughout S + curvature ceiling | **0/32** | **0/32** |

**Mechanism.** The leader accelerates away while ego is still completing the last left. The following cap rises rapidly, allowing acceleration before steering has unwound. At s=16.5, 171 reached 3.71 m/s with 0.324 rad wheel angle and 16 cm outward error. Adding the curvature ceiling reduced these to 3.04 m/s, 0.092 rad and 6 cm.

History contributes. Correction to r151: all four checkpoints actually use **240 adaptation steps (6 seconds)**. `train_rma_gpu.py:456` overrides `--hist 50`. The node’s 12-command history records executed actions, while adaptation retains policy proposals.

**Smallest fix:** Keep `h2h_trail_pp_below=2.5`. In `agent_node.py`, latch a speed ceiling when trailing in s=5.5–18, retaining it until section exit. Over the next 5 m compute

`min_j sqrt(4.2 / max(abs(k_j), 0.01) + 2*3.5*d_j)`

Apply the minimum with the existing safety cap. Preserve stop hysteresis and guards. Avoid all-speed Stanley alone.

These are controlled simulations without opponent LiDAR, PF or detection latency. They do not establish contact safety or fully explain every low-speed restart crash. Require corrected `modesw`, `dyn`, and `rearstart` validation. Continue 422 in parallel.

## 2. Transfer risk — 13:00 gate

I reran 32×5 laps, seed 41, reproducing 55.27 versus 57.72 seconds. Flying-lap measurements follow. Clearance uses the simulated eight-point footprint and map distance transform.

| Metric | 407 | 191 | Proposed car rejection criterion |
|---|---:|---:|---|
| Peak wheel rate, rad/s | 2.65 | 2.65 | New sustained oscillation |
| ≥95% lock | 24.7% | 24.2% | >30% |
| First braking onset, m/s | 6.84 | 7.19 | >7.4 or motor fault |
| S exit s16.9, m/s | 4.77 | 4.62 | >5.0 with outward drift |
| Loop s32, m/s | 4.30 | 4.77 | >5.0 or increasing outward error |
| Minimum S-exit clearance | 18.6 cm | 8.7 cm | <10 cm observed |
| Minimum loop clearance | 16.4 cm | 13.8 cm | <10 cm observed |

**The main risk is S-exit clearance.** 407 already scraped there in 0115. Alternate guarded 407→191→407→191. Require zero contacts, faults or localization jumps, ≥95% validity and ten consecutive clean laps before promotion.

## 3. Solo training — Ranked by gain/hour

191 versus the car-grip `Final1215L_r100_a55.npz` reference, sector seconds:

| s (m) | 191 | MLTS |
|---|---:|---:|
| 0–6 | 0.93 | 1.04 |
| 6–16 | 3.89 | 3.99 |
| 16–24 | 1.27 | 1.38 |
| 24–30 | 0.78 | 0.87 |
| 30–38 | 1.95 | 1.97 |
| 38–47.7 | 2.09 | 2.00 |

The remaining opportunity is the final right. At s45, 191 runs 4.64 versus planned 5.38 m/s, using only 0.30 rad steering.

1. **5060:** Continue 191 using `queue_r85_191.sh` settings. Set `F1_EVAL_SETS=real`, point `--real` at Final1215L, and use `eval_every_steps=1.25e7`. Broad evaluations consumed **17.6 minutes** of run 191.
2. **5090 A:** `lr=2e-5 lr_max=3e-5 lr_min=2e-6`. Actual 191 LR stayed at 1e-5 throughout, KL only 0.0012–0.0017 against target 0.01.
3. **5090 B:** Test `speed_deficit_cost_hi=0.9 speed_deficit_v=4.5` from 191. Preserve steering and speed-step penalties.

Defer expert initialization and preview changes. My guarded three-line comparison produced 10.96/10.96/10.99-second flying laps, with worse S-exit clearance on both alternatives. No larger solo gain is established yet.