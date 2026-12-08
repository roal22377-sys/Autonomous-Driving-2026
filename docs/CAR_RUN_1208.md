# 12/08 15:30 실차 주행: 할 일과 검증 방법 (어느 PC에서든)

브랜치: **`claude/1205-car-next`**. 출발 전에 꼭 `git pull` 하세요. 모델이 바뀌면 이 문서 맨 위 표와 차 설정이 같이 갱신됩니다.

| 항목 | 값 |
| --- | --- |
| 새 모델 | `src/f1tenth/results/rma_main1205/20/adapt/eval101M.pt` (RMA9을 12/05–12/07 이어서 학습, 랩 보너스 120 + 코너 라인 당김) |
| 차 설정 | `MODEL=preview_rma_next` (`agent_preview_rma_next.yaml`) |
| 비교 모델 | RMA9, `MODEL=preview_rma9` (12/04 실차 최고 16.38 s, run 2304 중앙값 16.88 s) |
| 최종 확인 | **확정 (12/08 00:45).** 시뮬레이터 예선 정·역방향에서 후보 3개 비교: 이 모델이 가장 빠르고(무작위 차 정방향 14.94 s, 나머지 15.10–15.15 s) 완주율은 같음(무작위 차 2랩 87.5 % vs 88.8 %, 각 320번). 나쁜 차 16.78/16.83 s |

## 0. 오늘 확인할 것 (세 가지)
1. **바뀐 VESC**: 구동 → 브레이크로 바뀔 때 끊기던 고장 4가 없어졌는지
2. **위치추정 개선** (12/05–12/07, 실차에서 처음): 정책 초당 40번, 위치추정 계산 시간, 유효 비율, 튐
3. **새 모델**: 같은 날, 같은 VESC와 위치추정 조건에서 RMA9보다 빠르고 안정적인지

VESC와 위치추정이 동시에 바뀌었으므로, **RMA9도 한 번 같이 달려야** 모델 효과와 차 쪽 변화를 구분할 수 있습니다(과제 4).

## 1. 받기
```bash
cd ~/Autonomous-Driving-2026
git fetch origin
git checkout claude/1205-car-next
git pull
```
`drive_session.sh`가 이 브랜치를 차로 보냅니다(`tools/deploy_car.sh`). 빌드는 필요 없습니다. 바뀐 것은 yaml, 파이썬, 모델 파일입니다.

## 2. 새 모델 설정 요약 (`agent_preview_rma_next.yaml`)
| 설정 | 값 | 이유 |
| --- | --- | --- |
| 모델 | `rma_main1205/20` (`name`, `algo_idx`, `rma_ckpt`) | 위 표 |
| 조향 배율 | 왼쪽 1.0 / 오른쪽 1.0 | 이 모델은 1.0으로 학습. **RMA9 설정과 섞지 말 것** (RMA9은 왼쪽 1.155) |
| 레이스 라인 | `Qualify1202_l1205.npz` (`_rev` 자동) | 학습에 쓴 라인과 같은 파일임을 확인함 (좌표 차이 0) |
| 계획 속도 | 모델 폴더 `backup/f1tenth.yaml` (접지 6.0, 가속 4.3, 감속 4.5) | 차가 자동으로 읽음 |
| 속도 상한 | 8.0 고정 | 대회는 최대 상한으로 달림 |
| 속도 명령 제한 | 가속 6 / 감속 6 + jerk 40 | 12/04와 같음 |
| 위치추정 | PF, `loc_async: true`, 12/07 개선 전부 기본 켬 | `docs/CAR_LOC_1205.md` |

시뮬레이터(12/04 실차 맞춤) 예선 맵 달리는 랩: 정방향 15.12 s, 역방향 14.94 s (8번 평균). 실차는 보통 이보다 느립니다.

## 3. 주행 과제 (순서대로)
배터리 한 개로 과제 2–4를 할 수 있으면 같은 배터리에서 비교가 됩니다. 각 세션은 `tools/drive_session.sh --finish`로 끝내서 로그를 받습니다.

### 과제 1. 출발 전 점검 (5분)
```bash
MODEL=preview_rma_next tools/drive_session.sh
MODEL=preview_rma_next tools/drive_session.sh --loc     # 두 번째 터미널: 위치 확인 창
```
- [ ] agent 탭 시작 로그에 `[preview] particle filter {...}` 줄이 있는지 (새 위치추정 코드)
- [ ] 출발 위치에서 `--loc` 창이 OK인지
- [ ] 차를 손으로 1–2 m 밀었을 때 위치가 따라오는지

### 과제 2. 새 모델 첫 세션: 속도 올려 가며 (3–5랩)
- 첫 세션만 설정에서 `speed_ramp_start: 0.0`을 `6.0`으로 바꿉니다. 그러면 6 → 7 → 8 m/s로 랩마다 올라갑니다. 끝나면 `0.0`으로 되돌립니다.
- 볼 것: 고장 4, 헤어핀과 (14, −3) 코너에서 위치 튐, 벽 접촉
- 6–7 m/s에서 벽에 닿거나 고장이 나면 과제 3으로 가지 말고 원인을 먼저 봅니다(6절).

### 과제 3. 새 모델 본 주행: 상한 8 고정 (세션당 5랩 이상, 2–3세션)
```bash
MODEL=preview_rma_next tools/drive_session.sh
tools/drive_session.sh --finish
```
- 예선 방향으로 먼저 하고, 시간이 되면 반대 방향도 합니다. 방향은 출발할 때 차가 보는 방향으로 자동으로 정해집니다.
- 볼 것: 랩타임(가장 빠른 랩, 중앙값), 벽 접촉, 고장 4

### 과제 4. RMA9 비교 (1세션, 5랩 이상, 같은 방향)
```bash
MODEL=preview_rma9 tools/drive_session.sh
tools/drive_session.sh --finish
```
- 오늘 조건(새 VESC, 새 위치추정)에서 RMA9 기록을 다시 잽니다. 12/04 RMA9 기록과 비교하면 VESC와 위치추정의 효과가 나오고, 새 모델과 비교하면 모델 효과가 나옵니다.

## 4. 주행 중 볼 것
- [ ] agent 탭의 `[preview] valid ..% of .. scans, e_y .., step .. ms` (5초마다):
  - `step` 25–30 ms. 35 ms를 넘으면 기록해 주세요.
  - 달리는 중 `valid` 95 % 이상
- [ ] 정책이 초당 40번 가까이 도는지 (`--finish` 뒤 `eval_drive.py` 결과)
- [ ] 고장 4가 나면 시각과 위치(어느 코너, 가속 중/감속 중)를 메모
- [ ] 벽에 박혔을 때 "localization lost"가 뜨는 것은 정상입니다(틀린 위치 대신 무효를 내보냄)

## 5. 끝나고: 판정
`--finish`가 로그를 `logs/run_1208_HHMM_extracted/`에 받고 `tools/eval_drive.py` 결과를 보여 줍니다. 그다음 세션별 랩타임과 고장 4를 한 번에 봅니다.
```bash
PY=~/venv/f1tenth/bin/python     # numpy, pandas, scipy 있는 파이썬
$PY tools/pulse_ab.py logs/run_1208_AAAA_extracted:next logs/run_1208_BBBB_extracted:next \
    --config src/f1tenth_ros/f1tenth_stack/config/agent_preview_rma_next.yaml
$PY tools/pulse_ab.py logs/run_1208_CCCC_extracted:rma9 --config src/f1tenth_ros/f1tenth_stack/config/agent_preview_rma9.yaml
```
출력 예 (12/04 RMA9 run 2304): `fault 4: 1 ... | laps 5, median 16.88 s, best 16.50 s`

| 항목 | 좋음 | 확인 필요 |
| --- | --- | --- |
| 새 모델 랩타임 | 가장 빠른 랩 < 16.38 s, 중앙값 < 16.88 s | RMA9보다 느림 |
| 새 모델 완주 | 상한 8에서 세션당 벽 접촉 0–1 | 같은 곳에서 반복 접촉 |
| VESC | 고장 4 = 0 | 1번이라도 나면 위치와 상황 기록 |
| 위치추정 | 달리는 중 valid ≥ 95 %, step ≤ 30 ms, 튐 없음 | 튐, 긴 무효 |
| 정책 주기 | 초당 약 40번 | 25번 근처면 `loc_async`가 안 켜진 것 |

위치추정을 오프라인으로 다시 보려면 `docs/CAR_LOC_1205.md` 5절을 따라 하면 됩니다.

### 로그 올리기 (다른 PC에서 분석할 수 있게)
```bash
git add -f logs/run_1208_*_extracted
git commit -m "Car logs 12/08: <세션 요약>"
git push origin claude/1205-car-next
```

## 6. 문제가 생기면
| 증상 | 할 일 |
| --- | --- |
| 새 모델이 이상하게 달림 (같은 곳에서 반복해서 박음, 조향이 한쪽으로 쏠림) | `MODEL=preview_rma9`로 바꿔 같은 곳을 확인. RMA9도 같으면 차, 위치추정 쪽 문제 |
| 왼쪽 코너만 덜 꺾임 | 설정의 `steer_gain_left`가 1.0인지 확인 (RMA9 설정을 새 모델에 쓰면 이렇게 됨) |
| 위치가 튀거나 자주 무효 | `docs/CAR_LOC_1205.md` 4절 표대로 한 줄씩 꺼 보기 |
| 정책 주기, 지연이 이상함 | `loc_async: false` |
| 고장 4가 남 | 시각, 위치, 속도를 기록하고 로그를 올리기. 속도 명령 제한(감속 6 + jerk 40)은 12/04와 같으니 그대로 둠 |

## 7. 결과 기록 (주행 후 채워서 올려 주세요)
| 세션 (run_1208_HHMM) | 모델 | 방향 | 상한 | 랩 수 | 가장 빠른 랩 | 중앙값 | 벽 접촉 | 고장 4 | valid % | step ms | 메모 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1540 | next | 예선 | 6→8 | 7 | 16.31 s | 16.45 s | 0 | 0 | 95.9 | – | 정책 약 40 Hz |
| 1552 | next | 예선 | 8 | 1 | 16.23 s | – | 1 (기록 안 됨) | 0 (로그) | 96.9 | – | 헤어핀 출구 (0.26, −0.11) 뒤 0–5 s 안에 접촉, 충격으로 차 전원 꺼짐 → 마지막 몇 초 로그 손실 |
| 1601 | next | 예선 | 8 | 10 | **16.20 s** | 16.65 s | 0 | 0 | 96.2 | – | 184 s, 645 m |
| 1622 | rma9 | 예선 | 8 | 5 | 16.76 s | 16.90 s | 1 (96.6 s, 아래 직선 끝 왼쪽 코너 (15.7, −3.2), 늦게 꺾음) | 0 | 95.8 | – | 같은 날 새 모델(1601)보다 랩당 0.25–0.55 s 느림 |

VESC에서 바꾼 내용도 한 줄 적어 두면, 다음 학습 시뮬레이터에 반영할 때 씁니다.

12/08 VESC: SSH로 읽은 설정이 12/04 23:02와 바이트 단위로 같음(fw 4.2, PID 0.006 / 0.006 / 0.0002, Allow Braking 켜짐, 보호 설정 그대로, 모터 재측정 R 8.26 mΩ, L 0.83 µH, λ 0.934 mWb). 오늘 4세션 모두 고장 4 = 0 (로그 + VESC 자체 기록).
