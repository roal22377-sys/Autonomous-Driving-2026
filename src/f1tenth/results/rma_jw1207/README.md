# 선배 PPO-위치추정 모델 (12/07–12/08) — 차에서 돌리기

출처: KIMKIHONG97/Autonomous-Driving-2026-jw, 브랜치 `ppo-loc` (9d8b98c), `src/f1tenth/results/rounds1207/`.
원본 설명은 `README_upstream.md`.

| 폴더 | 원본 파일 | 시뮬레이터 예선 코스 (10바퀴, 정방향+역방향, 상한 8) | 차 실행 |
|---|---|---|---|
| `151/adapt/eval302M.pt` | `model_13s_balanced_r151_eval302M.pt` | **균형형** 13.97 s, 보통 조건 12/12 완주, 다른 코스 89.2 % | `MODEL=preview_jw151 tools/drive_session.sh` |
| `150/adapt/adapt398M.pt` | `model_13s_r150_adapt398M.pt` | 가장 빠름 13.89 s, 20.3/24 완주 (보통+최악), 다른 코스 83.6 % | `MODEL=preview_jw150 tools/drive_session.sh` |

- 둘 다 RMA9와 같은 형식이다: 관측 132, z 8, 기록 120스텝, 정규화는 IL 17init(`sim2real/agent_obs_scale.pkl` = rma/9와 같은 파일).
  조향 배율도 0.866 / 1.012라서, 차 설정은 `agent_preview_rma9.yaml`과 같고(왼쪽 1.155) 모델과 코스만 바꿨다.
- 코스: 이 모델들은 12/03 MLTS 레이스라인으로 학습·측정됐다(그쪽 `installation_1203/maps_real/Qualify1202.npz`).
  여기서는 `installation/maps_real/Qualify1202_mlts1203.npz`(+ `_rev`)이다. 같은 지도(run_1202_1938), 같은 좌표계.
- 학습 조건: 우리 차의 12/05 한계(조향 L 0.40–0.48 / R 0.36–0.44, 가속 3.8–5.5, 감속 3.5–6.0, 속도 명령 변화 6/6 + jerk 40)와
  12/07 차 파티클 필터 오차 재생. `backup/f1tenth.yaml`, `backup/rma_args_adapt.json`은 원본 그대로.
- 12/09 PC에서 확인한 것: 체크포인트가 차 노드의 `RmaPolicy`와 같은 방식으로 불러와지고, 관측 설정(`get_obs_config`)과
  정규화 파일이 맞는다. 차에서는 아직 안 돌렸다. 처음에는 RMA9 때처럼 낮은 상한부터 올리는 것을 권한다.
