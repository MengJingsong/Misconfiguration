#!/usr/bin/env bash
# B3 whole-process tier (B3e with S4-A5): one compaction-stress run. Usage: run-b3.sh <n> <stock|unbounded> <S> <T> <G> <none|3s|10s>
set -uo pipefail
N=$1; BUILD=$2; S=$3; T=$4; G=$5; THR=$6
export WORK=/mydata/jingsong-cass-s4/o64/work
OUT=/mydata/jingsong-cass-s4/o64/run1/b3; mkdir -p $OUT
exec > >(tee -a $OUT/command.log) 2>&1
leftover() { ps -u $(id -un) -o pid=,args= | awk '/org.apache.cassandra.stress.CompactionStress/ && !/awk/'; }
[ $BUILD = stock ] && COPY=$WORK/c509 || COPY=$WORK/c509-unbounded
BYTEMAN=$WORK/c509/build/lib/jars/byteman-4.0.20.jar     # S4-A5
TAG=r$N-$BUILD-S$S-T$T-G$G-$THR
RUN=$WORK/runs/b3-$TAG
FREEK=$(df -k --output=avail /mydata | tail -1)
echo "== [$(date -u +%FT%TZ)] B3 run $TAG free=${FREEK}KiB"
[ "$FREEK" -lt $((3*1024*1024)) ] && { echo ABORT-DISK; exit 2; }
[ -z "$(leftover)" ] || { echo "LEFTOVER before run"; leftover; exit 3; }
cd $COPY; export CASSANDRA_HOME=$PWD
rm -rf $RUN $CASSANDRA_HOME/data; mkdir -p $RUN/data
export JVM_OPTS="-Xms4g -Xmx4g -XX:+UseG1GC -Xlog:gc:file=$RUN/gc.log"
case $THR in
  3s)  JVM_OPTS="$JVM_OPTS -javaagent:$BYTEMAN=script:$WORK/slow-diskwriter.btm";;
  10s) JVM_OPTS="$JVM_OPTS -javaagent:$BYTEMAN=script:$WORK/slow-diskwriter-10s.btm";;
esac
echo "+ CASSANDRA_HOME=$CASSANDRA_HOME JVM_OPTS=\"$JVM_OPTS\""
echo "+ timeout 1800 tools/bin/compaction-stress write -d $RUN/data -p $WORK/s3probe.yaml -g $G -t $T -b $S -c 4000000"
T0=$(date +%s%3N); echo $T0 > $RUN/t0
timeout 1800 tools/bin/compaction-stress write -d $RUN/data -p $WORK/s3probe.yaml -g $G -t $T -b $S -c 4000000 > $RUN/out.txt 2>&1 &
TPID=$!
sleep 5; PID=$(leftover | awk '{print $1}' | sort -n | tail -1); echo $PID > $RUN/pid; echo "  timeout-pid=$TPID jvm-pid=$PID"
[ -n "$PID" ] || { echo "NO-JVM"; wait $TPID; cat $RUN/out.txt | tail -20; exit 4; }
( while kill -0 $PID 2>/dev/null; do
    echo "T $(date +%s%3N)" >> $RUN/histo.txt
    jcmd $PID GC.class_histogram 2>/dev/null | grep -E 'SSTableSimpleUnsortedWriter\$Buffer|^Total' >> $RUN/histo.txt
    grep VmRSS /proc/$PID/status >> $RUN/rss.txt 2>/dev/null
    A=$(df -k --output=avail /mydata | tail -1); echo "$(date +%s) $A" >> $RUN/df.txt
    if [ "$A" -lt $((3*1024*1024)) ]; then echo "ABORT-DISK $(date -u +%FT%TZ)" | tee -a $RUN/histo.txt; kill $PID; fi
    sleep 10; done ) &
S1=$!
( while kill -0 $PID 2>/dev/null; do
    jstack $PID 2>/dev/null | grep -c 'SSTableSimpleUnsortedWriter.put' >> $RUN/inPut.txt; sleep 1; done ) &
S2=$!
wait $TPID; echo "  exit=$?"; wait $S1 $S2      # not a bare wait: bash 5.1 also waits for the tee process substitution
echo "  exit/elapsed_ms=$(( $(date +%s%3N) - T0 ))"
ls -l $RUN/data/*/*/*-Data.db 2>/dev/null | awk '{print $5}' > $RUN/datadb-sizes.txt
du -sb $RUN/data > $RUN/data-du.txt
rm -rf $RUN/data $CASSANDRA_HOME/data
[ -z "$(leftover)" ] && echo "  clean" || { echo "  LEFTOVER"; leftover; }
ps -u $(id -un) -o pid=,args= | awk '/jcmd|jstack|jmap/ && !/awk/'
grep -E 'Finished writing|Exception|Error|ERROR' $RUN/out.txt | head -5 | sed 's/^/  out: /'
echo "  Data.db count: $(wc -l < $RUN/datadb-sizes.txt)  inPut samples: $(wc -l < $RUN/inPut.txt)  >=1: $(awk '$1>=1' $RUN/inPut.txt | wc -l)"
mkdir -p $OUT/$TAG; cp $RUN/out.txt $RUN/histo.txt $RUN/rss.txt $RUN/inPut.txt $RUN/gc.log $RUN/datadb-sizes.txt $RUN/data-du.txt $RUN/df.txt $RUN/t0 $RUN/pid $OUT/$TAG/ 2>/dev/null
echo "B3-RUN-DONE $TAG"
