#!/bin/bash
# U12 RPC-TLS: run the lines "RUN ARM" of a spec file one after another with run_tls.sh (node copy; case A1 (b): never
# run bash scripts from the NFS repo). Stops at the first run whose run.log has ABORT. Usage (on the node):
#   queue.sh <spec> [first RUN]       (the code copy must exist: see README "Harness")
B=/mydata/jingsong-oom/hbase-u12-tls
SPEC=${1:?spec}; FROM=${2:-}
H=$B/code/rpc-tls/harness
go=0; [ -z "$FROM" ] && go=1
grep -v '^#' "$SPEC" | while read -r RUN ARM; do
  [ -z "$RUN" ] && continue
  [ "$RUN" = "$FROM" ] && go=1; [ $go = 1 ] || continue
  echo "$(date -u +%FT%TZ) start $RUN $ARM"
  RUN=$RUN ARM=$ARM "$H/run_tls.sh" > /dev/null 2>&1
  echo "$(date -u +%FT%TZ) end   $RUN: $(grep -E 'OUTCOME|ABORT' "$B/runs/$RUN/run.log" | tail -1 | cut -d' ' -f3-)"
  if grep -q ABORT "$B/runs/$RUN/run.log" 2>/dev/null; then echo "queue stopped at $RUN (ABORT)"; exit 1; fi
done
