# Round 149 — Pre-car-test review

**Verdict: Hold active H2H and shortcut testing until the critical findings are addressed.** I found no new blocker for the three solo 181 configurations.

I ran the requested `git diff 26ab6c43..HEAD` at `c66be319`. Two files changed, with 333 insertions and nine deletions. All eight race YAMLs match declared parameter names and types.

### Findings

1. **P0 — Stop hysteresis bypassed on detection or localization loss.** `agent_node.py:1375–1410, 962–975`  
   When the cap disappears, `h2h_stopped` remains true but `h2h_vc` becomes `None`. I reproduced a **0 → 2.0 → 0 m/s** command sequence across one invalid scan in both race H2H configurations. The restart timer also survives interruptions. Hold zero while latched, reset the timer on invalid scans, and require continuous fresh clearance before releasing.

2. **P0 — Detection confirmation exceeds braking budget.** `agent_node.py:1308–1322`, `tracking.py:37,187`  
   Eight measurements at 20 Hz require 350 ms versus 175 ms at 40 Hz. With a stationary obstacle first visible at 7 m and ego speed 5 m/s, I reproduced confirmation at 5.25 m remaining, where the configured safe speed is already 4.78 m/s. Recalibrate confirmation for detection frequency or impose a provisional braking cap before confirmation.

3. **P0 — Passage alignment failure still enables steering and acceleration.** `agent_node.py:1202–1215, 702–768`  
   Rejected alignment refreshes `pc_pose` with raw PF coordinates. On the actual shortcut profile, I reproduced `okA=0`, `engaged=1`, and a policy request of 0.5 m/s overwritten to 2.58 m/s. Require successful alignment when configured and use conservative fallback braking on rejection.

4. **P1 — Detection worker processes stale scans.** `agent_node.py:1299–1322,1083–1085`  
   The worker takes the job before sleeping. Newer scans arriving during sleep wait another cycle. Relocation also leaves pending detections and tracks intact. Take the newest job under a lock after rate limiting, and invalidate pre-relocation jobs/results using a generation counter.

5. **P1 — Yaw-rate timing error.** `agent_node.py:1209–1215,1339–1346`  
   Callback timing jitter distorts measured yaw rate and steering compensation. Use scan timestamps and reset yaw history after localization loss or direction changes.

6. **P1 — Default behavior regression.** `tracking.py:46,282`  
   Every configuration now expires unseen static obstacles after 1.5 seconds, including genuinely occluded obstacles. Default to zero and explicitly enable expiry in validated race configurations.

`ot_static_anywhere` and the moving-only blind floor already existed at the baseline. Cap fall is correctly disabled in both race H2H YAMLs.

**Verification scope:** Read-only diff, configuration checks and isolated numerical reproductions. No physical driving or full closed-loop validation.