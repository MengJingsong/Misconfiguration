#!/bin/bash
# B6 one run (design §2.5–§2.7), from a clean start: fresh copy of the distribution (base or patched), fresh conf and
# data dir, pseudo-distributed ZooKeeper + HMaster + RegionServer via hbase-daemon.sh (shipped defaults; only
# hbase.tmp.dir and hbase.cluster.distributed=true changed), RS in a user scope with MemorySwapMax=0 (no memory limit),
# stock-client data setup, samplers, victim probe, attacker, 120-s tail, endpoint extraction, stop, trim.
# Env: RUN ARM [HOLD(s), D3 diagnostic only, amendment A1] HEAP(2g|4g|8g|16g|default) VI(none|2.6.7) N K M BUILD(base|patched) DIAG(0|1) BUDGET(s, from the multi)
set -u
B=/mydata/jingsong-oom-hbase/B6; R=$B/runs/$RUN; HS=$B/harness
J8=/usr/lib/jvm/java-8-openjdk-amd64
export JAVA_HOME=$J8 PATH=$J8/bin:/usr/local/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_OPTS HBASE_HEAPSIZE HBASE_OFFHEAPSIZE HBASE_REGIONSERVER_OPTS HBASE_MASTER_OPTS HBASE_ZOOKEEPER_OPTS
ts() { date '+%F %T.%3N'; }
note() { echo "$(ts) $*" | tee -a $R/run.log; }
rm -rf $R; mkdir -p $R/logs $R/pids $R/s
note "RUN=$RUN ARM=$ARM HEAP=$HEAP VI=$VI N=$N K=$K M=$M BUILD=$BUILD DIAG=$DIAG BUDGET=$BUDGET"
# clean-start check
if pgrep -u $USER -f 'proc_(zookeeper|master|regionserver)' >/dev/null || ss -ltn | grep -qE ':(2181|160[0-2][0-9]|16030) '; then
  note "ABORT: HBase JVM or port already up"; exit 1; fi
SRC=/mydata/jingsong-s4-hbase/hbase-2.6.7; [ "$BUILD" = patched ] && SRC=$B/dist-patched
cp -a $SRC $R/hbase; H=$R/hbase
sha256sum $H/lib/hbase-server-2.6.7.jar > $R/server-jar.sha
cp -r $H/conf $R/conf
sed -i "s#<value>./tmp</value>#<value>$R/tmp</value>#" $R/conf/hbase-site.xml
sed -i '/<name>hbase.cluster.distributed<\/name>/{n;s#<value>false</value>#<value>true</value>#}' $R/conf/hbase-site.xml
diff -r /mydata/jingsong-s4-hbase/hbase-2.6.7/conf $R/conf > $R/conf-diff.txt
export HBASE_CONF_DIR=$R/conf HBASE_LOG_DIR=$R/logs HBASE_PID_DIR=$R/pids
cd $R
$H/bin/hbase-daemon.sh start zookeeper > $R/s/start-zk.out 2>&1
sleep 3
$H/bin/hbase-daemon.sh start master > $R/s/start-master.out 2>&1
# gc log name carries the pid: after the RS exits, hbase-daemon.sh cleanAfterRun starts `hbase zkcli` with the same
# HBASE_REGIONSERVER_OPTS, which would overwrite a fixed -Xloggc file (found in ts-1, 2026-12-08)
RSOPTS="-Xloggc:$R/logs/gc-rs-%p.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime -XX:NativeMemoryTracking=summary"
[ "$DIAG" = 1 ] && RSOPTS="$RSOPTS -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$R/rs-oom.hprof"
HSENV=(); [ "$HEAP" != default ] && HSENV=(HBASE_HEAPSIZE=$HEAP)
systemd-run --user --scope -q -p MemorySwapMax=0 --unit=b6-rs-$RUN \
  env "${HSENV[@]}" HBASE_REGIONSERVER_OPTS="$RSOPTS" $H/bin/hbase-daemon.sh start regionserver > $R/s/start-rs.out 2>&1
note "RS scope: $(systemctl --user show b6-rs-$RUN.scope -p MemorySwapMax -p MemoryMax 2>/dev/null | tr '\n' ' ')"
RSPID=$(cat $R/pids/hbase-$USER-regionserver.pid); ln -sf gc-rs-pid$(cat $R/pids/hbase-$USER-regionserver.pid).log $R/logs/gc-rs.log; MPID=$(cat $R/pids/hbase-$USER-master.pid); ZPID=$(cat $R/pids/hbase-$USER-zookeeper.pid)
note "pids zk=$ZPID master=$MPID rs=$RSPID"
for i in $(seq 180); do grep -q "Master has completed initialization" $R/logs/hbase-$USER-master-*.log 2>/dev/null && break; sleep 1; done
note "master initialized after ${i}s"
jcmd $RSPID VM.flags > $R/rs-vmflags.txt 2>&1
ps -o args= -p $RSPID > $R/rs-cmdline.txt
jcmd $MPID VM.flags > $R/master-vmflags.txt 2>&1; jcmd $ZPID VM.flags > $R/zk-vmflags.txt 2>&1
CP="$R/conf:$H/lib/*:$H/lib/client-facing-thirdparty/*:$HS/classes"
java -Xmx1g -cp "$CP" B6Setup > $R/setup.log 2>&1
HEX=$(awk '/^REGION_HEX/{print $2}' $R/setup.log)
RSHOST=$(grep -o 'on [^,]*,16020' $R/setup.log | head -1 | sed 's/^on //; s/,16020//')
[ -z "$HEX" ] && { note "ABORT: setup failed"; tail -20 $R/setup.log; }
note "setup done: rs host $RSHOST"
curl -s -m 10 http://localhost:16030/conf > $R/rs-conf.xml
curl -s -m 10 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server' > $R/jmx-server-pre.json
# samplers
python3 $HS/sampler.py $RSPID $R/jmx.jsonl $R/s/stop &
SP1=$!
jstat -gcutil -t $RSPID 500 > $R/jstat.log 2>&1 &
SP2=$!
( while kill -0 $RSPID 2>/dev/null && [ ! -e $R/s/stop ]; do echo "### $(date +%s%3N)"; jcmd $RSPID VM.native_memory summary 2>&1 | grep -E '^(Total|-)' ; sleep 5; done ) > $R/nmt.log 2>&1 &
SP3=$!
if [ "$ARM" = CAL ] && [ -n "$HEX" ]; then   # B0 (live heap of the idle RS) in calibration runs only (forces a full GC)
  sleep 5; jcmd $RSPID GC.class_histogram > $R/histo-pre.txt 2>&1; note "B0 histogram: $(tail -1 $R/histo-pre.txt)"; fi
HADOOP_USER_NAME=victim java -Xmx256m -cp "$CP" VictimProbe $R/s/probe-stop > $R/probe.log 2>&1 &
PP=$!
sleep 30
T_MULTI=$(date +%s%3N); note "attacker start (T_MULTI=$T_MULTI)"
if [ -n "$HEX" ]; then
  timeout $BUDGET java -Xmx1g -cp "$CP" B6Client --host $RSHOST --port 16020 --region-hex $HEX --n $N --k $K --m $M --vi $VI --hold-s ${HOLD:-0} > $R/attacker.log 2>&1 &
  AP=$!
else AP=0; fi
RS_EXIT=""
END=$(( $(date +%s) + BUDGET ))
while [ $(date +%s) -lt $END ]; do
  if [ -z "$RS_EXIT" ] && ! kill -0 $RSPID 2>/dev/null; then RS_EXIT=$(date +%s%3N); note "RS process gone at +$(( (RS_EXIT - T_MULTI) ))ms"; fi
  [ "$AP" != 0 ] && ! kill -0 $AP 2>/dev/null && break
  sleep 0.5
done
wait $AP 2>/dev/null; AEXIT=$?
note "attacker ended (exit $AEXIT) at +$(( $(date +%s%3N) - T_MULTI ))ms"
for i in $(seq 240); do   # 120 s tail
  if [ -z "$RS_EXIT" ] && ! kill -0 $RSPID 2>/dev/null; then RS_EXIT=$(date +%s%3N); note "RS process gone at +$(( (RS_EXIT - T_MULTI) ))ms"; fi
  sleep 0.5
done
if kill -0 $RSPID 2>/dev/null; then note "RS ALIVE 120 s after the attacker ended"; RS_UP=1
  curl -s -m 10 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC' > $R/jmx-ipc-post.json
  jcmd $RSPID GC.class_histogram > $R/histo-post.txt 2>&1
else RS_UP=0; fi
touch $R/s/probe-stop $R/s/stop
sleep 3; kill $PP $SP1 $SP2 $SP3 2>/dev/null
# endpoint extraction
RSLOG=$(ls $R/logs/hbase-$USER-regionserver-*.log | head -1); RSOUT=$(ls $R/logs/hbase-$USER-regionserver-*.out | head -1)
{
  echo "RUN=$RUN ARM=$ARM HEAP=$HEAP VI=$VI N=$N K=$K M=$M BUILD=$BUILD T_MULTI=$T_MULTI RS_EXIT=${RS_EXIT:-none} RS_UP_AT_END=$RS_UP"
  echo "--- rs .out (OOM / kill lines)"; grep -n -E 'java.lang.OutOfMemoryError|Killed|kill -9 [0-9]|Dumping heap|Heap dump' $RSOUT | head -20
  echo "--- rs .log first OutOfMemoryError (with 40 lines)"; grep -n -m1 -B2 -A40 'java.lang.OutOfMemoryError' $RSLOG
  echo "--- rs .log FATAL / abort"; grep -n -E 'FATAL|Run out of memory|ABORTING' $RSLOG | head -10
  echo "--- responseTooLarge"; grep -n 'responseTooLarge' $RSLOG | head -5 | cut -c1-600
  echo "--- audit (connection versions)"; grep -h 'Connection from' $R/logs/SecurityAuth.audit* 2>/dev/null | grep -v 'service=AdminService\|service=MasterService\|service=ClientMetaService' | tail -5
  echo "--- attacker"; cat $R/attacker.log | cut -c1-400 | tail -40
  echo "--- probe"; awk -v t=$T_MULTI '$2=="OK"{ if ($1<t) okb++; else oka++ } $2=="ERR"{ if ($1<t) eb++; else ea++ } END {print "before multi OK=" okb+0 " ERR=" eb+0 "; after OK=" oka+0 " ERR=" ea+0}' $R/probe.log
} > $R/endpoint.txt 2>&1
# stop everything this run started
for p in $RSPID $MPID $ZPID; do kill -TERM $p 2>/dev/null; done
for i in $(seq 30); do kill -0 $RSPID 2>/dev/null || kill -0 $MPID 2>/dev/null || kill -0 $ZPID 2>/dev/null || break; sleep 1; done
for p in $RSPID $MPID $ZPID; do kill -9 $p 2>/dev/null; done
sleep 2
systemctl --user stop b6-rs-$RUN.scope 2>/dev/null
sleep 3; LEFT=$(pgrep -u $USER -af 'Dproc_(zookeeper|master|regionserver)|java.* (B6Client|VictimProbe|B6Setup)'); [ -n "$LEFT" ] && note "WARNING: processes left: $LEFT"
ss -ltn | grep -E ':(2181|160[0-2][0-9]|16030) ' && note "WARNING: ports left"
sudo -n dmesg -T 2>/dev/null | tail -50 | grep -i -E 'killed process|out of memory' > $R/dmesg-oom.txt
# trim: distribution copy and table data
rm -rf $R/hbase $R/tmp
note "run done; folder $(du -sh $R | cut -f1)"
