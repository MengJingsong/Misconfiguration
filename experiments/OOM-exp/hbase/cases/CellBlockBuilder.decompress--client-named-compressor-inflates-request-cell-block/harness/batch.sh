#!/bin/bash
# OOM-exp hbase:B3 batch driver. Usage: batch.sh <specfile>
# Each spec line: <runid> VAR=VAL ...   (passed to run.sh as environment); '#' comments.
# Special lines:  S1  -> 4g (dump); if OOM -> 6g; if 6g survives -> 5g   (design §2.8 S1)
#                 S2  -> default heap, k = 4, 8, 12, 16, 24 (r = 4) ascending, stop after two failing steps
# After a run with a heap dump: hprof_summary.py, then the dump is deleted (size + sha256 prefix kept).
# Stops between runs if $B/STOP exists.
B=/mydata/jingsong-oom-hbase/B3
cd $B
echo $$ > $B/batch.pid
log() { echo "$(date -u +%FT%TZ) $*" | tee -a $B/batch.log; }
C=2088284
post() {
  local id=$1 R=$B/runs/$1
  for f in $R/dump/*.hprof; do
    [ -e "$f" ] || continue
    log "$id dump $(stat -c %s $f) B; analysing"
    if python3 -I $B/harness/hprof_summary.py $f $C > $R/out/hprof-summary.txt 2> $R/out/hprof-summary.err && grep -q 'threads with' $R/out/hprof-summary.txt; then
      echo "$id $(basename $f) size=$(stat -c %s $f) sha256=$(sha256sum $f | cut -c1-16) deleted=$(date -u +%FT%TZ)" >> $B/deleted-dumps.txt
      rm -f $f; log "$id dump analysed and deleted"
    else
      log "$id hprof summary FAILED; dump kept"
    fi
  done
}
one() {  # one <runid> VAR=VAL...
  local id=$1; shift
  [ -e $B/STOP ] && { log "STOP file: not starting $id"; exit 0; }
  [ -e $B/runs/$id/RESULT ] && { log "$id already done: $(cat $B/runs/$id/RESULT | tr '\n' ' ')"; return; }
  log "start $id $*"
  env "$@" bash $B/harness/run.sh $id > $B/runs-$id.driver.log 2>&1 < /dev/null
  post $id
  log "end $id $(cat $B/runs/$id/RESULT 2>/dev/null | tr '\n' ' ')"
}
oom() { grep -q -E 'OOM_IN_OUT=yes|KILLED=yes' $B/runs/$1/RESULT 2>/dev/null; }
while read -r line; do
  line=${line%%#*}; [ -z "${line// }" ] && continue
  set -- $line
  case $1 in
    S1)
      one S1-4G HEAP=4g PAYLOAD=bomb K=1 R=1 DUMP=1 TIMEOUT=300
      if oom S1-4G; then
        one S1-6G HEAP=6g PAYLOAD=bomb K=1 R=1 TIMEOUT=300
        if ! oom S1-6G; then one S1-5G HEAP=5g PAYLOAD=bomb K=1 R=1 TIMEOUT=300; fi
      fi ;;
    S2)
      nf=0
      for k in 4 8 12 16 24; do
        one S2-k$k HEAP=default PAYLOAD=bomb K=$k R=4 TIMEOUT=600
        oom S2-k$k && nf=$((nf+1))
        [ $nf -ge 2 ] && break
      done ;;
    *) one "$@" ;;
  esac
done < $1
log "batch $1 done"
rm -f $B/batch.pid
