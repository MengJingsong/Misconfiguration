#!/usr/bin/env bash
# Stage-4 o53 (from o51): run cluster-run.sh / unit-run.sh steps one after the other on the node (setsid-launched).
# Usage: chain.sh <step> [<step> ...]   where a step is "precheck", "setup", "instcheck", "K0".."K4" (boot) or "unit:<mode>".
R=/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-RpcExecutor-maxQueueLength-run1
for s in "$@"; do
  case $s in
    unit:*) "$R/harness/unit-run.sh" "${s#unit:}" ;;
    K?) "$R/harness/cluster-run.sh" boot "$s" ;;
    *) "$R/harness/cluster-run.sh" "$s" ;;
  esac
  echo "CHAIN step $s rc=$? epoch $(date +%s)"
done
echo "CHAIN DONE epoch $(date +%s)"
