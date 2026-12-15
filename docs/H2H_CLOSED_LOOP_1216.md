# 12/16 H2H closed-loop sim of the REAL car stack (tools/agent_sim_h2h.py)

## 요약 (한국어)

**무엇을 했나.** 차의 agent_node를 그대로 시뮬 차에 연결했습니다. 연결된 구성 요소는 실제 맵의 파티클 필터 위치 추정(비동기, 차와 같음), 정책, H2H 스택(LiDAR 검출 → 추적 → Spliner → 상태 기계 GB/TRAIL/OT → 속도 상한), 그리고 VESC 가드입니다.
- 시뮬: CB1 + 코너링 저항, 결선 긴 경로 Final1215L_l1207. 상대는 레이스 라인 위 차이고, LiDAR에 박스로 보입니다.
- 차 설정: `agent_preview_race407g_finL_vg.yaml` + `h2h_final_L.yaml`. 추종·추월 중에는 404@24M이 운전합니다(encounter).
- 차 코드: 26ab6c43(H2H 상한 재적용 수정 포함).

### 1. 직선에서 먼 차 때문에 급제동 → 주행 중에는 없음 (사용자 최우선 질문)
- 혼자 주행 7회 × 3랩: 오검출 트랙 0, GB 외 모드 0초, 속도 상한 0초. 랩 11.13초.
- 고스트(가짜 물체)로 인한 제동은 주행 중 0회였습니다. 모든 상한은 실제 차가 앞 6~8 m 안에 있을 때만 걸렸고, 검출 가능 거리는 8 m입니다.
- 첫 검출: 5~6 m 앞에서 처음 잡습니다.
  - 추적 거리 오차 −0.1~−0.2 m
  - 추적 속도 오차 평균 −0.5~+0.1 m/s. 속도는 0에서 시작하지 않습니다(유한차분).
- 위쪽 직선에서 느린 차에 0~10 m 접근할 때 상한이 만든 실제 감속(0.5초 창)은 중앙값 0.7, p95 2.8, 최대 3.3 m/s²입니다. 부드러운 편입니다.
  - 상한이 만든 4 m/s² 초과 명령 계단: 6회 주행에서 11스텝
  - 상한 하강 제한 필터(3.5 m/s²)를 넣으면 0스텝
- **단, 정지형 고스트 교착이 있습니다(가장 중요한 버그).**
  - 느린 차를 따라 S자 구간을 나온 직후(s 10.4~14.0) 생깁니다. 속도 0인 정적 트랙이 우리 코 앞 0.5~1.1 m에 남고, 차가 서서 10~11초 동안 움직이지 않습니다.
  - 실제 상대는 그동안 6 m 이상 멀어집니다. 결국 한 바퀴 돈 상대가 뒤에서 들이받았습니다.
  - E 계열 추종 시나리오 약 38회 중 5회 발생했습니다. CSV로 재현한 10회에서는 다시 나오지 않아, 근본 원인은 확인하지 못했습니다(아래 §4).

### 2. 느린 차 추종: 우리 과실 추돌 0, 그러나 S자 진입에서 벽 사고
- 모든 설정에서 **우리 과실 후방 추돌 0**입니다. 최소 중심 간격은 1.35~1.6 m입니다.
- **주 실패 = 벽 사고, 라인 s 7.3~8.2 m(S자 첫 좌 헤어핀).** 느린 차를 따라 0.9~1.8 m/s로 들어갈 때 생깁니다.

  | 구성 | 벽 사고 |
  |---|---|
  | 407 + 404 encounter | 4/6 |
  | 407 단독 | 3/4 |
  | 161 단독 | 9/10 |
  | 161 + 404 | 2/10 |

  - 원인: 추종 중 정책이 상대 옆(안쪽, 라인보다 +0.3 m 왼쪽)으로 붙습니다. 상한 때문에 1 m/s 근처까지 느려진 상태에서 안쪽 벽에 닿습니다.
  - preview는 레이스 라인 그대로(path 0)였으므로, 정책이 스스로 상대를 피해 안쪽으로 붙은 것입니다.
- 추월은 거의 없습니다. 주행당 OT 시간 0.0~1.3초, 성공 0~1회입니다.
  - 위쪽 직선에서 추월을 못 하는 이유: Spliner 'bounds'(경로 폭 부족) 약 65 %, 'ofree' 약 35 %.
  - 0.6~0.85배 속도의 차 뒤에서 랩이 13~16초가 됩니다(혼자 11.1초).

### 3. 정지 장애물
- 대부분 멈춰서 계속 기다립니다(TRAIL, 상한 0, 37~40초). 충돌은 없습니다.
  - 이유: 경로 폭이 모자라 회피 경로가 없거나('bounds'), 추월 구간 밖('sector')입니다.
  - `ot_static_anywhere: true`로 해도 'bounds'라서 달라지지 않습니다(통과 0/6).
- **충돌 1~2/6:** 라인에서 0.2~0.3 m 벗어난 정지 물체는 `static_line_tol 0.15` 때문에 무시됩니다. 그러면 정책이 그대로 들이받습니다(2.9~4.4 m/s). 출발 직선 s 43~45에서 발생했습니다.

### 4. 기타
- **박스 자기반사(LiDAR 우후방 0.22~0.31 m):** self_mask가 꺼져 있으면 정책이 **랩당 0.3~0.5초 느려집니다**(11.43~11.47초, 마스크 켜면 11.15~11.17초). H2H 오검출은 없었습니다(트랙만 생기고 모드 변화 없음). → **차에서 `self_mask: '-132:-48:0.34'` 켜기를 권장합니다.**
- **뒤에서 빠른 차:** 우리 스택은 GB를 유지하고 감속하지 않았습니다(정상). 시뮬 상대가 우리를 들이받았는데, 규칙상 상대 과실입니다.
- **safe_a_ego 5.0 vs 4.0:** 접촉은 둘 다 0입니다. 위쪽 직선에서 상한 감속이 더 급해졌고(4 m/s² 초과 53 vs 11스텝, 감속 중앙값 3.2 vs 0.7), 사고는 줄지 않았습니다. → 4.0 유지.
- **검출 범위 10 m:** 움직이는 차 상대로 이득이 없고, 이른 상한만 늘었습니다(3.5 vs 2.2초). → 8 m 유지. 정지 차에는 차이가 없었습니다. 정지 장애물은 원래 정지·대기하기 때문입니다.
- **필터 시험(속도 사전값 0.6, 상한 하강 3.5 m/s², 먼 물체 확인 16프레임):** 주행 중 고스트 제동이 없어서 고칠 대상이 없습니다. 상한 하강 제한은 급한 명령 계단만 없앱니다(11 → 0). 실제 실패 두 가지(S자 벽 사고, 고스트 교착)는 필터로 해결되지 않습니다.

### 우선순위 수정안 (아래 §5에 위치)
1. **고스트 교착 해제:** 정적 트랙이 일정 시간 재검출되지 않으면 시야와 무관하게 삭제(ttl_static 약 1.5초). 추가로 정지 상한이 2초 넘게 유지되면 트랙을 재검증합니다.
2. **S자에서 느린 차 추종:** 정책이 안쪽으로 붙는 문제는 설정만으로는 해결되지 않았습니다(safe_gap 2.0도 벽 사고 2/6). 두 가지 중 하나가 필요합니다.
   - TRAIL이면서 2 m/s 미만일 때 조향을 레이스 라인 추종(기하 제어)으로 고정하는 하드코딩
   - 404 계열 H2H 학습에 "느린 차 + S자" 시작 상태를 집중
3. **self_mask 켜기**(랩당 0.3~0.5초).
4. **static_line_tol 0.15 → 0.25 검토:** 0.2~0.3 m 옆의 정지 차를 무시하지 않게 합니다. 대신 벽 조각 오검출 위험이 늘어나므로, 차 섀도 로그로 먼저 확인해야 합니다.
5. **상한 하강 제한 3.5 m/s²**(RSS 위반 시 예외): 급제동 계단을 없앱니다. 접촉 증가는 없었습니다(4회 중 0).
6. 추월은 현재 설정으로는 사실상 불가입니다. 정지 장애물에는 대기가 맞습니다. 사고 차는 규칙상 재배치됩니다.

---

## Details

### Tool
`tools/agent_sim_h2h.py --scenario solo|dyn|static|behind --runs N --laps L --seed S [--config car.yaml] [--h2h_cfg h2h.yaml]
[--set k=v ...] [--self_returns P] [--h2h_csv] [--f_prior x] [--f_capslew a] [--f_farconfirm n] --out DIR --tag T`

**Node side**
- The real `AgentNode` runs with the ROS stand-ins of `tools/agent_replay.py`, `h2h_mode=active`, and the h2h_cfg given.
- `loc_async` follows the car yaml (true). The loop is paced to real time so the localization thread has car timing.
- Start: a click (`/initialpose`) at the true pose, then the node's own particle filter on `maps/run_1215_2022`.

**Sim side**
- A child process (`spawn`) because both trees have a `utils` package. It runs `/home/daehyeok/projects/ad_h2h15/src/f1tenth`, `GpuH2HEnv` on CPU (N=1), CB1 (`cal/cfg/CB1_p50.yaml`), `CORNER_DRAG=1.0`, track Final1215L_l1207.
- Opponent: gpu_h2h's kinematic car on the race line (0.6-0.85 x plan, offsets up to 0.25 m) or a static car (offset up to 0.3 m). For `behind`, a 1.05-1.15 x plan car is placed 3-6 m behind.

**Coupling**
- Scan: the sim's 1080-beam scan with the opponent box, resampled to the car layout (1081 beams, -135 deg, 0.25 deg), +-1 cm noise, 0.3 % dropouts, inf beyond 10 m.
- Odom: the true state, at base_link = CG + (0.17 - laser_x).
- Drive: the published steering angle / (max_steer x cmd_gain) gives the normalized steering, so the sim linkage and servo delay apply. The speed goes to the sim directly.
- The sim's own command filters (slew, low-speed / onset guards, kick) are off, because the node applies them.

**Metrics** (json + npz traces per run; `/tmp/claude-1000/s/822700645467/scratchpad/h2hsim/analyze.py` builds the tables)
- Contacts (footprints) and wall crashes.
- Time per mode (GB/TRAIL/OT), passes, and the state-machine reasons while trailing.
- Phantom braking: an H2H cap while no real car is within -1..8.5 m ahead.
- Early caps: a real car 6-8.5 m ahead.
- First-detection error, and approach deceleration on the upper straight.

**Harness bugs fixed during the work** (the first batch "M*" is invalid for trailing / static):
1. A 0 m/s command mapped to the sim's 0.5 m/s floor. Stopped cars crept into the obstacle.
2. The sim's auto-reset cleared the contact flag at the crash step. It is now sticky, and old runs were reclassified from the traces.
3. Localization ran synchronously. It is now asynchronous like the car.

### Results (batch 2/3: car code 26ab6c43, 407@19M main + 404@24M encounter unless noted; 3-lap runs, seeds paired)

| config | scenario | runs | finished | wall crash (s along line) | contact | median clean lap | TRAIL s/run | OT s/run | passes |
|---|---|---|---|---|---|---|---|---|---|
| E | solo | 3 | 3 | - | 0 | 11.13 | 0 | 0 | - |
| E + box returns, mask off | solo | 2 | 2 | - | 0 | **11.43** | 0 | 0 | - |
| E + box returns, mask on | solo | 2 | 2 | - | 0 | 11.15 | 0 | 0 | - |
| E | dyn | 6 | 0 (1 timeout) | 4 (7.8, 8.2, 8.1, 8.1) | 1 (ghost stop, hit from behind) | - | 20.1 | 0.18 | 1 |
| E safe_a_ego 5.0 | dyn | 6 | 2 | 3 (7.3, 8.2, 8.0) | 1 (ghost stop) | - | 14.7 | 0.03 | 3 |
| E view 10 m | dyn | 6 | 2 | 4 (8.1 x3, 8.2) | 0 | - | 15.0 | 0.09 | 0 |
| E safe_gap 2.0 | dyn | 6 | 1 | 4 (7.8, 7.3, 14.3, 11.1); ghost stops in runs 1 and 5 | 0 | - | 8.9 | 0 | 5 |
| E cap slew 3.5 (filter) | dyn | 4 | 1 | 3 (8.1, 8.2, 8.0) | 0 | - | 18.3 | 0.32 | 0 |
| E prior 0.6 (filter) | dyn | 4 | 1 | 2 (8.1, 7.9) | 1 (ghost stop) | - | 11.0 | 0.07 | 1 |
| E far-confirm 16 (filter) | dyn | 4 | 0 | 4 (8.2, 8.2, 8.0, 8.0) | 0 | - | 8.2 | 0.1 | 0 |
| 407 alone (no encounter) | dyn | 4 | 1 | 3 (7.4, 7.9, 7.6) | 0 | - | 6.4 | 0 | 0 |
| E + CSV (repeat, 2-lap runs) | dyn | 10 | 5 (1 timeout behind the car) | 4 (8.0-8.1) | 0 | 11.15 | - | - | - |
| E | static | 6 | 0 | 0 | 1 (s 45, obstacle 0.29 m off line, ignored) | - | 26.0 (waits) | 6.7 | 0 |
| E ot_static_anywhere | static | 6 | 0 | 1 | 2 (obstacles 0.28 / 0.29 m off line) | - | 13.7 | 6.1 | 0 |
| E view 10 m | static | 6 | 0 | 0 | 1 | - | 25.9 | 6.7 | 0 |
| E | behind (faster car) | 3 | 0 | 0 | 3 (hit from behind = their fault) | - | 0 | 0 | - |

"finished" = all laps within the time limit. A car that waits behind a static obstacle (correct behaviour) times out.

**Phantom / approach** (dyn, upper straight s 16.9-29.3, a real car 0-10 m ahead):

| config | H2H-cap steps with cmd decel > 4 m/s^2 | actual decel while capped (0.5 s): median / p95 / max | caps with the car 6-8.5 m ahead [s] | ghost caps while moving | first-detection error v / gap |
|---|---|---|---|---|---|
| E | 11 | 0.73 / 2.78 / 3.32 | 2.2 | 0 | -0.26 m/s / -0.16 m |
| E safe_a_ego 5.0 | 53 | 3.18 / 3.74 / 3.80 | 1.9 | 0 | -0.13 / -0.13 |
| E view 10 m | 32 | 1.38 / 3.40 / 3.53 | 3.5 | 0 | -0.14 / -0.18 |
| E cap slew 3.5 | **0** | 0.40 / 2.60 / 2.77 | 0 | 0 | -0.21 / -0.15 |

The policy's own braking into the left loop at the end of the straight gives 130 steps of > 4 m/s² command decel per 3 solo runs. That is normal, not H2H.

### Failure modes (positions on Final1215L_l1207)

**F1: wall crash while trailing into the first left hairpin, s 7.3-8.2 (about 55 % of trailing runs).**
- Example, node CSV (E+CSV run 0), from s 5.2 to the crash at s 8.1:
  - mode TRAIL, `path 0` (race-line preview), reason 'bounds'.
  - The cap falls 2.7 -> 1.5 -> 0 (stop_below) -> 1.1-1.9 m/s, and the car slows to 0.66-1.1 m/s.
  - The ego drifts +0.14 -> +0.34 m LEFT of the line (inside of the left turn). The opponent is at -0.1 m.
  - The car touches the inner wall at about 1 m/s.
- The policy (404 encounter, also 407 / 161 alone) positions beside the slower car instead of behind it. At crawl speed in the hairpin that line hits the inner wall.
- Not fixed by safe_gap 2.0, safe_a_ego, view range or filters.

**F2: ghost stop (deadlock), s 10.4-14.0 (5 of about 38 E-family trailing runs).**
- A static track (v 0, d -0.04) sits 0.5 m (safe_gap 1.2) or 1.1 m (safe_gap 2.0) ahead of the ego reference after leaving the S-complex behind the slow car.
- When it appears, the real car is 6.0 m ahead.
- The cap stays 0 for 10-11 s, until the lapping opponent hits us from behind.
- Not reproduced in 10 CSV-logged repeats, so the root cause is unconfirmed. Likely paths:
  - (a) A cluster at the car's nose (wall piece / occluded-opponent remnant) is confirmed as a static on-line object. Static tracks are dropped only after `fov_miss` frames in which `_in_fov` is true (tracking.py:275-276, planner.py:104 `_in_fov` with `cmap.ray_free`). An object at or behind the laser's near field or on a blocked ray is never "should have been seen", so it never expires.
  - (b) The trailing stop keeps the car still, so the same artefact is re-detected every frame.
- Repro: `--scenario dyn --seed 11 --runs 10 --h2h_csv --set h2h_encounter=...` and look for long `applied=1` with `opp_vs=0` and small `gap` in the per-run CSV.

**F3: static objects 0.2-0.3 m off the line are ignored.** planner.py:160 `static_line_tol 0.15` (an edge more than 0.15 m from the line counts as a wall piece). The policy does not avoid them and hits at 2.9-4.4 m/s (s 43-45).

**F4: no overtakes.** On the upper straight the Spliner reports 'bounds' about 65 % and 'ofree' about 35 % of the trailing time. With evasion 0.55 / margin 0.15 / ofree_lat 0.40 there is no pass path on this track's width. Laps behind a 0.6-0.85 x car: 13-16 s.

**F5: box self-returns slow the POLICY by 0.3-0.5 s/lap** (the H2H stack ignores them). `self_mask -132:-48:0.34` restores 11.15 s.

### Fixes ranked by impact (where they go; not applied: the code is unchanged)

1. **F2 deadlock breaker.** tracking.py `Tracker.update`, the `elif tr.static:` branch (line 275):
   - Also drop a confirmed static track not associated for `ttl_static` (e.g. 1.5 s) regardless of `in_fov`.
   - Optionally in state_machine / planner: if `v_cap == 0` for > 2 s and the capping target is static, require fresh associations (consec >= 3) before it may hold the stop.
2. **F1 trailing in the S-complex.** No config fix found. Options:
   - (a) Car hard-code: TRAIL and v < 2 m/s -> steer by pure pursuit on the race line (the policy keeps the speed, capped). This goes in agent_node.py after the model inference / before `h2hClamp` (line about 640-670).
   - (b) H2H training (5090 404/409 lineage) with start states "slow car 1-4 m ahead before s 6" and the hard cap.
3. **F5 self_mask ON** in the race yaml: `self_mask: '-132:-48:0.34'` (agent_node parameter; parsed at line 375-379).
4. **F3** `sm.static_line_tol 0.15 -> 0.25` in h2h_final_L.yaml. Verify first on car shadow logs (`tools/h2h_shadow_report.py`) that walls do not trigger.
5. **Cap fall limit 3.5 m/s^2 except inside the RSS distance.** agent_node.py `h2hClamp` (line 1077), before `vc = self.car_to_policy_speed(h.v_cap)` (line 1083). This removes the abrupt cap steps (11 -> 0) with no extra contacts in 4 runs.
6. Keep `safe_a_ego 4.0`: 5.0 gave sharper braking (median 3.2 m/s^2 while capped) and no safety or crash benefit. Keep `max_view` / `view_fwd 8 m`: 10 m gave more early caps and no benefit.

**Not needed:**
- **v_opp prior:** tracking.py:226 `kind = 'new'` already reports the finite-difference speed. The first-frame error is -0.5..+0.1 m/s, never 0.
- **Far-object confirmation:** no ghost tracks while driving.

**Untested** (time): localization loss inside TRAIL/OT (`agent_replay --blackout` style), relocation after a contact, overtakes near the sector end.

## 12/16 03:00 추가: 저속 추종 조향 하드코딩 (agent_node `h2h_trail_pp_below`)
- 원인(5090 F5): 정책이 2.5 m/s 이하에서 조향을 못 함 (학습 속도 상한이 4~8 m/s뿐).
- 수정: TRAIL 중, 회피 경로 없음, 위치 정상, 속도 < 2.0 m/s(2.5까지 섞음)이면 레이스 라인 Stanley 추종기(지연 0.15 s 보정)가 조향. 속도는 정책 + 상한 그대로.
- 실차 코드 폐루프(dyn, seed 11, 10회, 407 + 404 encounter, h2h_final_L_trail): **벽 사고 10/10 → 0/10**, 접촉 0/10, 느린 차 뒤 랩 중앙 13.8 s.
  결과 파일 `docs/h2h_closed_loop_1216/trailpp_{off,2.0}_dyn.json`. 결선 H2H 후보 설정 `agent_preview_race407g_finL_ngm_h2h.yaml`.
