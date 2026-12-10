#!/bin/bash
# OOM-exp hbase:U12: run the lines of a spec file (default spec.txt) one after another with run.sh; stops at the first
# run whose run.log has ABORT. Usage: batch.sh [spec] [first RUN id to start from]
HS=$(cd "$(dirname "$0")" && pwd); SPEC=${1:-$HS/spec.txt}; FROM=${2:-}
go=0; [ -z "$FROM" ] && go=1
grep -v '^#' "$SPEC" | while read -r RUN ARM BUDGET DIAG EXTRA; do
  [ -z "$RUN" ] && continue
  [ "$RUN" = "$FROM" ] && go=1; [ $go = 1 ] || continue
  RUN=$RUN ARM=$ARM BUDGET=$BUDGET DIAG=$DIAG AEXTRA="$EXTRA" "$HS/run.sh"
  if grep -q ABORT "/mydata/jingsong-oom-hbase/U12/runs/$RUN/run.log" 2>/dev/null; then echo "batch stopped at $RUN (ABORT)"; exit 1; fi
done
