#!/bin/bash
# B9 one run on pc99 (design §2.5-§2.8). Env:
#   RUN ARM HEAP(2g|4g|8g|16g|def) [OP(loc|list|stock) TPATH(/user/attacker/b/big) C(10) N(1048576) RAMP(n1,n2,..:S)
#   DUR(attack cap s, 600) HOLD(s after the endpoint, 120) RECOV(120) DUMP(0|1) DIST(base|i1) RUNMODE(normal|r0)
#   STOPATOOM(0|1: ramp runs stop the attacker at the first OOM) POST_CAT(0|1: unpatched `hadoop fs -cat` after the run)]
# Clean start: fresh distribution copy, the golden name directory restored (copied), fresh NameNode JVM; the DataNode
# reuses golden/data (the workload writes no blocks; BlocksTotal/MissingBlocks checked at start and end).
set -u
RUN=${RUN:?}; ARM=${ARM:?}; HEAP=${HEAP:?}; OP=${OP:-loc}; TPATH=${TPATH:-/user/attacker/b/big}; C=${C:-10}; N=${N:-1048576}
RAMP=${RAMP:-}; DUR=${DUR:-600}; HOLD=${HOLD:-120}; RECOV=${RECOV:-120}; DUMP=${DUMP:-0}; DIST=${DIST:-base}
RUNMODE=${RUNMODE:-normal}; STOPATOOM=${STOPATOOM:-0}; POST_CAT=${POST_CAT:-0}
BASE=/mydata/jingsong-oom/B9; HN=$BASE/harness; G=$BASE/golden
J8=/usr/lib/jvm/java-8-openjdk-amd64
H=$(hostname -f)
R=$BASE/runs/$RUN
[ -e "$R" ] && { echo "run dir $R exists"; exit 2; }
mkdir -p $R/{conf,logs,pids,tmp}
cp -a $BASE/dist-$DIST $R/hadoop
cp -a $G/name $R/name
HD=$R/hadoop
cp -r $HD/etc/hadoop/. $R/conf/
bash $HN/mkconf.sh $R/conf $H $R/name $G/data $R/tmp
export JAVA_HOME=$J8 HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/logs HADOOP_PID_DIR=$R/pids
export PATH=$HD/bin:$J8/bin:/usr/bin:/bin:/usr/sbin
ulimit -n 65536
log() { echo "$(date +%s.%N | cut -c1-14) $*" | tee -a $R/run.log; }
diff -r $HD/etc/hadoop $R/conf > $R/conf-diff.txt
log "RUN=$RUN ARM=$ARM HEAP=$HEAP OP=$OP TPATH=$TPATH C=$C N=$N RAMP=$RAMP DUR=$DUR HOLD=$HOLD RECOV=$RECOV DUMP=$DUMP DIST=$DIST RUNMODE=$RUNMODE STOPATOOM=$STOPATOOM"
sha256sum $HD/share/hadoop/hdfs/hadoop-hdfs-3.4.2.jar | cut -c1-16 > $R/hdfs-jar.sha

INSTR="-Xloggc:$R/gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime"
[ "$DUMP" = 1 ] && INSTR="$INSTR -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$R/"
HEAPENV=""; [ "$HEAP" != def ] && HEAPENV="HADOOP_HEAPSIZE_MAX=$HEAP"
# measured JVM in a transient scope with swap 0 and no memory limit (as C1/U2/U6)
SCOPE="sudo -n systemd-run --scope -q -p MemorySwapMax=0 --uid=$(id -u) --gid=$(id -g) -- /usr/bin/env JAVA_HOME=$J8 HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/logs HADOOP_PID_DIR=$R/pids PATH=$PATH USER=$(id -un) HOME=$HOME $HEAPENV"
T00=$(date +%s)
$SCOPE HDFS_NAMENODE_OPTS="$INSTR" $HD/bin/hdfs --daemon start namenode
sleep 3; PID=$(cat $R/pids/hadoop-*-namenode.pid)
HADOOP_HEAPSIZE_MAX=4g hdfs --daemon start datanode
timeout 900 hdfs dfsadmin -safemode wait > $R/safemode.log 2>&1
log "victim pid $PID; safe mode: $(tail -1 $R/safemode.log) after $(( $(date +%s) - T00 )) s"
echo $PID > $R/victim.pid
NNLOG=$(ls $R/logs/hadoop-*-namenode-*.log); NNOUT=${NNLOG%.log}.out
fsn() { curl -s -m 10 "http://$H:9870/jmx?qry=Hadoop:service=NameNode,name=FSNamesystem" | grep -E '"(BlocksTotal|MissingBlocks|FilesTotal|CorruptBlocks)"' | tr -s ' \n' ' '; }
log "start check: $(fsn)"
sudo -n dmesg | wc -l > $R/dmesg.start
jcmd $PID VM.flags > $R/vmflags.txt 2>&1
jinfo -flag MaxHeapSize $PID >> $R/vmflags.txt 2>&1
tr '\0' ' ' < /proc/$PID/cmdline > $R/cmdline.txt
grep "open files" /proc/$PID/limits >> $R/vmflags.txt
CG=$(cut -d: -f3 /proc/$PID/cgroup)
{ echo "cgroup $CG"; echo "memory.max $(cat /sys/fs/cgroup$CG/memory.max)"; echo "memory.swap.max $(cat /sys/fs/cgroup$CG/memory.swap.max)";
  swapon --show; free -m; uname -r; java -version 2>&1; df -h /mydata; df -i /mydata; } > $R/env.txt 2>&1
for k in dfs.namenode.fs-limits.max-blocks-per-file dfs.namenode.fs-limits.min-block-size dfs.ls.limit dfs.namenode.handler.count \
  ipc.server.handler.queue.size ipc.server.max.response.size ipc.maximum.data.length ipc.maximum.response.length ipc.server.max.connections \
  dfs.namenode.max.op.size dfs.namenode.max.objects dfs.blocksize dfs.namenode.fslock.fair dfs.namenode.read-lock-reporting-threshold-ms \
  dfs.namenode.accesstime.precision dfs.block.access.token.enable dfs.namenode.caching.enabled dfs.client.read.prefetch.size \
  dfs.namenode.service.rpc-address hadoop.security.authentication dfs.permissions.enabled dfs.replication; do
  echo "$k=$(hdfs getconf -confKey $k 2>/dev/null)"; done > $R/getconf.txt
grep -E "Computing capacity for map|capacity +=|VM type|Max memory" $NNLOG | cut -c1-200 > $R/maps.txt
# sampler (1 s): epoch_ms VmRSS_kB SentBytes RpcProcessingTimeNumOps CallQueueLength NumOpenConnections GetBlockLocations GetListingOps
J1="http://$H:9870/jmx?qry=Hadoop:service=NameNode,name=RpcActivityForPort8020"
J2="http://$H:9870/jmx?qry=Hadoop:service=NameNode,name=NameNodeActivity"
( while [ -e /proc/$PID ]; do
    j=$(curl -s -m 1 "$J1"); k=$(curl -s -m 1 "$J2")
    g() { echo "$1" | grep -o "\"$2\" : [0-9.E-]*" | head -1 | awk '{print $3}'; }
    rss=$(awk '/VmRSS/{print $2}' /proc/$PID/status 2>/dev/null)
    echo "$(date +%s%3N) ${rss:--} $(g "$j" SentBytes) $(g "$j" RpcProcessingTimeNumOps) $(g "$j" CallQueueLength) $(g "$j" NumOpenConnections) $(g "$k" GetBlockLocations) $(g "$k" GetListingOps)"
    sleep 1; done ) > $R/sampler.log 2>&1 &
SAMP=$!
jstat -gc -t $PID 1000 > $R/jstat.log 2>&1 &
JST=$!
CP=$HN:$(hadoop classpath)
HADOOP_USER_NAME=victim java -Xmx256m -cp $CP NnProbe hdfs://$H:8020 > $R/probe.log 2> $R/probe.err &
PROBE=$!
log "sampler $SAMP jstat $JST probe $PROBE; baseline 30 s"
sleep 30
histo() { timeout 120 jcmd $PID GC.class_histogram > $R/histo-$1.txt 2>&1; log "histo-$1 total $(tail -1 $R/histo-$1.txt)"; }
oom_seen() { grep -q OutOfMemoryError $NNLOG $NNOUT 2>/dev/null || [ ! -e /proc/$PID ]; }
atk() { # $1 tag, rest LocFlood args; background, sets APID
  local tag=$1; shift
  java -Xmx6g -cp $CP LocFlood --host $H --port 8020 --close-file $R/CLOSE-$tag "$@" > $R/attack-$tag.jsonl 2> $R/attack-$tag.err &
  APID=$!
}
histo base
if [ $RUNMODE = r0 ]; then
  log "R0 (a) loc c=1 n=$N calls=3"; atk a --op loc --path $TPATH --c 1 --n $N --calls 3
  wait $APID; log "R0 (a): $(grep -E '"decoded"|"call"|conn_error' $R/attack-a.jsonl | cut -c1-300 | tr '\n' ' ')"
  sleep 3; histo a
  log "R0 (c) loc c=1 n=$N calls=4 with a histogram loop"; atk c --op loc --path $TPATH --c 1 --n $N --calls 4
  i=0; while kill -0 $APID 2>/dev/null && [ $i -lt 120 ]; do
    timeout 60 jcmd $PID GC.class_histogram > $R/histo-c-$i.txt 2>&1; i=$((i+1)); done
  wait $APID
  for f in $R/histo-c-*.txt; do echo "$(basename $f) LB $(awk '$4=="org.apache.hadoop.hdfs.protocol.LocatedBlock"{print $2, $3}' $f) DIWS $(awk '$4=="org.apache.hadoop.hdfs.protocol.DatanodeInfoWithStorage"{print $2, $3}' $f) LBP $(awk '$4 ~ /HdfsProtos\$LocatedBlockProto$/{print $2, $3}' $f) total $(tail -1 $f)"; done > $R/r0c-scan.txt
  log "R0 (c) done, $i histograms; max LocatedBlock count: $(sort -k3 -n $R/r0c-scan.txt | tail -1)"
  sleep 3; histo c-end
  log "R0 (b) one call, response not read (held 60 s)"; atk b --op loc --path $TPATH --c 1 --n $N --noread 1
  sleep 60; histo b1
  touch $R/CLOSE-b; wait $APID; sleep 10; histo b2
  hdfs dfs -ls -d /user/victim > $R/newconn.txt 2>&1; sleep 5; histo b3
  log "R0 done"
else
  if [ $OP = stock ]; then
    log "attacker start (StockOpen c=$C)"; TS=$(date +%s)
    HADOOP_USER_NAME=attacker java -Xmx6g -cp $CP StockOpen hdfs://$H:8020 $TPATH $C $R/CLOSE-main > $R/attack-main.jsonl 2> $R/attack-main.err &
    APID=$!
  else
    NR="--n $N"; [ -n "$RAMP" ] && NR="--ramp $RAMP"
    log "attacker start"; TS=$(date +%s)
    atk main --op $OP --path $TPATH --c $C $NR
  fi
  TE=""
  while true; do
    NOW=$(date +%s)
    if [ -z "$TE" ] && oom_seen; then
      TE=$NOW; log "endpoint seen (OOM in NN log/.out or NN exited) after $(( TE - TS )) s"
      [ -e /proc/$PID ] && timeout 60 jcmd $PID Thread.print > $R/threads-endpoint.txt 2>&1
      # amendment A2: class histogram at the endpoint (replaces jhat dump analysis)
      [ "$STOPATOOM" = 0 ] && [ -e /proc/$PID ] && histo endpoint
      [ "$STOPATOOM" = 1 ] && break
    fi
    [ -n "$TE" ] && [ $NOW -ge $(( TE + HOLD )) ] && break
    [ -z "$TE" ] && [ $NOW -ge $(( TS + DUR )) ] && { log "attack cap $DUR s reached without endpoint"; break; }
    ! kill -0 $APID 2>/dev/null && { log "attacker exited early"; break; }
    sleep 1
  done
  if [ -e /proc/$PID ]; then
    timeout 60 jcmd $PID Thread.print > $R/threads-attackend.txt 2>&1
    log "live handlers at attack end: $(grep -c '^"IPC Server handler' $R/threads-attackend.txt)"
  fi
  touch $R/CLOSE-main; sleep 3; kill $APID 2>/dev/null; wait $APID 2>/dev/null
  log "attacker stopped: $(tail -2 $R/attack-main.jsonl | cut -c1-200 | tr '\n' ' ')"
  T0=$(date +%s)
  while [ $(( $(date +%s) - T0 )) -lt $RECOV ] && [ -e /proc/$PID ]; do sleep 2; done
  log "recovery window end"
fi
if [ -e /proc/$PID ]; then
  VICTIM=alive
  timeout 60 jcmd $PID Thread.print > $R/threads-end.txt 2>&1
  log "live handlers at end: $(grep -c '^"IPC Server handler' $R/threads-end.txt)"
  histo end
  jstat -gc $PID > $R/jstat-end.txt 2>&1
  log "end check: $(fsn)"
  if [ "$POST_CAT" = 1 ]; then
    ( time timeout 300 env HADOOP_USER_NAME=attacker hadoop fs -cat $TPATH | wc -c ) > $R/post-cat.txt 2>&1
    log "post-run cat: $(grep -v -E '^\s*at ' $R/post-cat.txt | tr '\n' ' ' | cut -c1-400)"
  fi
else VICTIM=exited; fi
log "victim $VICTIM"
kill $PROBE $SAMP $JST 2>/dev/null
hdfs --daemon stop datanode; [ -e /proc/$PID ] && hdfs --daemon stop namenode
sleep 3
pkill -9 -f "$R/conf" 2>/dev/null
{ echo "victim=$VICTIM"
  echo "--- first OOM in log (with 40 lines)"; grep -n -m1 -B2 -A40 'OutOfMemoryError' $NNLOG | cut -c1-400
  echo "--- OOM counts: log $(grep -c OutOfMemoryError $NNLOG) .out $(grep -c OutOfMemoryError $NNOUT)"
  echo "--- markers"; grep -n -E 'Bug in read selector|Exiting with status|SHUTDOWN_MSG|Error serializing call response|Out of Memory in server select|DIAG-I1|output error|GC overhead|Requested array|read lock held|ExitUtil' $NNLOG | cut -c1-300 | head -40
  echo "--- Large response size count $(grep -c 'Large response size' $NNLOG); first 3:"; grep -m3 'Large response size' $NNLOG | cut -c1-300
  echo "--- OOM call lines (first 12)"; grep -E 'OutOfMemoryError' $NNLOG | grep -o -E 'IPC Server handler [0-9]+ on default port 8020, call Call#[0-9]+ Retry#[-0-9]+ [A-Za-z.]+' | head -12
  echo "--- .out"; grep -v -E '^(ulimit|core file|data seg|scheduling|file size|pending|max |open files|pipe|POSIX|real-time|stack|cpu time|virtual|file locks)' $NNOUT | head -40
  echo "--- NN log size"; du -b $NNLOG
  echo "--- dumps"; ls -la $R/*.hprof 2>/dev/null
  echo "--- dmesg oom"; sudo -n dmesg -T | tail -n +$(( $(cat $R/dmesg.start) + 1 )) | grep -i -E 'oom|killed process' | tail -5
} > $R/endpoint.txt 2>&1
python3 -I $HN/gcstw.py $R > $R/gcstw.txt 2>&1
python3 -I $HN/summarize.py $R > $R/summary.txt 2>&1
rm -rf $R/hadoop $R/name $R/tmp
log "done; leftover: $(ps -u $(id -un) -o pid=,args= | grep -E '[N]ameNode|[D]ataNode|[N]nProbe|[L]ocFlood|[S]tockOpen' | grep -c .)"
