# Race day report

2026-12-10 15:53

## Result: OK

- course `Qualify1210`, map `maps/run_1210_1528`, line settings 1207 (given) (cornering grip 7.0, kmax left 1.16 / right 1.05, accel 4.3, brake 4.5), base config `agent_preview_rma67.yaml`
- steps: track, recenter, lines, check, cache, diff, sim, config

## Course files (map_to_track)
- course files exist (made by map_session.sh --finish): kept
- `Qualify1210.npz`: length 58.1 m, half width p5 left 0.52 / right 0.55 m, min 0.38 / 0.38 m
- `Qualify1210_rev.npz`: length 58.1 m, half width p5 left 0.55 / right 0.52 m, min 0.38 / 0.38 m

## Course centerline (taut reference, re-centred)
- `Qualify1210`: exit 0, 3 s: centerline 59.41 m (map_to_track 58.11 m), min width 0.87 m
- `Qualify1210_rev`: exit 0, 5 s: centerline 59.40 m (map_to_track 58.11 m), min width 0.85 m

## Race lines (MLTS, settings 1207)
- 6 MLTS runs in parallel (2 directions x wall margin 0.35, 0.3, 0.25 m)
- `Qualify1210` wall margin 0.35 m: OK (27 s)
- `Qualify1210` wall margin 0.30 m: OK (19 s)
- `Qualify1210` wall margin 0.25 m: OK (24 s)
- `Qualify1210_rev` wall margin 0.35 m: no MLTS line (221 s)
- `Qualify1210_rev` wall margin 0.30 m: OK (14 s)
- `Qualify1210_rev` wall margin 0.25 m: OK (26 s)
- all MLTS runs done in 222 s

## Line check
| line | source | wall margin used | closest wall (centre) | body corners | min radius left / right (limit 0.82 / 0.91) | length | planned lap | training-set old course |
|---|---|---|---|---|---|---|---|---|
| `Qualify1210_l1207.npz` | mlts_1203 | 0.35 m | 0.335 m | 0.200 m | 0.86 / 0.95 m | 54.9 m | 13.31 s | radius 0.85 / 0.95 m |
| `Qualify1210_l1207_rev.npz` | mlts_1203 | 0.30 m | 0.292 m | 0.141 m | 0.86 / 0.94 m | 54.7 m | 13.23 s | radius 0.86 / 0.94 m |

![lines](lines.png)

## Localization tables
- exit 0, 5 s: nn_grid_125.npz, pf_glt_180_1000.npz in `maps/run_1210_1528`

## Map change vs the old map
    aligned: new -> old yaw 204.71 deg, t (16.86, -0.47) m
    walls near the course: new cells within 5 / 10 cm of an old wall 52.1 / 73.0 %, old within 10 cm of a new wall 73.2 %, median 4.7 cm
    added (new wall, not in the old map): 32 clusters of >= 6 cells:
        247 cells, 5.71 m long, old map (2.75, 2.57) = new map (11.55, -8.65)
        197 cells, 4.75 m long, old map (8.21, 0.77) = new map (7.34, -4.74)
        165 cells, 5.36 m long, old map (12.04, -2.02) = new map (5.03, -0.60)
        156 cells, 3.38 m long, old map (13.88, 3.49) = new map (1.05, -4.84)
        142 cells, 3.19 m long, old map (9.00, 2.61) = new map (5.85, -6.08)
        129 cells, 2.59 m long, old map (17.05, -3.02) = new map (0.90, 2.40)
        122 cells, 1.68 m long, old map (16.96, 0.59) = new map (-0.53, -0.92)
         76 cells, 2.63 m long, old map (18.57, -0.11) = new map (-1.70, 0.39)
         75 cells, 1.42 m long, old map (12.31, 0.83) = new map (3.59, -3.08)
         47 cells, 1.58 m long, old map (0.72, -3.23) = new map (15.82, -4.24)
         46 cells, 1.44 m long, old map (-0.23, -5.10) = new map (17.46, -2.94)
         44 cells, 1.08 m long, old map (-0.48, -0.79) = new map (15.89, -6.96)
    removed (old wall, not in the new map): 29 clusters of >= 6 cells:
        321 cells, 5.22 m long, old map (17.47, 0.66) = new map (-1.02, -0.77)
        292 cells, 7.34 m long, old map (9.86, 0.82) = new map (5.82, -4.09)
        157 cells, 3.49 m long, old map (9.13, 2.13) = new map (5.94, -5.59)
        136 cells, 4.82 m long, old map (2.89, 2.34) = new map (11.52, -8.38)
        110 cells, 2.86 m long, old map (14.08, 3.21) = new map (0.99, -4.50)
         85 cells, 3.57 m long, old map (7.76, -5.06) = new map (10.19, 0.37)
         83 cells, 2.72 m long, old map (17.45, -3.25) = new map (0.63, 2.78)
         73 cells, 1.77 m long, old map (1.31, -2.85) = new map (15.12, -4.33)
         73 cells, 1.81 m long, old map (3.35, -2.21) = new map (13.00, -4.07)
         43 cells, 0.89 m long, old map (12.00, -1.71) = new map (4.94, -0.90)
         38 cells, 1.36 m long, old map (14.30, -2.20) = new map (3.05, 0.50)
         36 cells, 1.46 m long, old map (11.30, -0.42) = new map (5.03, -2.37)

![map diff](map_diff.png)

## Simulator check (race model, cap 8)
- model `src/f1tenth/results/rma_main1205/67/adapt/eval200M.pt`, 16 runs per course, 2 laps from the start line, cap 8, cpu
| sim | course | forward: completion, standing lap, flying lap | reverse: completion, standing lap, flying lap |
|---|---|---|---|
| nominal car | new | 100 %, 14.38 s, 13.56 s (13.38–13.78) | 100 %, 14.46 s, 13.80 s (13.70–13.97) |
| nominal car | old (training set) | 88 %, 14.22 s, 13.56 s (13.45–13.72) | 100 %, 14.54 s, 13.76 s (13.60–13.97) |
| car-matched 12/08 | new | 100 %, 15.67 s, 14.97 s (14.72–15.22) | 100 %, 15.01 s, 14.35 s (14.18–14.43) |
| car-matched 12/08 | old (training set) | 100 %, 15.45 s, 14.63 s (14.47–14.75) | 100 %, 15.01 s, 14.24 s (14.10–14.53) |
- judged against the old course with the same noise: completion >= 75 % and at most 15 points below it, flying lap at most 0.5 s slower

## Car config
- `src/f1tenth_ros/f1tenth_stack/config/agent_preview_race.yaml` (from `agent_preview_rma67.yaml`): course `src/f1tenth/installation/maps_real/Qualify1210_l1207.npz`, map_dir `maps/run_1210_1528`
- drive: `MODEL=preview_race tools/drive_session.sh` (old map: `MODEL=preview_rma67 tools/drive_session.sh`)

## Next
```bash
git add maps/run_1210_1528 src/f1tenth/installation/maps_real/Qualify1210_l1207.npz src/f1tenth/installation/maps_real/Qualify1210_l1207_rev.npz src/f1tenth/installation/maps_real/Qualify1210.npz src/f1tenth/installation/maps_real/Qualify1210_rev.npz src/f1tenth_ros/f1tenth_stack/config/agent_preview_race.yaml race_day/Qualify1210
git commit -m "race day: Qualify1210 map, 1207 lines, preview_race config" && git push
MODEL=preview_race tools/drive_session.sh        # pushes, the car pulls
```
