# Round 157 — There is still 0.8 s/lap to chase

**My independently optimized flying lap is 9.700 s.** However, that solution exploits 44° sideslip at s8.08. I would train toward the **9.975 s** solution with sideslip limited to 0.20 rad and 36 cm S-exit clearance.

## 1. Physical optimum

I solved periodic multiple shooting over the complete 47.705 m route with corrected CB1 RK4 dynamics, six-step steering and one-step speed delays, ±0.46 rad lock, 2.65 rad/s steering rate, acceleration/braking limits, command slew and node braking guards.

Independent 40 Hz forward replay, checking the rectangular footprint every millisecond, gave minimum clearances of 12.16/15.15 cm globally/S-exit for the aggressive solution and 12.08/20.14 cm for the recommended solution. Both closed numerically. These are feasible local optima.

I measured 186 from all 18 flying laps of its recorded solo-node evaluation.

| s (m) | 186 | Aggressive | Recommended | Recoverable |
|---|---:|---:|---:|---:|
| 0–6 | .918 | .792 | .838 | .081 |
| 6–9.5 | 1.272 | 1.103 | 1.219 | .053 |
| 9.5–12.5 | 1.106 | .938 | .994 | .112 |
| 12.5–16 | 1.440 | 1.198 | 1.212 | .228 |
| 16–28 | 1.785 | 1.803 | 1.807 | −.022 |
| 28–33 | .865 | .773 | .801 | .064 |
| 33–37 | 1.077 | .931 | .943 | .134 |
| 37–41 | .970 | 1.023 | 1.024 | −.053 |
| 41–47.705 | 1.346 | 1.139 | 1.139 | .207 |
| **Lap** | **10.780** | **9.700** | **9.975** | **.805** |

**The biggest opportunity is geometry.** Recommended path length is 46.96 m against 48.48 m for 186. At s15, lateral offset changes from −20.7 to +13.4 cm, saving 0.59 m through s12.5–16 alone. At s36 it changes from −20 to +14 cm. At s46 speed rises from 5.14 to 6.24 m/s.

## 2. Next six hours

Add a signed lateral tracking reward in `ad_h2h15/src/f1tenth/utils/gpu_sim.py::_reward`. Preserve the existing preview. Interpolate these optimized offsets in centimetres, positive left, at integer metres.

```text
s10–18:  1,-15,-16,-4,13,13,6,3,3
s32–47:  5,-2,-1,11,14,5,-9,-10,3,8,1,-2,-4,-7,-8,-5
```

Subtract `min(0.4, 6*max(abs(e-e_ref)-0.05,0)**2)` in metres within those windows on the nominal map. I measured 34.2 reward units/lap against 186 and zero against the recommended trajectory.

Clone 186, starting both checkpoints from 186@24M. Use `--steps 2.5e7`, `eval_every_steps=1.25e7`, `F1_EVAL_SETS=real`.

- **5060:** Existing recipe as control.
- **5090 A:** Tracking reward, unchanged LR.
- **5090 B:** Tracking reward plus `lr=1.5e-5 lr_max=2e-5 lr_min=2e-6 desired_kl=0.004`.

Repeat the winner across seeds, then halve tracking weight. Retain steering and speed-step penalties. Stop broad speed-deficit increases, blind continuation, preview replacement and weight averaging.

## 3. S-exit clearance

**36 cm is cheap.** Reoptimization costs under 1 ms at s16.5 alone and approximately 10–12 ms across s16–18 before timestep rounding.

Keep `wall_sec=0.314:0.388:0.42:10`. Extending it to s14 penalizes the optimal inside apex, where LiDAR clearance reaches 27.8 cm. Teach the earlier right-to-left transition through signed tracking instead.

Read-only computations. No trajectory files, training changes or jobs created.