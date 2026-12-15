**Route.** Keep long-route `156+_vg` as the race default. It ran 58.12 s over five laps with zero faults. The shortcut’s projected 0.8 s/lap gain is unverified, and the half-speed expert completed only 17–18/32 laps. Freeze the route **Wednesday, Dec 16 at 18:00 KST**. Promote the shortcut only after ≥31/32 clean five-lap simulations from race starts at target pace. On-car, start with a slow clearance check, then bracket ten consecutive shortcut laps with boxed long-route runs at matched voltage. Require zero contacts or faults, tracking and localization errors within the 0.11 m body margin, and both five-lap blocks averaging ≥0.4 s/lap faster.

**Long-route priorities.**

1. Tune entry speed and apex position through s=6–16 m. Rank changes by time through the exit, including the following straight.
2. Request full permitted acceleration earlier as steering unwinds and exit clearance opens. The 0.31–0.42 s exit delay may overlap the sector loss.
3. Compare straight and turning acceleration at 1.5–2.5 m/s under matched current. If steering scrub explains the deficit, straighten the exit sooner. Retain 30 A and `_vg`.

**Box.** Start with ×0.91 on full-current acceleration. Fit speed dependence from paired runs. Change CG or yaw inertia only with measurements.

**Training.** Finish long-route 161 on 5060, then shortcut BC 162. Run shortcut BC 403 on 5090 using clean passages and perturbed entries, then fine-tune with PPO. Benchmark a deterministic passage controller. Train H2H after solo selection, preserving the solo policy whenever the track ahead is clear.