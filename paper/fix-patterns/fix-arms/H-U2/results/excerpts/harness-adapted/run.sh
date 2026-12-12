#!/bin/bash
# U2 one run on pc91. Env: RUN ARM HEAP(2g|4g|8g|16g|def) [CHAR(1|a) WIRE CALLS TARGET AFTEROOM GREEDY(0|1) STOPFAT HOLD DUMP JFR DEBUGCMD MODE(normal|r0) HDIR]
set -u
RUN=${RUN:?}; ARM=${ARM:?}; HEAP=${HEAP:?}; CHAR=${CHAR:-1}; WIRE=${WIRE:-16777216}; CALLS=${CALLS:-15}
TARGET=${TARGET:-/}; AFTEROOM=${AFTEROOM:-5}; GREEDY=${GREEDY:-0}; STOPFAT=${STOPFAT:-0}; HOLD=${HOLD:-600}
GAP=${GAP:-2}; DUMP=${DUMP:-0}; JFR=${JFR:-0}; DEBUGCMD=${DEBUGCMD:-}; MODE=${MODE:-normal}
BASE=/mydata/jingsong-oom/a18-fx/H-U2; HD=${HDIR:?}; HN=$BASE/harness
# A18 FX guard: the stock control uses hadoop-stock, every FX arm hadoop-fx
case "$ARM" in T-2G) [ "$HD" = $BASE/hadoop-stock ] || { echo "guard: $ARM needs $BASE/hadoop-stock"; exit 4; };;
  FX-*) [ "$HD" = $BASE/hadoop-fx ] || { echo "guard: $ARM needs $BASE/hadoop-fx"; exit 4; };;
  *) echo "guard: arm $ARM not in the A18 design"; exit 4;; esac
J8=/usr/lib/jvm/java-8-openjdk-amd64
H=$(hostname -f)
R=$BASE/runs/$RUN
[ -e "$R" ] && { echo "run dir $R exists"; exit 2; }
mkdir -p $R/{conf,logs,pids,tmp,name,data}
cp -r $HD/etc/hadoop/. $R/conf/
export JAVA_HOME=$J8 HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/logs HADOOP_PID_DIR=$R/pids
export PATH=$HD/bin:$J8/bin:/usr/bin:/bin:/usr/sbin
log() { echo "$(date +%s.%N | cut -c1-14) $*" | tee -a $R/run.log; }
cat > $R/conf/core-site.xml <<EOC
<?xml version="1.0"?>
<configuration>
<property><name>fs.defaultFS</name><value>hdfs://$H:8020</value></property>
<property><name>hadoop.tmp.dir</name><value>$R/tmp</value></property>
</configuration>
EOC
cat > $R/conf/hdfs-site.xml <<EOC
<?xml version="1.0"?>
<configuration>
<property><name>dfs.namenode.name.dir</name><value>$R/name</value></property>
<property><name>dfs.datanode.data.dir</name><value>$R/data</value></property>
<property><name>dfs.replication</name><value>1</value></property>
${DEBUGCMD:+<property><name>dfs.namenode.audit.log.debug.cmdlist</name><value>$DEBUGCMD</value></property>}
</configuration>
EOC
diff -r $HD/etc/hadoop $R/conf > $R/conf-diff.txt
log "RUN=$RUN ARM=$ARM HEAP=$HEAP CHAR=$CHAR WIRE=$WIRE CALLS=$CALLS TARGET=$TARGET AFTEROOM=$AFTEROOM GREEDY=$GREEDY STOPFAT=$STOPFAT HOLD=$HOLD GAP=$GAP DUMP=$DUMP JFR=$JFR DEBUGCMD=$DEBUGCMD MODE=$MODE HD=$HD"
log "hdfs jar sha256 $(sha256sum $HD/share/hadoop/hdfs/hadoop-hdfs-3.4.2.jar)"

INSTR="-Xloggc:$R/gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime"
[ "$DUMP" = 1 ] && INSTR="$INSTR -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$R/"
[ "$JFR" = 1 ] && INSTR="$INSTR -XX:StartFlightRecording=name=u2,settings=profile"
HEAPENV=""; [ "$HEAP" != def ] && HEAPENV="HADOOP_HEAPSIZE_MAX=$HEAP"
# measured JVM in a transient scope with swap 0 and no memory limit
SCOPE="sudo -n systemd-run --scope -q -p MemorySwapMax=0 --uid=$(id -u) --gid=$(id -g) -- /usr/bin/env JAVA_HOME=$J8 HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/logs HADOOP_PID_DIR=$R/pids PATH=$PATH USER=$(id -un) HOME=$HOME $HEAPENV"
JMX="http://$H:9870/jmx?qry=Hadoop:service=NameNode,name=RpcActivityForPort8020"
hdfs namenode -format -nonInteractive > $R/format.log 2>&1 || { log "format failed"; exit 3; }
$SCOPE HDFS_NAMENODE_OPTS="$INSTR" $HD/bin/hdfs --daemon start namenode
sleep 3; PID=$(cat $R/pids/hadoop-*-namenode.pid)
HADOOP_HEAPSIZE_MAX=1g hdfs --daemon start datanode
timeout 180 hdfs dfsadmin -safemode wait > $R/safemode.log 2>&1
hdfs dfs -mkdir -p /user/mallory /user/victim && hdfs dfs -chown mallory /user/mallory && hdfs dfs -chown victim /user/victim
hdfs dfs -ls -d / /user/mallory /user/victim > $R/setup.txt 2>&1
echo $PID > $R/victim.pid
sudo -n dmesg | wc -l > $R/dmesg.start
NNLOG=$(ls $R/logs/hadoop-*-namenode-*.log)
log "victim pid $PID"
jcmd $PID VM.flags > $R/vmflags.txt 2>&1
jinfo -flag MaxHeapSize $PID >> $R/vmflags.txt 2>&1
tr '\0' ' ' < /proc/$PID/cmdline > $R/cmdline.txt
CG=$(cut -d: -f3 /proc/$PID/cgroup)
{ echo "cgroup $CG"; echo "memory.max $(cat /sys/fs/cgroup$CG/memory.max)"; echo "memory.swap.max $(cat /sys/fs/cgroup$CG/memory.swap.max)";
  swapon --show; free -m; uname -r; java -version 2>&1; } > $R/env.txt 2>&1
for k in dfs.namenode.handler.count ipc.maximum.data.length ipc.server.handler.queue.size ipc.callqueue.impl \
  dfs.namenode.audit.loggers dfs.namenode.audit.log.debug.cmdlist hadoop.caller.context.enabled dfs.namenode.top.enabled \
  dfs.namenode.write-lock-reporting-threshold-ms dfs.lock.suppress.warning.interval dfs.namenode.fs-limits.max-component-length \
  dfs.permissions.enabled hadoop.security.authentication dfs.namenode.service.rpc-address dfs.namenode.lifeline.rpc-address; do
  echo "$k=$(hdfs getconf -confKey $k 2>/dev/null)"; done > $R/getconf.txt
# sampler: epoch_ms VmRSS_kB VmSwap_kB ReceivedBytes RpcProcessingTimeAvgTime CallQueueLength NumOpenConnections
( while [ -e /proc/$PID ]; do
    j=$(curl -s -m 1 "$JMX")
    g() { echo "$j" | grep -o "\"$1\" : [0-9.E-]*" | head -1 | awk '{print $3}'; }
    rss=$(awk '/VmRSS/{print $2}' /proc/$PID/status 2>/dev/null); sw=$(awk '/VmSwap/{print $2}' /proc/$PID/status 2>/dev/null)
    echo "$(date +%s%3N) ${rss:--} ${sw:--} $(g ReceivedBytes) $(g RpcProcessingTimeAvgTime) $(g CallQueueLength) $(g NumOpenConnections)"; sleep 1; done ) > $R/sampler.log 2>&1 &
SAMP=$!
jstat -gc -t $PID 1000 > $R/jstat.log 2>&1 &
JST=$!
HADOOP_USER_NAME=victim java -Xmx256m -cp $HN:$(hadoop classpath) NnProbe hdfs://$H:8020 > $R/probe.log 2> $R/probe.err &
PROBE=$!
log "sampler $SAMP jstat $JST probe $PROBE; baseline 30 s"
sleep 30
CP=$HN:$(hadoop classpath)
atk() { # $1 = log tag, rest = extra args
  local tag=$1; shift
  HADOOP_USER_NAME=mallory java -Xmx6g -cp $CP ConcatAudit --uri hdfs://$H:8020 --nnlog $NNLOG "$@" > $R/attack-$tag.jsonl 2> $R/attack-$tag.err
}
if [ $MODE = r0 ]; then
  log "R0 (a) W=1MiB"; atk a --target / --char 1 --wire 1048576 --calls 1
  sleep 5; jcmd $PID GC.class_histogram > $R/histo-b0.txt 2>&1; log "R0 (b) W=16MiB"
  atk b --target / --char 1 --wire 16777216 --calls 1
  sleep 30; jcmd $PID GC.class_histogram > $R/histo-b1.txt 2>&1; sleep 5; jcmd $PID GC.class_histogram > $R/histo-b2.txt 2>&1
  log "R0 (c) CB W=16MiB"; atk c --target /user/mallory/none --char 1 --wire 16777216 --calls 1
  sleep 30; jcmd $PID GC.class_histogram > $R/histo-c1.txt 2>&1
  [ "$JFR" = 1 ] && jcmd $PID JFR.dump name=u2 filename=$R/nn.jfr > $R/jfr-dump.txt 2>&1
  log "R0 done"
else
  G=""; [ "$GREEDY" = 1 ] && G="--greedy"
  log "attacker start"
  atk main --target $TARGET --char $CHAR --wire $WIRE --calls $CALLS --gap $GAP --after-oom $AFTEROOM --stop-fat $STOPFAT $G
  log "attacker end: $(tail -1 $R/attack-main.jsonl)"
  T0=$(date +%s)
  while [ $(( $(date +%s) - T0 )) -lt $HOLD ] && [ -e /proc/$PID ]; do sleep 5; done
  log "hold end"
fi
if [ -e /proc/$PID ]; then
  VICTIM=alive
  jcmd $PID Thread.print > $R/threads-end.txt 2>&1
  echo "live handlers: $(grep -c '^"IPC Server handler' $R/threads-end.txt)" >> $R/run.log
  jcmd $PID GC.class_histogram > $R/histo-end.txt 2>&1
  jmap -histo:live $PID > $R/histo-live-end.txt 2>&1
  jstat -gc $PID > $R/jstat-end.txt 2>&1
else VICTIM=exited; fi
log "victim $VICTIM"
kill $PROBE $SAMP $JST 2>/dev/null
hdfs --daemon stop datanode; [ -e /proc/$PID ] && hdfs --daemon stop namenode
sleep 2
pkill -9 -f "$R/conf" 2>/dev/null
O=${NNLOG%.log}.out
{ echo "victim=$VICTIM"
  echo "--- first OOM in log (with 30 lines)"; grep -n -m1 -A30 'OutOfMemoryError' $NNLOG
  echo "--- markers"; grep -n -E 'Bug in read selector|Exiting with status|SHUTDOWN_MSG|longer than maximum configured RPC length|OutOfMemoryError|write lock held|Longest write-lock' $NNLOG | cut -c1-300 | head -30
  echo "--- concat log lines (handler kind)"; grep -o -E 'IPC Server handler [0-9]+ on default port 8020, call Call#[0-9]+ Retry#0 org.apache.hadoop.hdfs.protocol.ClientProtocol.concat from [^:]*: [A-Za-z.]+|IPC Server handler [0-9]+ on default port 8020, call Call#[0-9]+ Retry#0 org.apache.hadoop.hdfs.protocol.ClientProtocol.concat from \S+' $NNLOG | sed 's/ on default port 8020, call / /' | head -60
  echo "--- .out"; grep -v -E '^(ulimit|core file|data seg|scheduling|file size|pending|max |open files|pipe|POSIX|real-time|stack|cpu time|virtual|file locks)' $O | head -30
  echo "--- NN log size"; du -b $NNLOG
  echo "--- dumps"; ls -la $R/*.hprof 2>/dev/null
  echo "--- dmesg oom"; sudo -n dmesg -T | tail -n +$(( $(cat $R/dmesg.start) + 1 )) | grep -i -E 'oom|killed process' | tail -5
} > $R/endpoint.txt 2>&1
log "done; leftover: $(ps -eo pid,args | grep -E '[N]ameNode|[D]ataNode|[N]nProbe|[C]oncatAudit' | grep -c .)"
