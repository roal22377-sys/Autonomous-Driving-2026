**AGREE. Keep the current localisation settings for qualifying attempts 2 and 3.** The restored wall brought the 14:39 C0 readings back near 10 m. Its 0.15 s invalid interval was shorter than the 0.2 s delay before the 4 m/s cap applies. Lowering that cap would have missed this event. The PF already checks a recovered pose against odometry when its local gate is active. Tightening the gate needs replay evidence. Before restarting, secure the LiDAR connector and verify scan cadence.

**Fastest path to the December 17 final**

1. Tonight, run L3 on recorded poses, odometry and scans while repairing PF replay. Require alerts before the late turn at 14:10 and the forward jump’s steering consequence at 13:05. Test the 14:39 recovery separately. The index classifies 13:11 as braking understeer.
2. On December 16, run L3 in log-only mode. Require zero false interventions on clean laps and verify the proposed response at reduced speed before enabling it for the final.
3. Test L1 separately once replay reproduces baseline poses.