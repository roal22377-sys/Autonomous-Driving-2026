# Race-line / course tools the team uses (12/15)
- **MLTS min-time race line**: `mlts_raceline.py` (full source repo: branch `claude/1203-mlts-raceline`, run from its root;
  needs `src/f1tenth` of that branch on the path). Env: `bash setup_mlts_env.sh` (Python venv with casadi 3.8.2, numpy 1.26.4).
  Line settings "1207" (all current courses): `--a_lat 7.0 --a_acc 4.3 --a_brake 4.5 --kmax_left 1.16 --kmax_right 1.05
  --check_left 1.22 --check_right 1.10 --clearance 0.35` (fallback 0.30 / 0.25), `--recenter` for real maps.
  New: `--steer_table car1214` (12/14 car full-lock radius vs speed). Wider-radius lines for Qualify1214 (kmax 1.0/0.91 or the
  car table) FAILED the body-clearance check (0.05 m) on 12/14.
- **Race-day pipeline** (map -> course -> lines -> checks -> car config): `tools/race_day.py`, `tools/map_offline.py`,
  `tools/map_to_track.py` on branch `claude/1205-car-next` (your ad_carnext checkout); doc `docs/RACE_DAY_1215.md`.
  Qualify1214 was made with `race_day.py Qualify1214 --map maps/run_1214_2025 --lines 1207 --base preview_race91g_b9`.
- **Wall-shift variants**: `real_variants.py` (FIXED 12/14: walls really move now) then MLTS per variant
  (`gen_asym.sh` style); the original-line versions copy `raceline` / `raceline_v` from the course file.
- **Preview speed plan the policy SEES** (`src/f1tenth/utils/preview.py`, utils/speed_table.py): computed on the fly from the
  line geometry with `track_preview.plan` (grip x grip_share = 6.0 m/s^2 lateral, a_acc 4.3, a_brake = 5.5 in the late-braking
  overrides, 4.5 for 91). NOTE: it is grip-limited only, NOT steering-limited -> hairpin targets ~2.2-2.5 m/s vs the car's
  ~1.5 m/s full-lock speed at R 0.81 m (debate r34 topic).
