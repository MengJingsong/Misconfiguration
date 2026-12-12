#!/usr/bin/env bash
# Range-delete 64K confirm run: step 6, operator ways out, on arm M after its failed restarts (pc82, 2026-12-12; DESIGN.md).
#   R-a: same data, storage_compatibility_mode CASSANDRA_4 -> UPGRADING, restart (no data removed)
#   R-b: same data restored from the backup taken before R-a, back to CASSANDRA_4, commit-log segments moved aside, restart
set -uo pipefail
B=/mydata/jingsong-oom/range-delete; H=$B/harness; ARM=${1:-M}; a=$B/arms/$ARM; ev=$a/ev
CTL="bash $H/ctl.sh"; CL="python3 -I $H/cl.py $a"; NT="$a/bin/nodetool -h 127.0.0.1"
log(){ echo "[$(date -u '+%F %T UTC')] $*"; }
sst(){ for t in m other; do echo "sstables ks.$t: $(ls $a/data/data/ks/$t-*/ 2>/dev/null | grep -- '-Data.db' | tr '\n' ' ')"; done; }
clseg(){ echo "commitlog segments: $(ls $a/data/commitlog | grep -c '\.log$')"; }
[ -n "$($CTL pid)" ] && { log "REFUSE: java running"; exit 1; }
rm -rf $B/backup-$ARM-data; cp -a $a/data $B/backup-$ARM-data; log "backup of $ARM data taken ($(du -sh $B/backup-$ARM-data | cut -f1))"
log "R-a: mode UPGRADING on the same data"; $CTL mode $ARM UPGRADING; $CTL start $ARM ra; r=$($CTL ready $ARM ra 300); log "ra $r"
grep -c 'Exception encountered during startup' $a/logs-ra/system.log | sed 's/^/startup-exception lines: /'
if [ "$r" = READY ]; then $CL count 2>&1 | grep -v '^login'; sst; $CTL stop $ARM ra; fi; clseg
log "R-b: restore backup, mode CASSANDRA_4, commit-log segments moved aside"
rm -rf $a/data; cp -a $B/backup-$ARM-data $a/data; $CTL mode $ARM CASSANDRA_4
mkdir -p $a/commitlog-removed; mv $a/data/commitlog/* $a/commitlog-removed/; clseg; sst
$CTL start $ARM rb; r=$($CTL ready $ARM rb 300); log "rb $r"
grep -c 'Exception encountered during startup' $a/logs-rb/system.log | sed 's/^/startup-exception lines: /'
if [ "$r" = READY ]; then $CL count 2>&1 | grep -v '^login'; sst; $CTL stop $ARM rb; fi
log "recover done; $( [ -n "$($CTL pid)" ] && echo 'java STILL RUNNING' || echo 'no java')"
