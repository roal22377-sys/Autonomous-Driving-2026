# Round 198 — Hybrid, H2H and the 14:00 decision

**Recommendation: qualify 66 as STABLE, prioritize the distilled 675 for MAIN, and retain the dual-policy hybrid as an experimental challenger.** The H2H fix has higher priority than another 0.1 s/lap.

## 1. Hybrid switch — 11:00 test

I replayed both checkpoints on recorded observations from 0130, 0236, 0454 and 0458, rebuilding their adaptation inputs using transmitted commands. Median deployed-policy steering reconstruction error was below 0.001 rad.

**The standing-start advantage is real. The flying advantage remains unproven.**

| Run | Standing s3–19 | Flying median s3–19 |
|---|---:|---:|
| 0236 / 675 | 4.72 | 4.76 |
| 0454 / 675 | 4.60 | 4.81 |
| 0458 / 738 | **4.44** | 4.84 |

These estimates use logged poses and interpolated crossings. The 738 flyers occurred after its first crash and restart. Budget approximately 0.16 s for the start and **zero demonstrated recurring gain**.

### Switch location

The replay gives a better criterion than straightness alone.

| Blend window | p95 absolute steering disagreement | p95 speed disagreement |
|---|---:|---:|
| s3.1–4.1 | 0.037 rad | 0.265 m/s |
| s4.3–4.8 | 0.090 | 0.572 |
| s4.8–5.3 | 0.105 | 0.558 |
| s16.8–17.3 | 0.067 | 0.207 |
| s17.8–18.6 | 0.019 | 0.015 |

**Test 675→738 over s3.1–4.1, 738→675 over s17.8–18.6.** Use cubic smoothstep on physical steering and speed, before common guards. At 7 m/s, a 0.3 m blend takes fewer than two control steps. Require at least five updates, monotonic blend progress and one transition per boundary.

### Risks ranked

1. **Inside cut.** On 0352’s failing approach at logged s6.31, 738 requests +0.429 rad versus 675’s +0.224. Inhibit entry if the preceding second contains invalid localization, PF age >250 ms or a command interval >60 ms. Stay with 675 for that traversal. Initially qualify flying switches separately from standing starts.
2. **Compute.** 0454’s median callback was 15.3 ms, including 8.3 ms inference. Adding another identical inference gives an estimated 23.8 ms median and 31.8 ms p95 against 25 ms available. Benchmark on the car under recording and H2H load.
3. **RMA mismatch.** Separate encoders and normalized histories, identical executed-action feedback. Mirror `override_last`, `undo_last`, teleop resets and restart resets. Never transplant z. The 240-step history lasts six seconds, so 675 reaches the loop carrying hybrid history.
4. **Localization jumps.** Latch transitions and reproject the new window parameters after remapping.

**Pre-car gates:** reproduce P41 timing failures, replay all six logs including 0352/0358, then require 64/64 stressed five-lap finishes, 12/12 recoveries, zero contacts, zero false solo interventions, ≥0.10 m hairpin/S body clearance and no loop clearance regression. Require ≥38 Hz commands, p99 interval ≤45 ms and no >60 ms entry gap. Require ≥0.08 s median flying improvement through s19 in paired simulation.

**11:00 order:** 66, qualifying distilled model, qualifying hybrid. Distillation avoids the compute penalty, but require preserved 675 behavior outside the complex. Hybrid wins the test slot if distillation fails its gates.

## 2. H2H — prevent overlap early

**I reproduced the failure in v18 offline.** It released TRAIL at s27.57 with a dynamic opponent still 1.52 m ahead. The original car released at s27.42, approximately 1.48 s before overlap. Simply widening both lateral thresholds to 1.2 m produced a zero cap at 0.67 m gap in replay.

Implement a separate encounter latch.

- **Acquire:** confirmed dynamic, same corridor, lateral separation ≤1.2 m now or predicted. Preserve identity across ID changes. In 0458 the target changed from 19 to 33 immediately before overlap.
- **Approach:** with closing speed \(c=\max(v_e-v_o,0)\), begin matching by \(g=2.2+0.55c+c^2/5\) metres. At 3 m/s closing that is 5.65 m. Retain the existing emergency braking bound.
- **Yield:** target filtered opponent speed minus 0.3 m/s when too close, nominal deceleration ≤2.5 m/s². Preserve moving-target continuity and VESC shaping. Never feed a negative longitudinal gap into ordinary stopped-obstacle logic.
- **Hold:** retain through overlap, lateral separation up to 1.5 m and brief detection losses. Predict for 0.6 s, then require positive clearance evidence before accelerating. Resume following when the opponent is ahead.

**When overtaken:** recorded LiDAR covers ±135°, with a 90° rear blind sector. Detection also rejects sufficiently rearward clusters. Rear approach cannot be guaranteed detectable. Hold the existing predictable trajectory, avoid acceleration contests and lateral blocking, and yield smoothly once alongside is confirmed.

**Anti-flinch:** 66 still contains Stanley steering and a timed handback despite `trail_only`. Test the existing v17b handback settings `0.15,0.15,8`, `handback_fix=true`, ramp 2.5. During overlap, maintain the current safe lateral offset with curvature tracking. Avoid recentering into the opponent, masking raw LiDAR or freezing steering through bends.

Require both passing directions, ID loss, hard braking and solo-ghost tests before promotion.

## 3. Selection at 14:00

Use matched fresh packs ≥16.6 V, identical placement, active H2H and standing five-lap totals. Count every attempt.

| Tier | Minimum car evidence | Promotion threshold |
|---|---|---|
| STABLE | 3 × 5 clean | Worst ≤51.2 s, largest clearance |
| MAIN | 3 × 5 clean | Median <50.0, worst ≤50.5 |
| ADVENTUROUS | 2 × 5 clean | Best flyer ≤9.58, repeat ≤9.70, best total <49.8 |

All require zero contacts, faults, unintended stops and unsafe releases. Require a continuous ten-lap rehearsal for longer rounds. Leave tiers vacant if necessary.

**Schedule:** 11:00 baseline and challenger screening, 12:00 repeated blocks, 13:00 endurance and encounters, 13:40 final verification, 14:00 freeze exact checkpoint/config/map hashes with rollback.

**Race procedure:** first round use STABLE against 10.3 s pace. Semifinals use MAIN. Reserve ADVENTUROUS for demonstrated pace disadvantage. Fresh pack, clean tires, `PLACE OK`, `[ready] OK`, release once, marshal-assisted repositioning with autonomous restart. After any fault or unexplained excursion, revert one tier between heats.

A half-lap lead takes approximately **1.03 s/lap differential over five laps** to erase. Finishing cleanly remains the strongest first-round strategy.

*I ran the checkpoint and H2H replays in memory. The proposed hybrid and encounter latch still require closed-loop and car validation. No deployed files were changed.*