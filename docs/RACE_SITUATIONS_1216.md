# 경기 상황 검증: 추종(H2H) (12/16 12:10, 실차 물리, 모델 437 / 198 / 407)

## 요약 (이 5줄이 현재 결론, 아래 옛 표는 옛 물리)
1. **추종 설정: 혼자 주행에서 이긴 모델의 `agent_preview_race<437|198|407>g_finL_vgm_h2h.yaml`**(모델만 다르고 추종 설정은 같음). 437과 198 모두 느린 차를 꾸준히 따라가기 벽 0/16, 추돌 0/16. 정지한 차 바로 뒤에서 재출발 추돌 0/24 (최소 간격 0.89 m).
2. **못 막는 것: 안 보이는 코너 뒤에 서 있는 차.** 왼쪽 루프(s 34~38)에서는 남은 거리 2.1~2.7 m에서야 보이고, 4.8 m/s에서 서려면 약 3.1 m가 필요함. 검출이 늦은 것이 아님(보인 뒤 평균 0.22 s → 새 설정 0.13 s). 이 충돌은 **우리가 뒤에서 받는 것(우리 과실)**.
3. **구간 속도 제한으로 해결하지 말 것.** 루프를 4.2 m/s로 묶으면 198이 혼자 달려도 5/5 안쪽 벽에 박음(낯선 속도).
4. **13:00 시험: 같은 모델의 `..._vgm_h2h_cap5.yaml`(5 m/s) + 부드러운 빈 상자.** 정지 상자는 **위쪽 직선 s 23~32(지도 (6.1, 6.9) 근처) 또는 출발 직선 s 4~7에만.** S자(s 8.6~17.3)와 왼쪽 루프(s 37.9~41.6)에 두면 5 m/s에서도 받음(시뮬 2/6, 두 번 다 이 구간). 실제 차 뒤 시험은 상자 시험이 깨끗한 뒤에.
5. **볼 것:** 상자 4 m 이상 앞에서 감속 시작, 약 1 m 뒤 정지. 추종이 끝난 뒤 첫 바퀴의 S자 오른쪽 헤어핀(s 11~12) 안쪽 벽(평소보다 붙음).

## 결과 (실제 노드 + 파티클 필터, CAR_p50 + 잡음 + 잃은 스캔, `h2h_final_L_trail.yaml`)
| 설정 | 꾸준한 추종 `dyn` | 끼어들기 / 갑자기 선 차 `modesw` | 정지 차 뒤 재출발 `rearstart` |
|---|---|---|---|
| 198, 11:10 설정 | 벽 1/16, 추돌 0, 최소 간격 1.41 m | 벽 1/16, 추돌 10/16 | 0/8, 1.20 m |
| **198, 최종 설정**(조향 구간 s 24부터 + 빠른 반응) | **벽 0/16\*, 추돌 0, 1.38 m** | 벽 1/8, 추돌 4/8 (시드 33) | **0/16, 0.89 m** |
| **437, 최종 설정** | **벽 0/16, 추돌 0, 1.37 m** | 벽 1/8, 추돌 4/8 (시드 31) | **0/8, 0.91 m** |
| 407, 최종 설정 | 벽 0/8, 추돌 0, 1.41 m | - | - |
| 198 + 추종 때만 171 | 벽 0/8, 추돌 0, 1.41 m | 벽 1/8, 추돌 4/8 | 0/8, 0.86 m |
| 198, 5 m/s 제한 | 벽 0/6, 추돌 0, 1.40 m | - | 혼자 4회 벽 0 / 정지 상자 추돌 2/6 (안 보이는 코너) |
| 437, 5 m/s 제한 | - | - | 정지 상자 추돌 0/8, 벽 0. 혼자 5 m/s는 안 재 봄 |

\* 시드 32는 빠른 반응을 켜기 전(조향 구간만 바꾼 설정). 171을 추종 때만 쓰는 것은 이득이 없어 권하지 않음.

**추돌 원인 (11:10 설정의 10회):** 9회는 "코너 뒤에 갑자기 선 차", 1회는 7.9 m/s에서 1.8 m 앞 끼어들기. 전부 우리 앞부분이 상대 뒤에 닿음. 보인 순간 → 첫 검출 0.00~0.12 s → TRAIL(속도 상한)
0.12~0.30 s. 보인 순간 바로 제동했다고 해도(0.12 s) 10회 중 9회는 거리가 모자람. 남은 1회(s 40.5)는 0.07 m/s로 닿음.

**빠른 반응 `near_n: 2` (`h2h_final_L_trail.yaml`, 켬):** 라인 위, 제동거리 안의 물체는 측정 2번이면 반응. 같은 시드에서 추돌 수는 그대로(10 → 11)이고 부딪히는 속도만 평균 2.3 → 1.7 m/s.
헛제동 0: 시뮬 혼자 30랩, 실차 로그 3개(혼자 10랩, 5,369 스캔) 재생에서 속도 상한 0회.

**모든 곳에서 "보이면 설 수 있는" 속도로 달리려면** 랩당 약 +1.0 s. 거기에 198이 낯선 속도에서 벽에 박으므로 쓰지 않음.

**시험한 것 중 쓰지 않는 것:** `section_cap`(위 3번), `h2h_reset_hist_exit`(추종 뒤 안쪽으로 붙는 비율 31 % → 25 %, 표본 4회라 판단 불가).

**재배치:** 놓은 뒤 위치 추정이 돌아오지 않는 경우가 있음(195, 방향 0~±45°: 8번 중 3번 사고, +15°에서도 1번). `s`를 놓기 전에 **loc_gui에서 초기 위치를 클릭하고 화면의 방향까지 확인.** 시작 위치를 반대 방향으로 잡은 경우도 124번 중 1번.
정지 차 뒤에 서 있는 동안 위치가 "정상"으로 표시된 채 0.2~0.5 m 밀린 경우가 61번 중 11번(옛 물리).

## 도구
- `tools/agent_sim_h2h.py`: 실차 물리가 기본(`--phys cb1`이면 옛 물리). **11:20 이전에는 `--h2h_cfg`를 주지 않으면 설정 파일의 `h2h_final_L_trail.yaml` 대신 추월용 `h2h_final_L.yaml`로 돌았음**(고침, 시작할 때 쓰는 파일을 출력).
- 새 매개변수(기본 꺼짐): `section_cap`, `track.near_n`. 결선 설정에 켠 것은 `near_n`뿐.

---

# 옛 물리(CB1) 결과 — 결론으로 쓰지 말 것
아래는 12/16 새벽, 요 관성이 약 4배 작은 시뮬의 결과. 권장 설정과 숫자는 위 내용이 대신함.

## 경기 상황 폐루프 검증 (12/16 새벽, 실차 코드 그대로)

## 한국어 요약

실차 노드(`agent_node.py` + H2H)를 그대로 시뮬(CB1, Final1215L_l1207)에 물려서 경기 중 생길 수 있는 상황을 돌렸습니다
(`tools/agent_sim_h2h.py`, 새 시나리오: `reloc`, `reloc_fresh`, `rearstart`, `modesw`, `passby`, `grid`).
결선 H2H 설정은 `agent_preview_race171g_finL_vgm_h2h.yaml` + `h2h_final_L_trail.yaml`입니다.

| 상황 | 설정 | N | 결과 |
|---|---|---|---|
| 혼자 2랩 | **180** | 10 | **벽 5/10**, 전부 루프 진입(s 32.0, 4.2 m/s) |
| | 171 / 407 | 6 / 4 | 0 / 0 |
| 정지 출발(그리드 s≈0, L/2, 키보드 정지 2초 후) | 171 / 407 | 10 / 10 | 0 / 0 |
| | **180** | 10 | **벽 3/10** (s 32) |
| | 171 결선 H2H + `start_clear_m 1.6` | 10 | 0 (정상 출발을 막지 않음) |
| 재배치(0.5 m 뒤, 방향 오차, 노드 유지) | 171 결선 H2H | 16 | 방향 0~±15°: **0/6**, ±30°: 2/6, ±45°: **3/4** (45°에서 3번 위치 재획득 실패) |
| | + `relocate_search 0.5` | 16 | ≤15°: 1/6, 30°: 1/6, 45°: 2/4 → 의미 있는 개선 없음 |
| 정지한 차 바로 뒤(0.8~2.0 m)에서 재출발 | 171 결선 H2H | 8 | **뒤에서 추돌 3/8** |
| | + **`start_clear_m 1.6`(새 기능)** | 8 | **추돌 0/8**, 위치 추정 100% 유지, 10초 서 있는 차 뒤에서 기다렸다 출발 (벽 1: 루프 진입 2.7 m/s) |
| 느린 차 부드럽게 추종(기존 dyn) | 171 결선 H2H | 8 | 7/8 완주, 추돌 0, 최소 간격 1.31 m, 추종 중 랩 12~17초 |
| **모드 전환**(2~3 m 끼어들기 / 사라짐 / S자에서 정지) | 171 결선 H2H | 8+8+6+6 | **벽 6~8/8.** 헤어핀(s 7.4~8.2)과 루프 입구(s 32~34)에서 1~2 m/s로 안쪽 벽, 추종 끝나고 정책이 다시 몰 때(S 출구 s 16~17, 3~4.3 m/s) |
| | 추종 조향 4.0 m/s 이하로 확대 | 8 | 8/8 (더 나쁨: 4.4~4.9 m/s에서 다른 곳 벽) |
| | `h2h_trail_out 0.12` (+ 이력 리셋) | 8 / 8 | 6/8 / 6/8 (8/8 대비 약간, 통계적으로 불확실) |
| | H2H 끔(shadow, 비교용) | 8 | **8/8 사고, 그중 뒤에서 추돌 7/8**(우리 과실) → H2H를 켜는 것이 여전히 훨씬 나음 |
| 빠른 차가 뒤에서 옆으로 추월 | 171 결선 H2H | 6 | 우리 차 정상: 피하거나 급제동 안 함(최대 감속 4~6 m/s² = 코너 제동), H2H 모드 0. 접촉 6/6은 시뮬 상대가 코너 제동 중인 우리를 뒤에서 받은 것(시뮬 상대의 한계, 규칙상 뒤차 과실) |

### 결론과 권장
1. **180은 결선에 쓰지 말 것.** 실차 코드 폐루프에서 루프 진입(s 32.0, 4.2 m/s) 벽 8/20. 171·407은 같은 조건 30/30 깨끗.
2. **결선 H2H 설정에 `start_clear_m: 1.6` 추가 권장.** 정지 차 뒤 재출발 추돌 3/8 → 0/8. 원인: 키보드를 놓는 순간
   정책이 3~5 m/s를 명령하고 추적기가 차를 확정하는 0.2초 동안 0.2~0.3 m 밀고 들어감. 새 기능은 서 있을 때 앞 ±20°,
   1.6 m 안에 맵 벽이 아닌 LiDAR 점이 3개 이상이면 출발하지 않음(최대 15초, 맵에서 밀린 보드에 영원히 묶이지 않게).
3. **재배치 절차: 차 방향을 트랙 방향 ±15° 이내로 놓을 것.** 그러면 16번 중 6번 모두 깨끗. 30° 이상이면 5/10 사고,
   45°에서는 위치 추정이 스스로 회복하지 못함(그때는 loc_gui 클릭). 위치 추정은 회복될 때 대부분 1.1초 안에 됨.
4. **가장 큰 남은 약점 = 갑작스러운 상황에서의 추종.** 정책이 4 m/s 이하(헤어핀·루프 입구)와 추종 직후 상태를
   못 다룸. 파라미터(추종 조향 속도, 간격 1.6 m, 정지 대신 서행, 바깥쪽 목표선, 이력 리셋)로는 8/8 → 6/8 이상 안 됨.
   해결은 학습(저속·추종 상태를 포함한 H2H 학습, 5090 413번)이나 이 구간 전용 컨트롤러가 필요함.
5. 정지 차 뒤에서도 위치 추정은 100% 유지됨(박스가 앞 스캔을 많이 가려도). 10초 정지 차 뒤에서 기다리고, 치우면 출발함.

### 결선 설정에 넣을 줄 (`agent_preview_race171g_finL_vgm_h2h.yaml`, ros__parameters 아래)
```yaml
    start_clear_m: 1.6        # (12/16) standstill forward-clearance gate: rear-end on restart 3/8 -> 0/8 (closed loop)
```
나머지 새 파라미터는 기본값(꺼짐) 그대로: `relocate_search 0`, `restart_pp_below 0`, `h2h_trail_out 0`, `h2h_reset_hist_exit false`.

## Details (English)

Tool: `tools/agent_sim_h2h.py` `run_sit()` (new code path; the old scenarios are unchanged). The real node runs in-process with
`loc_async`; the car is held with keyboard teleop (`teleopCallback`, as on the car, `TELEOP_HOLD 0.25`); a watchdog sets speed 0
when the node publishes no `/drive` for > 0.1 s; a carried relocation keeps the odometry continuous (rigid OFF transform).
Trace columns: `t x y v s gap cmd_v cmd_st mode cap valid contact o_d err_xy err_yaw` (`{tag}_{scenario}_run{r}.npy`).

New node parameters (all default = old behaviour):
- `start_clear_m` (0 = off), `start_clear_deg` 20, `start_clear_max` 15 s: standstill gate. With H2H it uses raw LiDAR returns
  whose map EDT > 0.15 m (no tracking delay) plus H2H detections. The first version was skipped while `teleop_active`
  (the 0.25 s after the key is released, exactly when the car starts), fixed.
- `relocate_search` / `relocate_yaws`: while standing and lost after a valid pose, re-seed the PF at the last valid xy with the
  course heading (+ offsets). Triggered as designed, no measurable gain (16+16 paired runs).
- `restart_pp_below` / `restart_pp_dist`: the trailing Stanley also after a standstill. Worse (crashes right after the start).
- `h2h_trail_out`: the trail Stanley tracks a line moved outward at |k| -> 1/m. 8/8 -> 6/8 (not significant).
- `h2h_reset_hist_exit`: reset the policy histories when TRAIL ends. No gain on top of `h2h_trail_out`.

Weak spot seen everywhere at low speed: the loop entry s 31.7-33.8 at 2.7-4.3 m/s (180 at its normal 4.2 m/s; 171 only after a
disturbance: a start just before it, trailing, a relocation).

Scenario artefacts fixed during the work: random far relocations (now 0.5 m back), odometry jump on teleport, teleport counted as
deceleration, hold without teleop polluted the RMA history, the post-crash auto-reset row counted as a pose error (excluded now),
the stopping car in `modesw` was placed at 3 m regardless of our speed (now `v^2/8 + 3 m`).
