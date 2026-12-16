#!/bin/bash
# One-time Jetson setup for autonomous driving, run ON THE CAR with sudo:
#   sudo tools/car_optimize.sh
# 1) jetson_clocks at every boot (systemd service, after nvpmodel)
# 2) Wi-Fi power save off (latency spikes between PC and car: SSH, keyboard stop, ROS topics)
# 3) fan profile quiet -> cool (clocks are pinned at max, keep the chip cool)
# 4) stop + disable services the car does not need (asks for each)
# Power mode 20W 6-core (sudo nvpmodel -m 8) is separate and persists by itself.
# Undo hints are printed at the end.
# no set -e: one failing step must not skip the others
if [ "$(id -u)" != 0 ]; then echo "sudo로 실행하세요: sudo $0"; exit 1; fi

echo "=== 1. 부팅 때 jetson_clocks 자동 실행 ==="
cat > /etc/systemd/system/jetson-clocks-boot.service <<'EOF'
[Unit]
Description=Pin Jetson clocks at max after boot (autonomous driving)
After=nvpmodel.service nvfancontrol.service display-manager.service
Wants=nvpmodel.service

[Service]
Type=oneshot
# wait until the login screen is up: changing GPU/EMC clocks while Xorg starts made the screen glitch (12/16)
ExecStartPre=/bin/sleep 30
ExecStart=/usr/bin/jetson_clocks
RemainAfterExit=yes

[Install]
WantedBy=graphical.target
EOF
systemctl daemon-reload
systemctl reenable jetson-clocks-boot.service   # reenable: WantedBy changed
systemctl restart --no-block jetson-clocks-boot.service   # re-pin now (a fan restart can reset the clocks)
echo "  등록 완료: jetson-clocks-boot.service (enabled)"

echo "=== 2. 와이파이 절전 끄기, 로그인 전 연결 ==="
# Ruckus must not be a per-user profile, or it connects only after the desktop login (12/16)
nmcli connection modify "Ruckus-Wireless 1" connection.permissions "" 802-11-wireless-security.psk-flags 0 2>/dev/null || true
mkdir -p /etc/NetworkManager/conf.d
echo -e "[connection]\nwifi.powersave = 2" > /etc/NetworkManager/conf.d/default-wifi-powersave-on.conf
iw dev wlan0 set power_save off 2>/dev/null || true
echo "  지금 상태: $(iw dev wlan0 get power_save 2>/dev/null)"
# Intel 8265 (iwlwifi): power_scheme 1 = always active (default 2 = balanced dozes between packets -> latency
# spikes). Takes effect after a reboot (or driver reload).
echo "options iwlmvm power_scheme=1" > /etc/modprobe.d/iwlwifi-car.conf
echo "  와이파이 카드 절전 방식: 지금 $(cat /sys/module/iwlmvm/parameters/power_scheme 2>/dev/null) -> 재부팅 후 1(항상 켜짐)"

echo "=== 3. 팬 프로필 quiet -> cool ==="
if grep -q "FAN_DEFAULT_PROFILE quiet" /etc/nvfancontrol.conf; then
  cp -n /etc/nvfancontrol.conf /etc/nvfancontrol.conf.bak
  sed -i 's/FAN_DEFAULT_PROFILE quiet/FAN_DEFAULT_PROFILE cool/' /etc/nvfancontrol.conf
  systemctl stop nvfancontrol
  rm -f /var/lib/nvfancontrol/status
  systemctl start nvfancontrol
  systemctl restart --no-block jetson-clocks-boot.service   # fan restart resets the clock pin
fi
echo "  지금: $(grep FAN_DEFAULT_PROFILE /etc/nvfancontrol.conf | xargs)"

echo "=== 4. 필요 없는 서비스 끄기 (하나씩 물어봄) ==="
ask() {  # service, explanation
  systemctl is-enabled "$1" >/dev/null 2>&1 || return 0
  read -p "  $1 끄기? ($2) [y/N] " a
  if [ "$a" = y ] || [ "$a" = Y ]; then systemctl disable --now "$1" >/dev/null 2>&1 && echo "    -> 꺼짐"; fi
}
ask docker.service       "도커. 차에서 컨테이너를 안 쓰면 y"
ask containerd.service   "도커가 쓰는 런타임. 도커를 껐으면 y"
ask bluetooth.service    "블루투스. 블루투스 키보드·조이스틱을 안 쓰면 y"
ask ModemManager.service "휴대폰 모뎀 관리. 차에는 필요 없음"
ask apport.service       "오류 보고 수집"

echo
echo "=== 완료 ==="
nvpmodel -q 2>/dev/null | head -1
echo "코어: $(cat /sys/devices/system/cpu/online), CPU 최소 클럭 $(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_min_freq) = 최대 $(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_max_freq)"
echo "되돌리기: sudo systemctl disable jetson-clocks-boot / sudo cp /etc/nvfancontrol.conf.bak /etc/nvfancontrol.conf / sudo systemctl enable --now <서비스>"
