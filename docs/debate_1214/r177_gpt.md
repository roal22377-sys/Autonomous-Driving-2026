## R176 — Test a narrow apex floor plus a pulse cap

Keep `brake_onset_vmax=4.0`, `brake_onset_t=0.30`. My first choice is **C** below.

I reconstructed 622’s actual preview envelope and checked both logs. On all six flying laps of 1709, the minimum command was **0.93–1.46 m/s at s8.8–9.1, full lock**. Five had a distinct throttle/re-brake cycle.

The running `7.0:10.5:0.9` experiment imposes 3.02 m/s at s7, 2.09 at s8.5 and 3.19 at s10. That risks repeating the entry overshoot and compromising the S.

| Test | `section_floor` | `section_cap` |
|---|---|---|
| A — control | off | off |
| B — conservative | `7.7:9.35:0.78` | off |
| **C — preferred** | `7.7:9.35:0.78` | `7.4:8.6:2.10` |
| D — if C has clearance | `7.7:9.35:0.80` | `7.4:8.6:2.15` |

C targets a command band around 1.81–2.10 m/s through the apex, suppressing the intermediate throttle pulse while preserving exit acceleration. Keep global `lock_vfloor` and `push_dv` off.

**Important finding:** At s8.15 on the 1802 fault lap, H2H logged 3.904 m/s from odometry **185 ms old**. Concurrent odometry was 3.014. Verify the latest-only odometry fix in every variant. The fault occurred during the initial deceleration, so eliminating re-brakes alone cannot guarantee reliability.

## Acceptance

Compare five paired flying laps, same H2H configuration and comparable battery.

- Median s6–12 improves ≥0.08 s, s4–17.3 also improves, p90 no worse.
- Median apex minimum ≥1.7 m/s, none below 1.4.
- Zero s6–9.5 re-brakes (command rise ≥0.3 followed by fall ≥0.3 below 3 m/s). Count through s16 too.
- Outer-wall clearance p05 no worse; reject growing outward drift immediately. Require ten clean race-mode laps, zero faults/contact.

## 5060 tonight

**Yes.** Fine-tune 622@38M, REAL 1216v, 24M steps. Penalize throttle-to-brake reversals below 3 m/s in s6–16, exempt initial braking and H2H interventions. Retain pace reward and existing lateral reference. Second branch: `speed_step_vlo=1.8` instead of 2.5. Preserve preview geometry.

These are unvalidated candidates. No simulations run or files changed.
