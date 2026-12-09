# 12/07–12/08 PPO-localization speed run (roal car limits, car-log localization replay)

A-RMA adapt checkpoints (pi + phi in one file). Training config of each: `results/rma/<run>/backup/f1tenth.yaml`
(preview speed plan grip 7.3575 / a_acc 4.0 / a_brake 3.7; car limits = upstream 12/05: steer L 0.40–0.48, R 0.36–0.44,
accel 3.8–5.5, brake 3.5–6.0, slew 6/6, braking jerk 40; localization = the 12/07 car particle filter's recorded error).

| file | from | qualifying course, 10 laps, cap 8 (tools/measure_qualify_1207.py) |
| --- | --- | --- |
| `model_13s_r150_adapt398M.pt` | rma/150 adapt 398M (fastest) | mean flying lap 13.89 s (3 measurements), finished 20.3 / 24 (normal + worst), other courses 83.6 % |
| `model_13s_balanced_r151_eval302M.pt` | rma/151 adapt 302M (balanced) | 13.97 s (2 measurements), finished 20.5 / 24, normal 12 / 12, other courses 89.2 % |
| `model_13s_r149_adapt398M.pt` | rma/149 adapt 398M | first 13 s average: 13.91 s, finished 19 / 24 |

Start of the run (rma/13): 14.73 s, 15 / 24. Round-by-round log: `results/rounds1207.log`.
