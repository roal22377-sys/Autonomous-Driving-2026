## Round 125

**1. Tonight’s car session — YES, keep driving.**

1. `161g_finL_vg` — five laps. Establish whether 161 beats 156’s 58.12 s.
2. `_vgpx` — five laps. Measure exit acceleration, command–speed gap, post-apex current, right-complex sector time and fault-4.
3. `_vgp` — five laps if clean. Retain 0.9 envelope, 30 A and `_vg`. Stop immediately on any fault.
4. Repeat baseline at comparable voltage. Select the fastest consistently clean configuration.
5. **Slow manual shortcut traversal**, both entry and exit. Record raw LiDAR, localization, tracking error and minimum body clearance. Independently verify the 0.11 m margin. Replay `self_mask` offline before enabling it.

**2. Shortcut ETA.** Run 163’s first meaningful evaluation is around 22:35, 25M around 23:30. Earliest plausible candidate tonight, realistically Wednesday morning. No guaranteed ETA.

Prioritize corrected-expert strong BC on `lsp` (163/408). Start passage training at 1.5 m/s, progressively increase toward 2.2. If entry failures persist, use DAgger on failed approaches and perturbed starts. Retest braking-aware hybrid concurrently.

Require ≥31/32 clean five-lap race-start simulations at target pace before autonomous car testing. By **Wednesday 18:00**, require ten clean consecutive car laps, adequate clearance and ≥0.4 s/lap advantage in both five-lap blocks.

**3. 5090.** Replace 406 with 408 immediately. Benchmark three concurrent jobs for five minutes. Keep three only if aggregate steps/s improves without materially delaying 408. VRAM alone cannot establish saturation.

*Rounds 119, 121 and 123 were absent from the workspace.*