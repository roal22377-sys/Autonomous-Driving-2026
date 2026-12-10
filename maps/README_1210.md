# Maps of 12/10 (course re-mapped, race-day rehearsal)

| Map | From | Quality | Use |
|---|---|---|---|
| **run_1210_1528** | logs/run_1210_1528, t 40-231 s (7 clean laps) | 0 odom fall-backs, 1209 loops, correction median 1.49 / max 5.54 m, single walls | **use this one** |
| run_1210_1450b | logs/run_1210_1450, t 102-162.5 s (2.3 clean laps) | 0 fall-backs, 195 loops, correction 0.32 / 1.23 m, single walls, small openings | backup |
| run_1210_1450 | logs/run_1210_1450, whole log (2 wall contacts + hand moves) | 57 fall-backs, correction max 10.9 m, track width 0, expert failed | do not use |

The untracked src/f1tenth/installation/maps_real/Qualify1210*.npz/png on the home PC came from run_1210_1450 (bad):
they are NOT committed. Rebuild the course from run_1210_1528 (docs/CAR_RUN_1210.md, "다음 단계").

## Pictures (run_1210_1528)
- `maps/run_1210_1528/map_view.png`: the map with the mapping path, start point / direction and a 1 m grid (map frame).
- `maps/run_1210_1528/map_diff_vs_1202.png` (+ `.json`): tools/map_diff.py against maps/run_1202_1938, drawn in the OLD
  map's frame. Walls within 10 cm: 72.6 % (same course: >= ~90 %), median 4.7 cm -> walls moved in many places:
  outer top wall moved out (old y ~2.3 -> ~2.6-2.8 at x 1-5, bulge at (9.5, 1.9) gone), inner wall of the top straight
  moved up (old y ~0.2 -> ~0.6 at x 7-11), right hairpin walls (16-19, -1 .. 2) changed. Matches the off-map scan hits
  of today's runs on the old map (top-left hairpin entry, right hairpin).
