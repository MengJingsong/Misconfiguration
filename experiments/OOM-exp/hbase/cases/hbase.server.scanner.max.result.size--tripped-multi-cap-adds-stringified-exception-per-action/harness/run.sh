#!/bin/bash
# B9 one run (design §2.5–§2.7; adapted from B6's run.sh), from a clean start: fresh copy of the distribution (base,
# patched or diagb), fresh conf and data dir, pseudo-distributed ZooKeeper + HMaster + RegionServer via hbase-daemon.sh
# (shipped defaults; only hbase.tmp.dir and hbase.cluster.distributed=true changed; SITE_EXTRA only in the optional I2 arm),
# RS in a user scope with MemorySwapMax=0 (no memory limit), VM output mirrored to logs/rs-vm-<pid>.log, stock-client
# data setup, samplers (1-s /jmx + RSS, jstat 500 ms, NMT 5 s, jstack every JST s), victim probe from 30 s before the
# attack, attacker (stock B9Stock or raw B9Raw), run window, endpoint extraction, stop, trim.
# Env: RUN ARM HEAP(2g|4g|8g|16g|default) CLIENT(stock|raw) N K BUILD(base|patched|diagb|render|patchedrender; render builds: amendment A1) DIAG(0|1) WINDOW(s from the
#      attack start; the attack phase ends at WINDOW, or 30 s after the RS process is gone) JST(s) [SITE_EXTRA=name=value]
set -u
B=/mydata/jingsong-oom-hbase/B9; R=$B/runs/${RUN:?}; HS=$B/harness
J8=/usr/lib/jvm/java-8-openjdk-amd64
export JAVA_HOME=$J8 PATH=$J8/bin:/usr/local/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_OPTS HBASE_HEAPSIZE HBASE_OFFHEAPSIZE HBASE_REGIONSERVER_OPTS HBASE_MASTER_OPTS HBASE_ZOOKEEPER_OPTS
SITE_EXTRA=${SITE_EXTRA:-}
ts() { date '+%F %T.%3N'; }
note() { echo "$(ts) $*" | tee -a "$R/run.log"; }
rm -rf "${R:?}"; mkdir -p "$R/logs" "$R/pids" "$R/s"
note "RUN=$RUN ARM=$ARM HEAP=$HEAP CLIENT=$CLIENT N=$N K=$K BUILD=$BUILD DIAG=$DIAG WINDOW=$WINDOW JST=$JST SITE_EXTRA=$SITE_EXTRA"
# clean-start check: no HBase/ZK JVM, no harness JVM, no listener
LEFT=$(pgrep -af 'proc_(zookeeper|master|regionserver)|java.* (B9Stock|B9Raw|VictimProbe|B9Setup)')
if [ -n "$LEFT" ] || ss -ltn | grep -qE ':(2181|160[0-2][0-9]|16030) '; then
  note "ABORT: leftover JVM or port up: $LEFT $(ss -ltn | grep -E ':(2181|160[0-2][0-9]|16030) ' | tr '\n' ' ')"; exit 1; fi
case "$BUILD" in base) SRC=/mydata/jingsong-s4-hbase/hbase-2.6.7;; patched) SRC=$B/dist-patched;; diagb) SRC=$B/dist-diagb;; render) SRC=$B/dist-render;; patchedrender) SRC=$B/dist-patched-render;; *) note "bad BUILD"; exit 1;; esac
cp -a $SRC $R/hbase; H=$R/hbase
sha256sum $H/lib/hbase-server-2.6.7.jar > $R/server-jar.sha
cp -r $H/conf $R/conf
sed -i "s#<value>./tmp</value>#<value>$R/tmp</value>#" $R/conf/hbase-site.xml
sed -i '/<name>hbase.cluster.distributed<\/name>/{n;s#<value>false</value>#<value>true</value>#}' $R/conf/hbase-site.xml
if [ -n "$SITE_EXTRA" ]; then
  sed -i "s#</configuration>#  <property><name>${SITE_EXTRA%%=*}</name><value>${SITE_EXTRA#*=}</value></property>\n</configuration>#" $R/conf/hbase-site.xml; fi
diff -r /mydata/jingsong-s4-hbase/hbase-2.6.7/conf $R/conf > $R/conf-diff.txt
export HBASE_CONF_DIR=$R/conf HBASE_LOG_DIR=$R/logs HBASE_PID_DIR=$R/pids
cd $R
$H/bin/hbase-daemon.sh start zookeeper > $R/s/start-zk.out 2>&1
sleep 3
$H/bin/hbase-daemon.sh start master > $R/s/start-master.out 2>&1
# gc and VM-output log names carry the pid (hbase-daemon.sh cleanAfterRun starts `hbase zkcli` with the same
# HBASE_REGIONSERVER_OPTS; B6 ts-1); VM output mirrored because hbase-daemon.sh overwrites the JVM's OOM lines in .out
RSOPTS="-Xloggc:$R/logs/gc-rs-%p.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime -XX:NativeMemoryTracking=summary -XX:+UnlockDiagnosticVMOptions -XX:+LogVMOutput -XX:LogFile=$R/logs/rs-vm-%p.log"
[ "$DIAG" = 1 ] && RSOPTS="$RSOPTS -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$R/rs-oom.hprof"
HSENV=(); [ "$HEAP" != default ] && HSENV=(HBASE_HEAPSIZE=$HEAP)
systemd-run --user --scope -q -p MemorySwapMax=0 --unit=b9-rs-$RUN \
  env "${HSENV[@]}" HBASE_REGIONSERVER_OPTS="$RSOPTS" $H/bin/hbase-daemon.sh start regionserver > $R/s/start-rs.out 2>&1
note "RS scope: $(systemctl --user show b9-rs-$RUN.scope -p MemorySwapMax -p MemoryMax 2>/dev/null | tr '\n' ' ')"
RSPID=$(cat $R/pids/hbase-$USER-regionserver.pid); MPID=$(cat $R/pids/hbase-$USER-master.pid); ZPID=$(cat $R/pids/hbase-$USER-zookeeper.pid)
ln -sf gc-rs-pid$RSPID.log $R/logs/gc-rs.log; ln -sf rs-vm-pid$RSPID.log $R/logs/rs-vm.log
note "pids zk=$ZPID master=$MPID rs=$RSPID"
for i in $(seq 180); do grep -q "Master has completed initialization" $R/logs/hbase-$USER-master-*.log 2>/dev/null && break; sleep 1; done
note "master initialized after ${i}s"
jcmd $RSPID VM.flags > $R/rs-vmflags.txt 2>&1
ps -o args= -p $RSPID > $R/rs-cmdline.txt
jcmd $MPID VM.flags > $R/master-vmflags.txt 2>&1; jcmd $ZPID VM.flags > $R/zk-vmflags.txt 2>&1
CP="$R/conf:$H/lib/*:$H/lib/client-facing-thirdparty/*:$HS/classes"
java -Xmx1g -cp "$CP" B9Setup > $R/setup.log 2>&1
HEX=$(awk '/^REGION_HEX/{print $2}' $R/setup.log)
RSHOST=$(grep -o 'on [^,]*,16020' $R/setup.log | head -1 | sed 's/^on //; s/,16020//')
[ -z "$HEX" ] && { note "ABORT: setup failed"; tail -20 $R/setup.log; }
note "setup done: rs host $RSHOST"
curl -s -m 10 http://localhost:16030/conf > $R/rs-conf.xml
curl -s -m 10 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server' > $R/jmx-server-pre.json
curl -s -m 10 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Regions' | grep -E 'table_b9_.*_metric_(memStoreSize|storeFileCount)' > $R/b9-region-pre.txt
# samplers
python3 $HS/sampler.py $RSPID $R/jmx.jsonl $R/s/stop &
SP1=$!
jstat -gcutil -t $RSPID 500 > $R/jstat.log 2>&1 &
SP2=$!
( while kill -0 $RSPID 2>/dev/null && [ ! -e $R/s/stop ]; do echo "### $(date +%s%3N)"; jcmd $RSPID VM.native_memory summary 2>&1 | grep -E '^(Total|-)' ; sleep 5; done ) > $R/nmt.log 2>&1 &
SP3=$!
( while kill -0 $RSPID 2>/dev/null && [ ! -e $R/s/stop ]; do echo "### JSTACK $(date +%s%3N)"; timeout 20 jstack $RSPID 2>&1; sleep $JST; done ) > $R/jstack.log 2>&1 &
SP4=$!
if [ "$ARM" = CAL ] && [ -n "$HEX" ]; then   # B0 (live heap of the idle RS) in calibration runs only (forces a full GC)
  sleep 5; jcmd $RSPID GC.class_histogram > $R/histo-pre.txt 2>&1; note "B0 histogram: $(tail -1 $R/histo-pre.txt)"; fi
HADOOP_USER_NAME=victim java -Xmx256m -cp "$CP" VictimProbe $R/s/probe-stop > $R/probe.log 2>&1 &
PP=$!
sleep 30
T_MULTI=$(date +%s%3N); note "attacker start (T_MULTI=$T_MULTI)"
AP=0
if [ -n "$HEX" ]; then
  if [ "$CLIENT" = stock ]; then
    HADOOP_USER_NAME=mallory java -Xmx8g -cp "$CP" B9Stock --n $N > $R/attacker.log 2>&1 &
  else
    java -Xmx2g -cp "$CP" B9Raw --host $RSHOST --port 16020 --region-hex $HEX --n $N --k $K > $R/attacker.log 2>&1 &
  fi
  AP=$!
fi
RS_EXIT=""; AEND=""
END=$(( T_MULTI / 1000 + WINDOW ))
while [ $(date +%s) -lt $END ]; do
  if [ -z "$RS_EXIT" ] && ! kill -0 $RSPID 2>/dev/null; then RS_EXIT=$(date +%s%3N); note "RS process gone at +$(( RS_EXIT - T_MULTI ))ms"
    E2=$(( RS_EXIT / 1000 + 30 )); [ $E2 -lt $END ] && END=$E2; fi
  if [ -z "$AEND" ] && [ "$AP" != 0 ] && ! kill -0 $AP 2>/dev/null; then AEND=$(date +%s%3N); note "attacker exited by itself at +$(( AEND - T_MULTI ))ms"; fi
  sleep 0.5
done
if [ "$AP" != 0 ] && kill -0 $AP 2>/dev/null; then kill $AP; sleep 2; kill -9 $AP 2>/dev/null; note "attacker killed at the end of the window (+$(( $(date +%s%3N) - T_MULTI ))ms)"; fi
wait $AP 2>/dev/null
if [ -z "$RS_EXIT" ] && kill -0 $RSPID 2>/dev/null; then note "RS ALIVE at the end of the window (+$(( $(date +%s%3N) - T_MULTI ))ms)"; RS_UP=1
  curl -s -m 10 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC' > $R/jmx-ipc-post.json
  jcmd $RSPID GC.class_histogram > $R/histo-post.txt 2>&1
else RS_UP=0; [ -z "$RS_EXIT" ] && { RS_EXIT=$(date +%s%3N); note "RS process gone (seen at end) +$(( RS_EXIT - T_MULTI ))ms"; }; fi
touch $R/s/probe-stop $R/s/stop
sleep 3; kill $PP $SP1 $SP2 $SP3 $SP4 2>/dev/null
# endpoint extraction
RSLOG=$(ls $R/logs/hbase-$USER-regionserver-*.log | head -1); RSOUT=$(ls $R/logs/hbase-$USER-regionserver-*.out | head -1)
{
  echo "RUN=$RUN ARM=$ARM HEAP=$HEAP CLIENT=$CLIENT N=$N K=$K BUILD=$BUILD T_MULTI=$T_MULTI RS_EXIT=${RS_EXIT:-none} RS_UP_AT_END=$RS_UP"
  echo "--- rs .out (OOM / kill lines)"; grep -n -E 'java.lang.OutOfMemoryError|Killed|kill -9 [0-9]|Dumping heap|Heap dump' $RSOUT | head -20
  echo "--- rs VM output log (rs-vm.log)"; grep -n -E 'OutOfMemoryError|OnOutOfMemoryError|Executing|kill -9|Dumping heap|Heap dump' $R/logs/rs-vm-pid$RSPID.log 2>/dev/null | head -20
  echo "--- rs .log first OutOfMemoryError (with 40 lines)"; grep -n -m1 -B2 -A40 'java.lang.OutOfMemoryError' $RSLOG
  echo "--- rs .log FATAL / abort"; grep -n -E 'FATAL|Run out of memory|ABORTING|YouAreDead|session expired' $RSLOG | head -10
  echo "--- Large batch operation detected"; grep -c 'Large batch operation detected' $RSLOG; grep -m3 'Large batch operation detected' $RSLOG | cut -c1-400
  echo "--- responseTooLarge (count, first 3)"; grep -c 'responseTooLarge' $RSLOG; grep 'responseTooLarge' $RSLOG | head -3 | cut -c1-700
  echo "--- audit (connection versions)"; grep -h 'Connection from' $R/logs/SecurityAuth.audit* 2>/dev/null | grep -E 'mallory|victim' | tail -5
  echo "--- attacker"; cut -c1-500 $R/attacker.log | grep -v heartbeat | tail -40; grep heartbeat $R/attacker.log | tail -2
  echo "--- probe"; awk -v t=$T_MULTI '$2=="OK"{ if ($1<t) okb++; else oka++ } $2=="ERR"{ if ($1<t) eb++; else ea++ } END {print "before attack OK=" okb+0 " ERR=" eb+0 "; after OK=" oka+0 " ERR=" ea+0}' $R/probe.log
} > $R/endpoint.txt 2>&1
# stop everything this run started
for p in $RSPID $MPID $ZPID; do kill -TERM $p 2>/dev/null; done
for i in $(seq 30); do kill -0 $RSPID 2>/dev/null || kill -0 $MPID 2>/dev/null || kill -0 $ZPID 2>/dev/null || break; sleep 1; done
for p in $RSPID $MPID $ZPID; do kill -9 $p 2>/dev/null; done
sleep 2
systemctl --user stop b9-rs-$RUN.scope 2>/dev/null
sleep 3; LEFT=$(pgrep -af 'proc_(zookeeper|master|regionserver)|java.* (B9Stock|B9Raw|VictimProbe|B9Setup)'); [ -n "$LEFT" ] && note "WARNING: processes left: $LEFT"
ss -ltn | grep -E ':(2181|160[0-2][0-9]|16030) ' && note "WARNING: ports left"
sudo -n dmesg -T 2>/dev/null | tail -50 | grep -i -E 'killed process|out of memory' > $R/dmesg-oom.txt
# trim: distribution copy and table data
rm -rf "${R:?}/hbase" "${R:?}/tmp"
note "run done; folder $(du -sh $R | cut -f1)"
