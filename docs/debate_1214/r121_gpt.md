**CB1 calibration.** Fit boxed straight-line acceleration first (×0.91 initially), then cornering drag against matched-speed turning runs. Fit front stiffness to yaw response. Validate 156 against both 11.54–11.72 s flying laps and 1.4–2.5 m/s² exit acceleration at 1.5–2.5 m/s. Reproduce the box’s right-rear LiDAR returns and deployed mask in training. Keep CB0 checkpoints as controls. Stop biased-label runs and migrate training once CB1 passes.

**Shortcut.** Prioritize `Final1215S_lsp`. Regenerate labels with the corrected expert, verify clearance at 0.6/0.75/0.9× pace, then taper BC from 1.0 to 0.3 during PPO fine-tuning. For the hybrid, brake before entry, feed executed actions into policy history, and blend control back after exit alignment. Use **Dec 16 noon KST** to shortlist controllers reaching ≥31/32 clean five-lap simulations at race pace. Freeze at **18:00 KST**. Promote after ten contact- and fault-free boxed car laps, with each five-lap block ≥0.4 s/lap faster than matched-voltage long-route runs.

**GPUs.** Use 5060 for shortcut BC/PPO. Use 5090 slots for hybrid validation and 161 solo fine-tuning, then shift the latter to H2H with clear-track solo control frozen. Use only final-map variants.

**Long route.** Tune braking and apex through s=6–16 m, then request acceleration as steering unwinds. Score through the following straight. Retain `_vg` and 30 A.

Round 119 was unavailable.