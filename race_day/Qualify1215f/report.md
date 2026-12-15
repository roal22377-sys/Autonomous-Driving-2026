# Race day report

2026-12-15 15:43

## Result: OK

- course `Qualify1215f`, map `maps/run_1202_1938`, line settings 1207 (given) (cornering grip 7.0, kmax left 1.16 / right 1.05, accel 4.3, brake 4.5), base config `agent_preview_race91g_b9_q14.yaml`
- steps: track, recenter, lines, check, cache, diff

## Course files (map_to_track)
- map_to_track: exit 0, 1 s: [track] /home/daehyeok/projects/ad_carnext/src/f1tenth/installation/maps_real/Qualify1215f.npz: length 57.8 m, half width left 0.35-1.25 m, right 0.35-2.10 m, race line 557 pts / [track] /home/daehyeok/projects/ad_carnext/src/f1tenth/installation/maps_real/Qualify1215f_rev.npz: length 57.8 m, half width left 0.35-2.10 m, right 0.35-1.25 m, race line 558 pts / [next] check the png, then: python3 tools/check_track.py /home/daehyeok/projects/ad_carnext/src/f1tenth/installation/maps_real/Qualify1215f.npz
- `Qualify1215f.npz`: length 57.8 m, half width p5 left 0.50 / right 0.52 m, min 0.35 / 0.35 m
- `Qualify1215f_rev.npz`: length 57.8 m, half width p5 left 0.52 / right 0.50 m, min 0.35 / 0.35 m

## Course centerline (taut reference, re-centred)
- `Qualify1215f`: exit 0, 2 s: centerline 59.39 m (map_to_track 57.85 m), min width 0.84 m
- `Qualify1215f_rev`: exit 0, 2 s: centerline 59.44 m (map_to_track 57.85 m), min width 0.83 m

## Race lines (MLTS, settings 1207)
- 6 MLTS runs in parallel (2 directions x wall margin 0.35, 0.3, 0.25 m)
- `Qualify1215f` wall margin 0.35 m: OK (9 s)
- `Qualify1215f` wall margin 0.30 m: OK (13 s)
- `Qualify1215f` wall margin 0.25 m: OK (51 s)
- `Qualify1215f_rev` wall margin 0.35 m: no MLTS line (218 s)
- `Qualify1215f_rev` wall margin 0.30 m: no MLTS line (209 s)
- `Qualify1215f_rev` wall margin 0.25 m: OK (31 s)
- all MLTS runs done in 218 s

## Line check
| line | source | wall margin used | closest wall (centre) | body corners | min radius left / right (limit 0.82 / 0.91) | length | planned lap | training-set old course |
|---|---|---|---|---|---|---|---|---|
| `Qualify1215f_l1207.npz` | mlts_1203 | 0.35 m | 0.350 m | 0.180 m | 0.85 / 0.95 m | 54.2 m | 13.29 s | radius 0.85 / 0.95 m |
| `Qualify1215f_l1207_rev.npz` | mlts_1203 | 0.25 m | 0.250 m | 0.100 m | 0.86 / 0.94 m | 53.8 m | 13.1 s | radius 0.86 / 0.94 m |

![lines](lines.png)

## Localization tables
- exit 0, 0 s: nn_grid_125.npz, pf_glt_180_1000.npz in `maps/run_1202_1938`

## Map change vs the old map
    aligned: new -> old yaw 360.00 deg, t (0.00, 0.00) m
    walls near the course: new cells within 5 / 10 cm of an old wall 100.0 / 100.0 %, old within 10 cm of a new wall 100.0 %, median 0.0 cm
    added (new wall, not in the old map): 0 clusters of >= 6 cells
    removed (old wall, not in the new map): 0 clusters of >= 6 cells

![map diff](map_diff.png)

## Next
```bash
git add maps/run_1202_1938 src/f1tenth/installation/maps_real/Qualify1215f_l1207.npz src/f1tenth/installation/maps_real/Qualify1215f_l1207_rev.npz src/f1tenth/installation/maps_real/Qualify1215f.npz src/f1tenth/installation/maps_real/Qualify1215f_rev.npz src/f1tenth_ros/f1tenth_stack/config/agent_preview_race.yaml race_day/Qualify1215f
git commit -m "race day: Qualify1215f map, 1207 lines, preview_race config" && git push
MODEL=preview_race tools/drive_session.sh        # pushes, the car pulls
```
