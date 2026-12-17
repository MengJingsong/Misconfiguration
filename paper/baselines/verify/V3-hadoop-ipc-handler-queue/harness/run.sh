#!/bin/bash
# V3 one run on the node (design §2.5-§2.8; brief: run data under /mydata/bl1-verify/V3/<run>/). Env:
#   RUN ARM HEAP(2g|8g|16g|def) RUNMODE(golden|r0|k1|attack)
#   IMG(2m|4m) TPATH(/user/mallory/t) LEN(134217728) N RATE(0) QSIZE(empty = default) DUMP(0|1)
#   MAXT(600: s after the first frame) CAHOLD(0; CA: stop CAHOLD s after CallQueueLength first reaches 1000)
#   GD GE (golden: D x E leaf dirs)
set -u
RUN=${RUN:?}; ARM=${ARM:?}; HEAP=${HEAP:?}; RUNMODE=${RUNMODE:-attack}; IMG=${IMG:-2m}
TPATH=${TPATH:-/user/mallory/t}; LEN=${LEN:-134217728}; N=${N:-0}; RATE=${RATE:-0}; QSIZE=${QSIZE:-}
DUMP=${DUMP:-0}; MAXT=${MAXT:-600}; CAHOLD=${CAHOLD:-0}; GD=${GD:-1000}; GE=${GE:-2000}
BASE=/mydata/bl1-verify/V3; HN=$BASE/harness
J8=/usr/lib/jvm/java-8-openjdk-amd64
SRC=/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2
H=$(hostname -f)
R=$BASE/$RUN
[ -e "$R" ] && { echo "run dir $R exists"; exit 2; }
mkdir -p $R/{conf,logs,pids,tmp,name,data}
cp -a $SRC $R/hadoop
HD=$R/hadoop
cp -r $HD/etc/hadoop/. $R/conf/
export JAVA_HOME=$J8 HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/logs HADOOP_PID_DIR=$R/pids
export PATH=$HD/bin:$J8/bin:/usr/bin:/bin:/usr/sbin
log() { echo "$(date +%s.%N | cut -c1-14) $*" | tee -a $R/run.log; }
QPROP=""; [ -n "$QSIZE" ] && QPROP="<property><name>ipc.server.handler.queue.size</name><value>$QSIZE</value></property>"
cat > $R/conf/core-site.xml <<EOC
<?xml version="1.0"?>
<configuration>
<property><name>fs.defaultFS</name><value>hdfs://$H:8020</value></property>
<property><name>hadoop.tmp.dir</name><value>$R/tmp</value></property>
$QPROP
</configuration>
EOC
cat > $R/conf/hdfs-site.xml <<EOC
<?xml version="1.0"?>
<configuration>
<property><name>dfs.namenode.name.dir</name><value>$R/name</value></property>
<property><name>dfs.datanode.data.dir</name><value>$R/data</value></property>
<property><name>dfs.replication</name><value>1</value></property>
</configuration>
EOC
diff -r $HD/etc/hadoop $R/conf > $R/conf-diff.txt
log "RUN=$RUN ARM=$ARM HEAP=$HEAP RUNMODE=$RUNMODE IMG=$IMG TPATH=$TPATH LEN=$LEN N=$N RATE=$RATE QSIZE=${QSIZE:-default} DUMP=$DUMP MAXT=$MAXT CAHOLD=$CAHOLD"
sha256sum $HD/share/hadoop/common/hadoop-common-3.4.2.jar | cut -c1-16 > $R/common-jar.sha
hadoop version > $R/version.txt 2>&1

if [ $RUNMODE = golden ]; then
  hdfs namenode -format -nonInteractive > $R/format.log 2>&1 || { log "format failed"; exit 3; }
else
  tar -xf $BASE/golden-$IMG.tar -C $R/name || { log "restore failed"; exit 3; }
  log "restored golden-$IMG ($(du -sb $R/name | cut -f1) B)"
fi

INSTR="-Xloggc:$R/gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime"
[ "$DUMP" = 1 ] && INSTR="$INSTR -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$R/"
HEAPENV=""; [ "$HEAP" != def ] && HEAPENV="HADOOP_HEAPSIZE_MAX=$HEAP"
# measured JVM in a transient scope with swap 0 and no memory limit (as U6 harness/run.sh:48)
SCOPE="sudo -n systemd-run --scope -q -p MemorySwapMax=0 --uid=$(id -u) --gid=$(id -g) -- /usr/bin/env JAVA_HOME=$J8 HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/logs HADOOP_PID_DIR=$R/pids PATH=$PATH USER=$(id -un) HOME=$HOME $HEAPENV"
TSTART=$(date +%s)
$SCOPE HDFS_NAMENODE_OPTS="$INSTR" $HD/bin/hdfs --daemon start namenode
sleep 3; PID=$(cat $R/pids/hadoop-*-namenode.pid)
HADOOP_HEAPSIZE_MAX=1g hdfs --daemon start datanode
timeout 300 hdfs dfsadmin -safemode wait > $R/safemode.log 2>&1
log "victim pid $PID; NN up and out of safe mode after $(( $(date +%s) - TSTART )) s: $(tail -1 $R/safemode.log)"
echo $PID > $R/victim.pid
CP=$HN:$(hadoop classpath)
NNLOG=$(ls $R/logs/hadoop-*-namenode-*.log); NNOUT=${NNLOG%.log}.out

if [ $RUNMODE = golden ]; then
  hdfs dfs -mkdir -p /user/mallory /probe && hdfs dfs -chown mallory /user/mallory && hdfs dfs -chmod 777 /probe
  HADOOP_USER_NAME=mallory java -Xmx2g -cp $CP MkTree hdfs://$H:8020 $GD $GE 32 > $R/mktree.txt 2>&1
  RC=$?; log "MkTree rc=$RC: $(grep -v dirs_done $R/mktree.txt | tr '\n' ' ' | cut -c1-400)"
  hdfs dfs -count /user/mallory/t > $R/count.txt 2>&1; hdfs dfs -ls -d /user/mallory /user/mallory/t /probe >> $R/count.txt 2>&1
  log "count: $(head -1 $R/count.txt)"
  hdfs dfsadmin -safemode enter >> $R/save.log 2>&1; hdfs dfsadmin -saveNamespace >> $R/save.log 2>&1; hdfs dfsadmin -safemode leave >> $R/save.log 2>&1
  hdfs --daemon stop datanode; hdfs --daemon stop namenode; sleep 3
  [ -e /proc/$PID ] && { log "NN still up"; kill $PID; sleep 5; }
  ls -la $R/name/current > $R/name-ls.txt
  FI=$(ls $R/name/current/fsimage_* | grep -v md5 | tail -1)
  log "fsimage $FI size $(stat -c %s $FI) sha256 $(sha256sum $FI | cut -c1-16)"
  [ $RC = 0 ] && (cd $R/name && tar -cf $BASE/golden-$IMG.tar .) && log "archived $BASE/golden-$IMG.tar ($(stat -c %s $BASE/golden-$IMG.tar) B, sha256 $(sha256sum $BASE/golden-$IMG.tar | cut -c1-16))"
  cp $R/conf-diff.txt $BASE/golden-$IMG.conf-diff.txt
  rm -rf $R/hadoop $R/data $R/tmp
  log "done; leftover: $(ps -u $(id -un) -o pid=,args= | grep -E '[N]ameNode|[D]ataNode' | grep -c .)"
  exit 0
fi

sudo -n dmesg | wc -l > $R/dmesg.start
jcmd $PID VM.flags > $R/vmflags.txt 2>&1
jinfo -flag MaxHeapSize $PID >> $R/vmflags.txt 2>&1; jinfo -flag MaxDirectMemorySize $PID >> $R/vmflags.txt 2>&1
tr '\0' ' ' < /proc/$PID/cmdline > $R/cmdline.txt
cat /proc/$PID/limits > $R/limits.txt
CG=$(cut -d: -f3 /proc/$PID/cgroup)
{ echo "cgroup $CG"; echo "memory.max $(cat /sys/fs/cgroup$CG/memory.max)"; echo "memory.swap.max $(cat /sys/fs/cgroup$CG/memory.swap.max)";
  swapon --show; free -m; uname -r; java -version 2>&1; nproc; lsb_release -ds 2>/dev/null; } > $R/env.txt 2>&1
for k in ipc.server.handler.queue.size dfs.namenode.handler.count ipc.maximum.data.length ipc.server.read.threadpool.size \
  ipc.callqueue.impl ipc.scheduler.impl ipc.backoff.enable ipc.8020.callqueue.impl ipc.8020.backoff.enable \
  ipc.server.max.connections ipc.server.read.connection-queue.size ipc.server.listen.queue.size ipc.server.max.response.size \
  dfs.namenode.service.rpc-address dfs.namenode.lifeline.rpc-address dfs.namenode.state.context.enabled \
  dfs.content-summary.limit dfs.content-summary.sleep-microsec dfs.namenode.fslock.fair dfs.namenode.fs-limits.max-directory-items \
  hadoop.security.authentication hadoop.security.authorization dfs.permissions.enabled; do
  echo "$k=$(hdfs getconf -confKey $k 2>/dev/null)"; done > $R/getconf.txt
# sampler (1 s): epoch_ms VmRSS_kB CallQueueLength NumInProcessHandler NumOpenConnections ReceivedBytes RpcQueueTimeAvgTime RpcProcessingTimeAvgTime GetContentSummaryNumOps GetContentSummaryAvgTime
J1="http://$H:9870/jmx?qry=Hadoop:service=NameNode,name=RpcActivityForPort8020"
J2="http://$H:9870/jmx?qry=Hadoop:service=NameNode,name=RpcDetailedActivityForPort8020"
( while [ -e /proc/$PID ]; do
    j=$(curl -s -m 2 "$J1"); k=$(curl -s -m 2 "$J2")
    g() { echo "$1" | grep -o "\"$2\" : [0-9.E-]*" | head -1 | awk '{print $3}'; }
    rss=$(awk '/VmRSS/{print $2}' /proc/$PID/status 2>/dev/null)
    echo "$(date +%s%3N) ${rss:--} $(g "$j" CallQueueLength) $(g "$j" NumInProcessHandler) $(g "$j" NumOpenConnections) $(g "$j" ReceivedBytes) $(g "$j" RpcQueueTimeAvgTime) $(g "$j" RpcProcessingTimeAvgTime) $(g "$k" GetContentSummaryNumOps) $(g "$k" GetContentSummaryAvgTime)"
    sleep 1; done ) > $R/sampler.log 2>&1 &
SAMP=$!
jstat -gc -t $PID 1000 > $R/jstat.log 2>&1 &
JST=$!
HADOOP_USER_NAME=victim java -Xmx256m -cp $CP NnProbe hdfs://$H:8020 > $R/probe.log 2> $R/probe.err &
PROBE=$!
log "sampler $SAMP jstat $JST probe $PROBE; baseline 30 s"
sleep 30
histo() { jcmd $PID GC.class_histogram > $R/histo-$1.txt 2>&1; log "histo-$1 total $(tail -1 $R/histo-$1.txt)"; }
atk() { # $1 tag, rest: QFlood args; runs in the foreground unless BG=1
  local tag=$1; shift
  java -Xmx1g -cp $CP QFlood --host $H --port 8020 --close-file $R/CLOSE-$tag "$@" > $R/attack-$tag.jsonl 2> $R/attack-$tag.err
}
oom_seen() { grep -q OutOfMemoryError $NNLOG $NNOUT 2>/dev/null || [ ! -e /proc/$PID ]; }
lastgc() { grep -o -E '\[Full GC.*' $R/gc.log | tail -1 | grep -o -E '\] [0-9]+K->[0-9]+K\([0-9]+K\)' | tail -1; }

if [ $RUNMODE = r0 ] || [ $RUNMODE = k1 ]; then
  if [ $RUNMODE = r0 ]; then
    histo base; log "B: last full GC after histo: $(lastgc)"
    log "R0 (b1) padded frame, /user/mallory/empty"; atk b1 --path /user/mallory/empty --n 1 --len 134217728 --hold 120 --exit-when-done
    log "R0 (b1): $(grep -E '"resp"|recv_end|send_error' $R/attack-b1.jsonl | tr '\n' ' ')"; sleep 3
    log "R0 (b2) padded frame, $TPATH"; atk b2 --path $TPATH --n 1 --len 134217728 --hold 120 --exit-when-done
    log "R0 (b2): $(grep -E '"resp"|recv_end|send_error' $R/attack-b2.jsonl | tr '\n' ' ')"; sleep 3
    log "R0 (c) L=134217729"; atk c --path /user/mallory/empty --n 1 --len 134217729 --hold 20 --exit-when-done
    log "R0 (c): $(grep -E '"resp"|recv_end|send_error|"end"' $R/attack-c.jsonl | tr '\n' ' ')"
    log "R0 (c) NN log: $(grep -m2 -E 'Requested data length|longer than maximum' $NNLOG | cut -c1-300 | tr '\n' ' ')"; sleep 3
  fi
  for i in 1 2 3; do
    log "K1 D_1 #$i (un-padded, $TPATH)"; atk d1-$i --path $TPATH --n 1 --len 0 --hold 120 --exit-when-done
    log "K1 D_1 #$i: $(grep -E '"resp"' $R/attack-d1-$i.jsonl | tr '\n' ' ')"; sleep 3
  done
  log "K1 D_10 (10 un-padded pipelined, $TPATH)"; atk d10 --path $TPATH --n 10 --len 0 --hold 300 --exit-when-done
  log "K1 D_10: $(grep -o '"lat_ms":[0-9-]*' $R/attack-d10.jsonl | cut -d: -f2 | tr '\n' ' ')"; sleep 3
  log "K1 lambda (20 L-frames, /user/mallory/empty)"; atk lam --path /user/mallory/empty --n 20 --len 134217728 --hold 120 --exit-when-done
  log "K1 lambda: $(grep -E 'sent_done|recv_end|"end"' $R/attack-lam.jsonl | tr '\n' ' ')"
  sleep 5; histo end; log "after K1: last full GC $(lastgc)"
  TE=""
else
  log "attacker start"; TS=$(date +%s)
  java -Xmx1g -cp $CP QFlood --host $H --port 8020 --close-file $R/CLOSE-main --path $TPATH --n $N --len $LEN --rate $RATE \
    --hold 99999 --exit-when-done > $R/attack-main.jsonl 2> $R/attack-main.err &
  APID=$!
  TE=""; TQ=""; WHY=""
  while true; do
    NOW=$(date +%s)
    if oom_seen; then TE=$NOW; WHY="endpoint (OOM in NN log/.out or NN exited)"; break; fi
    if ! kill -0 $APID 2>/dev/null; then WHY="attacker ended: $(tail -1 $R/attack-main.jsonl)"; break; fi
    if [ $NOW -gt $(( TS + MAXT )) ]; then WHY="time cap $MAXT s"; break; fi
    if [ "$CAHOLD" -gt 0 ]; then
      Q=$(tail -1 $R/sampler.log | awk '{print $3}')
      if [ -z "$TQ" ] && [ -n "$Q" ] && [ "${Q%.*}" -ge 1000 ] 2>/dev/null; then TQ=$NOW; log "CallQueueLength reached $Q"; fi
      if [ -n "$TQ" ] && [ $NOW -ge $(( TQ + CAHOLD )) ]; then WHY="CA: CallQueueLength held >= 1000 since $TQ for $CAHOLD s"; break; fi
    fi
    sleep 1
  done
  log "stop condition: $WHY (t+$(( $(date +%s) - TS )) s)"
  if [ -n "$TE" ]; then
    # wait for the heap dump to be complete, then up to 60 s for the process to exit; probe keeps running
    if [ "$DUMP" = 1 ]; then
      for i in $(seq 900); do grep -q 'Heap dump file created' $NNOUT 2>/dev/null && break; [ -e /proc/$PID ] || break; sleep 1; done
      log "dump: $(grep -E 'Dumping heap|Heap dump file created' $NNOUT | tr '\n' ' ')"
    fi
    for i in $(seq 60); do [ -e /proc/$PID ] || break; sleep 1; done
    [ -e /proc/$PID ] && log "NN still up 60 s after the endpoint" || log "NN exited"
    sleep 20
  else
    histo stop
  fi
  touch $R/CLOSE-main; sleep 2; kill $APID 2>/dev/null; wait $APID 2>/dev/null
  log "attacker: $(grep -E 'sent_done|send_error|recv_end|"end"' $R/attack-main.jsonl | tr '\n' ' ' | cut -c1-600)"
fi
if [ -e /proc/$PID ]; then
  VICTIM=alive
  jcmd $PID Thread.print > $R/threads-end.txt 2>&1
  echo "live handlers at end: $(grep -c '^"IPC Server handler' $R/threads-end.txt); reader alive: $(grep -c '^"Socket Reader' $R/threads-end.txt)" >> $R/run.log
  jstat -gc $PID > $R/jstat-end.txt 2>&1
else VICTIM=exited; fi
log "victim $VICTIM"
kill $PROBE $SAMP $JST 2>/dev/null
hdfs --daemon stop datanode; [ -e /proc/$PID ] && hdfs --daemon stop namenode
sleep 3
[ -e /proc/$PID ] && kill -9 $PID
pkill -9 -f "$R/conf" 2>/dev/null
{ echo "victim=$VICTIM"
  echo "--- first OOM in log (with 30 lines)"; grep -n -m1 -B2 -A30 'OutOfMemoryError' $NNLOG | cut -c1-400
  echo "--- OOM counts: log $(grep -c OutOfMemoryError $NNLOG) .out $(grep -c OutOfMemoryError $NNOUT)"
  echo "--- markers"; grep -n -E 'Bug in read selector|Exiting with status|SHUTDOWN_MSG|Out of Memory in server select|GC overhead|Requested data length|caught an exception|Requested array' $NNLOG | cut -c1-300 | head -40
  echo "--- .out"; grep -v -E '^(ulimit|core file|data seg|scheduling|file size|pending|max |open files|pipe|POSIX|real-time|stack|cpu time|virtual|file locks)' $NNOUT | head -60
  echo "--- NN log size"; du -b $NNLOG
  echo "--- dumps"; ls -la $R/*.hprof 2>/dev/null
  echo "--- dmesg oom"; sudo -n dmesg -T | tail -n +$(( $(cat $R/dmesg.start) + 1 )) | grep -i -E 'oom|killed process' | tail -5
} > $R/endpoint.txt 2>&1
python3 -I $HN/gcstw.py $R > $R/gcstw.txt 2>&1
rm -rf $R/hadoop $R/data $R/name $R/tmp
log "done; leftover: $(ps -u $(id -un) -o pid=,args= | grep -E '[N]ameNode|[D]ataNode|[N]nProbe|[Q]Flood' | grep -c .)"
