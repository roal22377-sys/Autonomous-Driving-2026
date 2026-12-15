# Race day report

2026-12-15 20:47

## Result: OK

- course `Final1215S`, map `maps/run_1215_2022`, line settings 1207 (given) (cornering grip 7.0, kmax left 1.16 / right 1.05, accel 4.3, brake 4.5), base config `agent_preview_race91g_b9_q14.yaml`
- steps: track, recenter, lines, check

## Course files (map_to_track)
- map_to_track: exit 0, 1 s: [track] /home/daehyeok/projects/ad_carnext/src/f1tenth/installation/maps_real/Final1215S.npz: length 42.2 m, half width left 0.20-1.18 m, right 0.33-1.68 m, race line 407 pts / [track] /home/daehyeok/projects/ad_carnext/src/f1tenth/installation/maps_real/Final1215S_rev.npz: length 42.2 m, half width left 0.33-1.68 m, right 0.20-1.18 m, race line 414 pts / [next] check the png, then: python3 tools/check_track.py /home/daehyeok/projects/ad_carnext/src/f1tenth/installation/maps_real/Final1215S.npz
- `Final1215S.npz`: length 42.2 m, half width p5 left 0.35 / right 0.48 m, min 0.20 / 0.32 m
- `Final1215S_rev.npz`: length 42.2 m, half width p5 left 0.48 / right 0.35 m, min 0.32 / 0.20 m

## Course centerline (taut reference, re-centred)
- `Final1215S`: exit 0, 2 s: centerline 44.99 m (map_to_track 42.17 m), min width 0.64 m
- `Final1215S_rev`: exit 0, 2 s: centerline 45.15 m (map_to_track 42.17 m), min width 0.00 m

## Race lines (MLTS, settings 1207)
- 6 MLTS runs in parallel (2 directions x wall margin 0.35, 0.3, 0.25 m)
- `Final1215S` wall margin 0.35 m: OK (8 s)
- `Final1215S` wall margin 0.30 m: OK (8 s)
- `Final1215S` wall margin 0.25 m: OK (14 s)
- `Final1215S_rev` wall margin 0.35 m: OK (8 s)
- `Final1215S_rev` wall margin 0.30 m: OK (8 s)
- `Final1215S_rev` wall margin 0.25 m: OK (16 s)
- all MLTS runs done in 16 s

## Line check
| line | source | wall margin used | closest wall (centre) | body corners | min radius left / right (limit 0.82 / 0.91) | length | planned lap | training-set old course |
|---|---|---|---|---|---|---|---|---|
| `Final1215S_l1207.npz` | mlts_1203 | 0.35 m | 0.269 m | 0.112 m | 0.86 / 0.96 m | 39.7 m | 9.44 s | radius 0.85 / 0.95 m |
| `Final1215S_l1207_rev.npz` | mlts_1203 | 0.35 m | 0.269 m | 0.100 m | 0.88 / 0.95 m | 40.1 m | 9.52 s | radius 0.86 / 0.94 m |

![lines](lines.png)

## Next
```bash
git add maps/run_1215_2022 src/f1tenth/installation/maps_real/Final1215S_l1207.npz src/f1tenth/installation/maps_real/Final1215S_l1207_rev.npz src/f1tenth/installation/maps_real/Final1215S.npz src/f1tenth/installation/maps_real/Final1215S_rev.npz src/f1tenth_ros/f1tenth_stack/config/agent_preview_race.yaml race_day/Final1215S
git commit -m "race day: Final1215S map, 1207 lines, preview_race config" && git push
MODEL=preview_race tools/drive_session.sh        # pushes, the car pulls
```
