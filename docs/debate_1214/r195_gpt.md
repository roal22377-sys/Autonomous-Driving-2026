# Round 195 — Fix the acceleration through the steering reversal

**Test #59 unchanged. Keep #53 as the race fallback. Retire active R/L/H.**

My most important finding is an earlier predictor of the S1 wall problem. **The rear wheels start exhibiting large speed oscillations approximately 360–410 ms before R intervenes.** This gives us an opportunity to improve traction without sacrificing the clean flying laps.

## 1. What actually happened in #58

I reconstructed body motion by registering the original LiDAR scans against `maps/run_1216_1335`, projected the poses onto `Final1216L_l1207`, and compared them with timestamp-aligned VESC wheel speed.

### The decisive difference appears before R

Average speeds through physical s9.35–9.70, in m/s. Lap numbering follows the supplied extraction.

| Run/pass | Wheel | Scan-derived body | Excess | Outcome |
|---|---:|---:|---:|---|
| 0236 L2 | 2.18 | 2.39 | −0.21 | Clean |
| 0236 L5 | 1.95 | 1.74 | +0.21 | Close |
| 0240 L5 | 2.09 | 2.21 | −0.12 | Clean |
| 0240 L6 | 2.09 | 1.59 | **+0.50** | Near-contact, no R |
| 0240 L7 | 2.23 | 1.60 | **+0.64** | R, completed |
| 0240 L9 | 2.51 | 1.84 | **+0.66** | R, crash |
| 0240 L11 | 2.35 | 1.73 | **+0.62** | R, crash |

The excess is consistent with substantial rear-wheel slip. Scan registration has uncertainty, but the separation is striking. PF remained valid through these events, with approximately 150 ms p90 PF age on both clean and bad passes.

### Did R cause the crashes?

| Pass | First R, s | Request → sent | Right gap at trigger | Gap at release |
|---|---:|---:|---:|---:|
| L7 | 9.91 | 3.64 → 2.80 | 29.3 cm | 7.0 cm |
| L9 | 9.96 | 3.60 → 2.92 | 28.4 cm | 0 cm |
| L11 | 10.00 | 3.84 → 2.80 | 31.3 cm | 0 cm |

I recomputed `fpGap()` from `scan.npz`, using the node's footprint and fifth-nearest return. Zero means nominal footprint overlap, with some geometric uncertainty.

On L9/L11 the gap was already **2.6/2.3 cm while R remained active**. Motor current stayed positive during the intervention, with minima around +13/+10 A. R reduced driving torque. There is no evidence of regenerative braking there.

**Verdict:** R is primarily a late symptom. Its abrupt torque reduction could tighten the right turn, and its release could aggravate an existing slide. The release cannot explain the initial wall approach. L6 independently demonstrates the problem without R.

L8 fault-4 occurred with no R, around s9.5, while steering crossed zero. The last two core samples were +30.21 A and −5.26 A, the latter already reporting fault 4. The negative sample does not establish a commanded braking event.

Of the five holds associated with crashes, two followed failed restarts.

- **R:** Shadow only.
- **L:** Seven eligible rows, zero actual cuts. Shadow only.
- **H:** Twenty cuts, insufficient recovery protection. First restart gap fell below 3 cm approximately 530 ms before the first H cut. Use v17b's swept-wall arbitration instead.

Keep `grip_guard: 1` and existing VESC protections unchanged.

## 2. Fastest route to 9.58

I processed the completed `scr690/solo_722` and `solo_722s72` simulations against `bc/sim/b675_solo`.

| Physical sector | 675 | 722 seed 71 | 722 seed 72 |
|---|---:|---:|---:|
| 4.8–16.9 | 4.306 | **4.122** | **4.088** |
| 8–9.4 | .743 | **.581** | **.581** |
| 9.4–10.6 | .393 | .396 | .393 |
| 10.6–13.5 | 1.041 | 1.092 | 1.090 |
| 13.5–16.9 | 1.242 | 1.172 | 1.146 |
| 4.8–25 | 5.504 | **5.324** | **5.293** |

722 wins all 24 paired seed-71 complex comparisons. It gains through the apex and S2, while losing approximately 50 ms through S1. Its median d at s11–12 is 4.3 cm farther right. Watch that explicitly.

### Ranking

Estimated **real-car** gains against #53 through s4.8–16.9. These are forecasts, not additive.

| Rank | Option | Expected gain | Risk |
|---|---|---:|---|
| 1 | #59 unchanged | .07–.18 s | Medium-high, 60/64 and tight margins |
| 2 | Car-matched fine-tune | .10–.22 s | Medium-high, transfer and deadline |
| 3 | Slip-triggered acceleration shaping | ~0 clean, .03–.10 on slipping passes | Medium |
| 4 | Earlier left turn-in | .00–.03 s | Medium |
| 5 | Hard-coded controller | −.20 to +.03 s | High |

I ran an additional in-memory real-node simulation with synchronous localization, three paired starts and six comparable flying sectors. Adding +.030 rad left steering through s4.75/5.20/5.90/6.45 gained just **10 ms mean**. Forcing the acceleration ramp below on ordinary flips **cost 8 ms mean**, with considerable variation. Neither warrants unconditional deployment.

**5090 priority:** Fit both front saturation and driven-wheel slip. The lab's `ad_h2h15/src/f1tenth/utils/gpu_sim.py:1602–1609` clips acceleration-side wheel overspeed at 15%. The measured bad passes reach 32–40%. Randomize transient drive slip and reduced rear lateral authority together. Reward connected sector time, preserve loop constraints, and target apex speeds of 1.9–2.2 initially, progressing toward 2.3 with verified clearance.

## 3. New node experiment — detect wheel acceleration spikes

The raw `/odom` signal is much more useful than the decimated H2H speed.

My retrospective trigger fired:

- **Zero times across both scored #53 five-lap blocks.**
- On #58 L6, L7, L8, L9 and L11, including approximately **86 ms before fault-4** on L8.
- Across 59 earlier valid GB passes, 6/13 triggered versus 1/46 untriggered reached less than 6 cm nominal right clearance.

### Exact prototype

In `agent_node.py`, P40 line 1520, v17b line 1597, record consecutive raw odometry messages using header timestamps.

```python
spike = (
    .013 <= dt_odom <= .030
    and wheel - previous_wheel >= .20
    and 1.0 <= previous_wheel <= 2.7
)
```

Cache spike timestamp and previous wheel speed. Trigger once per pass when:

- s8.8–9.8, spike age ≤60 ms.
- Previous sent command ≥ pre-spike wheel + .50.
- Steering reached +.43 rad within the preceding .35 s.
- `ruleClear()` passes, solo or GB exclusively.

Immediately after `apply_speed_jerk()` at P40 line 2231, v17b line 2339, before `tc_vc` and final H2H arbitration:

```python
rate = np.interp(age, [0, .08, .24], [2., 2., 6.])
u = min(u, max(wheel + .10, previous_sent + rate * dt))
```

Use car-speed units. End after .24 s or s10.6. Cancel immediately on TRAIL, OT, lost localization, restart or teleop. Update RMA action history with transmitted speed as in `ggHist()`.

Open-loop replay reduces L9 command at trigger +120 ms from 3.62 to 3.10 and L11 from 3.53 to 3.00. It avoids the large sudden downward cut.

**Shadow first.** This establishes trigger timing, not crash prevention. A blanket `wheel + .8` cap would interfere with every scored 0236 flyer.

## 4. Next car session — 25 minutes

| Minutes | Test |
|---|---|
| 0–3 | Fresh pack, inspect rear tires and apex surface, verify readiness |
| 3–7 | #59 unchanged, five laps, monitor both hairpin walls and loop |
| 7–11 | #53 control, matched starting conditions |
| 11–15 | Repeat winning candidate, preferably fresh pack |
| 15–21 | v17b marshal placement, turned placement, near-wall placement, stationary target |
| 21–25 | Pull-away, TRAIL handback, restart and final configuration check |

Require zero contacts, faults and unintended launches. Target recovery within four seconds of valid placement. Promote #59 only with repeatable sector improvement of at least .08 s, no loss through s25, and acceptable clearance. Resolve its four simulation failures before race selection.

**The 9.76 flyer needs another .18 s.** 722 demonstrates that magnitude in simulation. The new wheel-spike evidence identifies where the real car throws away acceleration. Pursue both independently before combining them.

*The checkout is read-only. I ran the analysis and prototype simulations in memory, leaving deployed code unchanged. I cannot independently verify the runner's final output-file capture.*