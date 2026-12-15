**Amend.** Test the floor first on 161’s final-corner exit, where run 2140 showed a 1.40 s delay. Keep it off through the linked right turns until telemetry shows that accelerating between apexes saves time through the whole complex.

1. Start with `PUSH_DV=1.5`, `PUSH_SCALE=0.9`, and `PUSH_STEER=0.6`. The proposed `cmd >= v - 0.1` can turn mild deceleration into acceleration. Require positive speed demand to engage, release immediately on braking, and preserve the braking envelope and H2H cap.
2. Compare floor on/off over identical CB1 seeds and final-map variants. Require faster five-lap times with no additional crashes or loss of minimum clearance. Then run a solo car A/B before race use. Log exit current, sector time, and drive-to-brake transitions. Stop the trial if fault 4 recurs.
3. Fine-tune 161 with the mirrored floor after the car confirms the gain. Gate shortcut use separately on passage completion and clearance with the corrected expert. Skip the command-gap penalty because it would also penalize deliberate speed holding.

I read R120 and R122. R121 was unavailable.