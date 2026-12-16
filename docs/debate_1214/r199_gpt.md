# Round 199 — Why the simulation gains disappear

**Keep 675 as the race baseline. Test #71 (755@49M) next. Hold #72 (753@49M).** I replayed both new checkpoints against the recorded car observations. Despite its excellent simulation results, 753 reproduces much of the steering behaviour associated with both 7xx crashes.

## 1. Where the time goes

I reconstructed car trajectories using LiDAR registration against `run_1216_1335`, localization and wheel odometry, then interpolated crossings on the common l1207 raceline. I also reran REAL_p50 locally with 32 trials per checkpoint.

Mean flying-sector times in seconds. Four flyers per run except 0352, which has nine.

| Sector, s (m) | Sim 675 | Sim 738 | 0236 675 | 0454 675 | 0352 730 | 0458 738 |
|---|---:|---:|---:|---:|---:|---:|
| Start straight 0–4 | .56 | .54 | .57 | .55 | .55 | .57 |
| Hairpin entry 4–8.6 | 1.37 | 1.23 | 1.17 | 1.09 | 1.15 | 1.08 |
| Hairpin exit 8.6–11 | .87 | .83 | 1.04 | 1.09 | 1.05 | 1.16 |
| S1 11–13.5 | .87 | .93 | .78 | .86 | .84 | .88 |
| S2 13.5–17.3 | 1.35 | 1.21 | 1.26 | 1.33 | 1.25 | 1.28 |
| Straight 17.3–29 | 1.64 | 1.64 | 1.67 | 1.66 | 1.69 | 1.70 |
| Loop entry 29–33 | .71 | .69 | .69 | .69 | .66 | .68 |
| Loop 33–37.9 | 1.15 | 1.10 | 1.10 | 1.10 | 1.16 | 1.16 |
| Loop exit 37.9–41.6 | .78 | .76 | .79 | .78 | .82 | .87 |
| Last corner | 1.00 | .95 | .87 | .89 | .95 | .92 |
| **Total** | **10.31** | **9.89** | **9.94** | **10.04** | **10.11** | **10.30** |

These are reconstructed sector sums. The local simulator's own lap counter gives 10.31/9.92, consistent with the 5090. Allow several hundredths of uncertainty in individual car sectors.

**738 versus 0454, the closest configuration comparison:**

- Hairpin + S, s4–17.3: **−0.263 simulated → +0.039 actual.**
- Loop, s29–41.6: **−0.089 → +0.126.**
- S2 retains approximately 0.045 s of its predicted 0.147 s gain.

At s8.8–9.6, sim 675/738 take .298/.277 versus car .544/.561. The simulated apex improvement disappears completely.

Also, 0458 crashed approximately 9.2 s after release. Its reported 10.19 was a completed lap **after restart**. Do not count it as a successful standing-start result.

### Policy or physics?

Both. I reconstructed the normalized observations and 240-step executed-action histories. Deployed-policy median steering reconstruction error was below .001 rad.

On **identical recorded 675 flying observations**, 738 requests:

- s5.6–7.2: −0.615 m/s, +0.035 rad steering.
- S1: −0.285 m/s.
- s33–35.5: **+0.087 rad left steering, −0.367 m/s.**

Actual loop commands in 0454/0458 were .395/.491 rad and 4.73/4.21 m/s. Wheel speeds were 4.75/4.37.

The policy deliberately changes its driving. The simulator rewards that extra steering with a tighter, faster loop. The car loses speed and sometimes cuts inside. The 16.4 versus 16.6 V pack difference confounds the comparison, but cannot explain the matched-input steering differences.

## 2. Change the 5090 ranking immediately

**Use loop steering demand as a rejection criterion.** I checked 24 flying passes per model in the existing real-node simulations. Mean commanded steering at s33–35.5 was 675 **.415**, 730 **.473**, 738 **.485** rad. Their ranges do not overlap.

My proposed cheap filter:

1. Reject mean loop steering exceeding paired 675 by .030 rad, or loop-entry speed exceeding it by .10 m/s.
2. Cache recorded observations and histories from 0130/0236/0454 plus both crash approaches. Batch each checkpoint through them once.
3. Reject additional left steering above .030 rad on either crash approach.
4. Require clean stressed evaluation. Rank survivors by paired flying improvement, removing positive time credit earned at s8–9.6. Retain all losses. Report standing starts separately.

Here is my actual replay, showing additional steering relative to 675 in radians.

| Checkpoint | Normal loop | 0352 failing entry | 0458 failing loop |
|---|---:|---:|---:|
| 730 | .072 | .099 | .094 |
| 738 | .087 | .123 | .120 |
| **755@49M** | **.006** | **.011** | **.007** |
| 753@49M | .067 | .084 | .089 |
| 748@49M | .008 | .004 | .008 |

These thresholds are retrospective screening proposals. Replay establishes command differences, not alternative closed-loop outcomes.

## 3. Remaining car slots, ranked

**1. Consistency and CPU.** Highest expected five-lap return. 0534 lost 4.12 s before motion versus .094 s in 0236. Bench-test five starts, require readiness within 10 s and motion within .2 s. Fresh 16.6 V packs, identical placement and recording load.

On 0236, s8.6–17.3 deteriorated from 2.94 to 3.20 s. Bringing its last two flyers to 3.03 s saves approximately .25 s combined, enough for **49.96** with everything else unchanged.

**2. #71 / 755.** Best new-model bet. Its simulated S2 improvement is approximately .11 s, offset partly by slower S1. Budget **0–.08 s/lap** pending car evidence.

**3. Conditional S2 override on 675.** Test a small, smoothly blended speed correction around s14–15, only with good localization and normal lateral error. Preserve existing protections. Avoid apex floors and open-loop steering. Previous hairpin overrides disappointed.

**4. #72 / 753.** Withhold until its steering discrepancy is resolved. Prefer 748 as the conservative challenger.

| Time | Car order |
|---|---|
| Before 11:00 | CPU/start qualification, checkpoint replay and stressed gates |
| 11:00 | #69/675 → #71/755 → #69 control |
| 11:40 | Repeat winner twice, then conditional S2 experiment |
| 12:20 | Best challenger versus baseline, matched packs |
| 12:50 | Ten-lap endurance and encounter verification |
| 13:15–13:30 | Final clean five-lap rehearsal |
| 14:00 | Freeze car-validated checkpoint and configuration |

Stop a challenger on contact, fault or collapsing clearance. Require repeatable improvement before promotion.

**Sub-50 is within demonstrated consistency variation. The 9.58 target still needs a genuine .18 s improvement over the clean record.** I would spend the remaining GPU hours preserving 675's loop and improving connected hairpin-to-S2 time. No deployed files were changed.