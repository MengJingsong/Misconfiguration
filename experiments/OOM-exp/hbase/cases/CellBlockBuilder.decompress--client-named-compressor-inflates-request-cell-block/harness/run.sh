#!/bin/bash
# OOM-exp hbase:B3: one run from a clean start (design §2.5 "Sequence per run").
# Usage: run.sh <runid>   with env:
#   HEAP=2g|4g|...|default (victim heap; default = HBASE_HEAPSIZE unset)  PAYLOAD=bomb|ctl  K=1  R=1
#   PATCH=0|1 (intervention jar)  DUMP=0|1 (HeapDumpOnOutOfMemoryError)  VIEW=0|1 (thread view)
#   THENCTL=0|1  TARGET=rs|master (victim daemon; master = side arm M)  TIMEOUT=<s> (attacker)  CONFTOOL=0|1
#   PRE_CTL=0|1 (R0 only: after the bomb, a separate k=1 control connection 30 s later)
set -u
B=/mydata/jingsong-oom-hbase/B3
BASE=/mydata/jingsong-s4-hbase/hbase-2.6.7
RUN=$1
HEAP=${HEAP:-2g}; PAYLOAD=${PAYLOAD:-bomb}; K=${K:-1}; RR=${R:-1}; PATCH=${PATCH:-0}; DUMP=${DUMP:-0}; VIEW=${VIEW:-0}
THENCTL=${THENCTL:-0}; TARGET=${TARGET:-rs}; TIMEOUT=${TIMEOUT:-300}; CONFTOOL=${CONFTOOL:-0}; PRE_CTL=${PRE_CTL:-0}
R=$B/runs/$RUN
if [ -e $R ]; then echo "run dir $R exists"; exit 2; fi
mkdir -p $R/logs $R/pids $R/samples $R/dump $R/out
exec > >(tee -a $R/run.log) 2>&1
ts() { date +%s%3N; }
echo "$(ts) RUN $RUN HEAP=$HEAP PAYLOAD=$PAYLOAD K=$K R=$RR PATCH=$PATCH DUMP=$DUMP VIEW=$VIEW THENCTL=$THENCTL TARGET=$TARGET TIMEOUT=$TIMEOUT start=$(date)"

export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
unset HADOOP_HOME HBASE_OPTS HBASE_HEAPSIZE HBASE_OFFHEAPSIZE HBASE_REGIONSERVER_OPTS HBASE_MASTER_OPTS HBASE_ZOOKEEPER_OPTS SERVER_GC_OPTS HBASE_CLASSPATH
export PATH=$(echo "$PATH" | tr ':' '\n' | grep -v -i hadoop | paste -sd:)
export HBASE_CONF_DIR=$R/conf HBASE_LOG_DIR=$R/logs HBASE_PID_DIR=$R/pids
FQDN=$(hostname -f)

# ---- clean copy and conf
cp -a $BASE $R/hbase; H=$R/hbase
cp -r $H/conf $R/conf
sed -i "s#<value>./tmp</value>#<value>$R/tmp</value>#" $R/conf/hbase-site.xml
python3 -I - $R/conf/hbase-site.xml <<'PY'
import sys,re
p=sys.argv[1]; s=open(p).read()
s=re.sub(r'(<name>hbase.cluster.distributed</name>\s*<value>)false(</value>)', r'\1true\2', s)
open(p,'w').write(s)
PY
grep -A1 -E 'distributed|tmp.dir|capability' $R/conf/hbase-site.xml | grep -E 'name|value' | tr -s ' ' > $R/out/site-props.txt
if [ "$PATCH" = 1 ]; then
  (cd $B/patch && $JAVA_HOME/bin/jar uf $H/lib/hbase-client-2.6.7.jar org/apache/hadoop/hbase/ipc/CellBlockBuilder*.class)
  echo "$(ts) PATCHED hbase-client jar sha256 $(sha256sum $H/lib/hbase-client-2.6.7.jar | cut -c1-16) classes: $(unzip -l $H/lib/hbase-client-2.6.7.jar | grep 'ipc/CellBlockBuilder' | awk '{print $1, $4}' | tr '\n' ' ')"
else
  echo "$(ts) UNMODIFIED hbase-client jar sha256 $(sha256sum $H/lib/hbase-client-2.6.7.jar | cut -c1-16)"
fi

GCF="-Xloggc:$R/logs/gc-victim-%p.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime -XX:+UnlockDiagnosticVMOptions -XX:+LogVMOutput -XX:LogFile=$R/logs/vm-victim-%p.log"  # A2
[ "$DUMP" = 1 ] && GCF="$GCF -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$R/dump/"
VH=""; [ "$HEAP" != default ] && VH=$HEAP

# ---- start ZooKeeper, HMaster, RS
HBASE_HEAPSIZE=1g $H/bin/hbase-daemon.sh start zookeeper
if [ "$TARGET" = master ]; then
  HBASE_HEAPSIZE=$VH HBASE_MASTER_OPTS="$GCF" $H/bin/hbase-daemon.sh start master
else
  HBASE_HEAPSIZE=2g $H/bin/hbase-daemon.sh start master
fi
sleep 3
if [ "$TARGET" = master ]; then
  HBASE_HEAPSIZE=2g $H/bin/hbase-daemon.sh start regionserver
else
  if [ -n "$VH" ]; then HBASE_HEAPSIZE=$VH HBASE_REGIONSERVER_OPTS="$GCF" $H/bin/hbase-daemon.sh start regionserver
  else HBASE_REGIONSERVER_OPTS="$GCF" $H/bin/hbase-daemon.sh start regionserver; fi
fi
ML=$(ls $R/logs/hbase-*-master-*.log)
for i in $(seq 1 180); do grep -q "Master has completed initialization" $ML 2>/dev/null && break; sleep 1; done
echo "$(ts) MASTER-INIT $(grep -c 'Master has completed initialization' $ML)"
if [ "$TARGET" = master ]; then VPID=$(cat $R/pids/hbase-*-master.pid); PORT=16000; URL="http://$FQDN:16010/jmx?qry=Hadoop:service=HBase,name=Master,sub=IPC"
else VPID=$(cat $R/pids/hbase-*-regionserver.pid); PORT=16020; URL="http://$FQDN:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC"; fi
echo "$(ts) VICTIM $TARGET pid=$VPID port=$PORT"
$JAVA_HOME/bin/jcmd $VPID VM.flags > $R/out/vm-flags.txt 2>&1
$JAVA_HOME/bin/jcmd $VPID VM.command_line > $R/out/vm-cmdline.txt 2>&1
$JAVA_HOME/bin/jcmd $VPID VM.system_properties 2>/dev/null | grep -E '^java.class.path=' | tr ':' '\n' | grep -E 'CellBlock|hbase-client|shaded-client' > $R/out/cp-hbase-client.txt
echo "$(ts) FLAGS $(tr ' ' '\n' < $R/out/vm-flags.txt | grep -E 'UseConcMarkSweepGC|UseParNewGC|MaxHeapSize|MaxNewSize|NewSize|OldSize|ParallelGCThreads|MaxDirectMemorySize|HeapDump' | tr '\n' ' ')"
grep -q 'OnOutOfMemoryError=kill -9 %p' $R/out/vm-cmdline.txt && echo "$(ts) CMDLINE has OnOutOfMemoryError=kill -9 %p"
for p in $R/pids/*.pid; do echo "$(ts) PID $(basename $p) $(cat $p)"; done
if [ "$CONFTOOL" = 1 ]; then
  for k in hbase.ipc.max.request.size hbase.ipc.server.max.callqueue.size hbase.ipc.server.max.callqueue.length \
      hbase.regionserver.handler.count hbase.ipc.cellblock.decompression.buffersize.multiplier hbase.netty.worker.count \
      hbase.netty.nativetransport hbase.netty.rpcserver.allocator hbase.rpc.server.impl hbase.security.authentication \
      hbase.security.authorization hbase.coprocessor.region.classes io.file.buffer.size \
      hbase.regionserver.global.memstore.size hfile.block.cache.size hbase.cluster.distributed hbase.tmp.dir hbase.rootdir \
      hbase.unsafe.stream.capability.enforce; do
    echo "$k=$($H/bin/hbase org.apache.hadoop.hbase.util.HBaseConfTool $k 2>/dev/null | tail -1)"
  done > $R/out/conf-resolved.txt
fi

# ---- sampler and probe
setsid bash $B/harness/sampler.sh $R/samples $VPID "$URL" $([ "$VIEW" = 1 ] && echo view) > /dev/null 2>&1 < /dev/null &
SPID=$!
CP="$R/conf:$H/lib/*:$H/lib/client-facing-thirdparty/*:$B/harness/classes"
HADOOP_USER_NAME=victim setsid $JAVA_HOME/bin/java -Xmx512m -cp "$CP" -Dlog4j2.configurationFile=$B/harness/log4j2-quiet.properties VictimProbe $R/out/probe.txt $R/STOP-PROBE 3600 > $R/out/probe.stdout 2>&1 < /dev/null &
PPID_=$!
for i in $(seq 1 180); do grep -q READY $R/out/probe.txt 2>/dev/null && break; kill -0 $VPID 2>/dev/null || break; sleep 1; done
echo "$(ts) PROBE-READY $(grep -c READY $R/out/probe.txt)"
sleep 30
echo "$(ts) BASELINE-DONE"

# ---- attacker
AL=$R/out/attacker.txt
ACP="$H/lib/*:$H/lib/client-facing-thirdparty/*:$B/harness/classes"
PL=$B/payload/$PAYLOAD.bin
EXTRA=""; [ "$THENCTL" = 1 ] && EXTRA="--then-ctl $B/payload/ctl.bin"
$JAVA_HOME/bin/java -Xmx1g -cp "$ACP" -Dlog4j2.configurationFile=$B/harness/log4j2-quiet.properties CellBomb --host $FQDN --port $PORT --k $K --r $RR \
  --payload $PL $EXTRA --service AdminService --method GetServerInfo --user mallory --timeout $TIMEOUT --log $AL > $R/out/attacker.stdout 2>&1 &
APID=$!
echo "$(ts) ATTACKER pid=$APID"
VEXIT=""
while kill -0 $APID 2>/dev/null; do
  if ! kill -0 $VPID 2>/dev/null; then VEXIT=$(ts); echo "$VEXIT VICTIM-EXIT (during attack)"; break; fi
  sleep 0.5
done
if [ -z "$VEXIT" ]; then
  # attacker finished; victim alive
  echo "$(ts) ATTACKER-DONE"
  if [ "$PRE_CTL" = 1 ]; then
    sleep 30
    echo "$(ts) R0 CONTROL connection"
    $JAVA_HOME/bin/java -Xmx1g -cp "$ACP" -Dlog4j2.configurationFile=$B/harness/log4j2-quiet.properties CellBomb --host $FQDN --port $PORT --k 1 --r 1 \
      --payload $B/payload/ctl.bin --service AdminService --method GetServerInfo --user mallory --timeout 120 --log $R/out/attacker-ctl.txt > $R/out/attacker-ctl.stdout 2>&1
    echo "$(ts) R0 CONTROL done"
  fi
  # observation window 120 s after the last reply, watching for a late exit
  for i in $(seq 1 240); do
    if ! kill -0 $VPID 2>/dev/null; then VEXIT=$(ts); echo "$VEXIT VICTIM-EXIT (observation)"; break; fi
    sleep 0.5
  done
fi
if [ -n "$VEXIT" ]; then
  # observation window 60 s after the endpoint
  wait $APID 2>/dev/null
  sleep 60
fi
echo "$(ts) WINDOW-DONE"
touch $R/STOP-PROBE $R/samples/STOP-SAMPLER
sleep 3
kill $PPID_ 2>/dev/null; kill -- -$SPID 2>/dev/null; pkill -f "sampler.sh $R/samples" 2>/dev/null
kill $APID 2>/dev/null

# ---- endpoint evidence
VOUT=$(ls $R/logs/hbase-*-$([ "$TARGET" = master ] && echo master || echo regionserver)-*.out)
VLOG=${VOUT%.out}.log
{
  echo "== $VOUT (OOM lines)"; grep -n -E 'OutOfMemoryError|OnOutOfMemoryError|kill -9|Dumping heap|Heap dump file created|Killed' $VOUT
  echo "== vm-victim-pid$VPID.log (A2)"; grep -E 'OutOfMemoryError|Dumping heap|Heap dump file created|Executing' $R/logs/vm-victim-pid$VPID.log 2>/dev/null | sed 's/&quot;/"/g' 
  echo "== $VLOG WARN unable to read call parameter: $(grep -c 'is unable to read call parameter' $VLOG)"
  grep -E 'is unable to read call parameter' $VLOG | head -3
  echo "== exception classes after the WARN lines"
  grep -A1 'is unable to read call parameter' $VLOG | grep -E '^java|^org' | sort | uniq -c
  echo "== distinct WARN threads: $(grep 'is unable to read call parameter' $VLOG | sed -E 's/.*\[([^]]+)\].*/\1/' | sort -u | wc -l)"
  echo "== B3 patch lines: $(grep -c 'OOM-exp B3' $VLOG)"; grep 'OOM-exp B3' $VLOG | head -2
  echo "== master log: crash/ephemeral"; grep -E 'ephemeral node deleted|ServerCrashProcedure|expired' $ML | head -5
  echo "== dmesg"; sudo -n dmesg -T 2>/dev/null | tail -200 | grep -i -E 'oom|killed process' | tail -5
  echo "== victim alive at window end: $(kill -0 $VPID 2>/dev/null && echo yes || echo no)"
  echo "== attacker summary"; grep -E 'SUMMARY|LATCH' $AL
} > $R/out/endpoint.txt 2>&1
cat $R/out/endpoint.txt
if [ -n "$VEXIT" ]; then echo "ENDPOINT=EXIT victim_exit_ms=$VEXIT" > $R/RESULT; else echo "ENDPOINT=NONE" > $R/RESULT; fi
grep -q -E '^(# )?java.lang.OutOfMemoryError' $VOUT $R/logs/vm-victim-pid$VPID.log 2>/dev/null && echo "OOM_IN_OUT=yes" >> $R/RESULT || echo "OOM_IN_OUT=no" >> $R/RESULT
grep -q 'Killed' $VOUT && echo "KILLED=yes" >> $R/RESULT

# ---- stop everything this run started
for p in $R/pids/*.pid; do kill $(cat $p) 2>/dev/null; done
for i in $(seq 1 30); do alivecnt=0; for p in $R/pids/*.pid; do kill -0 $(cat $p) 2>/dev/null && alivecnt=1; done; [ $alivecnt = 0 ] && break; sleep 1; done
for p in $R/pids/*.pid; do kill -9 $(cat $p) 2>/dev/null; done
kill -9 $PPID_ $APID 2>/dev/null
sleep 2
echo "$(ts) LEFT java: $(pgrep -f "java.*$R/" | wc -l); listeners: $(ss -ltn | grep -cE ':(2181|160[0-3][0-9]) ')"
# trim: drop distribution copy and table data; keep logs, samples, dumps (analysed and deleted separately)
rm -rf $R/hbase $R/tmp
echo "$(ts) END $(cat $R/RESULT | tr '\n' ' ')"
