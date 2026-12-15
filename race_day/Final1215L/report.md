# Race day report

2026-12-15 20:47

## Result: OK

- course `Final1215L`, map `maps/run_1215_2022`, line settings 1207 (given) (cornering grip 7.0, kmax left 1.16 / right 1.05, accel 4.3, brake 4.5), base config `agent_preview_race91g_b9_q14.yaml`
- steps: track, recenter, lines, check, cache

## Course files (map_to_track)
- map_to_track: exit 0, 1 s: [track] /home/daehyeok/projects/ad_carnext/src/f1tenth/installation/maps_real/Final1215L.npz: length 50.4 m, half width left 0.35-2.38 m, right 0.53-1.38 m, race line 486 pts / [track] /home/daehyeok/projects/ad_carnext/src/f1tenth/installation/maps_real/Final1215L_rev.npz: length 50.4 m, half width left 0.53-1.38 m, right 0.35-2.38 m, race line 485 pts / [next] check the png, then: python3 tools/check_track.py /home/daehyeok/projects/ad_carnext/src/f1tenth/installation/maps_real/Final1215L.npz
- `Final1215L.npz`: length 50.4 m, half width p5 left 0.57 / right 0.65 m, min 0.35 / 0.52 m
- `Final1215L_rev.npz`: length 50.4 m, half width p5 left 0.65 / right 0.57 m, min 0.52 / 0.35 m

## Course centerline (taut reference, re-centred)
- `Final1215L`: exit 0, 2 s: centerline 51.52 m (map_to_track 50.43 m), min width 1.12 m
- `Final1215L_rev`: exit 0, 1 s: centerline 51.49 m (map_to_track 50.43 m), min width 1.10 m

## Race lines (MLTS, settings 1207)
- 6 MLTS runs in parallel (2 directions x wall margin 0.35, 0.3, 0.25 m)
- `Final1215L` wall margin 0.35 m: OK (16 s)
- `Final1215L` wall margin 0.30 m: OK (9 s)
- `Final1215L` wall margin 0.25 m: OK (14 s)
- `Final1215L_rev` wall margin 0.35 m: OK (13 s)
- `Final1215L_rev` wall margin 0.30 m: OK (9 s)
- `Final1215L_rev` wall margin 0.25 m: OK (14 s)
- all MLTS runs done in 16 s

## Line check
| line | source | wall margin used | closest wall (centre) | body corners | min radius left / right (limit 0.82 / 0.91) | length | planned lap | training-set old course |
|---|---|---|---|---|---|---|---|---|
| `Final1215L_l1207.npz` | mlts_1203 | 0.35 m | 0.335 m | 0.200 m | 0.86 / 0.96 m | 47.7 m | 10.22 s | radius 0.85 / 0.95 m |
| `Final1215L_l1207_rev.npz` | mlts_1203 | 0.35 m | 0.335 m | 0.200 m | 0.87 / 0.95 m | 47.9 m | 10.26 s | radius 0.86 / 0.94 m |

![lines](lines.png)

## Localization tables
- exit 0, 3 s: nn_grid_125.npz, pf_glt_180_1000.npz in `maps/run_1215_2022`

## Next
```bash
git add maps/run_1215_2022 src/f1tenth/installation/maps_real/Final1215L_l1207.npz src/f1tenth/installation/maps_real/Final1215L_l1207_rev.npz src/f1tenth/installation/maps_real/Final1215L.npz src/f1tenth/installation/maps_real/Final1215L_rev.npz src/f1tenth_ros/f1tenth_stack/config/agent_preview_race.yaml race_day/Final1215L
git commit -m "race day: Final1215L map, 1207 lines, preview_race config" && git push
MODEL=preview_race tools/drive_session.sh        # pushes, the car pulls
```
