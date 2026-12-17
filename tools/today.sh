#!/bin/bash
# 12/16 (Wed) car test, run on the driving PC. See docs/RUN_TODAY_1216.md
#   tools/today.sh            list of the steps
#   tools/today.sh setup      once: git pull + deploy + build on the car
#   tools/today.sh 1 ... 59   start that run (tools/drive_session.sh with the right config)
#   tools/today.sh end        stop, fetch the log, analysis      (after EVERY run)
#   tools/today.sh upload     push all of today's logs to GitHub
#   tools/today.sh freeze     (12/17) 결선 코드 고정 (이후 pull/push 안 함, 차에 이 커밋만) / unfreeze 풀기
#   tools/today.sh race       (12/17) 결선 설정 agent_preview_race.yaml 로 주행 (= 90번, docs/RACE_DAY_1217.md)
set -e
cd "$(dirname "${BASH_SOURCE[0]}")/.."
unset H2H H2H_CFG H2H_ENC      # the configs already switch H2H on; H2H=active would load the old overtaking settings
N=(x "407 긴 길 5랩" "437 긴 길 5랩" "407 긴 길 5랩 (반복)" "437 긴 길 5랩 (반복)" "437 H2H 켜고 앞차 없이 5랩" "437 H2H 5 m/s, 세운 상자 -> 끄는 상자" "437 H2H 8 m/s, 끄는 상자" "437 결선 리허설 10랩 + 재배치"
   "지름길 0.6배, 통로 3회" "지름길 0.8배, 통로 3회" "지름길 1.0배, 통로 3회 이상" "예비: 198 긴 길" "선택: 445 긴 길 5랩 (4번까지 깨끗할 때만)" "502 긴 길 5랩 (낮은 접지력에 강한 새 모델)" "601 긴 길 5랩 (오늘 오후 주행에 맞춘 새 물리로 학습, 추천)" "601 H2H 켜고 앞차 없이 5랩" "레이스 모드 손 시험 (601 H2H 3 m/s, 바퀴 띄우고 -> 직선)" "622 H2H 5 m/s, 세운 상자 -> 끄는 상자" "622 H2H 8 m/s, 끄는 상자" "622 결선 리허설 10랩 + 재배치" "615 긴 길 5랩 (601보다 시뮬에서 한 바퀴 0.25초 빠름)" "615 H2H 켜고 앞차 없이 5랩" "622 긴 길 5랩 (가장 새 모델 38M, 실차 코드 시험 0/8 10.35초)" "622 H2H 켜고 앞차 없이 5랩 (레이스 모드)" "638 H2H 결선 연습 10랩 (5090 H2H 강화 모델, RUN_TODAY에 시뮬 통과 표시가 있을 때만)" "(선택, A/B) 622 H2H 제동 보호 끔 10랩 — 24번과 같은 배터리 상태에서 비교" "645 새 라인(cx178) 10랩 장애물 없이 — 랩타임 후보, 24번(622)과 번갈아" "후보 228 (622 + 헤어핀 꼭짓점 속도 보상) 5랩 장애물 없이 — 24번과 번갈아, 구간 비교" "후보 hpa: 622 + 헤어핀 하드코딩 꼭짓점 2.15 m/s 5랩 — 24번 3랩 뒤" "후보 hpb: 622 + 헤어핀 하드코딩 꼭짓점 2.30 m/s 5랩 — hpa가 깨끗하고 빨라질 때만" "후보 651 (5090, 새 라인 cx178 계속 학습) 5랩 장애물 없이 — 24번과 번갈아")
M=(x race407g_finL_vg race437g_finL_vg race407g_finL_vg race437g_finL_vg race437g_finL_vgm_h2h race437g_finL_vgm_h2h_cap5 race437g_finL_vgm_h2h race437g_finL_vgm_h2h
   race437g_finS_ptkcar race437g_finS_ptkcar_vs08 race437g_finS_ptkcar_vs10 race198g_finL_vg race445g_finL_vg race502g_finL_vg race601g_finL_vg race601g_finL_vgm_h2h race601g_finL_vgm_h2h_racetest race622g_finL_vgm_h2h_cap5 race622g_finL_vgm_h2h race622g_finL_vgm_h2h race615g_finL_vg race615g_finL_vgm_h2h race622g_finL_vg race622g_finL_vgm_h2h race638g_finL_vgm_h2h race622g_finL_vgm_h2h_g0 race645g_cx178_vgm_h2h race7228g_finL_vgm_h2h race622g_finL_vgm_h2h_hpa race622g_finL_vgm_h2h_hpb race651g_cx178_vgm_h2h)
# (12/16 23:30) runs 32+ : one line each (N[i] / M[i]) so parallel additions do not conflict. 32-34 S2/loop/launch rules, 35 shortcut (agents add their own lines).
N[32]="675 + S2 보정 5랩 (S2 바닥 s14.15~14.75에서만 속도 명령 최대 +0.15 m/s, 1.75까지; 37번 기록과 비교)"; M[32]=race675g_finL_vgm_h2h_s2trim
N[33]="675 + 루프 진입 감속 5랩 (s27.6~30.5 속도 요청 최대 -0.15 m/s, 조향 그대로; 루프 바깥 벽 간격용)"; M[33]=race675g_finL_vgm_h2h_looptrim
N[34]="675 + 출발 헛돎 시험 (첫 출발만 0.2초 2.0 m/s 뒤 +6 m/s^2; 37번과 번갈아 출발 3번 이상)"; M[34]=race675g_finL_vgm_h2h_launch
N[38]="675 + S2 조향 미리 넣기 15 ms, 한 주행 안에서 기준/끔/켬/켬/끔 (s20 직선에서 바뀜; 다음 세트는 44번)"; M[38]=race675g_finL_vgm_h2h_lead15
N[39]="675 + S2 조향 미리 넣기 25 ms, 기준/끔/켬/켬/끔 (다음 세트는 45번)"; M[39]=race675g_finL_vgm_h2h_lead25
N[40]="675 + S2 바닥 속도 단계 상승 C (s14.15~15.05 최대 +0.25 m/s, s14 방향 좋을 때만), 기준/끔/켬/켬/끔 (다음 세트는 46번)"; M[40]=race675g_finL_vgm_h2h_s2c
N[41]="675 + 출발 슬립 제한 B (첫 출발만, 34번보다 강함; 37번과 번갈아 출발 3번씩)"; M[41]=race675g_finL_vgm_h2h_launchb
N[44]="38번 순서 반대 (기준/켬/끔/끔/켬)"; M[44]=race675g_finL_vgm_h2h_lead15_baab
N[45]="39번 순서 반대 (기준/켬/끔/끔/켬)"; M[45]=race675g_finL_vgm_h2h_lead25_baab
N[46]="40번 순서 반대 (기준/켬/끔/끔/켬)"; M[46]=race675g_finL_vgm_h2h_s2c_baab
N[36]="674@100M 긴 길 5랩 (622 + H2H·재배치·정지 강건화 학습, 시뮬 5랩 52.33 = 622 수준)"; M[36]=race674g_finL_vgm_h2h
N[37]="675@50M 긴 길 5랩 (622 + 혼자 주행 재배치·정지 강건화 학습, 시뮬 5랩 52.25)"; M[37]=race675g_finL_vgm_h2h
N[42]="675 + 헤어핀 H 5랩, 한 주행 안 A/B -ABBA (1랩 기준, 2~5랩 규칙 뺌/넣음/넣음/뺌 (H2H는 항상 켜짐); 켬: s7.15~9.15 속도 명령에 최대 +0.20 m/s 더함, 조향은 정책 그대로)"; M[42]=race675g_finL_vgm_h2h_hph
N[43]="675 + 헤어핀 V 5랩, -ABBA (켬: s6.2~9.85 속도 명령을 V 표 쪽으로 최대 +-0.25 m/s, 최저점 s8.95, 탈출은 올리기만; 조향 그대로)"; M[43]=race675g_finL_vgm_h2h_hpv
N[47]="675 + 헤어핀+S 통째 제어기 표 C (적응용, H2H 켬): s4~17.5 조향·속도를 실차 기준표로 직접; 1랩 675, 2·3랩 제어기 0.85배, 4·5랩 1.0배 — 바퀴마다 [hsc] pass 줄 확인"; M[47]=race675g_finL_vgm_h2h_hsc1
N[48]="675 + 헤어핀+S 통째 제어기 표 A (빠른 쪽, 구간 3.93초 목표), -ABBA (3·4랩 제어기 1.0배) — 47이 깨끗할 때만"; M[48]=race675g_finL_vgm_h2h_hsc2
N[49]="675 + 구간 바닥 속도 Z 0.85, -ABBA (켬: s6.5~16.5 속도 명령이 레이스라인 속도의 85 % 아래로 안 떨어지게 최대 +0.40 m/s, 올리기만; 조향 정책; 바깥 10 cm·방향 15°·벽 20 cm면 해제)"; M[49]=race675g_finL_vgm_h2h_zf85
N[50]="675 + 구간 바닥 속도 Z 0.75, -ABBA (49번보다 약하게: 레이스라인 속도의 75 %)"; M[50]=race675g_finL_vgm_h2h_zf75
N[53]="675 + 빠른 출발 넘김 (fast release, H2H 켬): r 누르면 mux가 곧바로 에이전트로 넘김 (0.2초 기다림 없음). 37번과 같은 정책·규칙. 먼저 바퀴 띄우고 s/r 10번"; M[53]=race675g_finL_vgm_h2h_fastrel
N[54]="53 + 출발 슬립 제한 약하게 (첫 출발만: launch_hold_t 0.45, 바퀴+0.42; r에서 무장, 로그 [launch]/[rule] launch_test 확인), 53번과 번갈아 출발 3번씩"; M[54]=race675g_finL_vgm_h2h_fastrel_lb2
N[51]="BC-1 7675 = 675을 오늘 실차 최고 헤어핀+S 통과로 모방 미세조정 (H2H 켬) 5랩: 헤어핀 진입 s6.3~8.6 속도 명령 +0.07~0.12, S2 바닥 s13.5~15.5 +0.05~0.09 m/s, 조향·S1·나머지 = 675; 37번 2312 기록과 비교"; M[51]=race7675g_finL_vgm_h2h
N[52]="BC-2 7676 = BC-1 + 기준표 A 쪽 헤어핀 진입 올리기 (H2H 켬) 5랩: 헤어핀 진입 +0.13~0.14, S2 바닥 +0.08~0.10 m/s; 51번이 깨끗할 때만"; M[52]=race7676g_finL_vgm_h2h
N[55]="53 + 그립 보호 켬 (grip_guard 2): 풀조향에서 가속 요청만 막음 (바퀴 속도 +0.1 아래로는 안 내림 = 브레이크 안 씀) — S1 오른쪽 탈출 2.8 / 왼쪽 되감기 3.1 / 재출발·멈춤(VESC 꺼짐 등) 뒤 첫 출발 명령부터 2.5 m/s (02:30, 0139 S1 벽); 위치 놓침 규칙 T는 끔; 서 있을 때 위치 나이 예외; 로그 [grip] CUT 확인, 53번(그림자 기록만)과 비교"; M[55]=race675g_finL_vgm_h2h_fastrel_grip
N[56]="5090 새 모델 703@25M (674 계열 -> 헤어핀~S 학습 -> H2H 학습) + 53과 같은 설정 (빠른 출발, H2H 켬). [빌드] 01:45 혼자 주행 확인용 5랩, 53과 비교. 이 PC 점검: 혼자 8/8 깨끗, 따라가기 4번 중 1번 S2 출구 충돌 (앞차 멀어진 직후, 675도 같은 유형) -> 결선 채택은 v17 수정 뒤"
N[58]="53 + 그립 보호 켬 (R 오른쪽 S1 탈출 / L / H 섰다가 출발 2초, 바퀴 1.0부터) - 55에서 정지 중 위치 판정 완화(loc_still)만 뺀 것. 5랩 + 재출발 시험"
N[59]="5090 새 모델 722@49M (710 = 헤어핀~S 빠름 + 루프를 675처럼 고침) + 53과 같은 설정. 이 PC 실제 노드: 8/8 깨끗, 랩 10.10 (675 10.32), 루프 진입 675와 같음. 혼자 5랩, 53과 비교"
M[56]=race703g_finL_vgm_h2h_fastrel
N[57]="53 + 감속 폭 0.3 유지 (step_keep, Codex r192 C4): VESC 셰이퍼가 감속 시작 0.3초 뒤에도 메시지당 0.3 m/s 넘게 안 떨어뜨림 (P38 0024 t123.09 꺼짐: 2.23->1.78->1.51). 나머지 53과 같음. 5랩, 53과 번갈아 비교 (랩, VESC 꺼짐)"; M[57]=race675g_finL_vgm_h2h_fastrel_vstep
N[90]="결선 (race): 오늘 아침 맵으로 race_day.py가 만든 agent_preview_race.yaml (기준 설정 = RUN_TODAY ★★★ 칸의 번호). tools/today.sh race 와 같음"; M[90]=race
M[58]=race675g_finL_vgm_h2h_fastrel_grip2
M[59]=race722g_finL_vgm_h2h_fastrel
N[60]="53 + 헤어핀 정점 '일찍·부드럽게 가속' (정점 s 8.2~9.6 명령 >= 1.6 m/s, s 8.8~11.2 보내는 명령 오름 <= 5 m/s^2) - 혼자 주행(H2H 제한·재출발·정지 2초 안 아닐 때)만. 로그 [rule] apex floor. 53과 A/B"; M[60]=race675g_finL_vgm_h2h_fastrel_apex
N[61]="53 + H2H v17a (따라가기만, 추월 안 함): 유령 물체 지우기(see 3번), 놓친 앞차 1.5초 기억, 직선 조향 고정, 서 있는 상자 앞 출발 킥 없음, 위치 끊김 때 cap 유지, 재출발 위치 4초/8초 완화. 혼자 랩은 53과 같음(시뮬 짝 비교 +0.001초/랩). 상자 시험 → 5랩 레이스"
M[61]=race675g_finL_vgm_h2h_fastrel_v17a
N[62]="53 + VESC 셰이퍼 v2 (vesc_shape_v2: 감속 중 가짜 재시작 없앰, 정지 뒤 출발 계단 없앰, 메시지 간격 0.10초까지 정상 감속률) + 바퀴 튐 감지 그림자 (slip_shape 1, 로그만). 53과의 차이는 이 둘뿐. 차 로그 재생 vs 53: 0130/0236 바뀐 명령 0/7개 (+0.01~0.05 m/s 덜 깊게), 0358 1랩 헤어핀 진입에서 요청보다 +1.27 m/s 붙잡던 것 없앰. 로그에서 grep '\[slip\]'"
M[62]=race675g_finL_vgm_h2h_fastrel_slip
N[64]="61 + 앞차 추적 고침 v17f (H2H만): 급정지하는 앞차 속도 빨리 확인, 루프에서 놓친 앞차 3초·10 m 기억, 섰다 다시 가는 앞차를 바로 움직이는 차로. 시뮬 앞차 급정지 16번 접촉 4 (모두 0.4 m/s 아래, 61은 6번 최대 1.5 m/s). 혼자 랩·서 있는 상자는 61과 같음. 상자 시험 → 5랩 레이스"
M[64]=race675g_finL_vgm_h2h_fastrel_v17f
N[63]="5090 새 모델 730@49M (722 계열 + 루프 안쪽 제한) + 53과 같은 설정. 이 PC 실제 노드 8/8, 랩 9.96 (675 10.32), 헤어핀~S 3.975 (675 4.300), 루프 675와 같음. 5090 시뮬 63/64, 5랩 50.66 (675 52.29)"
M[63]=race730g_finL_vgm_h2h_fastrel
N[65]="53 + 출발 게이트: r 출발 때 위치가 1번이라도 끊기면 1.0초 연속 정상일 때까지 0 (0358 첫 명령 7.18/6.88 m/s 막음), 재출발은 붙잡지 않고 재출발 상한만, 헤어핀 진입 s 4.5~8.0에서 위치 불안정하면 속도 안 올림. 재생: 0130/0236/0352 변화 0. + VESC 셰이퍼 v2 (62와 같음). 출발 게이트 위치 나이 0.35초 (0.2는 0130에서 서 있을 때 정상 나이(중앙 0.13, 최대 0.25초)에 걸려 출발을 최대 1초 늦출 수 있음)"
M[65]=race675g_finL_vgm_h2h_fastrel_sg
N[67]="65 + 5090 빠른 모델 738@49M (모델만 다름). 시뮬 랩 9.875 vs 675 10.32, 5090 5랩 50.40. 실차 처음. 부모 730은 실차 최고 9.72였지만 1랩 헤어핀·루프 안쪽 벽 충돌"
M[67]=race738g_finL_vgm_h2h_fastrel_sg
N[66]="빌드 66 (경주 후보) = 65 + 재시작(박은 자리 주변만, 반시계만 보고 0.5~3초 안에 위치 잡음, 약한 출발, 벽 보호, 벽 막힘 2초 뒤 탈출) + H2H v18(속도만 맞춰 따라감, 조향 안 건드림, 움직이던 앞차 앞에서 0 정지 안 함) + 출발 앞 확인: 밀린 꼬깔/벽은 최대 2초만 기다림(이전 15초), 사람·차 같은 물체는 그대로 기다림"
M[66]=race675g_finL_vgm_h2h_fastrel_b66
N[68]="66 + 5090 빠른 모델 738@49M (모델만 다름, 67과 같은 모델). 실차 미검증"
M[68]=race675g_finL_vgm_h2h_fastrel_b66_738
N[69]="66b = 66 + H2H 나란히 금지 (움직이는 차가 옆 1.4 m 안에 있고 따라잡을 때는 옆에 나란히 서지 않고 그 차 속도 - 0.3으로 물러나서 따라감; P43 루프 입구 충돌 2 대책) + Stanley 조향 반납 조건 (TRAIL 뒤 조향을 라인 위·정렬일 때만 정책에 돌려주고, 돌려준 뒤 속도는 2.5 m/s^2로만 올림; 66은 1초 뒤 무조건 반납). 혼자 랩은 66과 같음"
M[69]=race675g_finL_vgm_h2h_fastrel_b66b
N[70]="70 = 66b + 준비 10초 이내 (모델 미리 로드, 30초 고정 대기 없앰) + H2H cap 램프 (상자/차를 보고 속도 제한이 걸릴 때 VESC 명령을 계단 없이 낮춤: 3 m/s 이상은 한 번에 0.7~1.0 이하, 그 아래는 3 m/s^2; 바퀴 1.5 m/s 이상에서는 0 대신 1.0 m/s로 브레이크; P44 VESC 꺼짐 5건 대책) + 출발 지연 수정 (서 있는 동안 위치 나이 때문에 lost 처리 안 함) + 상자 정지 곡선 + 유령 cap 줄임 (H2H 먼 시야 11 m 끔, 8 m로). 혼자 랩은 66b와 같아야 함"
M[70]=race675g_finL_vgm_h2h_fastrel_b70
N[71]="69 + 5090 랩타임 후보 755@49M (675에 738의 헤어핀~S만 학습시킨 모델, 나머지는 675 그대로; 5090 시뮬 5랩 51.74 vs 675 52.27). 실차 처음"
M[71]=race755g_finL_vgm_h2h_fastrel_b66b
N[72]="69 + 5090 랩타임 후보 753@49M (안전판 7xx 계열, 루프 안쪽 제한 학습; 5090 시뮬 50.94, 스트레스 64/64). 실차 처음 (738은 시뮬만 빨랐음)"
M[72]=race753g_finL_vgm_h2h_fastrel_b66b
N[73]="70 + 5090 랩타임 후보 755@49M (71의 모델을 70 빌드에 올린 것: H2H cap 램프, 준비 10초, 출발 지연 수정, 유령 cap 줄임 포함)"
M[73]=race675g_finL_vgm_h2h_fastrel_b70_755
N[74]="70 + H2H 옆 래치 유령 막기 (확정된 차 크기 물체를 0.5초 이상 봤을 때만 옆 래치, 1 m 넘게 앞에서 시야에서 사라지면 바로 풀기; P45 0615 바닥 유령 cap 3.0 4.4초 대책). 혼자 랩은 70과 같아야 함"
M[74]=race675g_finL_vgm_h2h_fastrel_b74
N[75]="74 + 5090 랩타임 후보 755@49M (73과 같은 모델)"
M[75]=race675g_finL_vgm_h2h_fastrel_b74_755
N[76]="74 + 5090 새 랩타임 후보 767@38M (755 계열: 헤어핀~S 755보다 0.08초 빠름(시뮬 짝 비교), 랩 갈수록 느려지는 문제 대응 학습, 루프 조향 검사 통과). 실차 처음"
M[76]=race675g_finL_vgm_h2h_fastrel_b74_767
N[77]="76 + H2H 유령 수정 (같은 자리 3번 이상 꽉 찬 물체 / 확정된 차에만 감속, 루프 속도 묶임 해제) + 출발 grid 고침 (클릭이 항상 이김)"
M[77]=race675g_finL_vgm_h2h_fastrel_b77
N[78]="77 + 출발 대기 줄임: r 출발 때 앞 물체/벽 대기 최대 1초 (전에는 15초/2초), 위치가 2초 안에 맞았으면 위치 대기 최대 1초 (전에는 10초). 충돌 뒤 재출발은 77과 같음"
M[78]=race675g_finL_vgm_h2h_fastrel_b78
N[79]="77과 똑같은 노드 + 모델 755 (77 vs 79 = 모델만 다른 공정 비교)"
M[79]=race675g_finL_vgm_h2h_fastrel_b77_755
N[80]="78 + 출발 헛돎 제한 (첫 출발만, r 뒤 0.6초: 바퀴 속도 상한 2.0→1.5→1.9 m/s, 그 뒤 +6 m/s^2로 모델 명령까지; 재출발·주행 중엔 안 씀, 나머지 78과 같음). 실차 0610/0716/0811: 출발 0.6초에 바퀴 0.59 m vs 차체 0.26 m (헛돎), 바퀴 돌고 4 m까지 1.64~1.72초. 시뮬은 헛돎이 없어서 4 m까지 0.3초 느림 = 실차로만 판단. 한 번 띄울 때 첫 r만 80 (B), 같은 세션 두 번째 r는 78과 같음 (A) -> 세션마다 B·A 한 쌍, 3세션. 로그 [rule] launch_test 줄 확인"
M[80]=race675g_finL_vgm_h2h_fastrel_b80
N[82]="78 + (1) 뒤따라가다 나던 가짜 충돌 정지 수정 (0853에서 3번, 13초 낭비), (2) 멈춘 상대 뒤에서 0.4 m 더 일찍 멈춤 (0811은 범퍼 8 cm까지 붙었음), (3) 저속 정지 때 VESC 전류 줄임 (0853 VESC 오류의 원인). 혼자 달릴 때 명령은 78과 같음"
M[82]=race675g_finL_vgm_h2h_fastrel_b82
N[83]="82 + 앞차 따라가기 개선: 속도 명령을 부드럽게, 앞차가 떠나면 바로 출발, 앞차가 사라지면 0.5초 안에 모델 속도로. 혼자 달릴 때는 82와 같음"
M[83]=race675g_finL_vgm_h2h_fastrel_b83
N[84]="83 + 앞차 뒤에 멈췄다가 다시 출발할 때 4초쯤 기어가던 것 제거 (0.3~0.4초로). 시뮬: 움직이는 상대 6번 접촉 0, 벽 충돌 뒤 재출발은 83과 같음. 혼자 달릴 때는 83과 같음"
M[84]=race675g_finL_vgm_h2h_fastrel_b84
N[81]="[아직 확인 안 됨 - 주행 금지] 83 + 헤어핀 진입 전에 왼쪽으로 1도 더 꺾기 (s 4.15~6.05, 혼자 달릴 때만, 안전 조건 안에서만). 시뮬 5랩 합계 50.72 → 50.58초 (6번 중 5번 빠름), 충돌 0. 대신 헤어핀 안쪽 벽이 2~3 cm 가까워짐. 다른 시드로 확인 중"
M[81]=race675g_finL_vgm_h2h_fastrel_b81
N[85]="84 + 헤어핀 진입 전에 왼쪽으로 1도 더 꺾기 (혼자 달릴 때만). 시뮬 5랩 18쌍: 평균 -0.10초 (18번 중 14번 빠름), 충돌 0. 헤어핀 안쪽 벽이 2~3 cm 가까워짐. 뒤따라가기·앞차 뒤 재출발 개선(83·84) 포함"
M[85]=race675g_finL_vgm_h2h_fastrel_b85
N[94]="결선 주력 후보. 지금까지의 767 모델 + 상대 차 대응 수정: 바로 앞에 선 차를 보면 출발하지 않음, 앞차가 급정거하면 바로 감속, 앞차가 떠나면 바로 따라 나감, 달아나는 앞차 때문에 S에서 벽에 박던 것 수정, 루프에서 충돌한 뒤 재출발 개선. 85의 헤어핀 왼쪽 더 꺾기는 뺌. 혼자 달릴 때는 83과 같음"
M[94]=race675g_finL_vgm_h2h_fastrel_b94
N[89]="94 + 유령 급감속 2건(1314 첫 바퀴 헤어핀, 1317 루프 입구) 수정. 모델 767, 상대 차 설정 v18s9만 다름. 실차 처음"
M[89]=race675g_finL_vgm_h2h_fastrel_b89
N[88]="모험용 후보. 89 + 새 모델 859 (모델만 다름). 시뮬 5랩 0~-0.18초. 주의: 헤어핀 안쪽 꼭짓점(s 8.7~8.9), 시뮬 0.50 조건에서 256번 중 48번 실패. 손을 정지에. 실차 처음"
M[88]=race675g_finL_vgm_h2h_fastrel_b88
N[95]="시험용, 결선 후보 아님. 94 + 혼자 달릴 때 직선 끝에서 조금 일찍 감속 (2·5·6랩 켬, 3·4·7랩 끔) + 앞차 때문에 처음 감속할 때 나눠서 감속 (VESC 꺼짐 대책 시험)"
M[95]=race675g_finL_vgm_h2h_fastrel_b95
N[96]="달리지 말 것 (97 / 99로 대체: S 앞부분 오른쪽 벽에 가장 자주 붙음). 94 + 모델 823"
M[96]=race675g_finL_vgm_h2h_fastrel_b96
N[97]="안전한 결선 후보. 94 + 새 모델 829 (모델만 다름). 시뮬 5랩 -0.08~-0.22초, 완주율 94와 비슷함. 실차 처음"
M[97]=race675g_finL_vgm_h2h_fastrel_b97
N[99]="더 빠른 결선 후보. 94 + 새 모델 836 (모델만 다름). 시뮬 5랩 0~-0.39초 (실차에 맞춘 조건에서 -0.16~-0.39초). S 앞부분 오른쪽 벽(s 11~12) 간격은 94만큼. 실차 처음"
M[99]=race675g_finL_vgm_h2h_fastrel_b99
N[98]="94 + 새 모델 839 (모델만 다름). 시뮬 5랩 -0.09~-0.18초. 출발 뒤 s 1 근처와 S 앞부분 오른쪽 벽(s 11~12)에 1~1.5 cm 더 붙을 수 있음. 실차 처음"
M[98]=race675g_finL_vgm_h2h_fastrel_b98
N[93]="94 + 새 모델 843 (모델만 다름). 시뮬 5랩 0~-0.21초. S 앞부분 오른쪽 벽(s 11~12)에 1~2 cm 더 붙을 수 있음. 실차 처음"
M[93]=race675g_finL_vgm_h2h_fastrel_b93
N[92]="공격 후보. 94 + 새 모델 845 (모델만 다름). 차 프로그램 시뮬 5랩 -0.07~-0.27초. 루프에서 후보 중 가장 왼쪽으로 꺾음: 루프 안쪽 왼쪽 벽과 s 11~12 오른쪽 벽 확인. 실차 처음"
M[92]=race675g_finL_vgm_h2h_fastrel_b92
N[91]="새 1순위 후보. 94 + 새 모델 847 (모델만 다름). 시뮬 5랩 -0.05~-0.43초, 우리 컴 256번 중 253번 완주 (가장 많음). S 앞부분 오른쪽 벽(s 11~12)에 1~1.5 cm 더 붙을 수 있음. 실차 처음"
M[91]=race675g_finL_vgm_h2h_fastrel_b91
case "${1:-}" in
  setup) [ -f "$(git rev-parse --git-path race_freeze)" ] && echo "[freeze] 고정 중: git pull 안 함" || git pull --no-rebase --no-edit; exec tools/deploy_car.sh --build ;;
  freeze)
    # (12/17 Codex r191 F) 결선 코드 고정: 검증이 끝난 지금 커밋을 .git/race_freeze에 기록 -> 이후 today.sh / deploy_car.sh 는
    # git pull / push 안 함, 차에는 SSH로 정확히 이 커밋만 보냄. 풀기: tools/today.sh unfreeze
    [ -z "$(git status --porcelain -uno)" ] || { echo "[error] 커밋 안 된 변경이 있음 -> 먼저 정리"; git status --short -uno; exit 1; }
    git rev-parse HEAD > "$(git rev-parse --git-path race_freeze)"
    echo "[freeze] 결선 코드 고정: $(git log --oneline -1)"; echo "  풀기: tools/today.sh unfreeze" ;;
  unfreeze) rm -f "$(git rev-parse --git-path race_freeze)"; echo "[freeze] 고정 풀림 (다음 주행부터 git pull)" ;;
  end) exec tools/drive_session.sh --finish ;;
  upload)
    # (12/17 00:55) 12/17 runs were missed (patterns were 12/16 only): fetch 12/16 evening + every 12/17 bag
    tools/drive_session.sh --fetch-all run_1216_2 || echo "[warn] 12/16 저녁 로그 중 못 가져온 것 있음"
    tools/drive_session.sh --fetch-all run_1217 || echo "[warn] 12/17 로그 중 못 가져온 것 있음 (아직 주행 없으면 정상)"
    for p in "h2h_*121[67]*.csv" "ctl_*121[67]*.csv" "vesc_*121[67]*.csv" "h2h_hp_*.csv"; do
      scp -q -o ConnectTimeout=10 "${CAR_HOST:-jowonjun@10.106.0.73}:ros2_ws/logs/$p" logs/ 2>/dev/null || echo "[warn] $p 없음 (그 기능 안 쓴 주행이면 정상)"
    done
    git add -f logs/run_1216_2*_extracted logs/run_1217_*_extracted 2>/dev/null || true
    git add -f logs/h2h_*121[67]*.csv logs/ctl_*121[67]*.csv logs/vesc_*121[67]*.csv logs/h2h_hp_*.csv 2>/dev/null || true
    git add -f logs/cpu_121[67]*.txt 2>/dev/null || true
    [ -f docs/CAR_RUNS_1216_DAY.md ] && git add docs/CAR_RUNS_1216_DAY.md
    echo "[upload] 올릴 로그 폴더:"; git diff --cached --name-only | grep -oE "logs/run_121[67]_[0-9]+_extracted" | sort -u
    git diff --cached --quiet || git commit -m "FOR LAB PC: car logs $(date +%m%d_%H%M) ($(git diff --cached --name-only | grep -oE 'run_121[67]_[0-9]+' | sort -u | tr '\n' ' '))"
    if [ -f "$(git rev-parse --git-path race_freeze)" ]; then
      # (12/17) 고정 중: pull 하면 다른 코드가 들어옴 -> 로그 커밋만 별도 브랜치로 올림 (코드는 그대로)
      git push origin "HEAD:refs/heads/claude/1217-race-logs" --force && echo "[done] 고정 중: 로그를 claude/1217-race-logs 브랜치로 올림 (랩 Claude에 알리기)"
    else
      git pull --no-rebase --no-edit && git push && echo "[done] GitHub에 올림"
    fi ;;
  race) exec "$0" 90 ;;      # (12/17) 결선: race_day.py가 만든 agent_preview_race.yaml (docs/RACE_DAY_1217.md)
  [1-9]|[1-9][0-9])
    [ -n "${M[$1]:-}" ] || { echo "[error] $1번 없음"; exit 1; }; f="src/f1tenth_ros/f1tenth_stack/config/agent_preview_${M[$1]}.yaml"; [ -f "$f" ] || { echo "[error] 설정 없음: $f  ->  tools/today.sh setup 먼저"; exit 1; }
    echo "== $1. ${N[$1]}   (MODEL=preview_${M[$1]})"
    if grep -qE "^ *h2h_mode: *'?active'?" "$f"; then echo "[h2h] 이 설정은 H2H 켜짐 (active) — 결선과 같음"; else echo "[경고] 이 설정은 H2H가 active가 아님! 결선은 H2H 켜고 달림 -> 랩 Claude에 알리기 (계속하려면 Enter, 그만은 Ctrl+C)"; read -r _; fi
    # (12/17 edge-case audit) 무엇을 싣고 달리나 + 오래된 파일 막기 (잘못된 번호 / 아침에 맵을 새로 딴 뒤 옛 맵 / 12/10에 만든 race 설정)
    yv() { sed -n "s/^ *$1: *//p" "$f" | head -1 | sed "s/ \{1,\}#.*//; s/^['\"]//; s/['\"]$//"; }
    MD=$(yv map_dir); RMD=$(yv race_map_dir); CRS=$(yv course); HC=$(yv h2h_cfg)
    echo "[cfg] 모델 $(yv rma_ckpt) (algo $(yv algo_idx)) · 상한 $(yv speed_limit) · race_mode $(yv race_mode) · grid '$(yv race_grid)'"
    echo "[cfg] 맵 $MD · 재출발 맵 ${RMD:-$MD} · 코스 ${CRS##*/} · H2H ${HC##*/}"
    for x in "$CRS" "$MD" "${RMD:-$MD}" "$HC"; do
      [ -z "$x" ] || [ -e "$x" ] || { echo "[error] 설정이 가리키는 파일 없음: $x  ->  tools/today.sh setup (git pull) 먼저"; exit 1; }
    done
    [ -n "$RMD" ] && [ "$RMD" != "$MD" ] && echo "[경고] map_dir $MD 와 race_map_dir $RMD 가 다름 (재출발 검색이 다른 맵을 봄)"
    if [ "$1" = 90 ] && [ "${RACE_YAML_OK:-0}" != 1 ]; then
      RD=$(git log -1 --format=%cd --date=format:%m%d -- "$f" 2>/dev/null || true)
      if git diff --quiet HEAD -- "$f" 2>/dev/null && [ "$RD" != "$(date +%m%d)" ]; then
        echo "[error] $f 는 오늘 만든 설정이 아님 (마지막 커밋 ${RD:-?}): $(sed -n 1p "$f" | cut -c1-90)"
        echo "        오늘 맵을 새로 따서 tools/race_day.py로 만들고 커밋했을 때만 race. 아니면 RUN_TODAY ★★★ 칸의 번호로 달리기 (예: tools/today.sh 77)"
        echo "        (그래도 이 파일로 달리려면: RACE_YAML_OK=1 tools/today.sh race)"; exit 1
      fi
    fi
    NEWM=$(ls -d maps/run_* 2>/dev/null | sort | tail -1 || true)
    if [ -n "$MD" ] && [ -n "$NEWM" ] && [[ "${NEWM##*/}" > "${MD##*/}" ]]; then
      echo "[경고] 더 새 맵 $NEWM 이 있음 (이 설정의 map_dir = $MD). 오늘 맵을 새로 땄으면 race_day.py로 만든 설정(tools/today.sh race)으로"
      [ "$DRY" = 1 ] || read -p "이 설정 그대로 달리려면 Enter (그만은 Ctrl+C): " _
    fi
    [ "$DRY" = 1 ] && exit 0
    # (12/17 Codex r191 F) 고정(freeze) 중이면 pull 안 함: 검증한 코드 그대로 달림
    FZ="$(git rev-parse --git-path race_freeze)"
    if [ -f "$FZ" ]; then
      git diff --quiet "$(tr -d '[:space:]' < "$FZ")" HEAD -- src tools || { echo "[error] 고정 커밋 $(cut -c1-8 "$FZ") 과 src/ tools/ 가 다름 ($(git rev-parse --short HEAD))"; exit 1; }
      echo "[freeze] 결선 코드 고정 중 ($(git log --oneline -1 | cut -c1-60)): git pull 안 함"
    else
      git pull --no-rebase --no-edit
    fi
    echo; echo "== 지금 할 것 (docs/RUN_TODAY_1216.md 맨 위)"; sed -n '/^## ★★★/,/^### 후보/p' docs/RUN_TODAY_1216.md | head -40
    read -p "확인했으면 Enter (그만두려면 Ctrl+C): "
    # (12/17 02:30) car CPU capture for 150 s in the background (cause of the start-up slowdown): top 25 lines per second -> logs/cpu_1217_HHMM.txt (upload picks it up)
    # (12/17 08:13) the car CPU capture (top, ~10 % of a core for 150 s, inside the start and lap 1) only with CPU_CAPTURE=1
    if [ "${CPU_CAPTURE:-0}" = 1 ]; then
      CPUF="logs/cpu_$(date +%m%d_%H%M%S).txt"; setsid nohup ssh -o ConnectTimeout=10 $([ "${SSH_MUX:-1}" = 1 ] && echo "-o ControlMaster=auto -o ControlPath=/tmp/ds-ssh-%C -o ControlPersist=1800") "${CAR_HOST:-jowonjun@10.106.0.73}" "top -b -d 1 -n 150 -w 220 | awk '/^top -/{n=0} {n++; if(n<=25) print}'" > "$CPUF" 2>/dev/null < /dev/null &
      echo "[cpu] 차 컴퓨터 CPU 150초 기록 중 -> $CPUF"
    fi
    MODEL="preview_${M[$1]}" exec tools/drive_session.sh ;;
  *) sed -n 2,8p "$0"; for i in $(seq 99); do [ -n "${N[$i]:-}" ] && echo "  $i  ${N[$i]}"; done ;;
esac
