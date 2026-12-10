#!/bin/bash
# OOM-exp hbase:U12: run the lines of a spec file (default spec.txt) one after another with run.sh; stops at the first
# run whose run.log has ABORT. Usage: batch.sh [spec] [first RUN id to start from]
# A1 (stage 2, 2026-12-10): bash reads scripts incrementally, and the repo on /proj (NFS) is rewritten by other sessions'
# git operations: T-H-X-1 attempt 1 died with "run.sh: error reading input file: Stale file handle". batch.sh therefore
# copies this harness and the Kerberos kit to a node-local folder (same relative layout) and runs from the copy.
HS=$(cd "$(dirname "$0")" && pwd); SPEC=${1:-$HS/spec.txt}; FROM=${2:-}
C=/mydata/jingsong-oom-hbase/U12/code
if [ "${U12_NODE_COPY:-0}" != 1 ]; then
  rm -rf "$C"; mkdir -p "$C/cases/u12"
  cp -a "$HS" "$C/cases/u12/harness"; cp -a "$HS/../../../kerberos" "$C/kerberos"; cp "$SPEC" "$C/spec-run.txt"
  echo "$(date -u +%FT%TZ) node copy $C from $HS; analyze.py $(sha256sum "$C/cases/u12/harness/analyze.py" | cut -d' ' -f1)"
  U12_NODE_COPY=1 exec "$C/cases/u12/harness/batch.sh" "$C/spec-run.txt" "$FROM"
fi
go=0; [ -z "$FROM" ] && go=1
grep -v '^#' "$SPEC" | while read -r RUN ARM BUDGET DIAG EXTRA; do
  [ -z "$RUN" ] && continue
  [ "$RUN" = "$FROM" ] && go=1; [ $go = 1 ] || continue
  RUN=$RUN ARM=$ARM BUDGET=$BUDGET DIAG=$DIAG AEXTRA="$EXTRA" "$HS/run.sh"
  if grep -q ABORT "/mydata/jingsong-oom-hbase/U12/runs/$RUN/run.log" 2>/dev/null; then echo "batch stopped at $RUN (ABORT)"; exit 1; fi
done
