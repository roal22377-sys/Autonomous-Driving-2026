# 경기 상황 폐루프 검증 (12/16 새벽, 실차 코드 그대로)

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
