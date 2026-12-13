# 12/13 (일) 저녁 실차 주행 순서

브랜치 **`claude/1205-car-next`**에서 `git pull`만 하면 됩니다 (빌드 없음, `drive_session.sh`가 차에도 자동으로 pull).

> **19:20 새 맵 적용 완료.** 19:00 맵 확인에서 12/11 맵으로는 위치추정 53 %, 벽 접촉 → 맵 주행 `run_1213_1902`로 **새 맵 `maps/run_1213_1902` + 코스 `Qualify1213_l1207`** 을 만들었고,
> **`preview_race91_cap6`, `preview_race91`, `preview_race111`, `preview_race111s` 네 설정 모두 새 맵을 가리킵니다.** 모델 이름(`MODEL=`)은 그대로.
> - 맵 품질: 6.7바퀴, odom 대체 0, 루프 1431개. 12/11 맵 대비 벽 10 cm 이내 67 %, 중앙값 5.6 cm (같은 코스, 왼쪽 헤어핀 바깥 벽과 안쪽 벽 몇 곳이 약 20 cm 이동).
> - 레이스 라인 (정방향, 1207 설정, 벽 여유 0.30 m): 벽까지 0.29 m, 최소 반경 0.86 / 0.95 m, 54.6 m, 계획 랩 13.2 s → 12/11 라인과 같은 수준.
> - 역방향 라인은 회전 한계 조건에 근소하게 걸려 생성 안 됨 → **오늘은 정방향만** (예선도 정방향).
> - **1번 맵 확인부터 다시** 시작하면 됩니다.

**오늘의 목적 3가지**
1. 퀄리파잉 후보 **111번이 91번보다 실제로 빠른지** (같은 조건에서 번갈아)
2. **20바퀴 연속 주행** (결승 4강·결승 길이): 전압, VESC 고장, 뒤로 갈수록 느려지는지
3. **H2H shadow**: 상대가 없을 때 잘못된 따라가기·추월(유령 장애물)이 0인지 (주행은 평소와 똑같음)

---

## 준비 (매 세션 전)
- 배터리 **완충 (16.0 V 이상)**. 16.0 V 아래면 교체
- 모터가 뜨거우면 식히고 다음 세션
- 타이어 네 바퀴 닦기
- 차는 **메인 직선에서 정방향**으로 세우고 출발 (정지 출발 = 예선 형식)

## 주행 순서

| # | 무엇 | 명령 | 랩 | 볼 것 |
| --- | --- | --- | --- | --- |
| 1 | **맵 확인** (상한 6, **새 맵**) | `MODEL=preview_race91_cap6 tools/drive_session.sh` | 1–2 | 위치추정(LOC) 95 % 이상, 튀지 않음. 벽에 닿을 듯하면 바로 `s` → 알려 주세요 |
| **배터리 1** | | | | |
| 2 | 91번 (기준) | `MODEL=preview_race91 tools/drive_session.sh` | 5 | 정지 출발 5랩 |
| 3 | **111번** (1번 후보) | `MODEL=preview_race111 tools/drive_session.sh` | 5 | 정지 출발 5랩 |
| 4 | 91번 | `MODEL=preview_race91 tools/drive_session.sh` | 5 | 같은 배터리로 번갈아 → 공정한 비교 |
| 5 | **111번** | `MODEL=preview_race111 tools/drive_session.sh` | 5 | |
| **배터리 2 (완충)** | | | | |
| 6 | **20바퀴 + H2H shadow** (2–5에서 더 빨랐던 모델, 보통 111) | `H2H=shadow MODEL=preview_race111 tools/drive_session.sh` | **20** | 시작·끝 전압, 고장, 끝나고 모터 온도(손으로), 랩이 뒤로 갈수록 느려지는지 |
| **충전되면 / 시간 남으면** | | | | |
| 7 | 111s (안전형, 예선 1차 시도 후보) | `MODEL=preview_race111s tools/drive_session.sh` | 5 | |
| 8 | (선택) 배리어 하나를 10–30 cm 밀어 놓고 shadow | `H2H=shadow MODEL=preview_race111 tools/drive_session.sh` | 2 | 밀린 벽을 상대로 착각하는지 (주행은 평소와 같음) |

- 각 세션: teleop 탭에서 `s`(정지 유지) → agent 탭 Enter → `r` 출발 → 랩 다 돌면 `s`.
- **세션이 끝날 때마다** `tools/drive_session.sh --finish` (정지 + 로그 가져오기 + 분석).
- 충돌, 이상한 소리, VESC 고장이 나면 바로 `s`. 그 세션은 메모만 하고 다음으로.
- **오늘 하지 않는 것:** `H2H=active` (박스·상대 차 시험), 상한 변경, VESC 설정 변경.

## 세션마다 메모 (이 표에 적거나 말로 알려 주세요)
| # | 모델 | 시작 전압 | 끝 전압 | 충돌 | 고장 | 메모 (느낌, 헤어핀, 이상한 동작) |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 91 cap6 | | | | | |
| 2 | 91 | | | | | |
| 3 | 111 | | | | | |
| 4 | 91 | | | | | |
| 5 | 111 | | | | | |
| 6 | 111 20바퀴 + shadow | | | | | 모터 온도: |
| 7 | 111s | | | | | |

## 주행 후 (PC에서)
```bash
# 1) shadow 로그 가져오기 (6번, 8번 세션; --finish는 bag만 가져옴)
scp jowonjun@10.106.0.73:~/ros2_ws/logs/h2h_1213_*.csv logs/
# 2) 세션 요약: 랩, 정지 출발 5랩 합계, 플라잉 평균, 전압, VESC 고장
$PY tools/session_summary.py src/f1tenth/installation/maps_real/Qualify1213_l1207.npz logs/run_1213_19[1-9]*_extracted logs/run_1213_2*_extracted
# 3) shadow 요약: 잘못된 TRAIL / OT 개수와 위치
$PY tools/h2h_shadow_report.py logs/h2h_1213_*.csv --zones 3
```
- 로그가 `logs/run_1213_*_extracted`, `logs/h2h_1213_*.csv`에 있으면 제가 바로 분석합니다 (91 ↔ 111 차이, 헤어핀별 시간, 20바퀴 동안 변화, shadow). 그 결과로 시뮬을 다시 맞추고 퀄리파잉 마무리 학습을 합니다.
- 참고 (12/11, 91번): 정지 출발 5랩 71.81 s / 72.75 s, 플라잉 평균 14.31 s / 14.53 s. 시뮬은 70.68 s → 시뮬이 5랩에 약 1.1 s 낙관적.

---

## 맵이 깨졌으면 (1번에서 위치추정이 튐 / 벽이 옮겨짐)
`docs/CAR_RUN_1211_REMAP.md`와 같은 순서로 맵을 다시 땁니다 (15–20분). 새 맵 이름이 `maps/run_1213_HHMM`이면:
```bash
$PY tools/race_day.py Qualify1213 --map maps/run_1213_HHMM --lines 1207 --base preview_race111 \
    --config_out src/f1tenth_ros/f1tenth_stack/config/agent_preview_race111.yaml
$PY tools/race_day.py Qualify1213 --map maps/run_1213_HHMM --lines 1207 --base preview_race111s --steps config \
    --config_out src/f1tenth_ros/f1tenth_stack/config/agent_preview_race111s.yaml
$PY tools/race_day.py Qualify1213 --map maps/run_1213_HHMM --lines 1207 --base preview_race91 --steps config \
    --config_out src/f1tenth_ros/f1tenth_stack/config/agent_preview_race91.yaml
```
- `race_day.py`의 시뮬 경고는 예전 시뮬 기준이라 무시해도 됩니다.
- 맵을 다시 땄으면 주행 후 `session_summary.py`의 코스 파일도 새 것(`Qualify1213_l1207.npz`)으로 바꿉니다.
- 그다음 1번(맵 확인)부터 다시.

## 후보 모델 (시뮬, 오늘 코스 Qualify1211 정방향, 정지 출발 5랩, 16번씩)
| 모델 | `MODEL=` | 실차 맞춤 시뮬 | 보정 시뮬 (앞 0.67, 제동 4.6) | 벽 5–30 cm 밀린 맵 40개 | 비고 |
| --- | --- | --- | --- | --- | --- |
| 91 | `preview_race91` | 69.94 s | 70.68 s | 정방향 80/80, 70.5 s | 기준 (12/11 실차 최고 13.96, 평균 14.43) |
| **111** | **`preview_race111`** | **67.39 s** | **67.80 s** | 정방향 80/80, **67.65 s** (전체 155/160) | **퀄리파잉 1번 후보** |
| 111s | `preview_race111s` | 67.79 s | 68.17 s | 정방향 80/80, 68.0 s (**전체 160/160**) | 가장 튼튼함 → 예선 1차 시도 후보 |

- 시뮬에서 111은 91보다 5랩에 약 2.9 s (랩당 약 0.5 s) 빠릅니다. 실차에서 얼마나 옮겨지는지가 오늘의 핵심 질문입니다 (예상 랩당 0.2–0.35 s).
- 예선은 시도 사이 모델 교체 가능 → **1차는 안전한 모델로 기록 확보, 2·3차에 더 빠른 모델.** 오늘 비교가 그 순서를 정합니다.
- 모든 설정: 상한 8 (맵 확인용만 6), jerk 0, **12/13 새 맵 (`maps/run_1213_1902`, 코스 `Qualify1213_l1207`)**.

## 오늘 낮 학습 결과 (참고)
- **퀄리파잉:** 117번(111 미세조정)과 119번(111 다른 시드)은 시뮬에서 5랩 0.2–0.4 s 빠르지만, 강건성이 떨어지거나 차이가 실차 랩 편차(약 0.18 s)보다 작아 **111번 유지.** 시뮬 안에서는 거의 한계 → 오늘 실차 로그로 시뮬을 다시 맞추는 것이 다음 개선 방법.
- **H2H 만남 조종기:** 118번 5천만 + 플래너 수정 4가지 (`h2h_safe.yaml`에 켜짐: 상대가 옆에 있는 동안 라인 복귀 안 함, 실제 차 위치 기준 속도 제한, 1 m/s 미만이면 멈춰 기다림, 따라가는 중 라인 위 상대에게 항상 속도 제한). 시뮬에서 **상대 접촉 모든 시험 0**, 느린 상대 15/16 · 14/16, 20바퀴 16/16. 남은 실패는 저속 벽 1–2/16 → **오늘 실차는 shadow만.** 120번(수정된 플래너로 이어 학습) 결과를 보고 active 시험을 안내합니다.
- 12/11 로그 재생 (111 + 118 + 수정 설정, active): 위치추정 100 %, 상대 없을 때 잘못된 TRAIL / OT 0.

## 12/13 19:00 맵 확인 → 새 맵 (완료)
- `run_1213_1900` (91번 상한 6, 12/11 맵): 8.7 s 만에 벽 접촉, 위치 유효 53 % → 벽이 또 바뀜.
- 맵 주행 `run_1213_1902` (24.7–229.8 s, 388 m, 약 6.7바퀴, 벽 접촉·멈춤 없음)로 만든 것:
  - `maps/run_1213_1902/` (map.pgm, 위치추정 표, `map_diff_vs_1211.png`)
  - `src/f1tenth/installation/maps_real/Qualify1213.npz`, `Qualify1213_rev.npz`, `Qualify1213_l1207.npz` (정방향 라인)
  - `race_day/Qualify1213/report.md`
  - 설정 4개: `agent_preview_race91_cap6 / race91 / race111 / race111s.yaml` (course, map_dir만 바뀜)
- `tools/race_day.py`: 차 설정은 정방향 라인만 있으면 쓰도록 고침 (역방향 라인이 없어서 설정이 안 써지던 문제).

## 12/13 19:20–19:45 주행 기록 (로그만 올림, 분석은 학습 PC에서)
| 로그 | # | 모델 | 배터리 | VESC 기록 (차에서 읽음, 전원을 끄기 전까지 누적) | 메모 |
|---|---|---|---|---|---|
| `run_1213_1921` | 2 | 91 (`preview_race91`) | 배터리 1 | No faults | 맵 확인(상한 6)은 건너뜀. 사용자: 코너에서 좀 느려진 느낌 |
| `run_1213_1924` | 3 | 111 | 배터리 1 | 누적 1 (16.01 V) | |
| `run_1213_1929` | 4 | 91 | 배터리 1 | 누적 2 (+1, 14.96 V) | |
| `run_1213_1936` | 5 | 111 | **배터리 2** (교체하며 차 재부팅 → 기록 초기화) | 1 (15.18 V) | 이 111 세션만 새 배터리 |
| `run_1213_1941` | 6 | 111 **20바퀴 + H2H shadow** | 배터리 2 (세션 전 쉬는 전압 16.4 V) | 누적 9 (**+8**) | shadow 로그 `logs/h2h_1213_194138.csv` |

- 7번(111s), 8번(배리어 밀고 shadow)은 하지 않음 (20바퀴에서 고장 8번 → 오늘 마침).
- 각 로그 폴더의 `vesc_faults.txt` = 그 세션 직후 읽은 VESC 기록 (누적이므로 앞 세션과의 차이가 그 세션의 고장).
- 세션 요약: `$PY tools/session_summary.py src/f1tenth/installation/maps_real/Qualify1213_l1207.npz logs/run_1213_19[2-4]*_extracted`
