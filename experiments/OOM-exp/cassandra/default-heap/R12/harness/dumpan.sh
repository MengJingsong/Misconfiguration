#!/usr/bin/env bash
# A11 R12: dumpan.sh <run-id> [keep]  — V5 analysis of the run's heap dump with stage 2's unchanged scripts
# (hprof_oome_thread.py, holders.py, owners.py), nice 19 / idle I/O; then deletes the dump (unless "keep").
# A dump is used only if stdout.txt has "Heap dump file created" (shipped dump on OOM) or it is the instcheck's jcmd dump.
W=/mydata/jingsong-oom/a11-R12; H=$W/harness; RID=$1; R=$W/runs/$RID; DD=/dev/shm/a11r12/dump-$RID
exec >> $R/dumpan.log 2>&1
log(){ echo "$(date +%FT%T) $*"; }
f=$(ls $DD/*.hprof 2>/dev/null | head -1)
[ -n "$f" ] || { log "no dump in $DD"; exit 0; }
if ! grep -q "Heap dump file created" $R/stdout.txt 2>/dev/null && [ ! -e $R/jcmd-dump.txt ]; then log "dump not complete (no 'Heap dump file created'): not used"; [ "${2:-}" = keep ] || rm -f "$f"; exit 0; fi
log "dump $f $(stat -c %s $f) B"
N="nice -n 19 ionice -c3"
log "oome-thread start"; $N python3 -I $H/hprof_oome_thread.py "$f" 40 > $R/dump-oome-thread.txt 2>&1; log "oome-thread end rc=$?"
log "holders start"; /usr/bin/time -v $N python3 -I $H/holders.py "$f" > $R/dump-holders.txt 2> $R/dump-holders.time; log "holders end rc=$?"
log "owners start"; /usr/bin/time -v $N python3 -I $H/owners.py "$f" > $R/dump-owners.txt 2> $R/dump-owners.time; log "owners end rc=$?"
[ "${2:-}" = keep ] || { rm -f "$f"; log "dump deleted"; }
