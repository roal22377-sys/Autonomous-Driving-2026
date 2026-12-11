# Race day report

2026-12-11 13:24

## Result: 1 problem(s)

- sim car-matched 12/08: Qualify1211_rev completion 38 % on the new line vs 62 % on the old course

- course `Qualify1211`, map `maps/run_1211_1310`, line settings 1207 (given) (cornering grip 7.0, kmax left 1.16 / right 1.05, accel 4.3, brake 4.5), base config `agent_preview_race91.yaml`
- steps: track, recenter, lines, check, cache, diff, sim, config

## Course files (map_to_track)
- course files exist (made by map_session.sh --finish): kept
- `Qualify1211.npz`: length 58.5 m, half width p5 left 0.57 / right 0.57 m, min 0.22 / 0.43 m
- `Qualify1211_rev.npz`: length 58.5 m, half width p5 left 0.57 / right 0.57 m, min 0.43 / 0.22 m

## Course centerline (taut reference, re-centred)
- `Qualify1211`: exit 0, 2 s: centerline 60.28 m (map_to_track 58.48 m), min width 1.01 m
- `Qualify1211_rev`: exit 0, 2 s: centerline 60.19 m (map_to_track 58.48 m), min width 1.01 m

## Race lines (MLTS, settings 1207)
- 6 MLTS runs in parallel (2 directions x wall margin 0.35, 0.3, 0.25 m)
- `Qualify1211` wall margin 0.35 m: OK (18 s)
- `Qualify1211` wall margin 0.30 m: OK (9 s)
- `Qualify1211` wall margin 0.25 m: OK (22 s)
- `Qualify1211_rev` wall margin 0.35 m: no MLTS line (77 s)
- `Qualify1211_rev` wall margin 0.30 m: OK (167 s)
- `Qualify1211_rev` wall margin 0.25 m: no MLTS line (79 s)
- all MLTS runs done in 167 s

## Line check
| line | source | wall margin used | closest wall (centre) | body corners | min radius left / right (limit 0.82 / 0.91) | length | planned lap | training-set old course |
|---|---|---|---|---|---|---|---|---|
| `Qualify1211_l1207.npz` | mlts_1203 | 0.35 m | 0.335 m | 0.180 m | 0.86 / 0.95 m | 54.6 m | 13.19 s | radius 0.85 / 0.95 m |
| `Qualify1211_l1207_rev.npz` | mlts_1203 | 0.30 m | 0.292 m | 0.141 m | 0.86 / 0.94 m | 54.4 m | 13.08 s | radius 0.86 / 0.94 m |

![lines](lines.png)

## Localization tables
- exit 0, 3 s: nn_grid_125.npz, pf_glt_180_1000.npz in `maps/run_1211_1310`

## Map change vs the old map
    aligned: new -> old yaw 188.61 deg, t (15.75, 2.88) m
    walls near the course: new cells within 5 / 10 cm of an old wall 46.5 / 65.6 %, old within 10 cm of a new wall 64.7 %, median 5.7 cm
    added (new wall, not in the old map): 28 clusters of >= 6 cells:
        672 cells, 13.30 m long, old map (2.51, 2.32) = new map (13.17, -1.42)
        216 cells, 5.06 m long, old map (3.87, -0.11) = new map (12.19, 1.19)
        163 cells, 4.06 m long, old map (13.81, 3.50) = new map (1.82, -0.90)
        148 cells, 4.09 m long, old map (8.84, 0.79) = new map (7.14, 1.04)
        141 cells, 3.04 m long, old map (17.47, -2.80) = new map (-0.85, 5.88)
         86 cells, 2.11 m long, old map (1.82, -4.93) = new map (14.94, 5.64)
         84 cells, 1.17 m long, old map (16.84, 0.48) = new map (-0.72, 2.54)
         77 cells, 2.47 m long, old map (11.35, -2.08) = new map (5.09, 4.25)
         64 cells, 2.46 m long, old map (18.54, -0.05) = new map (-2.32, 3.32)
         61 cells, 2.30 m long, old map (-0.70, -1.87) = new map (16.98, 2.24)
         58 cells, 1.42 m long, old map (12.23, 0.89) = new map (3.78, 1.45)
         55 cells, 1.56 m long, old map (1.21, 1.13) = new map (14.64, -0.44)
    removed (old wall, not in the new map): 30 clusters of >= 6 cells:
        588 cells, 12.68 m long, old map (3.58, 1.94) = new map (12.17, -0.89)
        214 cells, 6.42 m long, old map (9.72, 0.70) = new map (6.29, 1.26)
        195 cells, 2.70 m long, old map (16.49, 0.85) = new map (-0.43, 2.12)
        152 cells, 3.00 m long, old map (17.88, -3.06) = new map (-1.22, 6.19)
        151 cells, 3.45 m long, old map (2.99, -0.87) = new map (13.17, 1.80)
        136 cells, 3.91 m long, old map (18.76, 0.35) = new map (-2.60, 2.95)
        118 cells, 3.32 m long, old map (14.04, 3.21) = new map (1.64, -0.57)
         90 cells, 1.92 m long, old map (1.61, -4.71) = new map (15.11, 5.39)
         86 cells, 3.57 m long, old map (7.77, -5.06) = new map (9.07, 6.66)
         64 cells, 2.09 m long, old map (1.05, 0.70) = new map (14.86, -0.05)
         59 cells, 2.12 m long, old map (15.76, -1.67) = new map (0.67, 4.51)
         46 cells, 2.02 m long, old map (-0.56, -2.05) = new map (16.87, 2.43)

![map diff](map_diff.png)

## Simulator check (race model, cap 8)
- model `src/f1tenth/results/rma_main1205/91/adapt/eval250M.pt`, 16 runs per course, 2 laps from the start line, cap 8, cpu
| sim | course | forward: completion, standing lap, flying lap | reverse: completion, standing lap, flying lap |
|---|---|---|---|
| nominal car | new | 100 %, 14.19 s, 13.44 s (13.32–13.60) | 88 %, 14.16 s, 13.52 s (13.45–13.70) |
| nominal car | old (training set) | 50 %, 14.28 s, 13.73 s (13.60–14.00) | 69 %, 14.25 s, 13.56 s (13.43–13.75) |
| car-matched 12/08 | new | 100 %, 15.33 s, 14.66 s (14.35–15.05) | 38 %, 14.72 s, 14.20 s (14.07–14.43) |
| car-matched 12/08 | old (training set) | 62 %, 15.61 s, 15.06 s (14.80–15.18) | 62 %, 14.81 s, 14.07 s (13.90–14.20) |
**PROBLEM:** sim car-matched 12/08: Qualify1211_rev completion 38 % on the new line vs 62 % on the old course
- judged against the old course with the same noise: completion >= 75 % and at most 15 points below it, flying lap at most 0.5 s slower

## Car config
- `src/f1tenth_ros/f1tenth_stack/config/agent_preview_race91.yaml` (from `agent_preview_race91.yaml`): course `src/f1tenth/installation/maps_real/Qualify1211_l1207.npz`, map_dir `maps/run_1211_1310`
- drive: `MODEL=preview_race91 tools/drive_session.sh` (old map: `MODEL=preview_race91 tools/drive_session.sh`)

## Next
```bash
git add maps/run_1211_1310 src/f1tenth/installation/maps_real/Qualify1211_l1207.npz src/f1tenth/installation/maps_real/Qualify1211_l1207_rev.npz src/f1tenth/installation/maps_real/Qualify1211.npz src/f1tenth/installation/maps_real/Qualify1211_rev.npz src/f1tenth_ros/f1tenth_stack/config/agent_preview_race91.yaml race_day/Qualify1211
git commit -m "race day: Qualify1211 map, 1207 lines, preview_race91 config" && git push
MODEL=preview_race91 tools/drive_session.sh        # pushes, the car pulls
```

## 12/11 note (lab PC): the flagged problem is the OLD car-matched sim
The race_day sim check uses `sim_eval_car1208` (12/08 car: left-turn understeer x0.6, no rear friction circle) and the old
training-set course. Models 91 / 92 are trained on the 12/10 car-matched sim (front x0.75 both sides, rear-wheel-drive friction
circle, jerk 0). Checked on Qualify1211 (this course, 1207 line, cap 8, 16 runs) with the ad_h2h simulator:

| model | 12/10 car-matched, jerk 0 (fwd / rev) | nominal car (fwd / rev) |
|---|---|---|
| 91 (`preview_race91`) | 15/16 13.78 s / 16/16 14.07 s | 15/16 13.41 s / 16/16 13.55 s |
| 92 (`preview_race92`) | 16/16 13.81 s / 16/16 14.10 s | 16/16 13.30 s / 8/16 13.35 s |

-> OK to drive. 91 first (qualifier candidate); 92 second (its reverse direction is weak in the nominal sim).
