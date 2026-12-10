# Maps of 12/10 (course re-mapped, race-day rehearsal)

| Map | From | Quality | Use |
|---|---|---|---|
| **run_1210_1528** | logs/run_1210_1528, t 40-231 s (7 clean laps) | 0 odom fall-backs, 1209 loops, correction median 1.49 / max 5.54 m, single walls | **use this one** |
| run_1210_1450b | logs/run_1210_1450, t 102-162.5 s (2.3 clean laps) | 0 fall-backs, 195 loops, correction 0.32 / 1.23 m, single walls, small openings | backup |
| run_1210_1450 | logs/run_1210_1450, whole log (2 wall contacts + hand moves) | 57 fall-backs, correction max 10.9 m, track width 0, expert failed | do not use |

The untracked src/f1tenth/installation/maps_real/Qualify1210*.npz/png on the home PC came from run_1210_1450 (bad):
they are NOT committed. Rebuild the course from run_1210_1528 (docs/CAR_RUN_1210.md, "다음 단계").
