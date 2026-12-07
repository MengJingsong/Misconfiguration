#!/bin/bash
# C5 one run on pc82 (design §2.5). Env: RUN ARM HEAP(2g|4g|8g|16g|def) [N LEN GAP HOLD POST TRICKLE MAXXC DUMP HISTO_AT MODE(normal|r0|L)]
set -u
RUN=${RUN:?}; ARM=${ARM:?}; HEAP=${HEAP:?}; N=${N:-1}; LEN=${LEN:-16777216}; GAP=${GAP:-0.25}; HOLD=${HOLD:-300}
POST=${POST:-5}; TRICKLE=${TRICKLE:-20}; MAXXC=${MAXXC:-}; DUMP=${DUMP:-0}; HISTO_AT=${HISTO_AT:-0}; MODE=${MODE:-normal}
NOFILE=16384
BASE=/mydata/jingsong-oom/C5; HD=${HDIR:-$BASE/hadoop}; HN=$BASE/harness/classes
J8=/usr/lib/jvm/java-8-openjdk-amd64
H=$(hostname -f)
R=$BASE/runs/$RUN
[ -e "$R" ] && { echo "run dir $R exists"; exit 2; }
mkdir -p $R/{conf,logs,pids,tmp,name,data}
cp -r $HD/etc/hadoop/. $R/conf/
export JAVA_HOME=$J8 HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/logs HADOOP_PID_DIR=$R/pids
export PATH=$HD/bin:$J8/bin:/usr/bin:/bin:/usr/sbin:/sbin
ulimit -n $NOFILE
log() { echo "$(date +%s.%N | cut -c1-14) $*" | tee -a $R/run.log; }

# free-space rule (§2.3): >= 1.2 x cap x 64 MiB
NEED=$(( (N + 70) * 64 * 1048576 * 12 / 10 )); FREE=$(df -B1 --output=avail /mydata | tail -1)
[ "$FREE" -lt "$NEED" ] && { log "not enough free space: $FREE < $NEED"; exit 4; }

cat > $R/conf/core-site.xml <<EOF
<?xml version="1.0"?>
<configuration>
<property><name>fs.defaultFS</name><value>hdfs://$H:8020</value></property>
<property><name>hadoop.tmp.dir</name><value>$R/tmp</value></property>
</configuration>
EOF
cat > $R/conf/hdfs-site.xml <<EOF
<?xml version="1.0"?>
<configuration>
<property><name>dfs.namenode.name.dir</name><value>$R/name</value></property>
<property><name>dfs.datanode.data.dir</name><value>$R/data</value></property>
<property><name>dfs.replication</name><value>1</value></property>
${MAXXC:+<property><name>dfs.datanode.max.transfer.threads</name><value>$MAXXC</value></property>}
</configuration>
EOF
diff -r $HD/etc/hadoop $R/conf > $R/conf-diff.txt
log "HD=$HD"
log "RUN=$RUN ARM=$ARM HEAP=$HEAP N=$N LEN=$LEN GAP=$GAP HOLD=$HOLD POST=$POST TRICKLE=$TRICKLE MAXXC=$MAXXC DUMP=$DUMP HISTO_AT=$HISTO_AT MODE=$MODE NOFILE=$(ulimit -n) FREE=$FREE"

INSTR="-Xloggc:$R/gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime"
[ "$DUMP" = 1 ] && INSTR="$INSTR -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$R/"
HEAPENV=""; [ "$HEAP" != def ] && HEAPENV="HADOOP_HEAPSIZE_MAX=$HEAP"
# DataNode JVM in a transient scope: no memory limit, swap 0 (as C1)
SCOPE="sudo -n systemd-run --scope -q -p MemorySwapMax=0 --uid=$(id -u) --gid=$(id -g) -- /usr/bin/env JAVA_HOME=$J8 HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/logs HADOOP_PID_DIR=$R/pids PATH=$PATH USER=$(id -un) HOME=$HOME $HEAPENV"

hdfs namenode -format -nonInteractive > $R/format.log 2>&1 || { log "format failed"; exit 3; }
HADOOP_HEAPSIZE_MAX=4g hdfs --daemon start namenode
NNPID=$(cat $R/pids/hadoop-*-namenode.pid)
$SCOPE HDFS_DATANODE_OPTS="$INSTR" bash -c "ulimit -n $NOFILE; exec $HD/bin/hdfs --daemon start datanode"
sleep 3; PID=$(cat $R/pids/hadoop-*-datanode.pid)
echo $PID > $R/victim.pid
timeout 180 hdfs dfsadmin -safemode wait > $R/safemode.log 2>&1
NNJMX="http://$H:9870/jmx?qry=Hadoop:service=NameNode,name=FSNamesystemState"
for i in $(seq 120); do curl -s -m 2 "$NNJMX" | grep -q '"NumLiveDataNodes" : 1' && break; sleep 1; done
hdfs dfs -mkdir -p /tmp /user/victim && hdfs dfs -chmod 1777 /tmp && hdfs dfs -chown victim /user/victim
log "victim (DataNode) pid $PID; namenode pid $NNPID; live DNs: $(curl -s -m 2 "$NNJMX" | grep -o '"NumLiveDataNodes" : [0-9]*')"
sudo -n dmesg | wc -l > $R/dmesg.start
jcmd $PID VM.flags > $R/vmflags.txt 2>&1
jinfo -flag MaxDirectMemorySize $PID >> $R/vmflags.txt 2>&1
tr '\0' ' ' < /proc/$PID/cmdline > $R/cmdline.txt
CG=$(cut -d: -f3 /proc/$PID/cgroup)
{ echo "cgroup $CG"; echo "memory.max $(cat /sys/fs/cgroup$CG/memory.max)"; echo "memory.swap.max $(cat /sys/fs/cgroup$CG/memory.swap.max)";
  grep -E 'open files|processes' /proc/$PID/limits; echo "threads-max $(cat /proc/sys/kernel/threads-max)"; swapon --show; free -m; uname -r;
  java -version 2>&1 | head -1; df -B1 /mydata | tail -1; } > $R/env.txt 2>&1
for k in dfs.data.transfer.max.packet.size dfs.datanode.max.transfer.threads dfs.client.socket-timeout dfs.block.access.token.enable \
  dfs.encrypt.data.transfer dfs.data.transfer.protection dfs.blocksize dfs.datanode.du.reserved dfs.datanode.data.write.bandwidthPerSec \
  dfs.datanode.socket.write.timeout dfs.namenode.fs-limits.min-block-size hadoop.security.authentication dfs.client-write-packet-size \
  dfs.datanode.handler.count dfs.namenode.redundancy.considerLoad; do
  echo "$k=$(hdfs getconf -confKey $k 2>/dev/null)"; done > $R/getconf.txt

DJ="http://$H:9864/jmx?qry=Hadoop:service=DataNode,name="
g() { echo "$1" | grep -o "\"$2\" : [0-9-]*" | head -1 | grep -o '[0-9-]*$'; }
# sampler (1 s): epoch_ms VmRSS_kB Threads ActiveXceivers BytesWritten PacketsReceived WriteBlockOps NetErrors XceiverCount Remaining
( while [ -e /proc/$PID ]; do
    a=$(curl -s -m 1 "${DJ}DataNodeActivity-*"); b=$(curl -s -m 1 "${DJ}DataNodeInfo"); c=$(curl -s -m 1 "${DJ}FSDatasetState*")
    rss=$(awk '/VmRSS/{print $2}' /proc/$PID/status 2>/dev/null); th=$(awk '/Threads/{print $2}' /proc/$PID/status 2>/dev/null)
    echo "$(date +%s%3N) ${rss:--} ${th:--} $(g "$a" DataNodeActiveXceiversCount) $(g "$a" BytesWritten) $(g "$a" PacketsReceived) $(g "$a" WriteBlockOpNumOps) $(g "$a" DatanodeNetworkErrors) $(g "$b" XceiverCount) $(g "$c" Remaining)"
    sleep 1; done ) > $R/sampler.log 2>&1 &
SAMP=$!
# fd count (5 s), NameNode liveness (5 s), df (30 s)
( while [ -e /proc/$PID ]; do echo "$(date +%s%3N) $(ls /proc/$PID/fd 2>/dev/null | wc -l)"; sleep 5; done ) > $R/fds.log 2>&1 &
FDS=$!
( while true; do j=$(curl -s -m 3 "$NNJMX"); echo "$(date +%s%3N) $(g "$j" NumLiveDataNodes) $(g "$j" NumDeadDataNodes) $([ -e /proc/$PID ] && echo up || echo gone)"; sleep 5; done ) > $R/nnlive.log 2>&1 &
NNL=$!
( while true; do echo "$(date +%s%3N) $(df -B1 --output=used,avail /mydata | tail -1)"; sleep 30; done ) > $R/df.log 2>&1 &
DFL=$!
jstat -gc -t $PID 1000 > $R/jstat.log 2>&1 &
JST=$!
CP=$HN:$($BASE/hadoop/bin/hadoop classpath)   # clients always on the unpatched build
HADOOP_USER_NAME=victim java -Xmx512m -cp $CP DnProbe hdfs://$H:8020 > $R/probe.log 2> $R/probe.err &
PROBE=$!
# DataNode-exit watcher: stop the probe 60 s after the DataNode exits
( while [ -e /proc/$PID ]; do sleep 1; done; echo "$(date +%s%3N) datanode gone" >> $R/run.log; sleep 60; kill $PROBE 2>/dev/null ) &
WATCH=$!
log "sampler $SAMP jstat $JST probe $PROBE; baseline 30 s"
sleep 30
ATT="java -Xmx512m -Xss256k -cp $CP"
if [ $MODE = r0 ]; then
  jcmd $PID GC.class_histogram > $R/histo-r0-before.txt 2>&1
  [ "${R0DUMP:-0}" = 1 ] && jmap -dump:live,format=b,file=$R/r0-before.hprof $PID > /dev/null 2>&1
  log "R0 (a): one stream L=16777216, trickle 20 s, hold 150 s"
  HADOOP_USER_NAME=attacker $ATT XceiverStall --nn hdfs://$H:8020 --n 1 --len 16777216 --hold 150 --post 0 --trickle 20 --recover 0 --dir /tmp/c5a --log $R/stall-a.jsonl > $R/stall-a.out 2> $R/stall-a.err &
  SA=$!; sleep 10
  jcmd $PID GC.class_histogram > $R/histo-r0-after-a.txt 2>&1
  [ "${R0DUMP:-0}" = 1 ] && jmap -dump:live,format=b,file=$R/r0-after-a.hprof $PID > /dev/null 2>&1
  log "R0 (b): one stream L=16777217"
  HADOOP_USER_NAME=attacker $ATT XceiverStall --nn hdfs://$H:8020 --n 1 --len 16777217 --hold 10 --post 0 --trickle 20 --recover 0 --dir /tmp/c5b --log $R/stall-b.jsonl > $R/stall-b.out 2> $R/stall-b.err
  jcmd $PID GC.class_histogram > $R/histo-r0-after-b.txt 2>&1
  [ "${R0DUMP:-0}" = 1 ] && jmap -dump:live,format=b,file=$R/r0-after-b.hprof $PID > /dev/null 2>&1
  log "R0 (c): one stream L=16777216 without trickle, hold 90 s"
  HADOOP_USER_NAME=attacker $ATT XceiverStall --nn hdfs://$H:8020 --n 1 --len 16777216 --hold 90 --post 0 --trickle 0 --recover 0 --dir /tmp/c5c --log $R/stall-c.jsonl > $R/stall-c.out 2> $R/stall-c.err
  wait $SA
  [ "${R0DUMP:-0}" = 1 ] && sleep 10
  jcmd $PID GC.class_histogram > $R/histo-r0-end.txt 2>&1
  [ "${R0DUMP:-0}" = 1 ] && jmap -dump:live,format=b,file=$R/r0-end.hprof $PID > /dev/null 2>&1
  log "R0 done: a=$(cat $R/stall-a.out) b=$(cat $R/stall-b.out) c=$(cat $R/stall-c.out)"
  sleep 20
elif [ $MODE = L ]; then
  log "attacker (arm L, stock hflush writers) start"
  HADOOP_USER_NAME=attacker java -Xmx4g -cp $CP HflushWriters --nn hdfs://$H:8020 --n $N --gap $GAP --hold $HOLD --post $POST --recover 60 --log $R/writers.jsonl > $R/writers.out 2> $R/writers.err
  log "attacker end: $(cat $R/writers.out)"
else
  HISTO="jcmd $PID GC.class_histogram > $R/histo-at-$HISTO_AT.txt 2>&1"
  log "attacker start"
  HADOOP_USER_NAME=attacker $ATT XceiverStall --nn hdfs://$H:8020 --n $N --len $LEN --gap $GAP --hold $HOLD --post $POST --trickle $TRICKLE \
    --recover 60 --histo-at $HISTO_AT --histo-cmd "$HISTO" --log $R/stall.jsonl > $R/stall.out 2> $R/stall.err
  log "attacker end: $(cat $R/stall.out)"
fi
if [ -e /proc/$PID ]; then log "victim alive at end"; VICTIM=alive; else log "victim exited"; VICTIM=exited; fi
# A2: end-of-R live dump (dump-enabled arms): who still holds large buffers 60 s after every stream closed
if [ "$DUMP" = 1 ] && [ "$MODE" != r0 ] && [ -e /proc/$PID ]; then
  jcmd $PID GC.run > /dev/null 2>&1; jcmd $PID GC.run_finalization > /dev/null 2>&1; sleep 2
  jcmd $PID GC.class_histogram > $R/histo-R-end.txt 2>&1
  jmap -dump:live,format=b,file=$R/r-end.hprof $PID > /dev/null 2>&1
  jcmd $PID GC.heap_info > $R/heapinfo-R-end.txt 2>&1
  log "R-end live dump taken"
fi
jcmd $PID GC.heap_info > $R/heapinfo-end.txt 2>&1
kill $PROBE $SAMP $FDS $NNL $DFL $JST $WATCH 2>/dev/null
[ -e /proc/$PID ] && hdfs --daemon stop datanode
hdfs --daemon stop namenode
sleep 3
pkill -9 -f "$R/conf" 2>/dev/null
pkill -9 -f "DnProbe hdfs://$H" 2>/dev/null
# endpoint evidence
L=$(ls $R/logs/hadoop-*-datanode-*.log); O=${L%.log}.out
{ echo "victim=$VICTIM"
  echo "--- first OOM in DN log (with 30 lines)"; grep -n -m1 -B2 -A30 'OutOfMemoryError' $L
  echo "--- marker counts"
  for m in 'OutOfMemoryError' 'DataXceiver error processing WRITE_BLOCK' 'DataNode is out of memory' 'Unexpected exception in block pool' \
    'Ending block pool service' 'Exiting Datanode' 'SHUTDOWN_MSG' 'Incorrect value for packet payload size' 'SocketTimeoutException' \
    'exceeds the limit of concurrent xceivers' 'GC overhead limit exceeded' 'Java heap space'; do echo "$m: $(grep -c "$m" $L)"; done
  echo "--- marker lines (first 25)"; grep -n -E 'OutOfMemoryError|Unexpected exception in block pool|Ending block pool|Exiting Datanode|SHUTDOWN_MSG|DataNode is out of memory|Incorrect value for packet|exceeds the limit of concurrent' $L | cut -c1-300 | head -25
  echo "--- OOM thread lines (Exception in thread) in .out"; grep -n 'Exception in thread' $O | head -10
  echo "--- dumps"; ls -la $R/*.hprof 2>/dev/null
  echo "--- dmesg oom"; sudo -n dmesg -T | tail -n +$(( $(cat $R/dmesg.start) + 1 )) | grep -i -E 'oom|killed process' | tail -5
} > $R/endpoint.txt 2>&1
# block data deleted after every run
du -sb $R/data > $R/data-size.txt 2>&1; rm -rf $R/data $R/name $R/tmp
log "done; leftover: $(ps -u $(id -un) -o pid=,args= | grep -E '[N]ameNode|[D]ataNode|[D]nProbe|[X]ceiverStall|[H]flushWriters' | grep -c .)"
