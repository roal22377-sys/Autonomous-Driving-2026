# run_1210_1528: mapping drive (tools/map_session.sh, agent_mapping.yaml, 2 m/s)
- Segment 1 (29.5-36.1 s): wall contact after 3 s -> excluded from the map.
- Segment 2 (39.6-231.1 s): 191 s, 360 m, about 7 laps, no contact, no stop.
- The bag was not closed cleanly (no metadata.yaml at first): --fetch-all skipped it; extracted by hand on the car with
  tools/bag_extract.py, then copied.
- Map: maps/run_1210_1528 = tools/map_offline.py --t0 40 --t1 231: 2380 keyframes, 0 odom fall-backs, 1209 loop closures,
  pose-graph correction median 1.49 m / max 5.54 m. preview.png: single walls, closed course.
