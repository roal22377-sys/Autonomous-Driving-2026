# 12/14 밤 2차 주행 — 새 맵 Qualify1214 확인 + 132g 비교

새 맵 `maps/run_1214_2025` (벽 고친 뒤 20:25 매핑), 코스 `Qualify1214`, 라인 1207 (벽 여유 0.35 m).
차 코드에 이미 안전 노드가 빌드돼 있으면 `git pull`만, 아니면 `tools/deploy_car.sh --build`.
배터리 완충(16.0V 이상), 노트북 절전 끄기.

| # | 할 일 | 명령 | 랩 |
|---|---|---|---|
| 1 | **새 맵 확인** (상한 6): 위치추정 창이 계속 초록인지, 라인이 벽에 안 붙는지 | `MODEL=preview_race91g_b9_q14_cap6 tools/drive_session.sh` | 2 |
| 2 | 기준 | `MODEL=preview_race91g_b9_q14 tools/drive_session.sh` | 5 |
| 3 | **후보 132@101M** | `MODEL=preview_race132g_b9_q14 tools/drive_session.sh` | 5 |
| 4 | 후보 다시 | (3과 같음) | 5 |
| 5 | 기준 다시 (시간 되면) | (2와 같음) | 5 |

- 1번에서 위치추정이 자주 끊기거나(빨강) 엉뚱한 데로 튀면 멈추고 알려 주세요 (맵 다시).
- 132@101M: 실차 맞춤 시뮬 5랩 91번보다 약 2초 빠름, 낮은 그립 완주 27/32 (91번 10/32). 헤어핀 최저 속도와 VESC 고장을 봐 주세요.
- 세션 사이 2~3분 휴식, 모터·타이어 온도 확인.

```bash
git add -f logs/run_1214_2*_extracted && git commit -m "12/14 night 2: Qualify1214 map check + 91g/132g A/B" && git push origin claude/1205-car-next
```
로그는 이 PC와 5090(watch_carlogs.sh)이 자동으로 받아 분석합니다.
