# 12/16 새벽 다음 주행 목록 (GPT r137 검토 반영) — 결선 맵 긴 경로 `Final1215L_l1207` (4b만 `Final1215L_k95`)

**먼저:** 차에서 `git pull` 후 **`tools/deploy_car.sh --build`** (agent_node.py 변경). VESC USB 고정, 벽 보드 위치 확인, 배터리 16.0 V 이상.

| 순서 | 설정 (`src/f1tenth_ros/f1tenth_stack/config/`) | 랩 | 목적 / 판정 |
|---|---|---|---|
| 1 | `agent_preview_race407g_finL_ng.yaml` | 5 | 407 + VESC 보호 없음 = 기준 |
| 2 | `agent_preview_race407g_finL_ngm.yaml` | 5 | + **박스 마스크**: 실차에서 빨라지는지 |
| 1' | `agent_preview_race407g_finL_ng.yaml` | 5 | 반복 (배터리 차이 보정) |
| 2' | `agent_preview_race407g_finL_ngm.yaml` | 5 | 반복 |
| 4a | `agent_preview_race407g_finL_vg.yaml` | 5 | 라인 비교 기준 (같은 세션) |
| 4b | `agent_preview_race407g_finL95_vg.yaml` | 5 | **S자를 덜 꺾는 라인** (k95) |
| 5 | `agent_preview_race407g_finL_ngm_sh.yaml` | 5 | 가벼운 H2H **shadow**: /drive 약 30 Hz, 오검출 0 확인. `logs/h2h_*.csv` 업로드 |
| 3a | `agent_preview_race407g_finL_ngm_f09.yaml` | 3 | 루프·마지막 코너 최저 속도 **계획 x 0.90**. 루프 탈출이 깨끗한지 |
| 3b | `agent_preview_race407g_finL_ngm_f095.yaml` | 1 → 4 | **x 0.95**: 1랩 시험 후 깨끗하면 4랩 더. **바깥으로 밀리거나 접촉하면 즉시 중단**. 1.0은 안 함 |

- **VESC 폴트가 한 번이라도 나면 즉시 중단하고, 남은 run은 전부 보호 있는 설정(_vg)으로** (161 무폴트가 407 무폴트를 보장하지 않음).
- 가장 위험한 3번을 맨 뒤에 둠. 위치 추정이 10초 안에 시작 안 되면 초기 위치 클릭.

## 6. (선택) 박스 추종 인지 시험 — 사람이 박스를 들고 이동, **차는 shadow라 반응하지 않음 → 라인 위에 서면 안 됨**
- 설정: `agent_preview_race407g_finL_ngm_sh.yaml` (5번과 같음). 박스 12 cm 이상, 높이 10~30 cm.
- 6a 정지: 위쪽 직선 **라인 옆(벽 쪽 0.5 m 이상 떨어져)** 에 박스를 들고 서 있기 → 차가 지나가며 몇 m에서 잡는지.
- 6b 이동: 같은 위치에서 진행 방향으로 걷기/뛰기 → 속도 추정이 맞는지.
- 6c 수동 추종 (가장 정확): **사람이 키보드로 차를 천천히(1~2 m/s) 몰아** 박스 든 사람 뒤 2~5 m를 따라감 → 검출·추적·계산된 속도 상한(실제로는 적용 안 됨) 기록.
- 사람 다리도 LiDAR에 잡힘(작은 물체 2개) → 박스는 다리보다 앞으로 내밀어 들기. 로그 `logs/h2h_*.csv` 업로드.
- **active(실제 감속·추종) 시험은 아직 안 함**: 모델이 2.5 m/s 이하에서 조향을 못 하는 문제(5090 F5)를 고친 뒤.
