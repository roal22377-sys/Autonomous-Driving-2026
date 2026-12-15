## Round 127

**C. Drop the shortcut for Wednesday.** The cap absolutely costs lap time. Break-even is approximately 2.9 m/s, and even 3.5 m/s barely reaches our previous 0.4 s/lap promotion threshold. The hybrid survives at 1.5 and fails at 2.0. Stop shortcut GPU work. Preserve the hybrid for future development.

**D. Ranked priorities**

1. **S-complex geometry.** I rechecked 2237. The 11.34 versus 11.82 s laps spent 4.05 versus 4.51 s in s=6–16. That explains 0.46 of the 0.48 s difference. Sweep MLTS curvature limits at 100%, 95%, 90%, 85%, preserving clearance. Test both 156 and 161 without retraining.
2. **Entry and steering reversal.** Sweep entry speed reductions of 0.2/0.4 m/s and earlier steering transitions. Score s=4–24 to capture exit consequences.
3. **CB1 fine-tuning** on the winning line.
4. **H2H 404**, retaining frozen solo control on clear track.

Keep `_vg`, 30 A, floor off. Investigate 2248 localization instability separately.

**E. Fixed-map training recipe**

- **5060:** 161@24M → pure PPO, three seeds × 25M.
- **5090 slot 1:** Continue 404.
- **5090 slot 2:** 156@13M → identical PPO, three seeds × 25M.
- **Optional third slot:** S-complex curriculum ablation.

Use 80% exact map, 20% wall variants. Starts 30% approaching S, 50% uniform, 20% race start. Actor LR `1e-5→2e-6`, existing step cost, BC weight zero. Car demonstrations reproduce existing steering saturation. Reserve DAgger for a demonstrably faster expert.

Shortlist Wednesday noon using paired five-lap evaluations, ≥31/32 clean. At 18:00, compare finalists against 156 at matched voltage.