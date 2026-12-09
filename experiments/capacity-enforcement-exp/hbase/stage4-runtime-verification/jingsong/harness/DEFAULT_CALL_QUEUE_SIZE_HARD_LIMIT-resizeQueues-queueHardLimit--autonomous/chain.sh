#!/usr/bin/env bash
# Stage-4 o51: run cluster-run.sh steps one after the other on the node (setsid-launched). Usage: chain.sh <step> [<step> ...]
# where a step is "setup", "instcheck", "K0".."K3" (boot) or "unit:<mode>".
R=/mydata/jingsong-s4-hbase/DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT-resizeQueues-queueHardLimit-run1
for s in "$@"; do
  case $s in
    unit:*) "$R/harness/unit-run.sh" "${s#unit:}" ;;
    K?) "$R/harness/cluster-run.sh" boot "$s" ;;
    *) "$R/harness/cluster-run.sh" "$s" ;;
  esac
  echo "CHAIN step $s rc=$? epoch $(date +%s)"
done
echo "CHAIN DONE epoch $(date +%s)"
