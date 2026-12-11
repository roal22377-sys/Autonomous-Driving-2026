# H2H port design: ForzaETH detect / tracking / Spliner / state machine -> agent_node (12/10)

Sources read: ForzaETH JFR paper (Sec. 5 opponent estimation, 6.3 state machine, 6.4 local planner, 7.2.2 trailing,
8.2 H2H, App. A.1), Predictive Spliner (RA-L 2024), and race_stack@ros2-humble: perception/{detect,tracking}.py,
spline_planner.py, state_machine/{state_machine,transitions,state_machine_params}.py, plus the parts they depend on:
local_planner.py (how the spline becomes the driven path), controller/map.py `trailing_controller`,
stack_master/config/{opponent_tracker,overtaking,state_machine,local_planner}_params.yaml, NUC10/l1_params.yaml.
Our side: ad_carnext agent_node.py, utils/{preview,localizer}.py; ad_h2h utils/gpu_h2h.py, gpu_sim.py `_preview_features`.

## 0. What ForzaETH actually does (facts + defaults used below)

Detection (`detect.py`, 40 Hz, one LiDAR scan in the map frame via TF at the scan stamp; same Hokuyo UST-10LX as ours):
- `scans2ObsPointCloud`: adaptive breakpoint. Consecutive beams go to the same cluster if their gap is under
  `d_max = r*sin(dphi)/sin(lambda-dphi) + 3*sigma` (lambda 10 deg, sigma 0.03 m). With 0.25 deg beams that is
  0.026*r + 0.09 m (0.17 m at 3 m).
- Clusters are dropped if they have fewer than `min_obs_size` points (yaml 10, paper 40) or if the cluster centre is
  not on the track (`laserPointOnTrack`: Frenet d of the centre inside the race line's d_left/d_right minus
  `boundaries_inflation` 0.1 m, and at most `max_viewing_distance` 9 m ahead in s).
- `obsPointClouds2obsArray`: L-shape rectangle fit (90 angle candidates, "closeness" criterion). Each obstacle is a
  square with `size` = one fitted side. Clusters with size > `max_obs_size` are dropped (code 0.5, yaml 1.0).
- Paper results: TPR 96.8 %, FDR 1.6 %, position RMSE 0.17 m (sigma 0.08 m), 6.4 ms latency for the whole perception.

Tracking (`tracking.py`):
- Every detection becomes an `ObstacleSD` with a buffer of (s, d) measurements. Association is nearest in (s, d),
  `max_dist` 0.5 m, doubled for the dynamic one.
- Static/dynamic vote (`isStatic`): after more than 5 measurements, a static vote if std_s and std_d < 0.16, a reset
  if either is > 0.2. Static if at least 50 % of the votes are static.
- Only one dynamic opponent has a KF. State [s, vs, d, vd]. H = I, the "measurements" vs and vd come from finite
  differences. R = diag(.002, .2, .002, .2), process variance 2 (s) and 8 (d), P_vs .2, P_d .02, P_vd .2.
  Out of line of sight, vs is driven toward 0.6 x the race-line speed; the track is dropped after 40 cycles (1 s).
  A dynamic track goes back to static if its average vs < 0.1 over more than 10 samples.
- Static obstacles keep their mean position. They are deleted only after 3 cycles in which they should have been
  visible in the scan (`check_in_field_of_view`) but were not.
- `publishObstacles`: obstacles not yet classified (`staticFlag` None) are published at once as static, vs = 0.

Spliner (`spline_planner.py`, 20 Hz). Live params from overtaking_params.yaml; the paper's values differ:
- Considered obstacles: |d_center| < `obs_traj_tresh` 0.4 m (`_obs_filtering`), at most `lookahead` 10 m ahead after
  prediction. Prediction ("constant" mode) moves the obstacle by `fixed_pred_time` 0.15 s x (vs, vd). Only the
  closest obstacle is used.
- `s_apex` = obstacle centre. `_more_space`: free gaps = race line's d_left/d_right at s_apex minus the obstacle edge,
  `min_space` = `evasion_dist` (yaml 0.35) + `spline_bound_mindist` (0.15).
  - Only one side has `min_space`: that side.
  - Both or neither: the side with the smaller |d_apex| (closer to the race line; a tie goes left).
  - d_apex = obstacle edge +/- evasion_dist. It is clipped to 0 if it would cross the race line.
- Knots: s_apex + c*(-4, -3, -1.5, 0, 2, 3, 4) with d = (0, 0, 0, d_apex, 0, 0, 0). scipy
  `InterpolatedUnivariateSpline` (cubic), sampled every 0.1 m, clipped to [0, d_apex].
  - c = clip(1 + v_ego/v_max_line, 1, 1.5), times 1.75 when the pass is on the outside of the corner. The outside is
    the sign of the summed race-line curvature over 2 m from s_apex.
  - The paper's knots are (2, 3, 4)/(4.5, 5, 5.5) and its delta_apex is 0.4 + half of both widths.
- Speed on the spline: race-line speed, x 0.9 when passing on the inside.
- The spline is invalid if:
  - any sample with |d| > 0.1 has |d| > |bound| - spline_bound_mindist. The bound is measured from the race line,
    and this is a check on the path centre only.
  - or the side would change while |ego d| > 0.25 (`_check_ot_side_possible`).

Shape of that spline (computed): the clipped profile is d = D * P(u/c), u = s - s_apex.
- P > 0.5 for u/c in [-0.82, 1.17]. P > 0.9 only in [-0.27, 0.55]; it peaks just after the apex.
- The main lobe runs from -1.5c to +2c. There are small 7 % bumps on the same side at -4c..-3c and 3c..4c.
- max |P''| is about 1.5. At c = 1.5 and D = 0.65 that is a path curvature of 0.44 1/m: about 10 m/s^2 lateral at 5 m/s
  if the obstacle is static.

State machine (`transitions.py`, 40 Hz) and local planner:
- GB_TRACK -> TRAILING when an obstacle is within `gb_horizon_m` 6.9 m ahead with |d| < `lateral_width_gb_m` 0.4.
- TRAILING -> OVERTAKE needs all of:
  - the global line is not free;
  - the car is inside an overtaking sector (`_check_ot_sector`, track-specific, from the ot_interpolator node);
  - a spline exists and the last side switch is more than 0.2 s old;
  - `_check_ofree`: no obstacle within 6.9 m whose |d_spline(s_obs) - d_obs| < 0.3.
- OVERTAKE -> TRAILING if the spline becomes invalid or blocked. -> GB_TRACK once outside the sector with the line
  free.
- In `state_machine.py` the spline ttl counter is never decremented, so a stale spline counts as "available"; only the
  local planner's 2 s ttl clears it.
- TRAILING -> GB_TRACK when the line is free and |ego d| < 0.4.
- There is no direct GB -> OVERTAKE, and the FTG state is disabled in code.
- `local_planner.get_splini_wpts` splices the last valid spline into the global waypoints (0.1 m grid). The spline is
  kept for `splini_ttl` 2 s, so after the pass the tail of the frozen spline is driven.
- TRAILING drives the race line, or the last spline if the car is more than 0.4 m off the line.

Trailing speed (`map.py trailing_controller`):
- `v = clip(v_opp - (kp*(gap_ref - gap) + kd*(v_ego - v_opp)), 0, v_line)`, with kp 1, ki 0, kd 0.2.
- gap_ref 1.5 m (NUC10 config; the paper uses 2 m nominal and 1.2 m in its H2H runs).
- If the opponent is not visible and gap > gap_ref, v is at least `blind_trailing_speed` 1.5 m/s.
- If static and dynamic obstacles are both present, the dynamic one is preferred.

What the paper says was hard:
- False positives on the track bounds and from reflections. The inflation is tuned per track.
- Static misclassification from identity switches: the vs RMSE goes from 0.49 to 1.00 m/s.
- Opponents out of line of sight in corners, which is why the model-based prediction exists.
- Narrow tracks, where the spline is often invalid; a smaller d_apex is riskier.
- Overtakes only work against opponents at up to ~70-80 % of our pace (Spliner S_max 81 % on the same line, 62-72 %
  on other lines). "Trail at 2 m, no overtakes" is the dominant strategy against slower cars if passing is not needed.
- Code comment: a stale TF creates ghost obstacles, so the latest TF is only accepted if its lag is under 50 ms.

## A. What to port for the car

### A1. Modules (new package `src/f1tenth/utils/h2h/`, numpy only; scipy only at init)

**detect.py (~130 LOC; ForzaETH 700)**
- Keep:
  - the breakpoint rule (same lambda and sigma);
  - the minimum point count, made adaptive: `n_min(r) = clip(0.10/(r*dphi), 3, 10)`. The rules allow a 12 cm box;
    at 3 m that is only 9 beams, so a fixed 10 misses it;
  - the rectangle fit (vectorised over the 90 angles);
  - the size filter with max 0.6 m.
- Replace:
  - the TF lookup by the PF pose of the same scan (laser = base_link + laser_x along the heading);
  - the Frenet bound filter by the map EDT of the course occupancy (scipy `distance_transform_edt`, once at init, like
    `localizer_pf.build_glt`). Keep a cluster if its centre's EDT >= `infl(r) = 0.10 + 0.02*r` m and it is inside the
    corridor (centerline/w_left/w_right of the npz);
  - the range check: 8 m along the line, and clusters behind the car are dropped.
- Drop invalid ranges (inf / NaN / < 0.05). ForzaETH does not do this.
- Bug to avoid: detect.py reads `self.scans.ranges[i]`, which may be a newer scan than the one being clustered.

**tracking.py (~170 LOC; ForzaETH 1134)**
- Keep:
  - nearest-(s, d) association;
  - the static/dynamic vote, ttl handling, the in-field-of-view check for static deletion;
  - the single-opponent KF with the line-speed prior out of line of sight.
- Write the KF in numpy: it is linear because H = I. filterpy is not needed.
- Frenet: the race line of `CarPreview.tp`.
  - s = `project(x, y, hint)` * ds plus the along-heading residual; d = the signed lateral, as in `TrackPreview.lateral`.
  - The hint is the ego index; the window is widened to about 10 m ahead.
- Reset the tracker when `info['switched']` (the course direction flips).
- Fix the s_start/s_end wrap. ForzaETH has an operator-precedence bug (`s - size/2 % L`).

**spliner.py (~90 LOC; ForzaETH 638)**
- Keep the geometry of section 0 exactly: knots, c, the x1.75 outside stretch, side choice, clip-at-race-line,
  constant 0.15 s prediction, the side-switch lock.
- Tabulate P(u) once (0.01 grid) so there is no per-step scipy call and the sim can use the same table.
- Bound check: use the course EDT at each spline sample (|d| > 0.1): EDT >= half_width 0.15 + margin 0.10.
  - This replaces `|d| <= |bound| - spline_bound_mindist`, a centre-only check measured along the normal. With
    mindist 0.15 that check lets the car's side touch the wall.
- Use the bound of the race line from the EDT along the normal (precomputed per line index) for `_more_space`.
- Our values:
  - evasion_dist 0.50 (centre-to-centre about 0.65 for a 0.3 m box, the same as the sim's current ot_width);
  - obs_traj_tresh applied to the obstacle EDGE: |d| - size/2 < 0.30 (see A3);
  - lookahead 10 m; v_max = the preview plan's v_max 8.

**state_machine.py + trailing (~90 LOC; ForzaETH ~740 + local planner 579)**
- States GB / TRAIL / OT with the transitions above: GB -> TRAIL first, 0.2 s side hysteresis, o_free 0.3 m, return
  to GB when the line is free and |e_y| < 0.4.
- OT sectors: optional s-ranges from the course yaml. Default = everywhere passable; see D for automatic ones.
- After the pass, freeze the last spline (s_apex, D, c) until the ego is past s_apex + 4c, or 2 s.
- Trailing cap: see B2.7. One formula on car and sim.

**preview_mod.py (~60 LOC)**
- A numpy twin of `GpuH2HEnv._preview_mod`. It turns (mode, profile) into the modified preview features
  (e_y, e_psi, kk[8], vv[4]).
- A parity unit test checks it against the torch version.

**Glue and logging (~100 LOC)**
- agent_node glue (~50): params `h2h` (off), `h2h_shadow` (compute + log, do not apply), plus the cfg yaml.
- A per-scan CSV logger (~40).

Total new code: ~550-650 LOC plus ~150 LOC of tests (bag replay, parity). The ForzaETH originals are ~3.8 k lines,
mostly ROS plumbing.

**Dropped:**
- All ROS message plumbing: ObstacleArray, OTWpntArray, WpntArray, markers. Keep 2 Marker publishers for RViz only.
- Dynamic reconfigure and the parameter event handlers.
- TF lookups and FrenetConverter. The battery / LOW_BAT state, LEDs, FTGONLY, the ot_interpolator node.
- Prediction modes other than "constant". Multi-obstacle splining (closest only, as in ForzaETH).
- The MAP/PP controllers: the policy drives.
- Things that need what we lack:
  - an IMU-fused odometry: our PF has no IMU, which is the main FP risk (C);
  - a second car for tuning;
  - the Predictive-Spliner GP/SQP, which the ros2 branch never ported either (`local_planner_params.yaml`).

### A2. Interface into agent_node (ad_carnext, claude/1205-car-next)

The car's "preview line" is not a point list. It is `TrackPreview.features()` =
[e_y, e_psi, curv at 2..30 m (8), speed at 0/5/10/20 m (4), valid]. That is the same vector the sim builds in
`gpu_sim._preview_features` and then passes through the `_preview_mod` hook, which is where gpu_h2h's planner acts.
The car port plugs into the same place.

Inputs:
- Scan: ranges, angles, stamp.
- The PF base_link pose of that same scan, with its validity.
- `self.carpv.tp`: race line xy, heading, k, v, ds, project, and the hint `self.carpv.hint`.
- Course npz: occupancy, origin, resolution, centerline, w_left/w_right. Build the EDT at init.
- `self.odom_speed`, mapped through `car_to_policy_speed` like the policy's speed.

Plug points:
1. `__init__` right after `self.carpv = CarPreview(...)` (line 337): build `self.h2h = H2H(course_npz, self.carpv, cfg)`.
   - Gated by param `h2h`; only allowed when the preview is enabled.
2. Detection runs on the localizer's own (scan, pose) pair, so walls line up.
   - loc_async: in `locWorker`, right after `pose, valid, info = self.carpv.loc_step(...)` (line 787). If valid, call
     `self.h2h.detect(ranges, angles, pose, stamp)` and store the clusters in the map frame plus the stamp.
   - Sync mode: in `trackPreview` after line 714.
   - Budget about 3 ms. It runs in the loc thread, so `scanCallback` is not delayed, but the GIL is shared: vectorise.
3. Tracking, spliner and state machine: in `trackPreview`, after the features (line 711 async / 714 sync) and before
   `return feat` (line 749).
   - If valid: `feat = self.h2h.step(feat, i=self.carpv.hint, tp=self.carpv.tp, ref=self.carpv.ref_pose(pose), v=speed, t=stamp)`.
   - Use the same reference point as the features, the CG (`ref_pose`), so the ego s matches the sim's.
   - If not valid: H2H off, tracker in prediction only, no modification. The sim also zeroes the whole preview when it
     is invalid.
   - Order relative to the speed cap is irrelevant: everything is a `min`.
4. Hard cap in `scanCallback` right after `action[1] = min(action[1], cap)` (line 526): if the H2H cap is set and
   `not fb_now`, then `action[1] = min(action[1], self.h2h.v_cap)`. The same clamp must exist in the sim (B2.7).
5. `tools/agent_replay.py` needs nothing extra. It runs the node, so shadow mode can be evaluated on old logs (C, T0).

Outputs:
- The modified preview features (the "preview line override").
- `v_cap` (a float, or None).
- `mode`, `side`, `D`, `c`, `s_apex`, the opponent estimate, and the reason (for logs).

### A3. Static obstacle (stopped car / box)

Does the Spliner handle it as-is? Mostly yes:
- Unclassified and static obstacles are published at once with vs = 0, so the prediction is a no-op and the apex is
  fixed.
- The state machine goes GB -> TRAIL -> OT (next cycle) if the spline is valid and the car is in an OT sector.
- A previously dynamic car that stops is re-flagged static (avg vs < 0.1, more than 10 samples).

Gaps to fix in the port:
1. **Lateral filter uses the obstacle centre.** A 0.4 m box centred 0.45 m off the line is ignored; its edge is then
   0.25 m from the line and the ego half width is 0.15, which leaves 0.1 m clearance. Filter on the edge instead.
2. **Too sharp at speed.** For a static obstacle the spline is driven as-is: 10 m/s^2 lateral at 5 m/s. For a moving
   opponent the path moves with it and is stretched by v_ego/closing speed. Keep the sim's offset-curvature speed limit
   (`plan_alat`); it replaces ForzaETH's x0.9 inside.
3. **No pass possible** (spline invalid, narrow section). The trailing law with v_opp = 0 stops the car about gap_ref
   behind the box and waits. ForzaETH's FTG escape is disabled. That is safe; log it and accept it for the race.
4. **Box size.** Use max size >= the box diagonal (0.6). A big box is otherwise dropped as "not an obstacle".
5. **New tracks look static at first.**
   - A new track is published as unclassified (vs = 0) for its first 6 measurements (0.15 s).
   - After that it votes static until the std of its s measurements around the cumulative mean exceeds 0.2 m. That
     takes about 0.7/v s: 0.25 s at 3 m/s, 0.7 s at 1 m/s.
   - Meanwhile trailing sees vs = 0. ForzaETH's PD would then brake hard at first sight (at gap 5 m and v_ego 5 m/s,
     the target is about 2.5 m/s).
   - Port fix: until a track has been classified, use the finite-difference vs (or 0.6 x line speed if the object is
     on the line) for the trailing cap, not 0.

## B. Sim alignment (ad_h2h utils/gpu_h2h.py, claude/1205-h2h-sim)

### B1. Concrete differences that make the sim's offset lines differ from the car's

1. **Opponent state.** The sim uses ground truth (o_p, o_d, o_v) with no latency, noise, misses, line-of-sight loss,
   range limit or static misclassification. The car gets the 0.17 m RMSE, 0.5 m/s vs error, about 50 ms latency and
   1 s blind prediction.
2. **Profile shape.**
   - Sim: smoothstep ramp-in 3 m, full offset from -1 to +1.5 m (above 99 % over 2.8 m), ramp-out 3 m; fixed in metres.
   - Spliner: cubic spline that peaks at the apex (above 90 % only for 0.8c m), main lobe -1.5c..+2c, small 7 % bumps
     at -4c..-3c and 3c..4c.
   - Spliner scales with speed (c = 1-1.5) and stretches x1.75 on the outside of a corner.
3. **Apex position.** Sim: the opponent's current s. Spliner: s + 0.15*vs (and d + 0.15*vd).
4. **Lateral magnitude.**
   - Sim: `ot_d = o_d +/- 0.65`, set once at OT start and then frozen, so it does not follow an opponent drifting at
     up to 0.4 m/s.
   - Spliner: `edge +/- evasion_dist`, recomputed every cycle, and clipped to 0 when it would cross the race line
     (the sim can deviate toward the opponent's side).
5. **Side choice.** Sim: the freer side (largest EDT clearance). Spliner: the only side with min_space, else the side
   closer to the race line (tie left). With the opponent on the line, the sim often picks the outside and the Spliner
   picks left.
6. **Trigger.**
   - Sim: gap < clamp(3 + 1.5*(v_e - v_o), 3, 8) m, for any lateral position, and GB -> OT directly.
   - Spliner: only obstacles within 0.4 m of the line; TRAIL at 6.9 m; OT only via TRAIL, inside OT sectors, with
     o_free.
   - Spliner only: the 0.2 s side hysteresis and the side lock at |e_y| > 0.25.
7. **Validity.**
   - Sim: EDT >= 0.25 at the full offset at 6 fixed points (-1..+4 m).
   - Spliner: every spline sample against the race-line bound - 0.15 (centre only).
8. **End of the pass.** Sim: the profile stays attached to the moving opponent until the ego is 4.5 m ahead.
   Spliner: the last spline is frozen in s for up to 2 s.
9. **Speeds.**
   - Sim: min(plan, sqrt(6/|k_offset|)), plus the RSS cap `sqrt(2*a_e*room + (a_e/a_o)*v_o^2)`. That cap applies only in
     the observation, never as a hard clamp, and it holds a speed-dependent gap of about 1.6 m at 2 m/s and 3.4 m at
     5 m/s.
   - ForzaETH: line speed (x0.9 inside) and a PD toward a fixed 1.5-2 m gap (feed-forward v_opp, a v_blind floor),
     applied as the actual speed command.
10. **Rate.** Sim: every step. Spliner: 20 Hz. The car port runs at scan rate, so this is not an issue if both run every
    step.

### B2. Minimal changes to gpu_h2h.py (~100-130 lines changed). The spec is shared with the car's numpy port.

1. **`DEFAULT_H2H`.**
   - Replace `ot_trigger`, `ot_width`, `ot_ramp_in/hold_before/hold_after/ramp_out` with:
     `spl_knots=(-4,-3,-1.5,0,2,3,4)`, `spl_c=(1.0,1.5)`, `spl_outside=1.75`, `evasion_dist=0.50`,
     `obs_edge_tresh=0.30`, `lookahead=10.0`, `gb_horizon=6.9`, `ofree_lat=0.30`, `side_lock_d=0.25`, `side_hyst=0.2`,
     `ttl=2.0`, `pred_t=0.15`.
   - Keep `free_margin` (0.10) as the EDT margin, plus `plan_alat` and `safe_*`.
2. **`_profile(u)`.** Replace with a lookup into the tabulated clipped spline `P(u/c)`, with a per-env c tensor:
   `c = clamp(1 + v_e/v_max, 1, 1.5) * (1.75 if side == outside)`. The outside comes from the sign of `ln['k']` summed
   over the 20 indices after s_apex. Use torch interpolation on a 1-D table (801 points over [-4, 4]); 0 outside.
3. **`_offset_at`.**
   - Centre at the predicted apex: `o_p + pred_t*o_v/ds`, using the observed state (item 6).
   - Recompute D every step from the observed d: left `max(0, d + size/2 + ev)`, right `min(0, d - size/2 - ev)`.
   - After the pass (opponent behind), use the frozen (s_apex, D, c) until `s_e > s_apex + 4c` or `ttl`.
4. **`_side_clear` -> `_spline_valid`.**
   - The EDT at the actual spline samples (every 0.2 m over [-1.5c, 2c] where |d| > 0.1) must be >= half_width +
     free_margin.
   - Side choice as in `_more_space`: gaps from the opponent's edges to the race-line wall distance along the normal
     at s_apex (precompute per line index from the EDT, once per track); min_space = ev + free_margin.
5. **`_plan`.**
   - GB -> TRAIL when the opponent is ahead with gap < 6.9 and its edge is within 0.30 of the line.
   - TRAIL -> OT if the spline is valid and o_free, `|D_at(s_opp) - d_opp| >= 0.30`.
   - OT -> TRAIL if it becomes invalid or not o_free.
   - Back to GB when there is no such opponent within 6.9 m (and |e_y| < 0.4 from TRAIL).
   - Side lock: keep the current side if |e_y| > 0.25. A side change starts a 0.2 s timer during which OT is refused.
   - OT sectors: an optional per-track boolean mask over line indices (all True by default).
6. **Perception model.** It feeds `_plan` and `_offset_at` only; the LiDAR and contact keep the true opponent.
   - Noise: s ~ N(0, 0.08), d ~ N(0, 0.05), 3 % outliers N(0, 0.3).
   - vs from an alpha-beta / KF on the noisy s at 40 Hz (gives about 0.5 m/s RMSE).
   - Latency: 2 steps.
   - Not observed when the gap is above 8 m or the line of sight is blocked (EDT ray march from the LiDAR to the
     opponent centre, about 20 samples). Then predict with vs -> 0.6 x line speed and drop after 1 s.
   - Mark the first max(0.15, 0.7/v) s of a new track as "static" (vs = 0, A3.5) unless the port fixes that; in that
     case mirror the fix.
7. **Speed.**
   - Keep `vlim = sqrt(plan_alat/|k_off|)` in OT (car too).
   - One trailing cap on both sides. Recommended: keep the RSS `vsafe` (stateless, stop-distance safe, already
     trained), add ForzaETH's `v_blind` 1.5 floor when the opponent is not visible, and feed it the OBSERVED opponent
     (v_o, gap).
   - Apply it to `vv` (as now) AND as a hard clamp in `_sim_step` (`speed = min(speed, vsafe)` where the cap is
     active), matching agent_node plug point 4.
   - If the ForzaETH PD is preferred (kp 1, kd 0.2, gap_ref 1.5-2), swap the formula in both places. Do not mix them.
8. **Parity test (CPU, ~60 LOC).** Random (ego pose, ego speed, observed opponent, mode history) on 3 real courses.
   Torch `_preview_mod` and the car's numpy `preview_mod` must give the same 15 features within 1e-4, and the same
   mode/side/D/c sequence over a scripted 10 s approach.

## C. Risks and car test plan (no second car)

Risks, from most to least likely:
1. **Ghost obstacles from pose error.**
   - Heading jitter is 3-6 deg (12/08 logs), and the loc_async pose is propagated by odometry.
   - At 5 m, 3 deg puts a wall 0.26 m off, so wall fragments (barrier ends, gaps, pillars) pass the inflation filter,
     and each one means a false TRAIL brake or swerve.
   - Mitigation: the scan/pose pair from the loc thread, range-dependent inflation, corridor gating, at least 3
     consecutive associations before a track can trigger anything, and an 8 m range.
   - Gate: 0 triggers per lap over 10 clean laps in shadow mode.
2. **Small or late detection.** A 12 cm box gives 4-9 beams at 3-8 m. Use the adaptive n_min; check the TPR at
   3/5/8 m.
3. **First-sight static vote** (A3.5): a hard brake when catching the opponent.
4. **Policy path following.** The RL policy follows the preview loosely. Its e_y error to the offset path adds to
   evasion_dist; measure it.
5. **Feature mismatch sim vs car.** Fine-tuning would learn the wrong lines. The B2.8 parity test is required before
   any fine-tune; the fine-tune itself is the user's call.
6. **Narrow tracks.** Qualify1202 width median 1.45 m, p10 1.14 m, min 0.84 m. With c2c 0.65 the spline is invalid in
   many corners: expect TRAIL there and passes only on wider sections. Run a passability map on the final course on
   12/15 evening.
7. **Side flip-flop** with the opponent centred on the line: the tie goes left, plus the 0.2 s hysteresis and side lock.
8. **CPU on the car computer.** Detect + track + plan must take <= 3-4 ms per scan in the loc thread. Log the step times.
9. **Frequent drive -> brake transitions while trailing.** Watch for VESC faults; do not touch the VESC limits.

Test plan (low cap first, ramp up; each step gates the next):
- **T0, replay, no car time.**
  - Run `tools/agent_replay.py` with `h2h_shadow` on the existing clean-lap logs (12/08, 12/10).
  - Any detection that triggers TRAIL/OT is a false positive. Target 0 per lap; tune inflation and n_min here.
  - Also run the parity test.
- **T1, car parked or pushed by hand, shadow.**
  - Boxes of 30x30 cm and 12x12 cm at LiDAR height, on the line at 2/4/6/8 m, and at d = 0, +-0.3, +-0.5.
  - Check detection range, size, and the s/d error against tape marks (< 0.1 m), the time to a static flag, and that
    walls give no clusters.
- **T2, driving in shadow mode at cap 3-4.**
  - Laps with the box off-track, then on the line. The planner logs the mode, side and D but changes nothing (the car
    is stopped by the driver before the box).
  - Check that TRAIL triggers at about 6.9 m and that the plan is stable (no flip-flop).
- **T3, active static avoidance.**
  - Box on a straight, cap 2 -> 3 -> 4 -> race cap. Then a corner on the inside and on the outside. Then edge cases
    d = +-0.35, and a narrow section where the spline must be invalid: expect a stop about gap_ref behind the box.
  - Pass criterion: minimum free distance >= 0.15 m (from the LiDAR), no wall contact, the speed limit honoured.
- **T4, moving obstacle.**
  - A box on a low cart pulled by a long string or pole from outside the barrier, at 1-2.5 m/s. Classification takes
    about 0.7/v s (A3.5).
  - Test dynamic classification, the vs estimate against cart speed from the string video or a marked distance and
    stopwatch, the trailing gap at cap 3, then passes on a straight.
  - Then stop the cart mid-straight: re-classification to static, then a pass.
- **T5, if a second car is available on race day.** Trail-only at gap_ref, then passes with a speed advantage of at
  least 30 % (paper: above 80 % of our pace, do not try).

Log per scan (CSV at 40 Hz plus a rosbag of /scan /odom /drive):
- stamp; PF pose, valid, age, residual; ego s, e_y, speed;
- raw clusters (n, centre, n_pts, size, EDT, reason dropped);
- tracks (id, s, d, vs, vd, static flag, P_ss, visible, age);
- the chosen opponent, gap, closing speed;
- mode / side / D / c / s_apex / valid, plus the invalid reason (bounds, side lock, hysteresis, o_free, sector);
- the preview features before and after the modification; v_cap; action before and after the caps;
- step times of detect, track and plan; VESC fault flags.
- Two RViz markers (obstacles, planned offset path) for live checks.

## D. Predictive Spliner: no, not for 12/17

What it adds:
- It trails the opponent for one full lap and bins (d, vs) every 0.1 m.
- Two GPs: d(s) with a Matern kernel, vs(s) with an RBF kernel.
- It propagates ego (constant acceleration) and opponent (GP speed) forward to find the region of collision
  [c_start, c_end].
- It optimises d over that region with scipy SQP: |d_ego - d_opp| >= delta_min, a curvature limit, track bounds, and a
  terminal rejoin.
- Gain over Spliner: S_max +8.4 % (75.9 vs 70.0 % of our pace) and overtake/crash ratio 84.5 vs 57.3 %, mostly by not
  starting premature passes. Cost 8.4 ms vs 5.5 ms on an i7.

Why not now:
1. It needs a full lap of trailing data per opponent, in the race, plus an opponent that repeats its line. We have no
   opponent data to tune or validate it.
2. Per-step SQP cannot be vectorised into the GPU sim, so the policy's preview lines in the sim would not match the
   car's. That defeats B.
3. The ros2-humble stack never ported it (local_planner_params.yaml), so it would come from ROS1 code.
4. Six days, and the Spliner itself plus perception is already the critical path.

Cheap 80 % substitute (optional, both sides, ~30 LOC):
- A passability-based OT-sector mask per course: line indices where a spline around an opponent on the race line is
  valid on some side, and the line is straight enough.
- A constant-velocity version of Algorithm 2: forward-propagate the ego and the KF opponent speed for 3 s. Allow OT
  only if the predicted overlap region falls inside an OT sector; otherwise TRAIL.
