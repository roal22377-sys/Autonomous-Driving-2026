## Round 147 — Train the race policy for trailing

**Tomorrow’s baseline: 171, kinematic Stanley below 2.5 m/s, encounter OFF, threaded light detection, existing guards.** Its 8/40 wall failures remain unacceptable, but it has the strongest multi-seed evidence.

**Important code findings**

- `preview_mod()` already clips all four preview speeds to `v_trail`. However, `getObs()` still supplies the global speed-limit input, and `h2hClamp()` applies slew and hysteresis afterward. The policy sees a different cap from the one executed.
- The 5090 training tree’s `gpu_h2h.py:353` still subtracts **opponent** reaction distance. The car correctly uses ego reaction distance. GPU training therefore has a different braking envelope.
- `h2hClamp()` bypasses fall limiting only below 1 m/s. It never explicitly checks RSS violation.

**Priority order**

1. **5090 immediately:** Fine-tune 171 with the car’s exact RSS equation, hard clamp, `trail_expert_below=2.5`, TRAIL-only, randomized tracking delays, and 0.4–0.9× leaders. Oversample approaches to all three crash locations. Retain solo episodes.
2. **Car-side experiment:** Anticipate braking before corners using a backward braking envelope. Limit acceleration during cornering while preserving immediate RSS reductions. Never freeze a falling safety cap.
3. Reject `safe_gap=2.0` as the primary fix. Earlier tests still produced substantial wall failures. Reject higher Stanley thresholds and measured yaw.

**Promotion gate:** Paired real-stack seeds 11–14 plus unseen seeds, zero contacts, materially fewer walls, unchanged solo reliability, then moving-leader car validation.

Half-lap separation buys time. A sufficiently slow opponent still guarantees an encounter.