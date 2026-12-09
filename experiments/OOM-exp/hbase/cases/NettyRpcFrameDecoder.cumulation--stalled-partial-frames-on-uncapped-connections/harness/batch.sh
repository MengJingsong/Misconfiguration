#!/bin/bash
# OOM-exp hbase:C10 batch driver. Usage: batch.sh <specfile>
# Spec line: <runid> VAR=VAL ...  (environment for run.sh); '#' comments. One run at a time; each run gets a private
# copy of run.sh (a running bash reads its script lazily). Stops between runs if $B/STOP exists; skips finished runs.
B=/mydata/jingsong-oom-hbase/C10
cd $B
SPEC=$1
echo $$ > $B/batch.pid
log() { echo "$(date -u +%FT%TZ) $*" | tee -a $B/batch.log; }
while read -r line; do
  line=${line%%#*}; [ -z "${line// }" ] && continue
  set -- $line; id=$1; shift
  [ -e $B/STOP ] && { log "STOP file: not starting $id"; break; }
  [ -e $B/runs/$id/out/summary.txt ] && { log "$id already done"; continue; }
  [ -e $B/runs/$id ] && { log "$id: stale run dir, moved to $B/runs-aborted/$id.$(date +%s)"; mkdir -p $B/runs-aborted; mv $B/runs/$id $B/runs-aborted/$id.$(date +%s); }
  mkdir -p $B/runscripts; cp $B/harness/run.sh $B/runscripts/run-$id.sh
  log "start $id $*"
  env RUN=$id "$@" bash $B/runscripts/run-$id.sh > $B/runs-$id.driver.log 2>&1 < /dev/null
  log "end $id: $(grep -m1 -E 'OutOfDirectMemoryError lines' $B/runs/$id/out/endpoint.txt 2>/dev/null) RS_UP=$(grep -o 'RS_UP_AT_END=[01]' $B/runs/$id/out/endpoint.txt 2>/dev/null)"
done < $SPEC
log "batch $SPEC done"
rm -f $B/batch.pid
