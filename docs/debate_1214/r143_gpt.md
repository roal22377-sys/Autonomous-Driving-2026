# Round 143 — Win the race

## 1. Strategy

**Maximize uninterrupted solo pace, then protect the lead.** The half-lap starting gap is approximately 5.7 seconds. Catching an opponent requires roughly 1.14 s/lap advantage in QF or 0.57 in SF/F. Once caught, trailing preserves the accumulated advantage. A second collision costs approximately 11.5 seconds, dwarfing 180’s projected 2.92-second improvement over ten laps. Prioritize eliminating faults, S-exit clearance, repeatable speed, and reliable trailing, in that order. Ignore overtaking and the 1.5-lap early victory.

## 2. Wednesday 13:00–15:00

Rebuild with `tools/deploy_car.sh --build`. Secure USB, inspect boards, verify ≥16 V and guard enabled.

| Time | Test and decision |
|---|---|
| 13:00–13:30 | Battery 1. 407 → 180 → 407 → 180, five laps each. Compare clean totals and consistency. Test 171 if 180 disappoints. |
| 13:30–14:00 | Battery 2. Winning model on R1.00/a5.5 and R1.05/a7. Prefer greater clearance within 0.05 s/lap. Test self-mask and require ten consecutive clean laps. |
| 14:00–14:35 | Battery 3. TRAIL-only at 5 m/s, stationary then dragged box. Progress to moving leader at 8. Test stop/restart, S-complex following and relocation. |
| 14:35–15:00 | Battery 4. Repeat exact race configuration for ten laps, including both starting positions. Rehearse recovery. |

Abort configuration immediately for fault, contact, oscillation or localization loss. Require ≥95% localization validity. Preserve the last clean configuration.

## 3. Overnight GPUs

- **5060:** Continue 180-lineage fixed-map CB1 PPO, 25M generations, using the winning geometry.
- **5090:** Parallel solo optimization and slow-leader/restart training. Evaluate shifted boards, measured localization errors and braking opponents. Validate finalists through the actual closed-loop stack.
- **Car-test:** Faster feasible lines and demonstrably superior checkpoints.
- **Reject:** Guard removal, caps above 8, throttle floors. Shortcut remains excluded unless ≥0.4 s/lap faster at matched voltage and all relocation starts succeed. Current 7/7 failures disqualify it.

## 4. Thursday

Inspect boards, verify localization at 6 m/s, remap if necessary. Freeze by 13:00. Fresh battery, cool motor, clean dry tires each race.

Use proven `_vgm_h2h`, lightweight detection, Stanley below 2.5, encounter OFF. Leave `H2H` unset to preserve the YAML’s trail-only configuration.

After collision, stop, relocate, clear tracking/history, reseed localization, verify heading, resume on authorization.

**QF:** Fastest proven configuration. **SF/F:** Ten-lap-proven configuration with maximum clearance.

*R139 was unavailable separately. Its fixes were verified in commit `4dd4de20`.*