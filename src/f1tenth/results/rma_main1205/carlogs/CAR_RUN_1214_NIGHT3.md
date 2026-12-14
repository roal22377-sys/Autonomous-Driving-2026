# 12/14 밤 3차 주행 (배터리 완충) — 예선 기준 기록 + 예측 시험 검증

| # | 할 일 | 명령 | 랩 |
|---|---|---|---|
| 1 | **예선 그대로: 91g_b9_q14, 정지 출발 5랩** (완충 직후, 식은 차) — 내일 1차 시도에서 확보할 기록의 기준 | `MODEL=preview_race91g_b9_q14 tools/drive_session.sh` | 5 |
| 2 | (시간·배터리 되면) 133@101M, 5랩 — 실차 관측 시험이 "C1에서 91보다 더 감속"을 예측함. 맞으면 그 시험을 내일 선택 기준으로 씀 | `MODEL=preview_race133g_b9_q14 tools/drive_session.sh` | 5 |

- 1번은 메인 직선 정지 출발, 5랩만 돌고 `s`. 세션 사이 2~3분 휴식.
- 로그: `git add -f logs/run_1214_2*_extracted && git commit -m "12/14 night 3" && git push origin claude/1205-car-next`
