# Race day report

2026-12-14 20:48

## Result: 1 problem(s)

- sim car-matched 12/08: Qualify1214_rev completion 69 % on the new line vs 62 % on the old course

- course `Qualify1214`, map `maps/run_1214_2025`, line settings 1207 (given) (cornering grip 7.0, kmax left 1.16 / right 1.05, accel 4.3, brake 4.5), base config `agent_preview_race91g_b9.yaml`
- steps: track, recenter, lines, check, cache, diff, sim, config

## Course files (map_to_track)
- map_to_track: exit 0, 1 s: [track] /home/daehyeok/projects/ad_carnext/src/f1tenth/installation/maps_real/Qualify1214.npz: length 58.1 m, half width left 0.40-1.18 m, right 0.35-1.65 m, race line 563 pts / [track] /home/daehyeok/projects/ad_carnext/src/f1tenth/installation/maps_real/Qualify1214_rev.npz: length 58.1 m, half width left 0.35-1.65 m, right 0.40-1.18 m, race line 563 pts / [next] check the png, then: python3 tools/check_track.py /home/daehyeok/projects/ad_carnext/src/f1tenth/installation/maps_real/Qualify1214.npz
- `Qualify1214.npz`: length 58.1 m, half width p5 left 0.52 / right 0.52 m, min 0.40 / 0.35 m
- `Qualify1214_rev.npz`: length 58.1 m, half width p5 left 0.52 / right 0.52 m, min 0.35 / 0.40 m

## Course centerline (taut reference, re-centred)
- `Qualify1214`: exit 0, 2 s: centerline 59.77 m (map_to_track 58.09 m), min width 0.89 m
- `Qualify1214_rev`: exit 0, 2 s: centerline 59.80 m (map_to_track 58.09 m), min width 0.89 m

## Race lines (MLTS, settings 1207)
- 6 MLTS runs in parallel (2 directions x wall margin 0.35, 0.3, 0.25 m)
- `Qualify1214` wall margin 0.35 m: OK (40 s)
- `Qualify1214` wall margin 0.30 m: OK (14 s)
- `Qualify1214` wall margin 0.25 m: OK (22 s)
- `Qualify1214_rev` wall margin 0.35 m: OK (23 s)
- `Qualify1214_rev` wall margin 0.30 m: OK (15 s)
- `Qualify1214_rev` wall margin 0.25 m: no MLTS line (97 s)
- all MLTS runs done in 97 s

## Line check
| line | source | wall margin used | closest wall (centre) | body corners | min radius left / right (limit 0.82 / 0.91) | length | planned lap | training-set old course |
|---|---|---|---|---|---|---|---|---|
| `Qualify1214_l1207.npz` | mlts_1203 | 0.35 m | 0.350 m | 0.200 m | 0.86 / 1.00 m | 54.8 m | 13.36 s | radius 0.85 / 0.95 m |
| `Qualify1214_l1207_rev.npz` | mlts_1203 | 0.35 m | 0.350 m | 0.180 m | 0.86 / 0.94 m | 55.3 m | 13.46 s | radius 0.86 / 0.94 m |

![lines](lines.png)

## Localization tables
- exit 0, 2 s: nn_grid_125.npz, pf_glt_180_1000.npz in `maps/run_1214_2025`

## Map change vs the old map
    aligned: new -> old yaw 349.69 deg, t (6.03, -0.75) m
    walls near the course: new cells within 5 / 10 cm of an old wall 57.3 / 75.6 %, old within 10 cm of a new wall 73.8 %, median 3.8 cm
    added (new wall, not in the old map): 23 clusters of >= 6 cells:
        466 cells, 10.95 m long, old map (9.92, -2.34) = new map (4.11, -0.87)
        345 cells, 7.88 m long, old map (14.89, 3.31) = new map (7.99, 5.58)
        110 cells, 2.73 m long, old map (-3.82, 1.02) = new map (-10.00, -0.01)
        101 cells, 2.86 m long, old map (3.64, 1.85) = new map (-2.81, 2.13)
         98 cells, 2.51 m long, old map (16.07, -1.71) = new map (10.05, 0.85)
         80 cells, 2.23 m long, old map (-0.03, -0.96) = new map (-5.93, -1.29)
         59 cells, 2.14 m long, old map (5.43, 0.75) = new map (-0.86, 1.37)
         46 cells, 1.27 m long, old map (7.51, 0.51) = new map (1.23, 1.51)
         44 cells, 1.12 m long, old map (13.60, -1.40) = new map (7.57, 0.72)
         39 cells, 1.14 m long, old map (-2.88, 5.30) = new map (-9.85, 4.36)
         27 cells, 1.73 m long, old map (3.76, 5.58) = new map (-3.37, 5.83)
         24 cells, 0.83 m long, old map (-1.91, 6.38) = new map (-9.09, 5.60)
    removed (old wall, not in the new map): 23 clusters of >= 6 cells:
        412 cells, 10.66 m long, old map (9.90, -2.72) = new map (4.16, -1.24)
        330 cells, 6.32 m long, old map (4.95, 1.15) = new map (-1.40, 1.68)
        205 cells, 7.32 m long, old map (12.94, 4.29) = new map (5.90, 6.20)
        165 cells, 3.67 m long, old map (17.20, 2.50) = new map (10.40, 5.20)
        132 cells, 2.51 m long, old map (16.54, -1.81) = new map (10.53, 0.84)
         81 cells, 2.06 m long, old map (-0.10, -0.72) = new map (-6.03, -1.07)
         63 cells, 2.14 m long, old map (13.25, -1.81) = new map (7.30, 0.25)
         61 cells, 2.01 m long, old map (-3.73, 0.23) = new map (-9.78, -0.78)
         59 cells, 1.19 m long, old map (-3.14, 5.30) = new map (-10.10, 4.31)
         54 cells, 2.01 m long, old map (9.73, -0.74) = new map (3.64, 0.67)
         38 cells, 1.93 m long, old map (6.69, 5.29) = new map (-0.43, 6.07)
         38 cells, 1.32 m long, old map (-1.71, 6.12) = new map (-8.84, 5.38)

![map diff](map_diff.png)

## Simulator check (race model, cap 8)
- model `src/f1tenth/results/rma_main1205/91/adapt/eval250M.pt`, 16 runs per course, 2 laps from the start line, cap 8, cpu
| sim | course | forward: completion, standing lap, flying lap | reverse: completion, standing lap, flying lap |
|---|---|---|---|
| nominal car | new | 100 %, 14.36 s, 13.64 s (13.55–13.72) | 94 %, 14.46 s, 13.72 s (13.60–13.85) |
| nominal car | old (training set) | 50 %, 14.28 s, 13.73 s (13.60–14.00) | 69 %, 14.25 s, 13.56 s (13.43–13.75) |
| car-matched 12/08 | new | 100 %, 15.56 s, 14.95 s (14.78–15.12) | 69 %, 15.13 s, 14.32 s (14.20–14.43) |
| car-matched 12/08 | old (training set) | 62 %, 15.61 s, 15.06 s (14.80–15.18) | 62 %, 14.81 s, 14.07 s (13.90–14.20) |
**PROBLEM:** sim car-matched 12/08: Qualify1214_rev completion 69 % on the new line vs 62 % on the old course
- judged against the old course with the same noise: completion >= 75 % and at most 15 points below it, flying lap at most 0.5 s slower

## Car config
- `src/f1tenth_ros/f1tenth_stack/config/agent_preview_race91g_b9_q14.yaml` (from `agent_preview_race91g_b9.yaml`): course `src/f1tenth/installation/maps_real/Qualify1214_l1207.npz`, map_dir `maps/run_1214_2025`
- drive: `MODEL=preview_race91g_b9_q14 tools/drive_session.sh` (old map: `MODEL=preview_race91g_b9 tools/drive_session.sh`)

## Next
```bash
git add maps/run_1214_2025 src/f1tenth/installation/maps_real/Qualify1214_l1207.npz src/f1tenth/installation/maps_real/Qualify1214_l1207_rev.npz src/f1tenth/installation/maps_real/Qualify1214.npz src/f1tenth/installation/maps_real/Qualify1214_rev.npz src/f1tenth_ros/f1tenth_stack/config/agent_preview_race91g_b9_q14.yaml race_day/Qualify1214
git commit -m "race day: Qualify1214 map, 1207 lines, preview_race91g_b9_q14 config" && git push
MODEL=preview_race91g_b9_q14 tools/drive_session.sh        # pushes, the car pulls
```
