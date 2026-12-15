## Round 141 — Race decisions

**A. Wednesday test order**

1. Rebuild, verify VESC guard, battery ≥16 V.
2. 407_vg → 171_vg → 407_vg → 171_vg, five laps each.
3. 171 R1.00/a5.5 → R1.05/a7. Prefer greater S-exit clearance if within 0.05 s/lap.
4. Box-mask A/B on winning configuration. Require ten consecutive clean laps.
5. H2H stationary box → dragged box → moving leader.
6. Shortcut 3 m/s → 4.5 → 6 → unrestricted, inspecting clearance after each stage.

Abort immediately on VESC fault, contact, steering oscillation or localization loss. Require ≥95% localization validity before progressing.

**B. Shortcut — retain long-route default.**

Keep the 0.4 s/lap promotion threshold. A 0.20 gain saves only one second over five laps. Ten clean laps cannot establish sufficient reliability against the observed localization gap. Compare against the fastest long-route configuration at matched voltage.

The detailed report confirms **7/7 relocation failures**. Require deterministic recovery steering from standstill through passage exit, validated across s=20–27 m, or guaranteed relocation outside that zone.

**C. H2H**

Start with lightweight detection, encounter OFF, measured-yaw Stanley below 2.5 m/s, `h2h_keep_guard=true`. Reject 3.0. Test 404 separately with identical backbone and threshold. Enable only if localization remains ≥95% and paired trials improve reliability.

**D. GPUs**

5060 continues long-route optimization. 5090 trains 171 on `lspr` with frozen passage controller, randomized entry offsets, pose errors and standing starts. Optimize approach and exit transitions. Prioritize recovery over passage speed.

*R139 was unavailable separately. I verified its documented fixes in commit `4dd4de20`.*