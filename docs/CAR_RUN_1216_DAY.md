# 12/16 (수) 실차 계획 — 밤새 토론 확정판 (GPT r139/r141 + 5090 + 실차 코드 폐루프 시뮬)

**공통 중단 규칙:** VESC 고장, 접촉, 조향 떨림, 위치 추정 끊김 중 하나라도 나오면 그 설정은 즉시 중단. 위치 유효 95 % 이상일 때만 다음 단계로.

## 0. 준비 (필수)
- `git pull` → **`tools/deploy_car.sh --build`** (VESC 끊김 원인 버그 수정, 추종 조향·지름길 컨트롤러 포함)
- VESC USB 고정, 벽 보드 위치 확인, 배터리 16.0 V 이상. **VESC 보호 켠 설정(_vg)만 사용.**

## 1. 혼자 주행 모델 (같은 배터리, 5랩씩 번갈아)
1. `agent_preview_race407g_finL_vg.yaml` (기준, 어젯밤 11.51 s, 보정 시뮬 57.71 s)
2. `agent_preview_race180g_finL_vg.yaml` (**밤새 최고: 180@24M, 보정 시뮬 5랩 56.25 s 32/32**)
3. `agent_preview_race171g_finL_vg.yaml` (171, 56.76 s) — 시간 되면
4. 407 다시 → 180 다시
- 이후 2~4번 항목의 171 설정은 승자 모델로 바꿔 씀 (180은 `agent_preview_race180g_finL_vgm.yaml`, `_vgm_h2h.yaml` 있음)

## 2. 라인 (1의 승자로; 171 기준 설정)
1. `agent_preview_race171g_finr100_a55_vg.yaml` (S자 출구 반경 1.0 m)
2. `agent_preview_race171g_finr105_a7_vg.yaml` (반경 1.05 m)
- 기존 라인(l1207, 반경 0.83 m: 벽 스침)과 비교. **0.05 s/랩 이내면 바깥 벽 여유가 큰 라인 선택.**

## 3. 박스 마스크 (승자 설정에 self_mask 추가: 171 l1207은 `agent_preview_race171g_finL_vgm.yaml`) → 10랩 연속 무사고면 혼자 주행 확정

## 4. H2H 추종 (추월 없음)
1. `agent_preview_race171g_finL_vgm_h2h_cap5.yaml` (5 m/s 제한): **정지 박스**(라인 위, 사람 멀리) → **줄로 끄는 박스** (사람 몸으로 막지 않기)
2. 정상이면 `agent_preview_race171g_finL_vgm_h2h.yaml` (8 m/s, 결선 후보): 움직이는 앞차/박스
- 내용: 경량 검출, 추종 모델 없음(CPU·위치 추정 보호), 2.5 m/s 이하 추종 조향 하드코딩, 추종 중에도 VESC 보호, 정지·출발 떨림 방지.
- 실차 코드 시뮬: 느린 차 추종 10회 중 벽 1~2, 접촉 0.

## 5. 지름길 (긴 경로가 기본; 시간 남으면)
1. `agent_preview_race171g_finS_pc_cap3.yaml` (3 m/s) → `_cap45` (4.5) → `_cap6` (6) → `agent_preview_race171g_finS_pc.yaml` (제한 없음)
- 단계마다 통로 벽 여유 확인. 시뮬: 25/25 완주, 긴 경로보다 랩당 0.2 s 빠름.
- **채택 기준(GPT): 랩당 0.4 s 이상 빠르고, 통로 직전 정지 출발(재배치) 회복까지 확인돼야 결선 사용.** 지금은 0.2 s라 미달.
