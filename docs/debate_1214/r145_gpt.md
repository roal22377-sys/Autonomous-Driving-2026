# Round 145 — Fix localization first

**1. The thread fix is necessary but unproven.**

I rechecked the raw logs. R144’s diagnosis is incomplete.

- Run 0127 median ICP residual was **1.14 cm valid versus 1.84 cm invalid** (excluding unavailable residuals). Longest continuous loss was 20.8 seconds.
- `/loc_pose` republishes odometry-propagated results. Its frequency cannot establish actual PF throughput.
- `localizer_pf.py` independently checks particle spread, explained fraction, multi-scan consistency and 1 m recovery confirmation. `agent_node.py` additionally rejects poses older than 250 ms.

**13:00 test sequence**

1. Keep 1,000 particles, hold 8, alignment enabled, threaded 20 Hz detection, encounter OFF.
2. Compare solo → shadow → active at matched speed and geometry, then moving-leader trials.
3. Record actual PF steps/s, p95 pose and detection age, rejection reasons, longest dropout and pose jumps. Require ≥95% moving validity, zero jumps and ten clean laps.
4. If CPU-bound, test 15 Hz detection, then 750 particles. Disable alignment only after checking false detections. Defer opponent masking unless losses correlate with proximity.

Keep hold 8. Increasing it conceals failures. Reinspect boards after every collision. Remap persistent discrepancies, regenerate lines and caches, then validate slowly.

**2. Solo gains ranked**

1. **Highest priority:** Continue 5060’s 180 lineage and compare feasible lines by S-exit clearance and exit speed.
2. **Moderate risk:** 5090 trains +5%/+10% grip variants continuously. Require nominal-CB1 success before guarded car trials.
3. **Low return:** 8.5 versus 8 saves at most 0.074 seconds over 10 metres. Defer.
4. Reject fixed braking points, throttle floors and guard removal.

*R139 was unavailable separately. Its fixes were verified in `4dd4de20`.*