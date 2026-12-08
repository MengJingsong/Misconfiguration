#!/bin/bash
# B13 batch: runs harness/<spec> line by line (re-read before each run, so lines can be appended while it runs).
# Line: RUN ARM HEAP K N DS R MODE HDIR(-) DUMP ENDDUMP FAILS MAXSEC X245 NMEXTRA(- or one yarn-site property, no spaces)
# Skips runs whose folder exists; stops when /mydata/jingsong-oom/B13/STOP-BATCH exists or a process is left over.
B=/mydata/jingsong-oom/B13; SPEC=$B/harness/${1:-spec.txt}
log() { echo "$(date +%s%3N) $(date +%T) $*" >> $B/batch.log; }
log "batch start pid $$ spec $SPEC"
while true; do
  [ -e $B/STOP-BATCH ] && { log "STOP-BATCH seen"; break; }
  line=$(grep -v '^#' $SPEC | while read -r run rest; do [ -n "$run" ] && [ ! -e $B/runs/$run ] && { echo "$run $rest"; break; }; done)
  [ -z "$line" ] && { log "no more runs"; break; }
  read -r RUN ARM HEAP K N DS R MODE HDIR DUMP ENDDUMP FAILS MAXSEC X245 NMX <<< "$line"
  [ "$HDIR" = - ] && HDIR=$B/hadoop
  [ "$NMX" = - ] && NMX=""
  log "start $line"
  RUN=$RUN ARM=$ARM HEAP=$HEAP K=$K N=$N DS=$DS R=$R MODE=$MODE HDIR=$HDIR DUMP=$DUMP ENDDUMP=$ENDDUMP FAILS=$FAILS MAXSEC=$MAXSEC X245=$X245 NMEXTRA="$NMX" \
    bash $B/harness/run.sh > $B/runs-$RUN.console 2>&1
  log "end $RUN rc=$? $(grep -E 'endpoint seen|stop:|victim NM=' $B/runs/$RUN/run.log | cut -d' ' -f3- | tr '\n' ' ')"
  left=$(ps -ww -u $(id -un) -o pid=,args= | grep -E '[N]odeManager|[R]esourceManager|[N]ameNode|[D]ataNode|[A]pplicationMaster|[b]13-container|[m]kfiles\.py' | grep -c .)
  [ "$left" != 0 ] && { log "leftover processes $left: stop batch"; break; }
  sleep 10
done
log "batch end"
