#!/bin/bash
# hbase:B2 one run (design §2.5–§2.7) from a clean start on pc91: fresh copy of the distribution (base or i1), fresh
# conf/rootdir/ZooKeeper data, pseudo-distributed ZooKeeper + HMaster + RegionServer via hbase-daemon.sh (shipped
# defaults; only hbase.tmp.dir, hbase.rootdir, hbase.zookeeper.property.dataDir and hbase.cluster.distributed=true set),
# HMaster in a user scope with MemorySwapMax=0 (no memory limit), meta-ready check, instruments (jstat 100 ms, GC log,
# NMT/direct 1 s, K poll 1 s, master liveness 0.5 s), victim probe, attacker warm-up, 30 s baseline, go, workload,
# 60 s hold (or master exit), final readings, endpoint extraction, stop, leftovers, trim.
# Env: RUN ARM HEAP(2g|3g|...|default) BUILD(base|i1) JFR(0|1) HPROF(0|1) CTRLDUMP(0|1)
#      LOADS="cpw:waves:bytes:gap [cpw:waves:bytes:gap ...]"  (several = one client each, 30 s apart, same session)
set -u
B=/mydata/jingsong-oom-hbase/B2; R=$B/runs/$RUN; HS=$B/harness
LIB=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib
J8=/usr/lib/jvm/java-8-openjdk-amd64
export JAVA_HOME=$J8 PATH=$J8/bin:/usr/local/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_OPTS HBASE_HEAPSIZE HBASE_OFFHEAPSIZE HBASE_REGIONSERVER_OPTS HBASE_MASTER_OPTS HBASE_ZOOKEEPER_OPTS
JFR=${JFR:-0}; HPROF=${HPROF:-0}; CTRLDUMP=${CTRLDUMP:-0}
ts() { date '+%F %T.%3N'; }
note() { echo "$(ts) $*" | tee -a $R/run.log; }
rm -rf $R; mkdir -p $R/logs $R/pids $R/s
note "RUN=$RUN ARM=$ARM HEAP=$HEAP BUILD=$BUILD JFR=$JFR HPROF=$HPROF CTRLDUMP=$CTRLDUMP LOADS='$LOADS'"
if pgrep -u $USER -f 'proc_(zookeeper|master|regionserver)' >/dev/null || ss -ltn | grep -qE ':(2181|160[0-3][0-9]) '; then
  note "ABORT: HBase JVM or port already up"; exit 1; fi
free -b > $R/free-before.txt
SRC=/mydata/jingsong-s4-hbase/hbase-2.6.7; [ "$BUILD" = i1 ] && SRC=$B/dist-i1
cp -a $SRC $R/hbase; H=$R/hbase
sha256sum $H/lib/hbase-server-2.6.7.jar > $R/server-jar.sha
cp -r $H/conf $R/conf
python3 - "$R" <<'PY'
import sys, re
R = sys.argv[1]; p = R + '/conf/hbase-site.xml'; s = open(p).read()
s = s.replace('<value>./tmp</value>', '<value>%s/tmp</value>' % R)
s = re.sub(r'(<name>hbase.cluster.distributed</name>\s*<value>)false(</value>)', r'\1true\2', s)
add = ('  <property>\n    <name>hbase.rootdir</name>\n    <value>file://%s/root</value>\n  </property>\n'
       '  <property>\n    <name>hbase.zookeeper.property.dataDir</name>\n    <value>%s/zk</value>\n  </property>\n'
       % (R, R))
s = s.replace('</configuration>', add + '</configuration>')
open(p, 'w').write(s)
PY
diff -r /mydata/jingsong-s4-hbase/hbase-2.6.7/conf $R/conf > $R/conf-diff.txt
export HBASE_CONF_DIR=$R/conf HBASE_LOG_DIR=$R/logs HBASE_PID_DIR=$R/pids
cd $R
HBASE_HEAPSIZE=1g $H/bin/hbase-daemon.sh start zookeeper > $R/s/start-zk.out 2>&1
sleep 3
MOPTS="-Xloggc:$R/logs/gc-master-%p.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCTimeStamps -XX:+PrintGCApplicationStoppedTime -XX:NativeMemoryTracking=summary -XX:+UnlockDiagnosticVMOptions -XX:+LogVMOutput -XX:LogFile=$R/logs/master-vm-%p.log"
[ "$HPROF" = 1 ] && MOPTS="$MOPTS -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$R/master.hprof"
HSENV=(); [ "$HEAP" != default ] && HSENV=(HBASE_HEAPSIZE=$HEAP)
systemd-run --user --scope -q -p MemorySwapMax=0 --unit=b2-master-$RUN \
  env "${HSENV[@]}" HBASE_MASTER_OPTS="$MOPTS" $H/bin/hbase-daemon.sh start master > $R/s/start-master.out 2>&1
note "master scope: $(systemctl --user show b2-master-$RUN.scope -p MemorySwapMax -p MemoryMax 2>/dev/null | tr '\n' ' ')"
sleep 2
HBASE_HEAPSIZE=1g $H/bin/hbase-daemon.sh start regionserver > $R/s/start-rs.out 2>&1
sleep 1
MPID=$(cat $R/pids/hbase-$USER-master.pid); RSPID=$(cat $R/pids/hbase-$USER-regionserver.pid); ZPID=$(cat $R/pids/hbase-$USER-zookeeper.pid)
note "pids zk=$ZPID master=$MPID rs=$RSPID"
python3 $LIB/jvm.py ready hbase master --timeout 180 > $R/ready-master.json 2>&1
CP="$R/conf:$H/lib/*:$H/lib/client-facing-thirdparty/*:$HS/classes"
java -Xmx256m -cp "$CP" MetaReady 240 > $R/metaready.log 2>&1
note "ready: $(tr -d '\n' < $R/ready-master.json | cut -c1-200) | $(tail -1 $R/metaready.log)"
jcmd $MPID VM.flags > $R/master-vmflags.txt 2>&1
ps -o args= -p $MPID > $R/master-cmdline.txt
jcmd $RSPID VM.flags > $R/rs-vmflags.txt 2>&1; jcmd $ZPID VM.flags > $R/zk-vmflags.txt 2>&1
MHOST=$(python3 -c 'import socket;print(socket.getfqdn())')
curl -s -m 10 http://$MHOST:16010/conf > $R/master-conf.xml
# instruments
jstat -gc -t $MPID 100 > $R/jstat.log 2>&1 &
SP1=$!
python3 $LIB/jvm.py direct $MPID > $R/direct-warmup.json 2>&1    # starts the local JMX agent before the baseline
( while kill -0 $MPID 2>/dev/null && [ ! -e $R/s/stop ]; do echo "### $(date +%s%3N) $(python3 $LIB/jvm.py direct $MPID 2>&1 | tr -d '\n ')"; sleep 1; done ) > $R/direct.log 2>&1 &
SP2=$!
IPC='Hadoop:service=HBase,name=Master,sub=IPC'
python3 $LIB/jvm.py poll $MPID 1000 900 "$IPC#queueSize" "$IPC#numActivePriorityHandler" "$IPC#numCallsInPriorityQueue" \
  "$IPC#exceptions.callQueueTooBig" "$IPC#numOpenConnections" "$IPC#receivedBytes" > $R/k-poll.tsv 2>&1 &
SP3=$!
( while kill -0 $MPID 2>/dev/null; do sleep 0.5; done; echo "MASTER_GONE $(date +%s%3N)" ) > $R/s/master-exit.txt 2>&1 &
SP4=$!
HADOOP_USER_NAME=victim java -Xmx256m -cp "$CP" VictimProbe $R/s/probe-stop > $R/probe.log 2>&1 &
PP=$!
python3 $LIB/jvm.py live-heap $MPID > $R/live-heap-base.json 2>&1
note "baseline live heap: $(python3 -c "import json;d=json.load(open('$R/live-heap-base.json'));print(d.get('live_bytes', d))" 2>&1 | cut -c1-200)"
# attacker(s)
ATT() { java -Xmx3g -XX:MaxDirectMemorySize=6g -cp "$CP" RsFatalBomb $1 $2 $3 $4 $R/s/go $6 > $R/attacker-$5.log 2>&1; }
i=0; T_GO=""; ENDS=()
for L in $LOADS; do
  i=$((i+1)); IFS=: read cpw waves bytes gap conns <<< "$L"; conns=${conns:-1}
  if ! kill -0 $MPID 2>/dev/null; then note "master gone before load $i; skipped"; break; fi
  ATT $cpw $waves $bytes $gap $i $conns &
  AP=$!
  for k in $(seq 600); do grep -q 'WARMUP ok' $R/attacker-$i.log 2>/dev/null && break; kill -0 $AP 2>/dev/null || break; sleep 0.2; done
  note "attacker $i ($L): $(grep -m1 MASTER $R/attacker-$i.log) $(grep -m1 RPCCLIENT $R/attacker-$i.log) $(grep -m1 WARMUP $R/attacker-$i.log)"
  if [ $i = 1 ]; then
    jcmd $MPID Thread.print > $R/threads-base.txt 2>&1   # maps the VM log's writer pthread to a thread name
    sleep 30   # baseline
    if [ "$JFR" = 1 ]; then jcmd $MPID JFR.start name=census settings=profile filename=$R/census.jfr > $R/jfr-start.txt 2>&1; note "JFR: $(tr '\n' ' ' < $R/jfr-start.txt | cut -c1-200)"; fi
    T_GO=$(date +%s%3N); touch $R/s/go; note "GO T_GO=$T_GO"
  fi
  WALL_END=$(( ${T_GO:0:10} + 600 ))
  while kill -0 $AP 2>/dev/null; do
    if [ $(date +%s) -ge $WALL_END ]; then note "wall budget (10 min) reached: killing attacker"; kill $AP; pkill -u $USER -f 'RsFatalBomb' ; break; fi
    sleep 0.5
  done
  wait $AP 2>/dev/null; AX=$?
  ENDS+=($(date +%s%3N))
  note "attacker $i exit $AX: $(grep -E '^(DONE|STOP)' $R/attacker-$i.log | tr '\n' ' ')"
  set -- $LOADS; [ $i -lt $# ] && sleep 30
done
T_LAST=$(date +%s%3N)
# hold 60 s after the last wave, or until the master exits (live-heap at +30 s if alive)
for k in $(seq 120); do
  kill -0 $MPID 2>/dev/null || break
  if [ $k = 60 ]; then python3 $LIB/jvm.py live-heap $MPID > $R/live-heap-end.json 2>&1 & LHP=$!; fi
  sleep 0.5
done
wait ${LHP:-0} 2>/dev/null
if kill -0 $MPID 2>/dev/null; then
  MUP=1; note "MASTER ALIVE at hold end"
  [ "$JFR" = 1 ] && { jcmd $MPID JFR.stop name=census > $R/jfr-stop.txt 2>&1; note "JFR stopped: $(tr '\n' ' ' < $R/jfr-stop.txt | cut -c1-200)"; }
  curl -s -m 20 "http://$MHOST:16010/jmx?qry=$IPC" > $R/jmx-ipc-end.json
  [ "$CTRLDUMP" = 1 ] && curl -s -m 60 "http://$MHOST:16010/dump" > $R/master-dump.txt
else MUP=0; note "MASTER GONE: $(cat $R/s/master-exit.txt)"; fi
touch $R/s/probe-stop $R/s/stop
sleep 3; kill $PP $SP1 $SP2 $SP3 $SP4 2>/dev/null
# endpoint extraction
MLOG=$(ls $R/logs/hbase-$USER-master-*.log | head -1); MOUT=$(ls $R/logs/hbase-$USER-master-*.out | head -1)
{
  echo "RUN=$RUN ARM=$ARM HEAP=$HEAP BUILD=$BUILD T_GO=$T_GO T_LAST=$T_LAST MASTER_EXIT=$(awk '{print $2}' $R/s/master-exit.txt 2>/dev/null) MASTER_UP_AT_END=$MUP"
  echo "--- master MaxHeapSize / MaxDirect / GC"; tr ' ' '\n' < $R/master-vmflags.txt | grep -E 'MaxHeapSize|MaxDirectMemorySize|UseConcMarkSweepGC|MaxNewSize|OnOutOfMemory'
  echo "--- master .out (OOM / kill lines)"; grep -n -E 'OutOfMemoryError|OnOutOfMemoryError|kill -9|Killed|Dumping heap|Heap dump|Exception in thread' $MOUT | head -20
  echo "--- master VM output log (LogVMOutput: tty copy; the .out is overwritten by hbase-daemon.sh's wrapper)"; grep -n -B1 -E 'OutOfMemoryError|Executing|Dumping heap|Heap dump' $R/logs/master-vm-pid$MPID.log | grep -v -- '-XX:LogFile' | head -12
  echo "--- master .log first java.lang.OutOfMemoryError (with 40 lines)"; grep -n -m1 -B2 -A40 'java.lang.OutOfMemoryError' $MLOG | cut -c1-400
  echo "--- master .log FATAL / abort / halt"; grep -n -E 'FATAL|Run out of memory|exiting on OutOfMemoryError|ABORTING' $MLOG | head -10 | cut -c1-400
  echo "--- MasterRpcServices WARN lines (thread, time, last 60 chars)"; grep -E 'master.MasterRpcServices: ' $MLOG | awk '{t=$0; print $1, $2, $3, $4, substr(t, length(t)-59)}' | grep -v warmup | head -100
  echo "--- callQueueTooBig / RequestTooBig"; grep -n -E 'CallQueueTooBig|RequestTooBig|too large' $MLOG | head -5 | cut -c1-300
  for f in $R/attacker-*.log; do echo "--- $f"; grep -E '^(MASTER|WARMUP|GO|WAVE|STOP|DONE)' $f | head -40; grep -c '^CALL .* ok ' $f | sed 's/^/calls ok: /'; grep '^CALL .* ERR' $f | head -5 | cut -c1-300; done
  echo "--- probe"; awk -v t=${T_GO:-0} '$2=="OK"{ if ($1<t) okb++; else oka++ } $2=="ERR"{ if ($1<t) eb++; else ea++ } END {print "before go OK=" okb+0 " ERR=" eb+0 "; after go OK=" oka+0 " ERR=" ea+0}' $R/probe.log
  echo "--- jstat max used (S0U+S1U+EU+OU) and max OU, MB"; awk 'NR>1 && $1 ~ /^[0-9.]+$/ {u=$4+$5+$7+$9; if (u>m) {m=u; l=$0}; if ($9>mo) mo=$9} END {printf "max used %.1f MB, max OU %.1f MB; at: %s\n", m/1024, mo/1024, l}' $R/jstat.log
} > $R/endpoint.txt 2>&1
# stop everything this run started
for d in regionserver master zookeeper; do timeout 60 $H/bin/hbase-daemon.sh stop $d > $R/s/stop-$d.out 2>&1; done
for p in $RSPID $MPID $ZPID; do python3 $LIB/jvm.py wait-exit $p --timeout 30 > /dev/null 2>&1 || kill -9 $p 2>/dev/null; done
pkill -u $USER -f 'RsFatalBomb|VictimProbe|MetaReady' 2>/dev/null
sleep 2
systemctl --user stop b2-master-$RUN.scope 2>/dev/null
python3 $LIB/jvm.py leftovers --ports 2181,16000,16010,16020,16030 > $R/leftovers.json 2>&1 || note "WARNING: leftovers: $(tr -d '\n' < $R/leftovers.json | cut -c1-400)"
free -b > $R/free-after.txt
# hprof: analyse, record size + sha256 prefix, delete (design: hprofs only for D-hprof runs; brief: drop after analysis)
if [ -f $R/master.hprof ]; then
  note "hprof $(stat -c %s $R/master.hprof) B; analysing"
  python3 $HS/hprof_big.py $R/master.hprof > $R/hprof-analysis.txt 2>&1
  echo "master.hprof size=$(stat -c %s $R/master.hprof) sha256=$(sha256sum $R/master.hprof | cut -c1-16)" > $R/hprof-deleted.txt
  rm -f $R/master.hprof
fi
if [ -f $R/census.jfr ]; then
  jfr print --events jdk.ObjectAllocationOutsideTLAB,jdk.ObjectAllocationInNewTLAB --stack-depth 12 $R/census.jfr > $R/census-alloc.txt 2>&1
  note "census.jfr $(stat -c %s $R/census.jfr) B; printed $(wc -l < $R/census-alloc.txt) lines"
fi
rm -rf $R/hbase $R/tmp $R/root $R/zk
note "run done; folder $(du -sh $R | cut -f1)"
