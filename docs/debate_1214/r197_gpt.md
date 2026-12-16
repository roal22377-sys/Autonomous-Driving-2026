# Round 197 — Fastest safe hairpin


**Test the 675-derived safety fine-tune first.** Use 0454’s standing start and 0236 L2’s flying exit as separate demonstrations. Train for elapsed time through S2, with progressive brake release and acceleration through the steering reversal. Reject the 1.6 floor and open-loop steering.

## 1. Where the time actually goes

**The plan comparison drops distance.** Integrating `1/raceline_v` over both endpoints gives 0.308 s for s8.8–9.6 and 4.016 s for s4.8–16.8. Integrating eight samples within each bin covers seven intervals and reproduces approximately 0.272 and 3.51 s.

Against the supplied 0.541, the local deficit is **0.233 s**. The whole 3.930 s complex already beats the unscaled plan.

I aligned commands, odometry and motor current by timestamp, registered raw LiDAR to `run_1216_1335` and projected onto the raceline. The five requested logs yielded 40 complete traversals.

Times are seconds. Pass identifiers give time at s7 after first release. Gaps are minimum fifth-return footprint estimates on the hairpin left and S1 right, in cm.

| Run/pass | s7–10 | s8.8–9.6 | s7–16.8 | Gaps L/R |
|---|---:|---:|---:|---:|
| 0352 +205.21 | **1.156** | .339 | 3.339 | 6/18 |
| 0358 +100.67 | 1.177 | .439 | 3.335 | 9/17 |
| 0352 +154.18 | 1.205 | .524 | 3.436 | 12/16 |
| 0130 L2 | 1.211 | .476 | **3.293** | 26/15 |
| 0236 L3 | 1.231 | .450 | 3.381 | 20/18 |
| 0236 L2 | 1.241 | .456 | **3.299** | 22/16 |
| 0352 +215.39 | 1.248 | **.312** | 3.334 | 11/18 |

The fastest 730 pass began braking at s4.45, reached +0.48 rad at s5.69, entered s7 at 3.23 m/s and resumed drive near s8.7. It cut 25 cm inside at s8.8. Its .339 s bin covered approximately .66 m of body travel versus .75 m on 0236 L2.

The .312 pass spent .814 s getting from s7 to 8.8 versus .648 on L2. **Both lost through s16.8.**

New P43 logs provide separate start targets. #65’s 0454 start ran 1.121/3.283 s through s7–10/7–16.8 with 20/20 cm gaps. It reached lock at s6.77, ran 3.29/2.59 m/s at s7/8 and picked up at s9.2. #67’s 0458 start ran 1.005/3.115 with 12/13 cm, then crashed in the loop. Exclude unmodified 738.

## 2. Flying target and rotation

On 0236 L2, sustained negative current began near s4.44. Steering passed +0.20 at s5.23 at 5.18 m/s and +0.48 at s6.49. Drive returned around s8.95. Wheel speed bottomed at 1.60 near s9.03 and steering crossed zero near s9.42.

Use these measured training targets. Speeds are m/s and steering radians.

| s | Wheel | Sent | Steering |
|---|---:|---:|---:|
| 5.6 | 5.02 | 3.99 | +.40 |
| 6.4 | 4.31 | 3.75 | +.47 |
| 7.0 | 3.56 | 2.75 | +.50 |
| 8.0 | 2.43 | 2.09 | +.50 |
| 8.4 | 2.20 | 1.75 | +.50 |
| 8.8 | 1.67 | 1.64 | +.50 |
| 9.0 | 1.60 | 2.09 | +.50 |
| 9.2 | 1.74 | 2.85 | +.25 |
| 9.6 | 2.34 | 3.79 | −.20 |
| 10.0 | 2.86 | 3.38 | −.49 |

**Brief excess yaw exists.** At 0352 +134.563–134.763 s, s7.38–7.86, mean current was −6.36 A. Scan-to-scan and scan-to-map yaw rates were 2.37 and 2.51 rad/s. Body speeds of 2.54 and 2.72 imply 1.85 and 1.99 rad/s from the supplied table.

At s7.8, both methods exceeded the wheel-based prediction by 10% on 15/39 braking, near-lock windows. Only 2/18 with both body speeds in range cleared that threshold using body speed. Rear braking biases wheel speed low. The evidence supports transient rotation, with substantial measurement uncertainty.

## 3. Trail braking and fault 4

On 0130 and 0236 L2–5, **186/198** motor samples at s7–9.1 and wheel speed 2–3.4 showed negative current, with zero faults. Controlled overlap already happens.

Preserve the shaper and VESC limits. Avoid abrupt reversals, deep low-speed requests and renewed braking after pickup. Keep exit slip detection in shadow until clean-lap neutrality is proven.

If braking must end above 3.4 m/s, releasing at 3.5 at s7.1 requires approximately 2.7 m/s² passive deceleration to reach 1.75 by s8.8. At 2 m/s² release must move to approximately s6.5. Measure genuine coast first. Zero commanded speed requests braking. No logged pass validates this restriction.

## 4. Ranked work to 11:00

1. **Physics fit and fine-tune.** Target .05–.09 s bin improvement. Eight fresh #53 flyers had .503 median and .450 best. Fit front `k_sat` on steady segments, then `LOADX_BRAKE` 0.2–1.0 on braking yaw, speed and d. Enable rear combined slip and zero front braking share. Require reproduction of 730’s inside and #60’s outside start failures.
2. **Consistency through S2.** On 0236, s7–16.8 took 3.448 and 3.610 on L4/L5. Bringing just those to 3.40 yields **49.95 s**, everything else fixed. For 9.58, target 1.16 through s7–10 and 1.24 through s12.6–16.8 versus 1.24 and 1.31 on L2. That leaves .03 elsewhere.
3. **Line change.** Keep l1207. Radius .84→.95 gives 6% more speed at equal lateral acceleration, approximately .03 s over a fixed .50 s segment.
4. **Node override.** Budget zero. 0236 L5 localization jumped s5.48→4.56. Replaying commands by s can mistime braking and amplify exit spin.

**05:10–07:00** Screen 746–748. Run parallel 49M-step trials from 748/675 and 747/735, then replicate winners. Randomize delay, grip and pack. Reward connected sector time, penalize swept-wall proximity and drive/brake reversals.

**07:00–10:00** Require 64/64 stressed five-lap finishes, zero contacts or unsafe releases and no paired clean-lap guard loss. Session one runs fresh-pack #65 first, then one qualifier on matched starts, five laps each. Stop on contact, fault or collapsing clearance.

**10:00–11:00** Remap, reproject and rerun gates. Lock the candidate by 11:00. Session two repeats two standing blocks plus following and recovery. Promote only with repeatable improvement through s16.8 and the full lap, preserved clearances and zero incidents.

**Sub-50 is credible through consistency alone. The 9.58 remains an unverified stretch target.**