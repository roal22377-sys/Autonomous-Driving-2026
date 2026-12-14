# 12/14 밤 주행 — 132번 후보 실차 비교 + 명령 끊김 안전장치 확인

## 0. 준비 (차 코드 받기 + 빌드)
```bash
tools/deploy_car.sh --build      # 차가 git pull + colcon build (새 노드 drive_watchdog 설치). 빌드 안 하면 감시 노드 없이 예전처럼 뜸
```
- 배터리 완충(16.0V 이상). 모터·타이어가 식은 상태로 시작.
- 노트북 절전/종료 끄기 (15:22 충돌 원인).

## 1. 안전장치 확인 — 트랙에서 상한 3 m/s로 5분 (예선 전 필수, GPT와 합의한 조건)
새 노드 `drive_watchdog`: agent 명령(/drive)이 0.15초 넘게 끊기면 mux 우선순위 50으로 끼어들어 속도를 4 m/s²(2.5 m/s 아래 3)로
줄여 0까지 세우고, 조향은 유지합니다. 정상 주행 중에는 아무것도 보내지 않습니다. 오프라인 확인: 1703·1522 충돌 로그에서 0.15초 뒤
개입, 1636 정상 로그에서 오작동 0회, ROS 실시간 시험에서 0.151초에 개입.
(바퀴를 띄우면 위치추정이 안 잡혀 agent가 명령을 안 보내므로, 트랙 위에서 느리게 시험합니다.)
1. `MODEL=preview_race91g_b9_cap3 tools/drive_session.sh` → s → Enter → r. 상한 3 m/s로 주행
2. 메인 직선에서 앞에 4m 이상 비었을 때 **agent 탭에서 Ctrl+C** (agent 강제 종료) → 차가 약 1.5m 안에 서서히 서야 함
   (예전에는 1초 동안 마지막 명령대로 계속 달림). 바로 옆에서 TELEOP `s` 준비.
3. TELEOP `s`, agent 다시 시작(`tools/drive_session.sh --agent`) → Enter → `r` → 다시 달리면 정상
4. 달리는 중 TELEOP `s` → 바로 멈춤 (조종기가 항상 우선)
- bringup 탭에 `[watchdog] armed -> tripped` 가 찍히면 정상. 이상하면 bringup을 `use_watchdog:=false`로 띄우고 알려 주세요.

## 2. 실차 비교 (5랩씩, 정지 출발, 메인 직선 정방향)
| 순서 | 모델 | 명령 |
|---|---|---|
| 1 | 91g_b9 (기준) | `MODEL=preview_race91g_b9 tools/drive_session.sh` |
| 2 | **132g_b9 (후보)** | `MODEL=preview_race132g_b9 tools/drive_session.sh` |
| 3 | 132g_b9 | (같은 명령) |
| 4 | 91g_b9 | (시간 되면) |
- 132번 = 91번 + 실차와 맞춘 감속 물리(감속하며 꺾을 때 덜 돎) + 늦은 제동(계획 감속 5.5) + 새 코스. 실차와 맞춘 시뮬에서 5랩
  75.8 / 75.2 / 74.8 / 출발위치 75.5초 (91번 76.9 / 76.2 / 76.0 / 76.5), 낮은 그립 완주 28/32 (91번 10/32).
- 볼 것: 헤어핀에서 거의 멈추는지(최저 속도), 직선 끝 제동이 늦어졌는지, 벽과의 거리, VESC 고장.
- 세션 사이 2~3분 쉬고 모터·타이어 온도 확인.

## 3. 로그 올리기
```bash
git add -f logs/run_1214_2*_extracted && git commit -m "12/14 night: watchdog test + 91g/132g A/B" && git push origin claude/1205-car-next
```
5090 PC(선배님)도 이 브랜치의 로그를 받아 학습에 반영합니다 (handoff_5090/PLAN_5090.md 8장).
