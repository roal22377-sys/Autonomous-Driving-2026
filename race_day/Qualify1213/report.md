# Race day report

2026-12-13 19:12

## Result: OK

- course `Qualify1213`, map `maps/run_1213_1902`, line settings 1207 (given) (cornering grip 7.0, kmax left 1.16 / right 1.05, accel 4.3, brake 4.5), base config `agent_preview_race111.yaml`
- steps: config

## Car config
- `src/f1tenth_ros/f1tenth_stack/config/agent_preview_race111.yaml` (from `agent_preview_race111.yaml`): course `src/f1tenth/installation/maps_real/Qualify1213_l1207.npz`, map_dir `maps/run_1213_1902`
- drive: `MODEL=preview_race111 tools/drive_session.sh` (old map: `MODEL=preview_race111 tools/drive_session.sh`)

## Next
```bash
git add maps/run_1213_1902 src/f1tenth/installation/maps_real/Qualify1213_l1207.npz src/f1tenth/installation/maps_real/Qualify1213.npz src/f1tenth/installation/maps_real/Qualify1213_rev.npz src/f1tenth_ros/f1tenth_stack/config/agent_preview_race111.yaml race_day/Qualify1213
git commit -m "race day: Qualify1213 map, 1207 lines, preview_race111 config" && git push
MODEL=preview_race111 tools/drive_session.sh        # pushes, the car pulls
```
