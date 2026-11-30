#!/usr/bin/env bash
# Unit tier (B2e with S4-A1, S4-A2, S4-A7): QueueProbe runs, one JVM per (copy, S, mode), in B2e's order.
set -uo pipefail
export WORK=/mydata/jingsong-cass-s4/o64/work
OUT=/mydata/jingsong-cass-s4/o64/run1/unit; mkdir -p $OUT
exec > >(tee -a $OUT/command.log) 2>&1
cp_of() { echo "$1/build/classes/main:$1/build/lib/jars/*:$1/lib/*"; }
JOPTS="$(grep -h '^-' $WORK/c509/conf/jvm-clients.options $WORK/c509/conf/jvm11-clients.options | tr '\n' ' ')"
EXCL='-XX:CompileCommand=exclude,org/apache/cassandra/io/sstable/SSTableSimpleUnsortedWriter$DiskWriter.run'   # S4-A2
leftover() { ps -u $(id -un) -o pid=,args= | awk '/QueueProbe/ && !/awk/'; }
one() {
  local COPY=$1 S=$2 MODE=$3
  local ROWS=$((8*S*1024))
  local RUN=$WORK/runs/$(basename $COPY)-S$S-$MODE
  local FREEK=$(df -k --output=avail /mydata | tail -1)
  echo "== [$(date -u +%FT%TZ)] run $(basename $COPY) S=$S MODE=$MODE ROWS=$ROWS free=${FREEK}KiB"
  if [ "$FREEK" -lt $((3*1024*1024)) ]; then echo "ABORT-DISK"; exit 2; fi
  [ -z "$(leftover)" ] || { echo "LEFTOVER before run"; leftover; exit 3; }
  rm -rf $RUN; mkdir -p $RUN
  echo "+ timeout 900 java -Xms2g -Xmx2g -XX:+UseG1GC -Xlog:gc:file=$RUN/gc.log $EXCL \$JOPTS -Dcassandra.logdir=$RUN -Dlogback.configurationFile=$WORK/c509/conf/logback-tools.xml -cp $WORK/probe-classes:$(cp_of $COPY) QueueProbe $S $MODE $ROWS $RUN/data 30"
  timeout 900 java -Xms2g -Xmx2g -XX:+UseG1GC -Xlog:gc:file=$RUN/gc.log "$EXCL" $JOPTS \
    -Dcassandra.logdir=$RUN -Dlogback.configurationFile=$WORK/c509/conf/logback-tools.xml \
    -cp "$WORK/probe-classes:$(cp_of $COPY)" QueueProbe $S $MODE $ROWS $RUN/data 30 > $RUN/out.txt 2>&1 &
  local JPID=$!
  # S4-A7: the JVM's own PID from the probe's first line
  until grep -q '^PID=' $RUN/out.txt 2>/dev/null || ! kill -0 $JPID 2>/dev/null; do sleep 0.5; done
  local VPID=$(sed -n 's/^PID=//p' $RUN/out.txt | head -1)
  echo "  timeout-pid=$JPID jvm-pid=$VPID"
  if [ $MODE = stall ]; then
    until grep -q '^HOLD t=5s' $RUN/out.txt || ! kill -0 $JPID 2>/dev/null; do sleep 1; done
    jmap -histo:live $VPID | grep 'SSTableSimpleUnsortedWriter\$Buffer' > $RUN/histo.txt
    jstack $VPID > $RUN/jstack-hold.txt 2>&1      # extra evidence: where DiskWriter and producer are parked
  else
    while kill -0 $JPID 2>/dev/null; do
      jmap -histo:live $VPID 2>/dev/null | grep 'SSTableSimpleUnsortedWriter\$Buffer' >> $RUN/histo.txt; echo "--- $(date +%s%3N)" >> $RUN/histo.txt; sleep 2; done
  fi
  wait $JPID; local RC=$?; echo "exit=$RC" >> $RUN/out.txt
  find $RUN/data -name '*-Data.db' | wc -l > $RUN/datadb-count.txt
  du -sm $RUN/data >> $RUN/datadb-count.txt
  rm -rf $RUN/data
  [ -z "$(leftover)" ] && echo "  clean" || { echo "  LEFTOVER"; leftover; }
  grep -E '^(WRITER|BASE|STATE|RESULT|exit)' $RUN/out.txt | sed 's/^/  /'
  cat $RUN/datadb-count.txt | sed 's/^/  datadb: /'
  mkdir -p $OUT/$(basename $RUN); cp $RUN/out.txt $RUN/histo.txt $RUN/datadb-count.txt $RUN/gc.log $OUT/$(basename $RUN)/ 2>/dev/null
  [ -f $RUN/jstack-hold.txt ] && cp $RUN/jstack-hold.txt $OUT/$(basename $RUN)/
  if [ $RC -ne 0 ]; then echo "STOP: run exited $RC (runbook stops at the first step it cannot run)"; tail -15 $RUN/out.txt; exit 5; fi
}
cp_of2() { echo "$1/build/classes/main:$1/build/lib/jars/*:$1/lib/*"; }
cp /mydata/jingsong-cass-s4/o64/harness/QueueProbe.java $WORK/probe/ && rm -rf $WORK/probe-classes/* && \
  javac -cp "$(cp_of2 $WORK/c509)" -d $WORK/probe-classes $WORK/probe/QueueProbe.java && echo "probe compiled $(md5sum $WORK/probe/QueueProbe.java)" || exit 6
echo "UNIT-START $(date -u +%FT%TZ)"; java -version 2>&1 | head -1
for S in 4 16 64; do one $WORK/c509 $S stall; done
for S in 4 16 64; do one $WORK/c509 $S free; done
one $WORK/c509-unbounded 16 stall
one $WORK/c509-unbounded 16 free
echo "UNIT-DONE $(date -u +%FT%TZ)"
