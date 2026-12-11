# 12/11 맵 다시 따기: 다른 PC에서 이어서 하기

12/11 13:08 91번 첫 출발에서 위치추정이 깨졌습니다(코스 벽이 12/10 이후 또 바뀜). 그래서 맵 주행부터 다시 했습니다.
맵 주행 로그는 올려 두었고, 아래 순서대로 하면 새 맵 → 코스 → 레이스 라인 → 91 / 92번 설정까지 만들 수 있습니다.
순서는 12/10과 같습니다(`docs/RACE_DAY_1215.md`, `docs/CAR_RUN_1210_NEWMAP.md`).

## 올라간 로그
| 로그 | 내용 |
|---|---|
| `logs/run_1211_1308_extracted` | 91번, 12/10 맵. 7.3 s 만에 벽 접촉 (위치추정 깨짐) |
| **`logs/run_1211_1310_extracted`** | **맵 주행**: 28.4–199.9 s 한 구간, 325 m (약 5.6바퀴), **벽 접촉 없음, 멈춤 없음** |

## 1. 맵 만들기 (약 5–8분)
```bash
git checkout claude/1205-car-next && git pull
PY=~/venv/torch210/bin/python        # 이 PC에서는 ~/venv/f1tenth 일 수 있음
$PY tools/map_offline.py logs/run_1211_1310_extracted maps/run_1211_1310 --t0 29 --t1 199.5
```
- 확인: `maps/run_1211_1310/report.txt` 에서 "fell back to odom" 이 0 또는 아주 적고, 경로 보정(correction) 최대가 수 m 이하.
  `preview.png` 오른쪽 맵의 벽이 한 겹. (12/10 `run_1210_1528`: fall-back 0, 보정 중앙값 1.5 m / 최대 5.5 m)

## 2. 12/10 맵과 비교 (어디가 바뀌었나)
```bash
$PY tools/map_diff.py maps/run_1210_1528 maps/run_1211_1310 --out maps/run_1211_1310/map_diff_vs_1210.png --json maps/run_1211_1310/map_diff_vs_1210.json
```

## 3. 코스 파일
```bash
tools/map_session.sh --rebuild maps/run_1211_1310 Qualify1211          # 열린 틈이 있으면 --block=x0,y0,x1,y1
git checkout -- src/f1tenth_ros/f1tenth_stack/config/                 # 주의: --rebuild 가 모든 agent_preview*.yaml 의 course/map_dir 을 바꿈 -> 되돌림
```
- 확인: `src/f1tenth/installation/maps_real/Qualify1211_check.png` 흰 영역이 통로만, 폭이 0으로 떨어지는 곳 없음.

## 4. 레이스 라인 + 위치추정 표 + 시뮬 + 차 설정 (약 10분)
```bash
$PY tools/race_day.py Qualify1211 --map maps/run_1211_1310 --lines 1207 --base preview_race91 \
    --config_out src/f1tenth_ros/f1tenth_stack/config/agent_preview_race91.yaml
$PY tools/race_day.py Qualify1211 --map maps/run_1211_1310 --lines 1207 --base preview_race92 --steps config \
    --config_out src/f1tenth_ros/f1tenth_stack/config/agent_preview_race92.yaml
```
- 라인은 **1207 (코너 그립 7.0)**: 91 / 92번이 학습한 설정.
- `race_day/Qualify1211/report.md` 맨 위가 "Result: OK" 인지 확인.
- 설정 파일 이름을 그대로 덮어쓰면 차에서 `MODEL=preview_race91` / `preview_race92` 그대로 씁니다
  (덮어쓰지 않으려면 `--config_out` 을 다른 이름으로).
- 67번 비교용 `agent_preview_race_nojerk.yaml` 도 새 맵으로 쓰려면 course / map_dir 두 줄만 같은 값으로 바꾸면 됩니다.

## 5. 올리기
```bash
git add -f maps/run_1211_1310 src/f1tenth/installation/maps_real/Qualify1211* race_day/Qualify1211 \
          src/f1tenth_ros/f1tenth_stack/config/agent_preview_race9*.yaml
git commit -m "12/11 new map Qualify1211 (run_1211_1310), 1207 lines, configs race91 / race92" && git push origin claude/1205-car-next
```
그 뒤 차 PC에서 `MODEL=preview_race91 tools/drive_session.sh` (배포 포함) → `docs/CAR_RUN_1211.md` 순서대로 주행.
