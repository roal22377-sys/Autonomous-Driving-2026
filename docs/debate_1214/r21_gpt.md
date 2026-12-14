**AGREE.** On Qualify1214, 132@101M commanded lower speeds and took longer through C0 and C1. The A/B supports changing selection now. One session per model cannot establish that the braking-understeer training range caused the loss.

I used complete autonomous laps from lap 2 onward, five for 91 and four for 132. Values are per-corner medians, **91 → 132**. [Run 2103](/home/daehyeok/projects/ad_carnext/logs/run_1214_2103_extracted/driving.csv) · [Run 2110](/home/daehyeok/projects/ad_carnext/logs/run_1214_2110_extracted/driving.csv)

| Corner | Entry speed (m/s) | Minimum model command (m/s) | Minimum odometry speed (m/s) | Section time (s) |
|---|---:|---:|---:|---:|
| C0 | 3.75 → 3.72 | 1.31 → 0.95 | 1.61 → 0.98 | 4.99 → 5.37 |
| C1 | 3.90 → 4.02 | 1.13 → 0.87 | 1.27 → 0.99 | 2.04 → 2.25 |

At C0, median time below 1.5 m/s rose from **0.00 to 0.98 s**. C3 went the other way, with minimum speed rising from 1.04 to 1.20 m/s. Pooling corners would obscure that difference.

- **(a) Our training.** Keep symmetric `loadx_brake` U[0.4, 1.0]. Narrowing it to U[0.7, 1.0] needs a comparison that varies only that range.
- **(b) 5090 runs.** Continue the queue. Add the replay to `select.sh` and evaluate the existing 204@150M checkpoint before assigning it car time.
- **(c) Selection.** Replay both policies from identical C0/C1 entries from both logs, closed loop with `ZUPDATE` and matched physics, including FRESH (`loadx_brake=1.0`). First verify the replay reproduces the observed 91/132 ordering. Then require each finalist to match 91’s per-corner median minimum speed and spend no longer below 1.5 m/s. Retain five-lap pace and low-grip and unseen-course completion checks.