#!/bin/bash
# C7 one run (design §2.5–§2.7), from a clean start: $B/data restored from the golden copy (load.sh), pseudo-distributed
# ZooKeeper + HMaster + RegionServer via hbase-daemon.sh (shipped defaults; conf-int adds only hbase.table.max.rowsize =
# 268435456 for the intervention arms), RS in a user scope with MemorySwapMax=0 (no memory limit), readiness wait
# (C7Wait), samplers, B0 window, victim probe from 30 s before the latch, C7Get, endpoint wait, 120-s tail, extraction, stop.
# Env: RUN ARM HEAP(2g|1536m|4g|8g|16g|default) CONF(default|int) ROWS(r1,r2,..) [THEN(rows run after ROWS)] M(1|2)
#      DEADLINE(s from the latch) DIAG(0|hprof|histo|histo-hprof: amendment A1) [CAL=1: 180-s idle + class histogram before the Gets]
set -u
source /mydata/jingsong-oom-hbase/C7/harness/lib.sh
R=$B/runs/$RUN; THEN=${THEN:-}; CAL=${CAL:-0}
rm -rf $R; mkdir -p $R/logs $R/pids $R/s
note "RUN=$RUN ARM=$ARM HEAP=$HEAP CONF=$CONF ROWS=$ROWS THEN=$THEN M=$M DEADLINE=$DEADLINE DIAG=$DIAG CAL=$CAL"
for i in $(seq 120); do hbase_up || break; sleep 1; done   # a previous run's cleanup JVM may still be exiting
if hbase_up; then note "ABORT: HBase JVM or port already up (leftover daemons) after 120 s: $(pgrep -u $USER -af 'Dproc_' | cut -c1-200)"; exit 1; fi
if pgrep -u $USER -f 'java.* (C7Get|C7Probe|C7Wait|C7Load)' >/dev/null; then note "ABORT: client JVM left"; exit 1; fi
T0=$(date +%s); restore_data; note "data restored from golden in $(( $(date +%s) - T0 )) s"
CONFDIR=$B/conf; [ "$CONF" = int ] && CONFDIR=$B/conf-int
cp -r $CONFDIR $R/conf-used
free -b > $R/free-before.txt; cat /proc/swaps >> $R/free-before.txt
RSOPTS="-Xloggc:$R/logs/gc-rs-%p.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime -XX:+UnlockDiagnosticVMOptions -XX:+LogVMOutput -XX:LogFile=$R/logs/rs-vm-%p.log"
case "$DIAG" in *hprof*) RSOPTS="$RSOPTS -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$R/rs-oom.hprof";; esac
start_cluster $CONFDIR $HEAP "$RSOPTS"
CPX="$(CP $CONFDIR)"
java -Xmx512m -cp "$CPX" C7Wait 900 > $R/wait.log 2>&1; WX=$?
note "C7Wait exit $WX: $(grep -E 'READY|TIMEOUT' $R/wait.log | cut -c1-120)"
if [ $WX != 0 ]; then note "INVALID: cluster not ready"; kill_cluster; exit 2; fi
curl -s -m 10 http://localhost:16030/conf > $R/rs-conf.xml
curl -s -m 10 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server' > $R/jmx-server-pre.json
note "pre: compactionQueueLength=$(grep -o '"compactionQueueLength": [0-9]*' $R/jmx-server-pre.json | grep -o '[0-9]*$') storeFileCount=$(grep -o '"storeFileCount": [0-9]*' $R/jmx-server-pre.json | grep -o '[0-9]*$') rowsize=$(grep -o 'hbase.table.max.rowsize</name><value>[0-9]*' $R/rs-conf.xml | sed 's/.*<value>//')"
python3 $HS/sampler.py jmx $RSPID $R/jmx.jsonl $R/s/stop & SP1=$!
python3 $HS/sampler.py proc $RSPID $R/proc.jsonl $R/s/stop & SP2=$!
jstat -gc -t $RSPID 500 > $R/jstat.log 2>&1 & SP3=$!
if [ "$CAL" = 1 ]; then
  note "CAL: idle 180 s"; sleep 180
  jcmd $RSPID GC.class_histogram > $R/histo-idle.txt 2>&1; note "CAL idle histogram total: $(tail -1 $R/histo-idle.txt)"
else
  note "B0 window 60 s"; sleep 60
fi
HADOOP_USER_NAME=victim java -Xmx512m -cp "$CPX" C7Probe $R/s/probe-stop > $R/probe.log 2>&1 & PP=$!
sleep 30
free -b > $R/free-prelatch.txt
RS_EXIT=""
check_rs() { if [ -z "$RS_EXIT" ] && ! kill -0 $RSPID 2>/dev/null; then RS_EXIT=$(date +%s%3N); note "RS process gone (epoch ms $RS_EXIT)"; fi; }
getphase() {  # <tag> <rows>
  local TAG=$1 ROWSX=$2
  java -Xmx24g -cp "$CPX" C7Get --rows $ROWSX --m $M --deadline $DEADLINE > $R/client-$TAG.log 2>&1 & local AP=$!
  local i; for i in $(seq 120); do grep -q ' LATCH ' $R/client-$TAG.log && break; kill -0 $AP 2>/dev/null || break; sleep 0.5; done
  local TL=$(awk '/ LATCH /{print $1; exit}' $R/client-$TAG.log); note "client $TAG ($ROWSX) latch at ${TL:-none}"
  [ "$TAG" = main ] && T_LATCH=${TL:-0}
  if [[ "$DIAG" == *histo* ]] && [ "$TAG" = main ]; then ( sleep 10; jmap -histo $RSPID > $R/histo-10s.txt 2>&1; echo "$(ts) jmap -histo done" >> $R/run.log ) & fi
  while kill -0 $AP 2>/dev/null; do
    check_rs
    if [ -n "$RS_EXIT" ] && [ $(( $(date +%s%3N) - RS_EXIT )) -gt 30000 ]; then note "RS exit + 30 s: stopping client $TAG"; kill $AP; sleep 1; kill -9 $AP 2>/dev/null; break; fi
    sleep 0.5
  done
  wait $AP 2>/dev/null
  note "client $TAG ended: $(grep -E ' END ' $R/client-$TAG.log | cut -c1-200)"
}
T_LATCH=0
getphase main "$ROWS"
check_rs
if [ -n "$THEN" ] && [ -z "$RS_EXIT" ]; then getphase then "$THEN"; fi
note "tail 120 s"
for i in $(seq 240); do check_rs; sleep 0.5; done
if kill -0 $RSPID 2>/dev/null; then RS_UP=1; note "RS ALIVE 120 s after the last Get"
  curl -s -m 10 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC' > $R/jmx-ipc-post.json
  curl -s -m 10 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server' > $R/jmx-server-post.json
  jcmd $RSPID GC.class_histogram > $R/histo-post.txt 2>&1
else RS_UP=0; fi
touch $R/s/probe-stop $R/s/stop
sleep 3; kill $PP $SP1 $SP2 $SP3 2>/dev/null
free -b > $R/free-after.txt
RSLOG=$(ls $R/logs/hbase-$USER-regionserver-*.log | head -1)
{
  echo "RUN=$RUN ARM=$ARM HEAP=$HEAP CONF=$CONF ROWS=$ROWS THEN=$THEN M=$M T_LATCH=$T_LATCH RS_EXIT=${RS_EXIT:-none} RS_UP_AT_END=$RS_UP"
  [ -n "$RS_EXIT" ] && echo "RS exit after latch: $(( RS_EXIT - T_LATCH )) ms (sampling resolution 0.5 s)"
  echo "--- RS VM output log (LogVMOutput) OOM / kill lines"; grep -h -n -B1 -A3 -E 'OutOfMemoryError|kill -9|Dumping heap|Heap dump file' $R/logs/rs-vm-*.log 2>/dev/null | head -30
  echo "--- rs .out"; grep -h -n -E 'OutOfMemoryError|kill -9|Killed' $R/logs/hbase-$USER-regionserver-*.out | head
  echo "--- rs .log first OutOfMemoryError (with 45 lines)"; grep -n -m1 -B3 -A45 'java.lang.OutOfMemoryError' $RSLOG
  echo "--- rs .log FATAL / abort"; grep -n -E 'FATAL|Run out of memory|ABORTING' $RSLOG | head -10 | cut -c1-400
  echo "--- responseTooLarge ($(grep -c 'responseTooLarge' $RSLOG))"; grep 'responseTooLarge' $RSLOG | cut -c1-700 | head -40
  echo "--- RowTooBig WARN ($(grep -c 'Max row size allowed' $RSLOG))"; grep 'Max row size allowed' $RSLOG | cut -c1-400 | head -5
  echo "--- clients"; for f in $R/client-*.log; do echo "## $f"; grep -E '^[0-9]{13} ' $f | grep -v ' LOC ' | cut -c1-500 | tail -70; done
  echo "--- probe"; awk -v t=$T_LATCH '$2=="OK"{ if ($1<t) okb++; else oka++ } $2=="ERR"{ if ($1<t) eb++; else ea++ } END {print "before latch OK=" okb+0 " ERR=" eb+0 "; after OK=" oka+0 " ERR=" ea+0}' $R/probe.log
} > $R/endpoint.txt 2>&1
kill_cluster
sudo -n dmesg -T 2>/dev/null | tail -100 | grep -i -E 'killed process|out of memory' > $R/dmesg-oom.txt
note "run done; folder $(du -sh $R | cut -f1)"
