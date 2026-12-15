# run_1215_2022 — new layout with a SHORTCUT (keyboard mapping, 12/15 20:22)

- Log: `logs/run_1215_2022_extracted` (keyboard drive, tools/map_keys.py, cap 1.5 m/s), t 80-635 s, ~465 m.
- Built: `tools/map_offline.py logs/run_1215_2022_extracted maps/run_1215_2022 --t0 80 --t1 635 --kf_dist 0.10 --kf_ang 3`
  (denser keyframes than default; 2847 loop closures). Default settings gave the same fit (98.1 %).
- Fit: recorded LiDAR points vs map walls (600 keyframes): median 0 cm, **98.2 % within 5 cm**, 99.5 % within 10 cm, p95 5 cm.
- `map_view.png`: map + driven path (color = time), 1 m grid, star = start (0, 0).

## Two routes (map frame, see map_view.png)
- **Long route:** top straight going left -> around the left island (x -2..1, y 0.8..4.5) -> start area -> bottom straight.
- **Shortcut:** from the top straight at about (1.5, 6) straight down the narrow passage right of the island
  (x ~1.3-1.7) to about (2, 2) -> bottom straight.
- Next: build one course per route with `tools/map_to_track.py maps/run_1215_2022 --name ... --block x0,y0,x1,y1`
  (block the other route), then race lines on both and compare the planned lap time. No race config uses this map yet.
