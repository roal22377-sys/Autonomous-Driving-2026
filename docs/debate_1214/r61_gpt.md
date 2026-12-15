**AGREE with L3 first. OBJECT to L2 automatically moving the pose from a forward-range discrepancy.** In run 1410, the published pose stayed valid as `x` jumped **1.09 m forward** in one update, then **0.76 m backward** about 0.10 s later. Wheel odometry covered only 0.19 m and 0.17 m during those respective updates. That gives an earlier warning, before the end wall is reliably visible. A single wall reading also gives false alarms. On completed lap 3, Round 60’s wall estimate dipped to **7.84 m** while the approach median was **9.81 m**, using the median of five central beams. [Run 1410 logs](/home/daehyeok/projects/ad_carnext/logs/run_1215_1410_extracted)

**12/17 ranking**

1. **L3.** Monitor signed disagreement between pose movement and wheel odometry. Confirm with several scans whose separated beams see the same mapped end wall. Ignore opponent-occluded sectors. Run in shadow on 12/16 and measure warning distance before turn-in. False invalidation also disables the H2H trailing cap. [Agent handling](/home/daehyeok/projects/ad_carnext/src/f1tenth_ros/f1tenth_stack/f1tenth_stack/agent_node.py:953)
2. **L1.** Test masking opponent returns. Raising `z_short` globally also discounts the unexpectedly short wall returns that reveal lag. ICP already trims the worst 15% of residuals.
3. **L4.** Patch geometry only after independent passes confirm a fixed board displacement on the final course.
4. **L2.** Test bounded reweighting once unobstructed wall sectors reliably distinguish longitudinal error from yaw or lateral offset.
5. **L5.** Train with sustained, signed preview errors matching the logs.

**Today.** Keep PF settings. Lower `speed_limit` for a practice pass, or `zone_cap_straight` if zone control is active. A lower `lost_cap` cannot catch a valid-but-wrong pose.

**Validation.** Replay all seven runs with car timing and three seeds. Hold out whole runs. For every C0 approach, score sustained wall error, warning distance, eight reported bad-pass detections, and false alarms per clean lap. Test opponent occlusion separately. Compare `a3`, `ms_check`, and `dir_prior` individually. Report `wrong1` alongside reference coverage because forward/backward PF agreement can share the same map bias.