#!/usr/bin/env bash
# A11 B27: kill this host's client JVMs of RUN (pids from clients.pids, SIGKILL), report what is left.
RUN=$1; BASE=/mydata/jingsong-oom/a11-B27; H=$(hostname -s); L=$BASE/logs/$RUN/clients-$H
n=0
if [ -f "$L/clients.pids" ]; then
  for p in $(cat "$L/clients.pids"); do kill -9 "$p" 2>/dev/null && n=$((n + 1)); done
fi
sleep 1
left=$(ps -u "$USER" -o pid,args | grep '[N]ativeFlood' | wc -l)
echo "$H: killed $n; NativeFlood left $left"
