# 12/13 (일) 19:00 이후 실차 주행: 퀄리파잉 후보 비교 + 20바퀴 시험 + H2H shadow

브랜치 **`claude/1205-car-next`** → `git pull`만 하면 됩니다 (빌드 없음). 학습 계획: `docs/TRAINING_PLAN_1212.md`.

## 12/13 낮 결과 요약 (자동 진행, 19:00 기준)
- **퀄리파잉 1번은 111번 그대로** (`preview_race111`). 117번(111번 미세조정)은 정방향 5랩이 0.13–0.44 s 빠르지만 역방향 벽 변형 실패가 늘어 (146–139/160) 채택하지 않음. 시뮬 안에서는 거의 한계 → **오늘 실차 로그로 시뮬을 다시 맞추는 것**이 다음 개선 방법.
- **119번** (111번에서 다른 시드로 이어 학습)은 평가 중. 결과가 111번보다 확실히 나으면 이 표에 추가합니다.
- **H2H 만남 조종기:** 118번 5천만 + **플래너 수정 4가지** (상대가 옆에 있는 동안 라인으로 복귀하지 않음 `pass_back`, 실제 차 위치 기준 속도 제한 `ego_lat_cap`, 1 m/s 미만이면 멈춰 기다림 `stop_below`, 따라가는 중에는 라인 위 상대에게 항상 속도 제한 `trail_cap_all`)를 `h2h_safe.yaml`에 켜고 차 브랜치에 올림.
  - 시뮬 (오늘 코스, 혼자 111번 + 만남 조종기, 16경기씩): 반 바퀴 출발 느린 상대 10바퀴 13 → **15/16** (접촉 0), 비슷한 상대 20바퀴 **16/16**, 가까이서 만난 느린 상대 8 → **14/16**, 박스 접촉 5 → **0**. **모든 시험에서 상대 접촉 0.** 남은 실패는 저속 벽 충돌 1–2/16.
  - 아직 기준(접촉 0, 벽 1/16 이하)을 다 넘지는 못함 → **오늘 실차는 `H2H=shadow`만.** 박스 등 active 시험은 하지 않습니다.
- **GPU 다음 순서:** 119 (퀄리파잉) → 120 (수정된 플래너를 켜고 만남 조종기 이어 학습) → 오늘 실차 로그로 시뮬 재보정 후 퀄리파잉 마무리.

## 0. 요약 (순서대로)
| 순서 | 할 일 | `MODEL=` / 옵션 | 확인할 것 |
| --- | --- | --- | --- |
| 0 | 배터리 **완충 (16.0 V 이상)**, 모터 식힘, 타이어 네 바퀴 닦기 | – | 매 세션 시작 전압 메모 |
| 1 | **맵 확인**: 91번 상한 6으로 1바퀴 | `preview_race91_cap6` | 위치추정 창(LOC) 95 % 이상, 튀지 않음. 아니면 2절로 맵 다시 따기 |
| 2 | **퀄리파잉 비교 (정방향, 5랩 정지 출발)** 91 → 111 → 91 → 111 (배터리 1) | `preview_race91` / **`preview_race111`** | 5랩 합계, 충돌 0, VESC 고장 |
| 3 | **20바퀴 연속 + H2H shadow를 한 번에** (배터리 2개라 합침, 2번에서 가장 빠른 모델, 완충) | 위 모델 + `H2H=shadow` | 시작·끝 전압, 고장, 뒤로 갈수록 느려지는지, 끝나고 모터 온도(손), 잘못된 TRAIL / OT 0 (`tools/h2h_shadow_report.py`). shadow는 주행을 바꾸지 않음 |
| 4 | (배터리 남으면) 104번 5랩 | `preview_race104` | |
| 5 | (시간 있으면) 배리어 하나를 10–30 cm 밀어 놓고 shadow 2바퀴 | 위 + `H2H=shadow` | 밀린 벽에 TRAIL / OT가 뜨는지 |
| 6 | (오늘은 하지 않음) 만남 조종기 시험 | `H2H=active H2H_ENC=results/rma_main1205/118/adapt/eval50M.pt` | 시뮬 기준 통과 후 (120번 결과 보고 월요일 안내) |

```bash
MODEL=preview_race111 tools/drive_session.sh          # 퀄리파잉 1번 후보 (12/13 01:30 갱신)
H2H=shadow MODEL=preview_race111 tools/drive_session.sh   # 3번 (20바퀴 + shadow)
tools/drive_session.sh --finish                        # 세션마다 (로그)
```
- 각 세션은 **정지 출발 5랩** (예선 형식). 2번은 모델을 번갈아 2번씩 → 같은 조건(배터리, 타이어, 맵)에서 비교.
- **배터리 2개 기준 순서 (12/13 갱신):** 배터리 1: 91 → 111 → 91 → 111 (각 5랩). 배터리 2: 20바퀴 + shadow (가장 빠른 모델). 충전되면 111s(안전형) 5랩. (112 벽 여유 0.25는 시뮬에서 빨라지지 않아 쓰지 않음)
- 예선은 시도 사이 모델 교체 가능 → **1차는 안전한 모델로 기록 확보, 2·3차에 더 빠른 모델.** 오늘 비교가 그 순서를 정합니다.
- 모든 설정이 상한 8, jerk 0, 12/11 맵(`maps/run_1211_1310`)입니다.

## 1. 후보 모델 (12/12 시뮬, Qualify1211 정방향, 5랩 정지 출발, 16번씩)
| 모델 | `MODEL=` | 실차 맞춤 시뮬 | 보정 시뮬 (앞 0.67, 제동 4.6) | 벽 5–30 cm 밀린 맵 40개 (정방향) | 비고 |
| --- | --- | --- | --- | --- | --- |
| 91 | `preview_race91` | 69.94 s | 70.68 s | 80/80, 70.5 s | **기준** (12/11 실차 최고 13.96, 평균 14.43) |
| **111** (12/13 새 1번) | **`preview_race111`** | **67.39 s** | **67.80 s** | 80/80, **67.65 s** (전체 155/160) | 107에서 코스 연습 60 %로 이어 학습. 가장 빠르고 강건성도 107보다 좋음 |
| 111s (안전형) | `preview_race111s` | 67.79 s | 68.17 s | 80/80, 68.0 s (**전체 160/160**) | 107 속도에 가장 튼튼함. 예선 1차 시도용 후보 |
| 107 | `preview_race107` | 67.76 s | 68.13 s | 80/80, 68.0 s | 이전 1번 (12/12). 역방향은 덜 튼튼 → 정방향만 |
| 104 | `preview_race104` | 68.17 s | 68.82 s | 80/80, 68.6 s | 두 방향 모두 튼튼한 예비 |
| 102 | `preview_race102` | 69.16 s | 69.73 s | 80/80, 69.5 s | 다른 교사 계열 (시간 남으면) |

- 시뮬 차이는 91 대비 5랩에 2–2.5 s (랩당 0.4–0.5 s). 실차에서 얼마나 옮겨지는지가 오늘의 핵심 질문입니다 (예상 랩당 0.2–0.35 s).
- 일요일 낮 학습(111 / 112)에서 더 나은 모델이 나오면 이 표와 설정을 갱신해 둡니다 (19:00 전).

## 2. 맵이 깨졌으면 (벽 이동)
`docs/CAR_RUN_1211_REMAP.md`와 같은 순서 (15–20분). 새 맵 이름이 `maps/run_1213_HHMM`이면:
```bash
$PY tools/race_day.py Qualify1213 --map maps/run_1213_HHMM --lines 1207 --base preview_race111 \
    --config_out src/f1tenth_ros/f1tenth_stack/config/agent_preview_race111.yaml
$PY tools/race_day.py Qualify1213 --map maps/run_1213_HHMM --lines 1207 --base preview_race111s --steps config \
    --config_out src/f1tenth_ros/f1tenth_stack/config/agent_preview_race111s.yaml
$PY tools/race_day.py Qualify1213 --map maps/run_1213_HHMM --lines 1207 --base preview_race91 --steps config \
    --config_out src/f1tenth_ros/f1tenth_stack/config/agent_preview_race91.yaml
```
- `race_day.py`의 시뮬 경고는 예전 시뮬 기준이라 무시해도 됩니다 (12/11 참고).

## 3. 기록 (세션마다)
| 세션 | 모델 | 시작 전압 | 5랩 합계 / 랩 | 충돌 | 고장 | 메모 |
| --- | --- | --- | --- | --- | --- | --- |
| | | | | | | |

## 3.5 세션 요약 (주행 후 PC에서, 랩·정지 출발 5랩·전압·고장)
```bash
$PY tools/session_summary.py src/f1tenth/installation/maps_real/Qualify1211_l1207.npz logs/run_1213_*_extracted
```
- 참고 (12/11 91번): 1329 정지 출발 5랩 71.81 s, 플라잉 평균 14.31 s / 1336 72.75 s, 14.53 s. 시뮬(보정)은 70.68 s → 시뮬이 5랩에 약 1.1 s 낙관적. 오늘 91 ↔ 111 비교로 이 차이가 111번에서도 같은지 봅니다.

## 4. 주의
- 완충 배터리만. 16.0 V 아래면 교체.
- 모터가 뜨거우면 식히고 다음 세션.
- 오늘 H2H는 **shadow만** (주행은 평소와 같음). active는 만남 조종기가 시뮬 기준을 통과한 뒤에만.
- (12/12 확인) 오프라인 재생은 **`REPLAY_REALTIME=1`** 로 돌려야 위치추정이 시작됩니다 (시작 탐색이 백그라운드). 12/11 로그 63 s: 107번 + `h2h_safe.yaml` active에서 위치 100 %, 잘못된 TRAIL / OT 0, 전환 기능을 켜도 상대 없으면 개입 0, 스캔 처리 1.7 ms (전환 켜면 3.6 ms).
  `REPLAY_REALTIME=1 python tools/agent_replay.py logs/run_1211_1329_extracted --config src/f1tenth_ros/f1tenth_stack/config/agent_preview_race107.yaml --t0 47 --click 47.5 --t1 110 --set h2h_mode=active h2h_cfg=src/f1tenth_ros/f1tenth_stack/config/h2h_safe.yaml`
