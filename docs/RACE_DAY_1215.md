# 예선 당일 계획 (12/15)

> **12/11 갱신 (예선 당일에 이것부터 보세요)**
> - **예선 모델은 91번**입니다(`MODEL=preview_race91`, 12/11 실차 14.00 s, jerk 0). `race_day.py`에는 `--base preview_race91 --lines 1207`을 씁니다.
> - 12/10, 12/11 모두 하루 만에 벽이 옮겨졌습니다. **예선 날 아침 맵은 반드시 새로 땁니다.**
> - `race_day.py`의 시뮬 검사는 예전(12/08) 차 맞춤 시뮬입니다. 경고가 떠도 12/11 실차 맞춤 시뮬(`sim_eval_car1211`)로 다시 확인합니다(12/11 예: 경고 38 %, 실제 기준 16/16).
> - 맵 다시 따기 실제 순서와 명령은 `docs/CAR_RUN_1211_REMAP.md`(약 15–20분)를 보세요.
> - 배터리는 완충(16.0 V 이상)으로만 주행합니다. 결승 계획은 `docs/RACE_DAY_1217.md`에 있습니다.

작성 12/09 · 브랜치 `claude/1205-car-next` · 도구 `tools/race_day.py`, `tools/race_day_sim.py`, `tools/map_diff.py`

예선날 아침 10시에 코스 맵을 새로 따고, 오후 3시 대회 전까지 레이스라인과 차 설정을 새 맵에 맞춰 바꾸는 순서입니다.

- 코스는 12/02에 딴 맵(`maps/run_1202_1938`)과 비슷하지만 조금씩 다를 것으로 봅니다. 위치추정은 스캔이 맵 벽과 맞아야 유효가 되므로, 벽이 바뀌었으면 새 맵이 필요합니다.
- 새 맵은 좌표계가 달라서 맵만 바꿀 수 없습니다. 코스 파일, 레이스라인, 위치추정 표, 차 설정을 새 맵 기준으로 다시 만듭니다.
- 맵 주행과 코스 파일은 기존 `tools/map_session.sh`로 만듭니다. 그 뒤 단계는 `tools/race_day.py` 명령 하나로 돌고, 결과는 `race_day/<이름>/report.md`에 남습니다.

## 1. 일정표

| 시간 | 할 일 | 어디서 | 확인할 것 |
|---|---|---|---|
| 10:00–10:30 | 맵 주행 (2 m/s, 3바퀴 이상) | 차 | 벽에 안 닿고 3바퀴 |
| 10:30–11:00 | `map_session.sh --finish`: 맵, 코스 파일, expert 확인 | PC | 맵 벽이 한 겹, 통로만 흰색, expert 완주 |
| 11:00–11:30 | `race_day.py`: 레이스라인, 검사, 위치추정 표, 맵 비교, 시뮬, 차 설정 (리허설 9분) | PC | `report.md` 결과가 OK |
| 11:30–11:50 | 커밋, 푸시, 차에 배포 | PC → 차 | `MODEL=preview_race`로 노드가 뜸 |
| 11:50–13:30 | 실차 시험 주행 | 차 | 위치 유효 비율, 벽 접촉, 랩타임 |
| 13:30–14:30 | 판단, 필요하면 수정 | 같이 | 7절 표 |
| 14:30– | 설정 고정, 배터리·출발 준비 | 차 | 더 바꾸지 않음 |

## 2. 그 전에 해 둘 것 (12/10–12/14)

1. **최종 모델과 기준 설정 확정:** `race_day.py`는 `--base` 설정(기본 `agent_preview_rma_next.yaml`)을 복사해서 `course`와 `map_dir`만 바꿉니다. 대회에 쓸 모델의 설정 파일을 미리 만들어 두고 `--base`로 지정합니다.
2. **라인 설정 맞추기:** 모델이 학습한 라인과 같은 설정으로 만들어야 합니다. `--lines`를 주지 않으면 `--base` 설정의 `course` 파일 이름에서 읽습니다(`Qualify1202_l1205.npz` → 1205). 지금 차 모델(rma_main1205/20)은 1205, 지금 학습 중인 round 2 모델은 installation_1207 라인이라 1207입니다(코너 그립 7.0). 새 모델 설정을 만들 때 `course`를 그 모델의 라인 파일(`..._l1207.npz`)로 해 두면 자동으로 맞습니다. 이름에 `_lNNNN`이 없으면 스크립트가 멈추고 `--lines`를 달라고 합니다.
3. **리허설:** 실차 날(12/10, 12/12, 12/14 중) 지금 코스를 새로 따서 1~5단계를 처음부터 끝까지 해 보고 시간을 잽니다. 지금 맵이 바뀌었는지도 이때 같이 확인됩니다.
4. **PC 준비:** 지금 이 PC에서 하면 준비할 것이 없습니다. 다른 PC에서 하려면 9절대로 설치합니다.
5. **차 점검:** 배터리, 타이어(12/08 왼쪽 회전 언더스티어: 오른쪽 앞 타이어 확인), LiDAR 수평.

## 3. 맵 주행 (10:00–10:30)

```bash
tools/map_session.sh          # 탭 6개: bringup / TELEOP(s=정지, r=주행) / bag / status / cmd / agent
```

- **반드시 2 m/s로 땁니다.** 12/09 시험에서 12/08 실차 로그(8 m/s 주행)로 맵을 만들었더니 바퀴가 미끄러져 벽이 두 겹으로 찍혔습니다. 코스가 바뀌었는지도 판단할 수 없었습니다.
- **코스 위 직선 가운데에서 진행 방향으로 출발합니다.** 코스 밖 진입로에서 출발하면 궤적이 출발점으로 돌아오지 않아 `map_to_track.py`가 "the path never returns to its start"로 멈춥니다(12/09 시험에서 겪음). 이때는 진입로 구간을 `--t0`로 빼면 됩니다.
- 3바퀴 이상 돕니다. 같은 곳을 여러 번 지날수록 루프 클로저가 많아져 맵이 좋아집니다.
- 벽에 닿으면 `s` → 손으로 옮기기 → `r`. 손으로 옮긴 구간은 맵에서 빼는 게 좋습니다(`--t0 --t1`).

## 4. 맵과 코스 파일 (10:30–11:00)

```bash
tools/map_session.sh --finish Qualify1215                  # 이름은 영문·숫자만 (_ 없이)
tools/map_session.sh --finish Qualify1215 --t0 12 --t1 140 # 자율 주행 구간만 (eval.txt의 start/dur)
```

나오는 것: `maps/run_1215_HHMM/`(맵), `src/f1tenth/installation/maps_real/Qualify1215(_rev).npz`(코스), 시뮬 expert 확인.

확인 3가지 (`src/f1tenth/MAP_TOOL.md` 2절과 같음):

1. `maps/run_1215_HHMM/preview.png`: 오른쪽 맵의 벽이 한 겹인지 봅니다. `report.txt`에서 "fell back to odom"이 키프레임의 10 % 이하여야 합니다.
2. `maps_real/Qualify1215_check.png`: 흰 영역이 코스 통로만인지, 폭 그래프가 0으로 떨어지는 곳이 없는지 봅니다. 열린 곳이 붙으면 `--block`으로 막습니다.
   ```bash
   tools/map_session.sh --rebuild maps/run_1215_HHMM Qualify1215 --block=-10.5,4.75,-7,6.5
   ```
3. expert가 모든 상한, 양방향에서 완주하는지 봅니다.

## 5. race_day.py (11:00–11:30)

```bash
~/venv/f1tenth/bin/python tools/race_day.py Qualify1215 --map maps/run_1215_HHMM
#   옵션: --base <대회 모델 설정 이름, 기본 preview_rma_next>  --lines 1205|1207  --block x0,y0,x1,y1  --steps lines,check,...
```

| 단계 | 하는 일 | 시간 (12/09 시험) |
|---|---|---|
| track | 코스 파일이 없거나 `--block`/`--poses`를 줄 때만 `map_to_track.py` | 1 s |
| recenter | 중심선을 통로 가운데로 다시 맞춤(12/02 Qualify1202에 했던 `mintime_raceline.py --recenter`와 같은 처리, 최적화는 뺌) → `race_day/<이름>/course/`. 학습 세트의 Qualify1202가 이 처리를 거쳤고, 빼면 역방향 라인이 안 나옴 | 2 s |
| lines | MLTS 레이스라인 정/역. 벽 여유 0.35/0.30/0.25 m를 동시에 풀어 되는 것 중 가장 넓은 것 → `maps_real/<이름>_l<라인 설정>(_rev).npz`. 예전 라인으로 대신 쓰지 않음 | 약 5분 |
| check | MLTS 라인인지, 벽 여유, 차체 모서리 여유, 좌/우 최소 반경(차 최대 조향 반경 이상인지), 계획 랩타임, 라인 그림 `lines.png` | 수 초 |
| cache | 위치추정 표(`pf_glt_*.npz`, `nn_grid_125.npz`)를 PC에서 만들어 맵 폴더에 저장, 맵과 같이 커밋. 차가 시작할 때 만들지 않게 함 | 3–6 s |
| diff | 12/02 맵과 비교: 벽이 어디서 얼마나 바뀌었는지 `map_diff.png` | 수 초 |
| sim | 대회 모델을 학습 시뮬(CPU)에서 2랩씩, 새 라인과 예전 코스(학습 세트) 정/역 16번씩, 기본 차 시뮬과 12/08 차 맞춤 시뮬: 완주율, 첫 랩, 플라잉 랩. 새 코스와 예전 코스는 같은 잡음으로 짝지어 비교 | 약 4분 |
| config | `config/agent_preview_race.yaml` = `--base` 설정에서 `course`, `map_dir`만 바꾼 것 | 즉시 |

`race_day/Qualify1215/report.md` 맨 위에 "Result: OK" 또는 문제 목록이 나옵니다. 문제가 있으면 끝 코드가 1입니다.

볼 것:

- **map_diff.png:** 빨강(새 맵에만 있는 벽)과 파랑(예전 맵에만 있는 벽)이 코스 통로를 따라 길게 나오면 그 벽이 옮겨진 것입니다. 이때는 새 맵을 써야 합니다. 10 cm 이내 비율이 90 % 이상이고 큰 묶음이 없으면 같은 코스입니다.
- **lines.png:** 빨간 레이스라인이 통로 안에 있고 벽을 스치지 않는지 봅니다.
- **시뮬 표:** 새 라인을 예전 코스와 비교합니다. 완주율이 75 % 이상이고 예전 코스보다 15점 넘게 낮지 않아야 하며, 플라잉 랩이 0.5 s 넘게 느리지 않아야 합니다. 모델이 학습한 코스에서도 일부 실패하므로(8절) 100 %를 기준으로 하지 않습니다.

## 6. 커밋, 배포, 실차 시험 (11:30–13:30)

`report.md` 끝의 명령 그대로입니다.

```bash
git add maps/run_1215_HHMM src/f1tenth/installation/maps_real/Qualify1215* \
        src/f1tenth_ros/f1tenth_stack/config/agent_preview_race.yaml race_day/Qualify1215
git commit -m "race day: Qualify1215 map, <라인 설정> lines, preview_race config" && git push
MODEL=preview_race tools/drive_session.sh            # 푸시하고 차가 받아 감. 설정 파일만 바뀌면 빌드 필요 없음
MODEL=preview_race tools/drive_session.sh --loc      # 두 번째 터미널: 위치 확인 창
```

실차 시험 순서:

- [ ] agent 탭 시작 로그에 `[preview] particle filter` 줄과 새 코스 이름이 있는지
- [ ] 출발 위치에서 `--loc` 창이 OK인지
- [ ] 첫 세션은 설정에서 `speed_ramp_start: 6.0`으로 랩마다 6 → 7 → 8 (끝나면 `0.0`으로 되돌림)
- [ ] 다음 세션은 상한 8로 5–10랩
- [ ] 로그 확인: `eval.txt`의 위치 유효 비율(12/08 예전 맵 96 %), 위치를 잃은 곳, 벽 접촉, 랩타임(12/08 16.2–16.5 s)

## 7. 판단 (13:30–14:30)

| 상황 | 할 일 |
|---|---|
| 새 맵에서 유효 비율이 12/08 수준(약 96 %) 이상, 벽 접촉 없음 | 새 맵 확정 |
| 특정 구간에서 위치를 계속 잃음 | `map_diff.png`과 맵에서 그 구간 벽이 깨졌는지 확인. 깨졌으면 `--block` 또는 맵 다시 따기(3~6단계, 약 1시간) |
| 레이스라인이 벽을 스침, 시뮬 완주율이 예전 코스보다 크게 낮음 | `lines.png`, `sim_*.log` 확인. 코스 파일(4단계) 문제인지 먼저 봄 |
| 새 맵이 전체적으로 나쁘고 다시 딸 시간이 없음 | 예전 맵 설정으로 돌아감: `MODEL=<base 이름> tools/drive_session.sh`. 벽 변화가 작을 때만 의미 있음 |

14:30 이후에는 아무것도 바꾸지 않습니다.

## 8. 12/09 시험 결과 (이 PC)

### 12/02 맵으로 전체 리허설

12/02 맵(`maps/run_1202_1938`)을 새로 딴 맵인 것처럼 넣고 처음부터 끝까지 돌렸습니다. 지금 차 모델(rma_main1205/20)에 맞춰 `--lines 1205`로 돌렸고, 9분 17초 만에 "all OK"로 끝났습니다.

- **단계별 시간:**
  - track 1 s, recenter 2 s씩, check 수 초, cache 3 s, diff 수 초
  - lines 290 s: 역방향 0.35 m가 실패로 끝나는 데 걸린 시간입니다. 나머지 풀이는 10–75 s입니다.
  - sim 약 4분
- **라인 재현:**
  - `--lines 1205`로 만든 라인은 지금 차 설정의 `Qualify1202_l1205(_rev).npz`와 숫자 필드가 전부 같습니다. 벽 여유는 정 0.35 m, 역 0.30 m입니다.
  - `--lines 1207`로 만든 라인은 학습 세트 `installation_1207/maps_real/Qualify1202(_rev).npz`와 같습니다. 벽 여유는 정 0.35 m, 역 0.25 m이고, 계획 랩은 13.29 / 13.10 s입니다.
- **중심선 다시 맞추기가 필요한 이유:**
  - `map_to_track.py`가 만든 그대로의 코스로는 역방향 라인이 벽 여유 0.35/0.30/0.25 m에서 모두 실패했습니다(차체 모서리 0.07 m).
  - recenter를 거친 중심선은 학습 세트 중심선과 0.0 cm 차이로 같았습니다.
- **시뮬 (지금 차 모델, 1205 라인, 16번씩):**

| 시뮬 | 정방향: 완주율, 플라잉 랩 | 역방향: 완주율, 플라잉 랩 |
|---|---|---|
| 기본 차 | 88 %, 15.10 s | 100 %, 14.98 s |
| 12/08 차 맞춤 | 75 %, 16.77 s | 94 %, 16.16 s |

  - 12/08 실차는 정방향 중앙값 16.51 s, 최고 16.17 s였습니다.
  - 새 코스와 예전 코스가 같은 라인이라 결과도 똑같이 나왔습니다. 짝지은 비교가 맞게 동작한다는 뜻입니다.
  - 처음 한 배치에 섞어 돌렸을 때는 같은 라인인데도 88 % 대 100 %가 나왔습니다. 그래서 짝지은 비교로 바꿨습니다.

### 12/08 실차 로그(8 m/s)로 만든 맵

같은 코스를 12/08 경주 로그(run_1208_1601)로 다시 따 보았습니다. 이 맵으로는 코스가 바뀌었는지 판단할 수 없었습니다.

- **맵 품질:**
  - 빠른 주행이라 바퀴 오도메트리가 크게 틀어졌습니다. 루프 클로저 보정이 중앙값 8–10 m였습니다.
  - 헤어핀 쪽 벽이 두 겹으로 찍혔습니다.
- **코스 파일:**
  - 진입로에서 출발한 로그라 `map_to_track.py`가 처음에 멈췄습니다.
  - 진입로를 빼고 만든 코스는 통로 폭이 0인 곳이 생겼습니다. `race_day.py` track 단계가 이 경우를 문제로 잡습니다.
- **맵 비교:** `map_diff.py`는 두 맵의 회전과 이동을 자동으로 찾았습니다. 하지만 두 겹 벽 때문에 10 cm 이내 비율이 55 %에 그쳤습니다.

그래서 당일 맵은 2 m/s로 따야 합니다(3절).

## 9. 다른 PC에서 할 때

`race_day.py`는 세 체크아웃을 씁니다. 경로가 다르면 옵션으로 지정합니다.

| 무엇 | 기본 경로 | 옵션 | 준비 |
|---|---|---|---|
| 차 코드 (이 브랜치) | 이 저장소 | – | `git checkout claude/1205-car-next`, `~/venv/f1tenth` (map_session.sh와 같은 Python) |
| MLTS 레이스라인, recenter | `~/projects/raceline_ext/wt1201` (브랜치 `claude/1203-mlts-raceline`) | `--raceline_repo` | `git worktree add <경로> claude/1203-mlts-raceline` 후 그 안에서 `tools/setup_mlts_env.sh` → `~/venv/mlts` (`--mlts_py`) |
| 학습 시뮬 (sim 단계) | `~/projects/ad_rmasim` (브랜치 `claude/1205-rma-car-sim`) | `--train_repo`, `--train_py` | `tools/race_day_sim.py`를 그 체크아웃의 `src/f1tenth`에서 실행. 학습 환경과 `results/rma/9/backup/f1tenth.yaml`, `results/imitation/17init/sim2real`가 있어야 함. 없으면 `--steps track,recenter,lines,check,cache,diff,config`로 sim만 빼고 돌림 |
| 학습 세트 (비교 기준) | `~/projects/Autonomous-Driving-2026-codex-training/src/f1tenth/installation_1205`, `_1207` | 코드의 `LINESETS` | 없으면 비교 열만 빠짐 |
