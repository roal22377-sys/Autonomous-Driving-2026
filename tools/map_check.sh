#!/bin/bash
# (12/17) Map check by hand, the way the TAs do it: drive the car yourself with the keyboard and watch the LiDAR
# scan on the race map. Where the scan (red dots) does not land on the map walls, the track differs from the map
# (moved cones / walls, new objects) -> those are the places to fix or to re-map.
#
#   tools/map_check.sh [--max 1.5]      # start (default max speed 1.5 m/s)
#   tools/drive_session.sh --stop       # end (also closes the key window's car side)
#
# What opens:
#   - the usual tabs: 1 bringup / 2 TELEOP / 3 bag record (scan + odom are recorded: the drive can be re-mapped or
#     compared with tools/map_diff.py later) / 6 agent (tabs 4 + 5 are closed: they only cost car CPU)
#   - the localization window (tools/loc_gui.py): race map (grey), race line (pink), the car's pose, the scan:
#     green = on a map wall, red = NOT on the map. Wrong pose -> press-drag-release on the map, Enter.
#   - the key window (tools/map_keys.py): HOLD W/A/S/D or arrows (several at once), Shift = gentle steering,
#     Space = brake, Esc = quit. Speed <= --max. The window must have the focus.
# Steps: put the car on the track -> press Enter in the agent tab (it only LOCALIZES: never press r) -> wait until
# the loc window shows the car -> click the key window and drive slowly around; watch the red dots.
# Safety: the key window streams /teleop (top mux priority) all the time, so the agent can never drive; the car side
# stops by itself if the key lines stop for 0.3 s (window closed, Wi-Fi drop).
set -e
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MAX=1.5
if [ "$1" = "--max" ]; then MAX="$2"; shift 2; fi
MODEL=${MODEL:-preview_race675g_finL_vgm_h2h_fastrel_b66b}

env -u H2H -u H2H_CFG -u H2H_ENC MODEL="$MODEL" "$REPO/tools/drive_session.sh" --no-deploy "$@"
sleep 8
D=$(ls -dt /tmp/drive_session.* 2>/dev/null | head -1)
[ -n "$D" ] && { pkill -f "$D/status.sh" || true; pkill -f "$D/monitor.sh" || true; }
KPY="$HOME/venv/torch210/bin/python"; [ -x "$KPY" ] || KPY=python3
(cd "$REPO" && nohup "$KPY" tools/map_keys.py --max "$MAX" > /tmp/map_keys_$USER.log 2>&1 &)
echo "[map check] key window opened (max $MAX m/s). Steps:"
echo "  1. car on the track, press Enter in the agent tab (localization only, do NOT press r)"
echo "  2. loc window (~20 s): car arrow on the map; wrong -> press-drag-release + Enter"
echo "  3. click the key window, hold W/A/S/D; red dots = scan not on the map"
echo "  end: tools/drive_session.sh --stop"
