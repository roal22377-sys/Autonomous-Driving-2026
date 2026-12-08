# run_1208_1552: new model rma_main1205/20, fixed cap 8 (CAR_RUN_1208 task 3, first try)
- 20.1 s auto (77.2-97.3 s), 69 m, 1 lap 16.23 s, top 8.05 m/s, localization valid 96.9 %, 0 VESC faults in the log.
- The log stops at 97.34 s (15:54:37.69) in the middle of normal driving: left-hairpin exit (0.26, -0.11), 2.7 m/s,
  accelerating (motor 25-29 A, 16.1 V, duty 0.17, no fault). The db3 file's last write is 15:54:37.74 and the car then
  rebooted (unclean shutdown in `last -x`): the whole car lost power. The wall contact the operator saw is NOT in the log.
- With ext4's 5 s commit, up to ~5 s before the power loss may be missing; so the contact happened within ~0-5 s after
  97.3 s, in the right turn after the hairpin exit (1.3, -0.2) -> (2.2, -0.6) or the following left hairpin (-0.4, -3).
- The state at the log end matches the 8 passes of run_1208_1540 at the same spot (exit speed 2.15-3.19, cmd 3.07-3.58,
  steer +0.16..+0.35): nothing abnormal in the policy or localization before the cut.
- The VESC fault record was lost with the power cycle.
