# 12/13 (일) 밤: FOC 다시 측정한 뒤 확인 주행 (91번, 약 10분)

브랜치 **`claude/1205-car-next`** → `git pull` (빌드 없음). 모델 **91번** (`preview_race91`, 상한 8).

## 왜 하나
- 오늘 VESC 고장 (ABS_OVER_CURRENT) 은 전부 **3,000–6,000 ERPM (1–2 m/s) 에서 제동할 때, duty -0.95, 전류 -140 ~ -178 A** →
  센서 없는 모터 제어가 **저속에서 회전자 위치를 놓치는** 모양. 12/03에도 FOC 값이 안 맞아서 같은 고장 → 다시 측정 후 안정 (`vesc/README.md`).
- 오늘 저녁 **FOC 모터 측정 (Detect) 을 다시 함** (사용자, 22:50 무렵). 이 주행으로 고장 / 덜덜거림이 줄었는지 봅니다.
- 보호 설정 (전류 한계 +30 / -30 A, Absolute Max 80 A 등) 과 속도 PID (Kp 0.006 / Ki 0.006 / Kd 0.0002) 는 **그대로**.

## 순서
| # | 할 일 | 명령 |
| --- | --- | --- |
| 1 | 배터리 **완충 (16.0 V 이상)**, 메인 직선 정방향, 정지 출발 | – |
| 2 | **6랩** → `s` → `--finish` | `MODEL=preview_race91 tools/drive_session.sh` → 끝나면 `tools/drive_session.sh --finish` |
| 3 | (시간 되면) 3분 쉬고 **6랩** 더 → `--finish` | 같은 명령 |

- 헤어핀에서 거의 멈추거나 덜덜거려도 계속 (보려는 현상). 벽에 닿거나 VESC가 꺼지면 `s`.
- H2H 끔, 상한 그대로, 새 규칙 (`nobrake_below`) 은 **쓰지 않음** (꺼진 채로 있음).

## 새 FOC 값 기록 (읽기만)
아래 중 하나:
- 숫자를 그대로 알려 주기: **모터 R / L / 자속 (flux linkage) / observer gain / 전류 루프 Kp, Ki**
- 또는 설정 파일을 **읽기만** 해서 올리기 (`vesc/README.md`와 같은 방법):
```bash
vesc_tool_7.00 --offscreen --vescPort /dev/ttyACM0 --getMcConf vesc/vesc6_1213_foc_mcconf.xml
```
비교 기준 (12/04): **R 7.8 mΩ, L 0.88 µH, 자속 0.880 mWb, observer 1.29e9, 전류 Kp 0.0018 / Ki 15.6**. 값이 크게 다르면 그게 고장의 원인이었을 가능성이 큽니다.

## 주행 후 (PC에서)
```bash
git add -f logs/run_1213_2*_extracted vesc/vesc6_1213_foc_mcconf.xml 2>/dev/null
git commit -m "12/13 after FOC detect (91)" && git push origin claude/1205-car-next
```
분석: VESC 고장 횟수 (오늘 세션당 1–8번), 헤어핀 재출발 덜덜거림 (2.5 → 4 m/s 가속 시간: 좋은 날 0.32–0.38 s, 오늘 나쁜 세션 0.50–0.62 s), 랩마다 느려지는지.

## 참고: "2 m/s 아래 제동 금지" 규칙을 쓰지 않는 이유
시뮬에서 91번에 켜면 정상 그립은 거의 같음 (5랩 72.25 → 72.47 s, 16/16) 이지만 **그립이 낮을 때 완주 7/16 → 0/16** (감속이 필요할 때 못 해서 벽).
랩타임 / 강건성 손해가 있어서 쓰지 않음. 고장은 FOC 측정 + 124번 학습 (헤어핀에서 거의 멈추지 않게) 으로 잡습니다.
