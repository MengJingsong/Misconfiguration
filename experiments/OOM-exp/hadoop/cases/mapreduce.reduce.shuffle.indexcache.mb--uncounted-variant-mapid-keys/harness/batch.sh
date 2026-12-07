#!/bin/bash
# B8 batch: runs harness/spec.txt line by line (re-read before each run, so lines can be appended while it runs).
# Line: RUN ARM HEAP FMODE LEN KEYS HDIR(-=default) NMEXTRA(-=none, else a yarn-site property line without spaces)
# Skips runs whose folder exists; stops when /mydata/jingsong-oom/B8/STOP-BATCH exists.
B=/mydata/jingsong-oom/B8
log() { echo "$(date +%s%3N) $(date +%T) $*" >> $B/batch.log; }
log "batch start pid $$"
while true; do
  [ -e $B/STOP-BATCH ] && { log "STOP-BATCH seen"; break; }
  line=$(grep -v '^#' $B/harness/spec.txt | while read -r run rest; do [ -n "$run" ] && [ ! -e $B/runs/$run ] && { echo "$run $rest"; break; }; done)
  [ -z "$line" ] && { log "no more runs"; break; }
  read -r RUN ARM HEAP FMODE LEN KEYS HDIR NMX <<< "$line"
  [ "$HDIR" = - ] && HDIR=$B/hadoop
  [ "$NMX" = - ] && NMX=""
  log "start $line"
  RUN=$RUN ARM=$ARM HEAP=$HEAP MODE=attack FMODE=$FMODE LEN=$LEN KEYS=$KEYS HDIR=$HDIR NMEXTRA="$NMX" bash $B/harness/run.sh > $B/runs-$RUN.console 2>&1
  log "end $RUN rc=$? $(grep -E 'victim NM=|kAtFirstFail' $B/runs/$RUN/run.log | tail -2 | cut -d' ' -f3- | tr '\n' ' ')"
  left=$(ps -ww -u $(id -un) -o pid=,args= | grep -E '[N]odeManager|[R]esourceManager|[N]ameNode|[D]ataNode|[Y]arnChild|[M]RAppMaster|[I]xFlood' | grep -c .)
  [ "$left" != 0 ] && { log "leftover processes $left: stop batch"; break; }
  sleep 10
done
log "batch end"
