#!/bin/bash
# Run on the local PC: push to GitHub, make the car git pull over SSH, optionally start bringup there.
#   tools/deploy_car.sh                      # push, car pulls
#   tools/deploy_car.sh -m "message"         # commit all changes first
#   tools/deploy_car.sh --launch             # ...then start bringup (use_agent:=false) on the car; Ctrl+C stops it
#   tools/deploy_car.sh --launch-agent       # ...then start bringup with the policy (agent_node)
#   tools/deploy_car.sh --build              # also colcon build f1tenth_stack (new files / setup.py changes)
# yaml params are read straight from src/ (vesc_config:=...), so param changes need no build.
# Override target with CAR_HOST / CAR_WS / CAR_DOMAIN_ID env vars.
set -e
CAR_HOST="${CAR_HOST:-jowonjun@10.106.0.73}"
CAR_WS="${CAR_WS:-\$HOME/ros2_ws}"
CAR_DOMAIN_ID="${CAR_DOMAIN_ID:-6}"
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO"
# fail fast instead of hanging when the car's Wi-Fi drops (no answer for ~15 s -> ssh exits)
SSH_OPTS=(-o ConnectTimeout=10 -o ServerAliveInterval=5 -o ServerAliveCountMax=3)

MSG="" BUILD=0 LAUNCH=""
while [ $# -gt 0 ]; do
  case "$1" in
    -m) [ -n "$2" ] || { echo "usage: $0 -m \"commit message\""; exit 1; }
        MSG="$2"; shift 2 ;;
    --build) BUILD=1; shift ;;
    --launch) LAUNCH="use_agent:=false"; shift ;;
    --launch-agent) LAUNCH="use_agent:=true"; shift ;;
    *) echo "unknown option: $1"; exit 1 ;;
  esac
done

if [ -n "$MSG" ]; then
  git add -A
  git diff --cached --quiet || git commit -m "$MSG"
elif [ -n "$(git status --porcelain)" ]; then
  echo "[warn] uncommitted changes are NOT deployed (use -m \"msg\" to commit them):"
  git status --short
fi

# (12/17 Codex r191 F) RACE FREEZE (tools/today.sh freeze): the verified commit is written to .git/race_freeze. While it exists
# nothing pulls or pushes: this PC must be ON that commit, the car gets exactly it over SSH (no GitHub pull of newer commits
# that other agents keep pushing). tools/today.sh unfreeze ends it.
FREEZE_F="$(git rev-parse --git-path race_freeze)"
FROZEN=""
[ -f "$FREEZE_F" ] && FROZEN="$(tr -d '[:space:]' < "$FREEZE_F")"
if [ -n "$FROZEN" ]; then
  # HEAD may move by log commits (today.sh upload) only: src/ and tools/ must be byte-identical to the frozen commit
  git diff --quiet "$FROZEN" HEAD -- src tools || { echo "[error] RACE FREEZE on ${FROZEN:0:8} but src/ or tools/ differ on $(git rev-parse --short HEAD): git checkout $FROZEN (or tools/today.sh unfreeze)"; git diff --stat "$FROZEN" HEAD -- src tools | tail -5; exit 1; }
  echo "[freeze] RACE FREEZE ${FROZEN:0:8}: no git push / pull; the car gets exactly this commit over SSH"
else
  echo "[local] git push"
  git push
fi

echo "[car] git pull on $CAR_HOST"
if ! { ssh "${SSH_OPTS[@]}" -o BatchMode=yes "$CAR_HOST" true || { sleep 2; ssh "${SSH_OPTS[@]}" -o BatchMode=yes "$CAR_HOST" true; }; }; then
  echo "[error] cannot reach $CAR_HOST (car off / not on Wi-Fi?). GitHub is updated; rerun when the car is up."
  exit 1
fi
if [ -z "$FROZEN" ]; then
  ssh "${SSH_OPTS[@]}" -o BatchMode=yes "$CAR_HOST" "cd $CAR_WS && timeout 60 git pull --ff-only; git log --oneline -1" || true
fi
# 12/03: the car's git pull hung with no error (no route to GitHub) and the car drove the previous day's code. Check the
# car's commit; if it is not ours, push straight from this PC over SSH (no GitHub needed) and fast-forward there.
WANT=$(git rev-parse HEAD)
HAVE=$(ssh "${SSH_OPTS[@]}" -o BatchMode=yes "$CAR_HOST" "cd $CAR_WS && git rev-parse HEAD" 2>/dev/null)
if [ "$HAVE" != "$WANT" ]; then
  echo "[car] git pull did not reach $(git log --oneline -1 | cut -c1-60): pushing from this PC over SSH"
  git push -q "$CAR_HOST:${CAR_WS#\$HOME/}" "HEAD:refs/heads/deploy_incoming" --force &&
    ssh "${SSH_OPTS[@]}" -o BatchMode=yes "$CAR_HOST" "cd $CAR_WS && git merge -q --ff-only deploy_incoming && git log --oneline -1"
  HAVE=$(ssh "${SSH_OPTS[@]}" -o BatchMode=yes "$CAR_HOST" "cd $CAR_WS && git rev-parse HEAD" 2>/dev/null)
  if [ "$HAVE" != "$WANT" ]; then
    echo "[error] the car is still on ${HAVE:0:7}, not ${WANT:0:7}: do NOT drive (old code). Fix the car repo first."
    [ -n "$FROZEN" ] && echo "        (frozen: if the car is AHEAD of the freeze: ssh $CAR_HOST 'cd ros2_ws && git checkout -B \$(git branch --show-current) deploy_incoming' after checking 'git status' there)"
    exit 1
  fi
fi
ssh "${SSH_OPTS[@]}" -o BatchMode=yes "$CAR_HOST" "set -e
  if [ $BUILD = 1 ]; then
    source /opt/ros/foxy/setup.bash
    cd $CAR_WS && colcon build --symlink-install --packages-select f1tenth_stack
    # (12/17 fast release) the mux's explicit teleop release (C++). A failed build keeps the old mux binary = the old 0.2 s
    # teleop timeout (fast_release then only logs); key_teleop is Python (symlink install: no build needed)
    # (12/17 r191 F) a failed mux build is an ERROR now (it carries the fast release AND the watchdog handoff release; an old
    # binary silently keeps both 0.2 s tails). ALLOW_OLD_MUX=1 tools/deploy_car.sh --build to drive on the old mux anyway.
    colcon build --symlink-install --packages-select ackermann_mux || { if [ '${ALLOW_OLD_MUX:-0}' = 1 ]; then echo '[warn] ackermann_mux build FAILED: old mux (0.2 s handovers), ALLOW_OLD_MUX=1'; else echo '[error] ackermann_mux build FAILED: do NOT drive (old mux = 0.2 s teleop / watchdog handover tails). Fix the build, or ALLOW_OLD_MUX=1'; exit 1; fi; }
  fi"

if [ -n "$LAUNCH" ]; then
  echo "[car] bringup ($LAUNCH) -- Ctrl+C to stop"
  exec ssh "${SSH_OPTS[@]}" -t "$CAR_HOST" "cd $CAR_WS && export PYTHONPATH=\$HOME/venv/torch210/lib/python3.8/site-packages:\$PYTHONPATH && source \$HOME/venv/torch210/bin/activate && source /opt/ros/foxy/setup.bash && source $CAR_WS/install/setup.bash && \
    export ROS_DOMAIN_ID=$CAR_DOMAIN_ID && \
    ros2 launch f1tenth_stack bringup_launch.py \
      vesc_config:=$CAR_WS/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml $LAUNCH"
fi
echo "[done] car on $(git log --oneline -1 | cut -c1-70) (checked). Restart bringup to apply."
