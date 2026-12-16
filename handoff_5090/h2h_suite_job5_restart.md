# H2H suite summary (/tmp/h2h_job5_rs)
(5090 job 5 restart pass, 12-17 05:50; claude/1217-restart b1ff0ea5, seed 71, 32 runs per scenario x config; rs_wb0 = rs with race_wall_block_t 0, rc_nearwall only, 8 of 32 so far. Columns: contact, contact v max, crash (wall/any), wrong pose, not restarted, restart med / p90 s, crash after restart)

## rc_hand

| config | runs | contact | contact v max | crash (wall/any) | wrong pose | not restarted | restart med / p90 [s] | crash after restart | lap 1 med | flying med | paired flying delta vs c53 (mean / max, n) | min gap ahead | wall min |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| c53 | 32 | 0 | - | 0 | 5 | 0 | 1.54 / 7.66 | 3 | - | - | - | - | -0.025 |
| rs | 32 | 0 | - | 0 | 0 | 4 | 0.54 / 0.86 | 1 | - | - | - | - | 0.025 |
| sg_rs | 32 | 0 | - | 0 | 1 | 1 | 0.57 / 0.88 | 6 | - | - | - | - | 0.025 |
| v17b | 32 | 0 | - | 0 | 0 | 2 | 0.97 / 2.51 | 3 | - | - | - | - | 0.025 |

## rc_nearwall

| config | runs | contact | contact v max | crash (wall/any) | wrong pose | not restarted | restart med / p90 [s] | crash after restart | lap 1 med | flying med | paired flying delta vs c53 (mean / max, n) | min gap ahead | wall min |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| c53 | 32 | 0 | - | 0 | 3 | 0 | 1.89 / 4.50 | 10 | - | - | - | - | 0.025 |
| rs | 32 | 0 | - | 0 | 0 | 3 | 0.67 / 1.09 | 9 | - | - | - | - | 0.025 |
| rs_wb0 | 8 | 0 | - | 0 | 0 | 0 | 0.62 / 0.79 | 2 | - | - | - | - | 0.025 |
| sg_rs | 32 | 0 | - | 0 | 3 | 0 | 0.71 / 2.47 | 5 | - | - | - | - | 0.025 |
| v17b | 32 | 0 | - | 0 | 1 | 1 | 0.97 / 3.70 | 5 | - | - | - | - | 0.025 |

## rc_spin

| config | runs | contact | contact v max | crash (wall/any) | wrong pose | not restarted | restart med / p90 [s] | crash after restart | lap 1 med | flying med | paired flying delta vs c53 (mean / max, n) | min gap ahead | wall min |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| c53 | 32 | 0 | - | 0 | 7 | 6 | 3.31 / 31.25 | 4 | - | - | - | - | 0.025 |
| rs | 32 | 0 | - | 0 | 10 | 1 | 1.10 / 3.02 | 13 | - | - | - | - | 0.025 |
| sg_rs | 32 | 0 | - | 0 | 9 | 4 | 0.80 / 3.46 | 7 | - | - | - | - | 0.025 |
| v17b | 32 | 0 | - | 0 | 2 | 6 | 1.01 / 3.20 | 5 | - | - | - | - | 0.025 |

