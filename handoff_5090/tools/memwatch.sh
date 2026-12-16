#!/bin/bash
# (5090 12/17 04:15, NEWS 03:35 user rule) every 60 s: if MemAvailable < 10 GB, kill the NEWEST CPU sim worker of the H2H suite (agent_sim_h2h*),
# never a training run; log to /tmp/memwatch.log. Stops itself at the stop time.
while [ "$(date '+%m-%d %H:%M')" \< "12-17 15:00" ]; do
  a=$(awk '/MemAvailable/ {print int($2/1048576)}' /proc/meminfo)
  if [ "$a" -lt 10 ]; then
    p=$(pgrep -n -f "agent_sim_h2h")
    [ -n "$p" ] && kill "$p" && echo "$(date '+%T') MemAvailable ${a} GB -> killed H2H sim worker $p" >> /tmp/memwatch.log
  fi
  sleep 60
done
