# 12/17 (목) 결선 아침 체크리스트 — 맵 다시 따기 → 설정 → 확인 → 코드 고정 → 결선

작성 12/17 01:30 · 브랜치 `claude/1205-car-next` · 예전 계획(12/11 작성)은 git 기록에 있음 (`git log -p docs/RACE_DAY_1217.md`)
대회 15:30 (8강 10랩 → 4강·결승 20랩, 3판 2선승). **13:00 이후 설정·코드 안 바꿈.**

## 0. 어떤 설정으로 달리나
- **기준 설정(base) = 연구실 PC가 `docs/RUN_TODAY_1216.md` 맨 위 ★★★ 칸에 적어 둔 번호의 설정.** (지금 후보: 53번 = 675 + 빠른 출발 넘김 + H2H.
  아침까지 H2H v17 · 그립 보호 · 셰이퍼 v2 · 703 모델이 더해질 수 있음 → ★★★ 칸이 이기면 그것을 씀.)
  번호 → 설정 이름은 `tools/today.sh`의 `M[번호]` (예: 53 → `preview_race675g_finL_vgm_h2h_fastrel`).
- H2H는 **항상 켬 (active)**. 따라가기(trail) 위주, 추월은 확실할 때만 (H2H 설정 = 기준 설정의 `h2h_cfg` 그대로).
- 상한 8, 1207 라인, 긴 길(L) — 지름길 안 씀.

## 1. 맵 다시 따기 (10:00, 주행컴, 약 20분)
- [ ] 완충 팩. `tools/map_session.sh` → **2 m/s**로 **긴 길(L)** 3바퀴 이상 (코스 위 직선 가운데에서 진행 방향으로 출발).
- [ ] `tools/map_session.sh --finish Final1217L` (이름은 영문·숫자만, 수동으로 옮긴 구간은 `--t0 --t1`로 뺌).
- [ ] 확인: `maps/run_1217_HHMM/preview.png` 벽 한 겹 · `maps_real/Final1217L_check.png` 통로만 흰색 · expert 완주.
- [ ] 맵·코스 파일 커밋·푸시 → 연구실 PC에 알리기.

## 2a. (12/17 08:50 추가, 기본 경로) 새 벽만 바꾸기 — 모든 빌드, 레이스라인 그대로 (연구실 PC, 약 10분)
코스 모양이 같으면(벽·판이 조금 옮겨진 정도) 이것만 함. 레이스라인·구간 값·H2H 구간·재출발 창은 **레이스 좌표계**(maps/run_1216_1335)에
있으므로, 새 맵을 그 좌표계로 옮기고 벽만 바꿈 (12/16 17:50과 같은 방식: 옛 벽이면 PF가 직선에서 2 m 앞에 있었음 → 루프 충돌).
```bash
git pull --no-rebase
~/venv/f1tenth/bin/python tools/remap_race.py maps/run_1217_HHMM --name Final1217L --builds 77,78,79   # (80, 81 생기면 추가)
```
- 하는 일: align(새 맵 → 레이스 좌표계, 회전 탐색 + ICP) → `maps/run_1217_HHMM_r/` (레이스 좌표계 맵 + PF 표) →
  `maps_real/Final1217L_l1207(_rev).npz` (라인·중심선·폭은 Final1216L_l1207 그대로, 벽 = 새 맵: H2H 벽 / 시뮬 벽) →
  라인·통로 여유 확인 → 각 빌드 설정의 `course` / `map_dir` / `race_map_dir`를 새 파일로 (그 자리에서 바꿈) →
  빌드마다 실제 노드 솔로 시뮬 1번 (새 벽, 2랩).
- [ ] `race_day/Final1217L_remap/report.md` 맨 끝 **`Result: OK`**. 확인할 숫자: align `new within 10 cm` 70 % 이상(보통 85-95 %),
      `race line ... new min` 0.20 m 이상, 빌드마다 `crash False, contact False`, 랩타임이 옛 벽과 비슷.
- [ ] `remap.png`: 회색(새 벽)과 주황(옛 벽)이 겹치는지, 빨간 라인이 통로 안인지.
- [ ] PROBLEM이면: align 실패 → `python3 tools/map_diff.py maps/run_1216_1335 maps/run_1217_HHMM`로 그림 확인 /
      라인이 벽에 0.20 m 미만 또는 통로가 0.30 m 넘게 바뀜 → 2. (race_day.py, `--map maps/run_1217_HHMM_r`)로 새 라인.
- [ ] 커밋·푸시 (report.md 끝의 git 명령) → 주행컴 `tools/today.sh setup` → loc_gui 창에 새 맵이 보이는지.

## 2. 설정 만들기 (연구실 PC, 약 10분) — 코스 모양이 바뀌었을 때만 (2a가 PROBLEM)
```bash
git pull --no-rebase
~/venv/f1tenth/bin/python tools/race_day.py Final1217L --map maps/run_1217_HHMM \
    --base preview_<★★★ 칸의 설정 이름> --lines 1207
```
- 만드는 것: `config/agent_preview_race.yaml` = 기준 설정을 **그대로** 복사하고 바꾸는 것은 `course`, `map_dir`, **`race_map_dir`(새 맵)**,
  레이스라인 위치로 정한 구간 값들(H2H trail 구간, 헤어핀·구간 규칙 창, H2H `ot_sectors`)을 새 라인 위치로 옮긴 것뿐.
- [ ] `race_day/Final1217L/report.md` 맨 위 `base config` 항목이 ★★★ 칸의 설정인지 확인 (만든 설정 파일 첫 줄에도 `from agent_<base>.yaml`).
- [ ] **확인 표** (report.md `### Verification`): map_dir = race_map_dir = 새 맵, 경로 모두 yes, 격자 같음, 구간 값이 모두 옮겨졌는지, `PROBLEM` 줄 0개. 라인이 거꾸로 / 라인 거리 중앙값 > 0.5 m / 파일 없음이면 **쓰지 않고 멈춤** → 원인 고치고 다시.
- [ ] `race_day/Final1217L/report.md` "Result: OK", `lines.png` 라인이 통로 안, `map_diff.png`로 벽 바뀐 곳 확인.
- [ ] 주의: 맵 좌표가 0.8 m 미만으로 어긋난 것은 확인 표가 못 잡음 → `map_diff.png`로 봄.
- [ ] 커밋·푸시 (report.md 끝의 git 명령 그대로).

## 3. 확인 주행 (주행컴, 11:00–12:30)
- [ ] `tools/today.sh setup` (pull + 차 배포 + 빌드). **먹스 빌드 오류면 멈춤** (주행하지 말고 알리기).
- [ ] `tools/today.sh race` (= `MODEL=preview_race`). 시작 로그 확인:
  - `[h2h] 이 설정은 H2H 켜짐 (active)` · `[model] RMA ... TorchScript`
  - **bringup 탭 `[watchdog] agent_config '...agent_preview_race.yaml': RACE MODE`** (`NOT race mode`면 멈추고 알리기)
  - `[speed] VESC BRAKE SHAPER v2` 줄
  - `[ready] OK to release` 뒤에 `r` (노드 켠 뒤 약 35초. 그 전에는 차 컴퓨터 CPU가 바빠 위치 계산·명령이 느림 → 첫 헤어핀에서 손해,
    P39 0135는 0.8초. 연습 중 노드를 다시 켜서 출발할 때마다 같음)
- [ ] 제자리 출발 5랩, 손대지 않음. 볼 것: 위치 유효 95 % 이상, 랩타임(★★★ 칸 기준 주행과 비슷), VESC 꺼짐 0, 벽 접촉 0.
- [ ] 재출발 1번: 달리는 차를 잡아 세움 → 들어서 라인 위에 내려놓기 → 저절로 다시 출발하는지 (대회 규칙: `r` 한 번 뒤로는 손 안 댐).
- [ ] `tools/today.sh end` → `tools/today.sh upload` → 연구실 PC 확인 기다림.

## 4. 코드 고정 (13:00, 주행컴)
- [ ] 마지막 확인 주행이 깨끗하면: `git status`가 깨끗한지 보고 **`tools/today.sh freeze`** → `[freeze] 결선 코드 고정: <SHA>` 줄을 메모.
- 고정 뒤에는 `today.sh race` / `setup` / `deploy_car.sh`가 **git pull·push를 하지 않고**, 차에는 SSH로 정확히 이 커밋만 보냄.
  `src/`·`tools/`가 고정 커밋과 다르면 시작을 거부함. `upload`는 `claude/1217-race-logs` 브랜치로만 올림.
- 풀기(정말 필요할 때만, 연구실 PC와 합의): `tools/today.sh unfreeze`.

## 5. 경기마다 (15:30~)
- [ ] 완충 팩 (16.4 V 이상, 판마다 교체). 모터 온도 손으로 확인.
- [ ] **출발 신호 40초 전까지** `tools/today.sh race`로 노드를 켬 → 시작 로그 4줄(3번과 같음) 확인.
- [ ] 그리드에 놓기: 라인 위 ±3 cm·±2°, 핸들 중앙. 차를 잡고 **`[ready] OK to release` 줄을 기다림** (첫 명령 뒤 약 35초:
      위치 계산 12 Hz 이상·명령 35 Hz 이상이 5초 연속이면 나옴).
- [ ] 출발 신호에 `r` **한 번** (`[ready]`가 나온 뒤에만). 60초 안에 안 나오면 마지막 `[ready] PF x Hz, cmd y Hz ...` 줄을 메모하고 그냥 `r`.
      (P39 세 주행 모두 노드 켜고 1~8초 만에 `r` → CPU가 바쁜 동안 출발, 0135는 첫 헤어핀에서 0.8초 손해)
- [ ] 충돌 뒤에는 마샬이 내려놓고 차가 스스로 다시 출발 (키보드 안 만짐). 판이 끝나면 `s` → `tools/today.sh end`.
- 노드는 랩 수를 세서 멈추지 않음: 5·10·20랩 뒤에도 심판이 멈출 때까지 그대로 달림 (`s`로 세움).
- 문제가 생기면 고치지 말고 기록: 시간, 랩, 증상. 고정 코드 그대로 다음 판.
