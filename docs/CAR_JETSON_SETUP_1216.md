# 차 컴퓨터(Jetson Xavier NX) 자율주행용 최적화 — 12/16

차에 달린 Jetson을 자율주행에 맞게 설정한 내용이다. 학습 PC, 5090, 주행 PC 어디서 보든 같은 기준으로 차 상태를 판단할 수 있게 정리했다.
**원칙: 이 컴퓨터는 자율주행 전용이다. 와이파이는 Ruckus만, CPU는 주행에만 쓴다.** 무거운 작업(학습, 큰 분석, 긴 시뮬레이션)은 PC에서 한다.

## 1. 적용한 설정

| 항목 | 이전 | 지금 | 유지 방식 |
|---|---|---|---|
| 전원 모드 | 10 W (MODE_10W_DESKTOP), **CPU 4코어** | **20 W 6코어 (MODE_20W_6CORE, `nvpmodel -m 8`)** | 재부팅해도 유지 |
| 클럭 | 상황에 따라 변동 | **CPU 6코어 1.42 GHz, GPU 1.11 GHz로 고정 (`jetson_clocks`)** | 부팅 때 자동 실행: `jetson-clocks-boot.service` (nvpmodel, nvfancontrol 다음) |
| 와이파이 | 4개 네트워크 자동 연결 | **Ruckus-Wireless 1만 자동 연결 (우선순위 100)** | NetworkManager 설정 |
| 와이파이 절전 | 켜짐 (PC↔차 통신이 가끔 수십~수백 ms 늦어짐) | **꺼짐** | `/etc/NetworkManager/conf.d/default-wifi-powersave-on.conf` (`wifi.powersave = 2`) + Ruckus 프로필 |
| 와이파이 카드 절전 (Intel 8265) | `iwlmvm power_scheme=2` (균형, 패킷 사이에 졸음) | **1 (항상 켜짐)** | `/etc/modprobe.d/iwlwifi-car.conf`, 재부팅 후 적용 |
| 팬 | quiet | **cool** | `/etc/nvfancontrol.conf` (원본 `.bak`) |
| 업데이트·색인 | gnome-software, update-notifier, tracker 실행 중 | 멈춤 + 자동 업데이트·색인 끔 (gsettings) | 사용자 설정 |

- 결과: 쉬는 상태에서 CPU 여유가 36–62 %(4코어) → 약 80 %(6코어).
- 남은 가장 큰 CPU 사용은 **VS Code**(Pylance 포함, 코어 1개의 약 35 %). **주행할 때는 VS Code를 닫고 일반 터미널을 쓴다.**
- 아직 켜져 있는 서비스: docker, containerd, bluetooth, ModemManager, apport. 주행 스택은 도커를 쓰지 않는다(`/opt/ros/foxy` 직접 설치). 끄려면 `sudo tools/car_optimize.sh`를 다시 실행해 4번에서 `y`.

### 재부팅 후 확인 (12/16)

| 항목 | 결과 |
|---|---|
| 전원 모드, 클럭 | 20 W 6코어, 6코어 모두 1.42 GHz 고정 (`jetson-clocks-boot` 자동 실행) |
| 와이파이 카드 절전 | `power_scheme` 1 (항상 켜짐) |
| 와이파이 | Ruckus-Wireless 1, 5 GHz, −63 dBm, 절전 꺼짐 |
| 라우터 ping | **평균 2.3 ms, 최대 4.0 ms** (큰 업로드 중에는 53 / 179 ms였음) |
| CPU 여유 | 약 85 % |

- 업데이트·색인 프로그램(gnome-software, update-notifier, tracker)이 로그인할 때 다시 켜져서, 사용자 자동 실행을 껐다(sudo 필요 없음):
  ```bash
  mkdir -p ~/.config/autostart
  for f in gnome-software-service update-notifier tracker-miner-fs tracker-extract; do
    cp /etc/xdg/autostart/$f.desktop ~/.config/autostart/ && printf 'Hidden=true\nX-GNOME-Autostart-enabled=false\n' >> ~/.config/autostart/$f.desktop
  done
  ```
  되돌리기: `rm ~/.config/autostart/{gnome-software-service,update-notifier,tracker-miner-fs,tracker-extract}.desktop`

### 부팅 때 와이파이가 로그인 후에만 연결되던 문제 (12/16 해결)

- 증상: 부팅 후 사용자 비밀번호로 로그인해야 Ruckus에 연결됨(예전에는 모니터 없이 부팅만 해도 연결).
- 원인: Ruckus 프로필이 **사용자 전용**(`connection.permissions = user:jowonjun`)이고 비밀번호가 사용자 열쇠고리에 있었다. 바탕화면 와이파이 창에서 비밀번호를 넣으면 이렇게 저장될 수 있다.
- 해결: 시스템 전체용으로 변경 + 비밀번호를 시스템 파일에 저장.
  ```bash
  nmcli connection modify "Ruckus-Wireless 1" connection.permissions "" 802-11-wireless-security.psk-flags 0
  ```
  확인: 부팅 후 27초에 연결, 로그인(55초)보다 먼저. **바탕화면 와이파이 창에서 Ruckus 비밀번호를 다시 넣지 말 것**(다시 사용자 전용이 될 수 있음). 바꿔야 하면 위 명령 뒤에 `wifi-sec.psk "<비밀번호>"`를 붙인다.

### 부팅 화면 지직거림 (12/16)

- 부팅 때 `jetson_clocks`가 화면(Xorg)이 켜지는 순간 GPU·메모리 클럭을 바꿔서 생긴 것으로 판단. 로그인 화면이 뜬 뒤 30초 기다렸다가 실행하도록 바꿨다(`tools/car_optimize.sh`).
- 재부팅 확인: 지직거림 없음. 다만 그 30초 시점에 사용자가 로그인하면 다시 겹칠 수 있다. 다시 생기면 서비스를 `Before=display-manager.service`(화면이 켜지기 전에 고정)로 바꾼다.

## 2. 다시 설정하거나 확인하기

```bash
sudo nvpmodel -m 8            # 20 W 6코어 (한 번만, 유지됨)
sudo tools/car_optimize.sh    # 부팅 때 jetson_clocks, 와이파이 절전 끄기, 팬 cool, 서비스 끄기(하나씩 y/n)
```
확인 (sudo 필요 없음):
```bash
nvpmodel -q | head -1                                     # MODE_20W_6CORE
cat /sys/devices/system/cpu/online                         # 0-5
cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_{min,max}_freq   # 둘 다 1420800이면 고정됨
iw dev wlan0 get power_save                               # off
nmcli -t -f NAME,DEVICE connection show --active          # Ruckus-Wireless 1:wlan0
```
- **클럭이 풀렸으면**(min < max): `sudo systemctl restart jetson-clocks-boot` 또는 `sudo jetson_clocks`. 팬 서비스를 재시작하면 고정이 풀린다(12/16 확인).
- 되돌리기: `sudo systemctl disable jetson-clocks-boot`, `sudo cp /etc/nvfancontrol.conf.bak /etc/nvfancontrol.conf`, `sudo systemctl enable --now <서비스>`.

## 3. 와이파이가 느려질 때

- 12/16 측정: 5 GHz 36번 채널, 신호 −58 dBm, 링크 144–173 Mbit/s로 신호 자체는 양호. 보이는 Ruckus AP는 1대(AP 사이를 옮겨 다니지 않음).
- **차에서 큰 업로드를 하면 와이파이가 막힌다:** 329개 커밋 push(초당 약 8 MB) 중 라우터 ping이 평균 53 ms, 최대 179 ms. **주행 중에는 차에서 git push, 로그 복사 같은 큰 전송을 하지 않는다.** 큰 push는 같은 커밋이 있는 PC에서 한다.
- 대역(5 GHz)이나 AP(BSSID)를 고정하지 않았다. 다른 장소(대회장)에서 Ruckus가 2.4 GHz만 있거나 AP가 바뀌면 연결이 안 될 수 있어서다.
- 차 안테나가 금속 판이나 배터리에 가려지지 않게 둔다.

## 4. 주의

- 20 W + 클럭 고정은 NVIDIA 공식 모드라 상시 사용해도 된다. 다만 전력을 몇 W 더 쓰고 열이 더 난다 → 팬 동작 확인, **배터리 전압이 낮을 때는 컴퓨터가 꺼질 수 있으니 충분히 충전**.
- sudo는 `!` 명령으로는 비밀번호를 못 받는다. 차 모니터의 터미널이나 PC에서 `ssh -t`로 실행한다.
- `agent_preview_codex_a46_cap8.yaml`: 12/16 15:34에 차에서 만들어진 설정(커밋 안 된 상태였음)을 이 커밋에 같이 올렸다. 내용은 파일 머리말 참고.
