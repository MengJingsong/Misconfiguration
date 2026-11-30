#!/usr/bin/env bash
# stop the detached driver (process group) and verify nothing of this run is left
P=$(cat /mydata/s4/DRIVER-jingsong-c202.pid 2>/dev/null)
[ -n "$P" ] && kill -TERM -"$P" 2>/dev/null
for i in $(seq 90); do ps -eo cmd | grep -qE '[C]assandraDaemon|[c]dc-sampler202|[r]un-cluster.sh|[s]tress\.Stress|[r]un-unit.sh' || break; sleep 1; done
ps -eo pid,cmd | grep -E '[C]assandraDaemon|[c]dc-sampler202|[r]un-cluster.sh|[s]tress\.Stress|[r]un-unit.sh|[C]DCCapProbeTest' | cut -c1-150 || echo "nothing left"
ss -ltn | grep -E ':(7000|7199|9042)\b' || echo "ports free"
