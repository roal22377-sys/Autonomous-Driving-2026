# Round 172 — Fix the odometry backlog

**Root cause, high confidence:** the ROS executor falls behind on `/odom`, then catches up abruptly. The PF interprets accumulated wheel travel as motion between recent scans. The weak longitudinal constraint on the straight lets that error persist.

## Evidence

The scan subscription has depth **1**, while odometry has depth **10**. Freshness uses callback execution time, so queued odometry appears fresh (`agent_node.py:648–659,690–700`).

I reconstructed the consumed odometry samples by matching consecutive published poses with identical ICP residuals against `fitOdom` increments. **5,031/5,134** nonzero pairs matched uniquely across the three logs.

| Run | Scan interval | Odom age | Consumed travel | Actual wheel travel |
|---|---|---|---:|---:|
| 1648 | 107.661–107.693 | 142→20 ms | 0.91 m | 0.20 m |
| 1626 | 93.917–93.997 | 171→26 ms | 1.88 m | 0.67 m |

Even clean 1709 briefly jumped ahead by **1.2–1.4 m** at 81.91–81.96, recovering by 82.01.

`locAsync` correctly snapshots fitted odometry and propagates once (`agent_node.py:1797–1829`, `localizer.py:572–574`). The PF uses odometry displacement directly, with scan timestamps determining speed and a forward-biased motion model (`localizer_pf.py:367–375,426–433`). No double counting found.

`driving.csv` silently removes the backlog through its backward timestamp join (`bag_extract.py:100–105,127–128`). That explains the offline discrepancy. CPU contention is a plausible trigger, although these logs cannot establish it directly.

## Tonight’s fix

**Change only the `/odom` subscription depth from 10 to 1**, retaining reliable delivery (`agent_node.py:659`). Log scan-header minus consumed-odom-header age. Keep PF parameters, map, stride and propagation unchanged.

## Offline A/B completed

I reconstructed the approximate worker schedule, held it fixed, and varied odometry consumption and PF seeds.

| Window | Inferred backlog, >1 m | Latest-only, >1 m |
|---|---:|---:|
| 1648 106.19–108.99 | 10/20 | 0/20 |
| 1626 91.78–94.58 | 20/20 | 0/20 |
| 22 other approaches | 6/110 | 0/110 |

**Release gate:** independent scan-map longitudinal error at eight 50 ms-spaced samples around each logged s27 crossing. Require p95 ≤0.35 m, maximum <1 m, zero new invalid poses. Latest-only passed, including callback-jitter stress (worst 0.83 m).

Before racing, replay bags on the Jetson with drive output disconnected and verify odometry age and unchanged command throughput. Fresher speed also affects policy inputs.

Scratch reproduction: `gpt172/run.sh`. Repository untouched.
