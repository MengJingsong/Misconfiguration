#!/bin/bash
# U4 one run on pc72 (design §2.5–§2.8). Env: RUN ARM HEAP(2g|4g|8g|16g|def)
#   [MODE normal|cb|r0|rse|rsi|a125  AMODE fresh|same  CALLS AFTEROOM HOLD HOLD2 DUMP(0|1) KB KS ACLS(''|false) HDIR LEN GAP]
# normal: fresh/same calls to the endpoint or CALLS, --after-oom, then HOLD s (T arms, CA, I1, I2)
# cb: KB fresh calls, HOLD, removeAcl + delete -r, HOLD2 (CB);  r0: calibration (a)–(e);  rse/rsi: restart arms;  a125: short names
set -u
RUN=${RUN:?}; ARM=${ARM:?}; HEAP=${HEAP:?}; MODE=${MODE:-normal}; AMODE=${AMODE:-fresh}; CALLS=${CALLS:-40}
AFTEROOM=${AFTEROOM:-5}; HOLD=${HOLD:-600}; HOLD2=${HOLD2:-300}; DUMP=${DUMP:-0}; KB=${KB:-0}; KS=${KS:-0}; ACLS=${ACLS:-}
LEN=${LEN:-786432}; GAP=${GAP:-1}
BASE=/mydata/jingsong-oom/U4; HD=${HDIR:-$BASE/hadoop}; HN=$BASE/harness
J8=/usr/lib/jvm/java-8-openjdk-amd64
H=$(hostname -f)
R=$BASE/runs/$RUN
[ -e "$R" ] && { echo "run dir $R exists"; exit 2; }
mkdir -p $R/{conf,logs,pids,tmp,name,data}
cp -r $HD/etc/hadoop/. $R/conf/
export JAVA_HOME=$J8 HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/logs HADOOP_PID_DIR=$R/pids
export PATH=$HD/bin:$J8/bin:/usr/bin:/bin:/usr/sbin
log() { echo "$(date +%s.%N | cut -c1-14) $(date +%H:%M:%S) $*" | tee -a $R/run.log; }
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
${ACLS:+<property><name>dfs.namenode.acls.enabled</name><value>$ACLS</value></property>}
</configuration>
EOC
diff -r $HD/etc/hadoop $R/conf > $R/conf-diff.txt
log "RUN=$RUN ARM=$ARM HEAP=$HEAP MODE=$MODE AMODE=$AMODE CALLS=$CALLS AFTEROOM=$AFTEROOM HOLD=$HOLD HOLD2=$HOLD2 DUMP=$DUMP KB=$KB KS=$KS ACLS=$ACLS LEN=$LEN GAP=$GAP HD=$HD"

HEAPENV=""; [ "$HEAP" != def ] && HEAPENV="HADOOP_HEAPSIZE_MAX=$HEAP"
# measured JVM in a transient scope with swap 0 and no memory limit (as U2)
SCOPE="sudo -n systemd-run --scope -q -p MemorySwapMax=0 --uid=$(id -u) --gid=$(id -g) -- /usr/bin/env JAVA_HOME=$J8 HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/logs HADOOP_PID_DIR=$R/pids PATH=$PATH USER=$(id -un) HOME=$HOME $HEAPENV"
JMX="http://$H:9870/jmx?qry=Hadoop:service=NameNode,name=RpcActivityForPort8020"
NST=0; PID=0; JST=0
start_nn() { # start the NameNode (start number NST); wait until safe mode is off or the process is gone (<= $1 s)
  NST=$((NST + 1)); local gl=$R/gc.log; [ $NST -gt 1 ] && gl=$R/gc-$NST.log
  local INSTR="-Xloggc:$gl -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime"
  [ "$DUMP" = 1 ] && INSTR="$INSTR -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$R/"
  local t0=$(date +%s%3N)
  log "NN start #$NST"
  $SCOPE HDFS_NAMENODE_OPTS="$INSTR" $HD/bin/hdfs --daemon start namenode
  sleep 2; PID=$(cat $R/pids/hadoop-*-namenode.pid); echo $PID > $R/nn.cur; echo $PID > $R/nn$NST.pid
  jstat -gc -t $PID 1000 > $R/jstat-$NST.log 2>&1 & JST=$!
  local i=0
  while [ $i -lt ${1:-900} ]; do
    [ -e /proc/$PID ] || { log "NN #$NST exited during startup after $(( $(date +%s%3N) - t0 )) ms"; return 1; }
    curl -s -m 2 "http://$H:9870/jmx?qry=Hadoop:service=NameNode,name=NameNodeInfo" | grep -q '"Safemode" : ""' && break
    sleep 1; i=$((i + 1))
  done
  log "NN #$NST pid $PID ready (safe mode off) after $(( $(date +%s%3N) - t0 )) ms"
  return 0
}
stop_nn() {
  [ -e /proc/$PID ] && { hdfs --daemon stop namenode; for i in $(seq 60); do [ -e /proc/$PID ] || break; sleep 1; done; }
  [ -e /proc/$PID ] && kill -9 $PID
  kill $JST 2>/dev/null; log "NN #$NST stopped"
}
histo() { # $1 tag: class histogram (forces a full GC); twice when $2 = 2
  [ -e /proc/$PID ] || { log "histo $1 skipped (NN gone)"; return; }
  jcmd $PID GC.class_histogram > $R/histo-$1.txt 2>&1
  [ "${2:-1}" = 2 ] && { sleep 2; jcmd $PID GC.class_histogram > $R/histo-$1.txt 2>&1; }
  log "histo $1: [C $(awk '$4=="[C"{print $3}' $R/histo-$1.txt) total $(awk '/^Total/{print $3}' $R/histo-$1.txt)"
}
hold() { local T0=$(date +%s); while [ $(( $(date +%s) - T0 )) -lt $1 ] && [ -e /proc/$PID ]; do sleep 5; done; log "hold $1 end (NN $([ -e /proc/$PID ] && echo up || echo gone))"; }
CP=$HN:$(hadoop classpath)
atk() { # $1 = log tag, rest = AclNames args
  local tag=$1; shift
  log "attacker $tag: $*"
  HADOOP_USER_NAME=mallory java -Xmx2g -cp $CP AclNames --uri hdfs://$H:8020 --nnpid $PID "$@" > $R/attack-$tag.jsonl 2> $R/attack-$tag.err
  log "attacker $tag end: $(tail -1 $R/attack-$tag.jsonl)"
}

hdfs namenode -format -nonInteractive > $R/format.log 2>&1 || { log "format failed"; exit 3; }
start_nn 300 || { log "NN failed to start"; }
HADOOP_HEAPSIZE_MAX=1g hdfs --daemon start datanode
timeout 180 hdfs dfsadmin -safemode wait > $R/safemode.log 2>&1
hdfs dfs -mkdir -p /user/mallory /user/victim && hdfs dfs -chown mallory /user/mallory && hdfs dfs -chown victim /user/victim
hdfs dfs -ls -d / /user/mallory /user/victim > $R/setup.txt 2>&1
sudo -n dmesg | wc -l > $R/dmesg.start
NNLOG=$(ls $R/logs/hadoop-*-namenode-*.log)
jcmd $PID VM.flags > $R/vmflags.txt 2>&1
jinfo -flag MaxHeapSize $PID >> $R/vmflags.txt 2>&1
tr '\0' ' ' < /proc/$PID/cmdline > $R/cmdline.txt
CG=$(cut -d: -f3 /proc/$PID/cgroup)
{ echo "cgroup $CG"; echo "memory.max $(cat /sys/fs/cgroup$CG/memory.max)"; echo "memory.swap.max $(cat /sys/fs/cgroup$CG/memory.swap.max)";
  swapon --show; free -m; uname -r; java -version 2>&1; nproc; } > $R/env.txt 2>&1
for k in dfs.namenode.acls.enabled ipc.maximum.data.length dfs.namenode.max.op.size dfs.namenode.handler.count \
  ipc.server.handler.queue.size ipc.server.max.connections dfs.namenode.edits.asynclogging dfs.namenode.edits.dir \
  dfs.namenode.checkpoint.period dfs.namenode.checkpoint.txns dfs.namenode.edit.log.autoroll.multiplier.threshold \
  dfs.namenode.write-lock-reporting-threshold-ms dfs.permissions.enabled hadoop.security.authentication \
  dfs.namenode.fs-limits.max-component-length dfs.namenode.service.rpc-address dfs.ha.namenodes.ns1; do
  echo "$k=$(hdfs getconf -confKey $k 2>/dev/null)"; done > $R/getconf.txt
# sampler: epoch_ms nn_pid VmRSS_kB VmSwap_kB ReceivedBytes RpcProcessingTimeAvgTime CallQueueLength NumOpenConnections
( while [ ! -e $R/STOPSAMP ]; do
    P=$(cat $R/nn.cur); j=$(curl -s -m 1 "$JMX")
    g() { echo "$j" | grep -o "\"$1\" : [0-9.E-]*" | head -1 | awk '{print $3}'; }
    rss=$(awk '/VmRSS/{print $2}' /proc/$P/status 2>/dev/null); sw=$(awk '/VmSwap/{print $2}' /proc/$P/status 2>/dev/null)
    echo "$(date +%s%3N) $P ${rss:--} ${sw:--} $(g ReceivedBytes) $(g RpcProcessingTimeAvgTime) $(g CallQueueLength) $(g NumOpenConnections)"; sleep 1; done ) > $R/sampler.log 2>&1 &
SAMP=$!
HADOOP_USER_NAME=victim java -Xmx256m -cp $CP NnProbe hdfs://$H:8020 > $R/probe.log 2> $R/probe.err &
PROBE=$!
log "NN pid $PID sampler $SAMP probe $PROBE; baseline 30 s"
sleep 30

case $MODE in
normal)
  atk main --dir /user/mallory/d --mkdir --check --mode $AMODE --calls $CALLS --after-oom $AFTEROOM --gap $GAP --len $LEN
  hold $HOLD ;;
cb)
  atk main --dir /user/mallory/d --mkdir --check --mode fresh --calls $KB --after-oom $AFTEROOM --gap $GAP --len $LEN
  histo cb0
  hold $HOLD; histo cb1
  atk rm --dir /user/mallory/d --calls 0 --remove
  hold $HOLD2 ;;
r0)
  atk mk --dir /user/mallory/d --mkdir --calls 0
  histo r0-0 2
  atk a --dir /user/mallory/d --mode fresh --start 0 --calls 1 --check --len $LEN
  histo r0-a 2; jmap -dump:live,format=b,file=$R/r0-a.hprof $PID > $R/jmap-a.txt 2>&1
  atk b --dir /user/mallory/d --mode same --start 0 --calls 1 --len $LEN
  histo r0-b 2
  atk c --dir /user/mallory/d --calls 0 --remove
  histo r0-c 2; jmap -dump:live,format=b,file=$R/r0-c.hprof $PID > $R/jmap-c.txt 2>&1
  atk d --dir /user/mallory/d --mkdir --mode fresh --start 100 --calls 2 --check --len $LEN
  histo r0-d 2; jmap -dump:live,format=b,file=$R/r0-d.hprof $PID > $R/jmap-d.txt 2>&1
  atk e --dir /user/mallory/s --mkdir --threads 8 --len 16 --mode fresh --start 0 --calls 125 --gap 0 --logevery 25
  histo r0-e 2 ;;
rse)
  atk s1 --dir /user/mallory/d --mkdir --check --mode fresh --start 0 --calls $KS --after-oom $AFTEROOM --gap $GAP --len $LEN
  sleep 20; histo rse-pre
  stop_nn; sleep 5
  if start_nn 900; then
    histo rse-post1
    atk s2 --dir /user/mallory/d --mode fresh --start $KS --calls $((CALLS - KS)) --after-oom $AFTEROOM --gap $GAP --len $LEN
    sleep 20; [ -e /proc/$PID ] && { histo rse-end2; stop_nn; }
    sleep 30; kill $JST 2>/dev/null
    if start_nn 900; then
      histo rse-post2
      atk s3 --dir /user/mallory/d --mode fresh --start 5000 --calls 5 --after-oom 1 --gap $GAP --len $LEN
      sleep 20
    fi
  fi ;;
rsi)
  atk s1 --dir /user/mallory/d --mkdir --check --mode fresh --start 0 --calls $KS --after-oom $AFTEROOM --gap $GAP --len $LEN
  atk rm --dir /user/mallory/d --calls 0 --remove
  sleep 10; histo rsi-pre
  { hdfs dfsadmin -safemode enter; time hdfs dfsadmin -saveNamespace; hdfs dfsadmin -safemode leave; } > $R/savens.txt 2>&1
  ls -la $R/name/current >> $R/savens.txt; log "saveNamespace done: $(grep -E 'fsimage_[0-9]+$' $R/savens.txt | tail -1 | awk '{print $5, $9}')"
  stop_nn; sleep 5
  start_nn 900 && { sleep 10; histo rsi-post; } ;;
a125)
  atk main --dir /user/mallory/s --mkdir --threads 8 --len 16 --mode fresh --start 0 --calls 10000000 --gap 0 --duration 5400 --after-oom $AFTEROOM --logevery 5000
  hold $HOLD ;;
esac

if [ -e /proc/$PID ]; then
  VICTIM=alive
  jcmd $PID Thread.print > $R/threads-end.txt 2>&1
  echo "live handlers: $(grep -c '^"IPC Server handler' $R/threads-end.txt)" >> $R/run.log
  histo end
  jstat -gc $PID > $R/jstat-end.txt 2>&1
else VICTIM=exited; sleep 30; fi
log "victim $VICTIM"
kill $PROBE 2>/dev/null; touch $R/STOPSAMP
hdfs --daemon stop datanode; stop_nn
sleep 2
for p in $(ps -u $(id -un) -o pid=,args= | awk -v r="$R/" 'index($0, r) && /java/ && !/awk/ {print $1}'); do kill -9 $p; done
O=${NNLOG%.log}.out
{ echo "victim=$VICTIM"
  echo "--- first OOM in log (with 40 lines)"; grep -n -m1 -B2 -A40 'OutOfMemoryError' $NNLOG | cut -c1-400
  echo "--- markers"; grep -n -E 'Bug in read selector|Could not sync enough journals|write op failed|Exception while edit logging|Exiting with status|SHUTDOWN_MSG|serial number map is full|OutOfMemoryError|Leaving safe mode|STARTUP_MSG: Starting|Loaded [0-9]+ edits|Edits file .* of size|Saving image file|Image file .* of size' $NNLOG | cut -c1-300 | head -60
  echo "--- OOM lines count"; grep -c OutOfMemoryError $NNLOG
  echo "--- .out files"; for f in $O*; do echo "## $f"; grep -v -E '^(ulimit|core file|data seg|scheduling|file size|pending|max |open files|pipe|POSIX|real-time|stack|cpu time|virtual|file locks)' $f | head -30; done
  echo "--- NN log size"; du -b $NNLOG
  echo "--- dumps"; ls -la $R/*.hprof 2>/dev/null
  echo "--- dmesg oom"; sudo -n dmesg -T | tail -n +$(( $(cat $R/dmesg.start) + 1 )) | grep -i -E 'oom|killed process' | tail -5
} > $R/endpoint.txt 2>&1
# edits: sizes and oev stats, then delete name/data dirs
{ ls -la $R/name/current; du -sb $R/name $R/data; } > $R/edits-sizes.txt 2>&1
for f in $R/name/current/edits_*; do
  [ -e "$f" ] || continue
  hdfs oev -p stats -i $f -o $R/oev-$(basename $f).txt > /dev/null 2>&1
done
# heap dumps: analyse, record size + sha256 prefix, delete
for d in $R/*.hprof; do
  [ -e "$d" ] || continue
  LQ=$LEN; XM=24g; [ "$MODE" = a125 ] && XM=80g
  A=$R/dump-$(basename $d .hprof).txt
  bash $HN/dump-analyze.sh $d $A $LQ $XM
  if grep -q 'n:USER' $A; then
    echo "$(basename $d) $(stat -c %s $d) $(sha256sum $d | cut -c1-16)" >> $R/deleted-dumps.txt; rm -f $d
  else log "dump analysis of $d incomplete; dump kept"; fi
done
rm -rf $R/name $R/data $R/tmp
log "done; leftover: $(ps -u $(id -un) -o pid=,args= | awk '/NameNode|DataNode|NnProbe|AclNames|jhat/ && !/awk/' | grep -c .)"
