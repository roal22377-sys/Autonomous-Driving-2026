# VESC 모터 값을 12/08 (고장 0인 날) 설정으로 되돌리기 — 약 5분

## 왜
- 12/08 4세션 고장 0: 그날 VESC 설정 = **12/04 23:02 읽은 값과 바이트 단위로 같음** (`docs/CAR_RUN_1208.md`, 파일 `vesc/vesc_car_1204_2302_mcconf.bin`).
- 12/13 밤 FOC 재측정 두 번이 몇 분 사이 크게 다름 (자속 0.870 → 0.993 mWb, +14 %) → 측정이 흔들림. 1차 측정 값으로도 같은 헤어핀에서 고장 2번.
- 그래서 **검증된 12/08 값으로 되돌립니다.** 보호 설정 (전류 한계 ±30 A, 배터리 +60 / -20 A, Absolute Max 80 A, 배터리 차단) 은 **건드리지 않습니다.**

## 넣을 값 (VESC Tool → Motor Settings → FOC → General)
| 항목 | 12/08 값 | 지금 (22:23 2차 측정) |
| --- | --- | --- |
| Motor Resistance (R) | **8.26 mΩ** (0.00826 Ω) | 8.67 mΩ |
| Motor Inductance (L) | **0.83 µH** (0.00000083 H) | 0.88 µH |
| Motor Flux Linkage (λ) | **0.934 mWb** (0.000934 Wb) | 0.993 mWb |
| Observer Gain | **1.15e9** (VESC Tool에서 "x1M" 단위면 **1150**) | 1.01e9 |
| Current Controller Kp | **0.0017** | 0.0018 |
| Current Controller Ki | **16.52** | 17.34 |

## 순서 (VESC Tool, USB로 VESC 연결)
1. VESC Tool 실행 → **Connect** (USB).
2. 먼저 **Read Motor Configuration** (위쪽 "M" 아래 화살표 = 읽기) 로 지금 값 불러오기.
3. 왼쪽 **Motor Settings → FOC → General** 탭에서 위 표의 6개 값만 바꾸기.
   - 단위 표시를 꼭 확인 (mΩ / Ω, µH / H, mWb / Wb, observer x1M).
   - **"Calculate" / "Detect" 버튼은 누르지 않기** (다시 측정하면 값이 또 바뀜).
4. **Write Motor Configuration** (위쪽 "M" 위 화살표 = 쓰기).
5. 다시 **Read Motor Configuration** → 6개 값이 들어갔는지 확인.
6. (기록) **File → Save Motor Configuration XML** → `vesc/vesc6_1213_restore1208_mcconf.xml` 로 저장해서 올리기.
7. Motor Settings의 **Current 탭 (Motor Current Max / Min, Absolute Max)** 은 **보기만 하고 바꾸지 않기**: +30 / -30 A, 80 A 그대로인지만 확인.

## 확인 (차에서, 선택)
차에 VESC USB를 다시 꽂은 뒤 읽기만:
```bash
python3 tools/vesc_getconf_raw.py            # /tmp/vesc_mcconf.bin 등으로 저장 (읽기만)
cmp /tmp/vesc_mcconf.bin vesc/vesc_car_1204_2302_mcconf.bin && echo "12/08 설정과 같음"
```
- 다르게 나와도 FOC General 6개 값이 맞으면 괜찮습니다 (다른 칸의 사소한 차이일 수 있음). 그때는 두 파일을 올려 주시면 제가 비교합니다
  (`tools/vesc_decode_conf.py vesc/vesc6_1204_2138_mcconf.xml <bin> foc_motor_r foc_motor_l foc_motor_flux_linkage foc_observer_gain`).

## 그다음 주행 (내일)
91번 5랩: VESC 고장 수와 헤어핀 재출발 덜덜거림을 오늘 (세션당 1–8번) 과 비교 → 그 뒤 124번 비교 (`docs/CAR_RUN_1214.md`, 내일 아침에 올림).
