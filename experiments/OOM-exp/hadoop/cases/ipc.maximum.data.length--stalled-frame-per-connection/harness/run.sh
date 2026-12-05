#!/bin/bash
# C1 one run on pc99. Env: RUN ARM HEAP(2g|4g|8g|16g|def) N HOLD [LEN GAP DAEMON(nn|rm) MAXCONN DUMP HISTO_AT MODE(normal|r0) NOFILE]
set -u
RUN=${RUN:?}; ARM=${ARM:?}; HEAP=${HEAP:?}; N=${N:-1}; HOLD=${HOLD:-300}
LEN=${LEN:-134217728}; GAP=${GAP:-0.25}; DAEMON=${DAEMON:-nn}; MAXCONN=${MAXCONN:-}
DUMP=${DUMP:-0}; HISTO_AT=${HISTO_AT:-0}; MODE=${MODE:-normal}; NOFILE=${NOFILE:-1024}
BASE=/mydata/jingsong-oom/C1; HD=${HDIR:-$BASE/hadoop}; HN=$BASE/harness
J8=/usr/lib/jvm/java-8-openjdk-amd64
H=$(hostname -f)
R=$BASE/runs/$RUN
[ -e "$R" ] && { echo "run dir $R exists"; exit 2; }
mkdir -p $R/{conf,logs,pids,tmp,name,data}
cp -r $HD/etc/hadoop/. $R/conf/
export JAVA_HOME=$J8 HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/logs HADOOP_PID_DIR=$R/pids
export PATH=$HD/bin:$J8/bin:/usr/bin:/bin
ulimit -n $NOFILE
log() { echo "$(date +%s.%N | cut -c1-14) $*" | tee -a $R/run.log; }

cat > $R/conf/core-site.xml <<EOF
<?xml version="1.0"?>
<configuration>
<property><name>fs.defaultFS</name><value>hdfs://$H:8020</value></property>
<property><name>hadoop.tmp.dir</name><value>$R/tmp</value></property>
${MAXCONN:+<property><name>ipc.server.max.connections</name><value>$MAXCONN</value></property>}
</configuration>
EOF
cat > $R/conf/hdfs-site.xml <<EOF
<?xml version="1.0"?>
<configuration>
<property><name>dfs.namenode.name.dir</name><value>$R/name</value></property>
<property><name>dfs.datanode.data.dir</name><value>$R/data</value></property>
<property><name>dfs.replication</name><value>1</value></property>
</configuration>
EOF
cat > $R/conf/yarn-site.xml <<EOF
<?xml version="1.0"?>
<configuration>
<property><name>yarn.resourcemanager.hostname</name><value>$H</value></property>
</configuration>
EOF
diff -r $HD/etc/hadoop $R/conf > $R/conf-diff.txt
log "RUN=$RUN ARM=$ARM HEAP=$HEAP N=$N LEN=$LEN GAP=$GAP HOLD=$HOLD DAEMON=$DAEMON MAXCONN=$MAXCONN DUMP=$DUMP HISTO_AT=$HISTO_AT MODE=$MODE NOFILE=$(ulimit -n)"

INSTR="-Xloggc:$R/gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime"
[ "$DUMP" = 1 ] && INSTR="$INSTR -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$R/"
HEAPENV=""; [ "$HEAP" != def ] && HEAPENV="HADOOP_HEAPSIZE_MAX=$HEAP"
# measured JVM in a transient scope with swap 0 and no memory limit
SCOPE="sudo -n systemd-run --scope -q -p MemorySwapMax=0 --uid=$(id -u) --gid=$(id -g) -- /usr/bin/env JAVA_HOME=$J8 HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/logs HADOOP_PID_DIR=$R/pids PATH=$PATH USER=$(id -un) HOME=$HOME $HEAPENV"

if [ $DAEMON = nn ]; then
  PORT=8020; JMX="http://$H:9870/jmx?qry=Hadoop:service=NameNode,name=RpcActivityForPort8020"
  hdfs namenode -format -nonInteractive > $R/format.log 2>&1 || { log "format failed"; exit 3; }
  $SCOPE HDFS_NAMENODE_OPTS="$INSTR" bash -c "ulimit -n $NOFILE; exec $HD/bin/hdfs --daemon start namenode"
  sleep 3; PID=$(cat $R/pids/hadoop-*-namenode.pid)
  HADOOP_HEAPSIZE_MAX=1g hdfs --daemon start datanode
  timeout 180 hdfs dfsadmin -safemode wait > $R/safemode.log 2>&1
  hdfs dfs -mkdir /probe && hdfs dfs -chmod 777 /probe
else
  PORT=8032; JMX="http://$H:8088/jmx?qry=Hadoop:service=ResourceManager,name=RpcActivityForPort8032"
  $SCOPE YARN_RESOURCEMANAGER_OPTS="$INSTR" bash -c "ulimit -n $NOFILE; exec $HD/bin/yarn --daemon start resourcemanager"
  sleep 3; PID=$(cat $R/pids/hadoop-*-resourcemanager.pid)
  for i in $(seq 90); do ss -ltn | grep -q ":8032 " && curl -sf "$JMX" >/dev/null && break; sleep 1; done
fi
echo $PID > $R/victim.pid
sudo -n dmesg | wc -l > $R/dmesg.start
log "victim pid $PID"
# records: flags, command line, cgroup, swap, limits, resolved constraints
jcmd $PID VM.flags > $R/vmflags.txt 2>&1
jinfo -flag MaxDirectMemorySize $PID >> $R/vmflags.txt 2>&1
tr '\0' ' ' < /proc/$PID/cmdline > $R/cmdline.txt
CG=$(cut -d: -f3 /proc/$PID/cgroup)
{ echo "cgroup $CG"; echo "memory.max $(cat /sys/fs/cgroup$CG/memory.max)"; echo "memory.swap.max $(cat /sys/fs/cgroup$CG/memory.swap.max)";
  grep -E 'open files' /proc/$PID/limits; /usr/sbin/swapon --show; free -m; uname -r; } > $R/env.txt 2>&1
for k in ipc.maximum.data.length ipc.server.max.connections ipc.client.idlethreshold ipc.client.kill.max \
  ipc.client.connection.maxidletime ipc.client.connection.idle-scan-interval.ms ipc.server.read.threadpool.size \
  ipc.server.read.connection-queue.size ipc.server.listen.queue.size ipc.server.handler.queue.size \
  dfs.namenode.handler.count hadoop.security.authentication; do
  echo "$k=$(hdfs getconf -confKey $k 2>/dev/null)"; done > $R/getconf.txt

# sampler: epoch_ms VmRSS_kB VmSwap_kB NumOpenConnections ReceivedBytes NumDroppedConnections
( while [ -e /proc/$PID ]; do
    j=$(curl -s -m 1 "$JMX")
    oc=$(echo "$j" | grep -o '"NumOpenConnections" : [0-9]*' | grep -o '[0-9]*$')
    rb=$(echo "$j" | grep -o '"ReceivedBytes" : [0-9]*' | grep -o '[0-9]*$')
    dc=$(echo "$j" | grep -o '"NumDroppedConnections" : [0-9]*' | grep -o '[0-9]*$')
    rss=$(awk '/VmRSS/{print $2}' /proc/$PID/status 2>/dev/null); sw=$(awk '/VmSwap/{print $2}' /proc/$PID/status 2>/dev/null)
    echo "$(date +%s%3N) ${rss:--} ${sw:--} ${oc:--} ${rb:--} ${dc:--}"; sleep 1; done ) > $R/sampler.log 2>&1 &
SAMP=$!
jstat -gc -t $PID 1000 > $R/jstat.log 2>&1 &
JST=$!
# victim probe
if [ $DAEMON = nn ]; then
  HADOOP_USER_NAME=victim java -cp $HN:$(hadoop classpath) NnProbe hdfs://$H:8020 > $R/probe.log 2> $R/probe.err &
else
  ( while true; do t0=$(date +%s%3N); if timeout 20 yarn application -list > /dev/null 2>&1; then r=OK; else r=ERR; fi
      echo "$t0 $r $(( $(date +%s%3N) - t0 ))"; sleep 5; done ) > $R/probe.log 2>&1 &
fi
PROBE=$!
log "sampler $SAMP jstat $JST probe $PROBE; baseline 30 s"
sleep 30
HISTO="jcmd $PID GC.class_histogram > $R/histo-at-$HISTO_AT.txt 2>&1"
if [ $MODE = r0 ]; then
  jcmd $PID GC.class_histogram > $R/histo-r0-before.txt 2>&1
  python3 -I $HN/stall.py --host $H --port $PORT --n 1 --len 134217728 --hold 60 --pid $PID --log $R/stall-a.jsonl > $R/stall-a.out &
  SA=$!; sleep 10
  jcmd $PID GC.class_histogram > $R/histo-r0-after1.txt 2>&1
  python3 -I $HN/stall.py --host $H --port $PORT --n 1 --len 134217729 --hold 10 --pid $PID --log $R/stall-b.jsonl > $R/stall-b.out
  jcmd $PID GC.class_histogram > $R/histo-r0-after2.txt 2>&1
  wait $SA
else
  log "attacker start"
  python3 -I $HN/stall.py --host $H --port $PORT --n $N --len $LEN --gap $GAP --hold $HOLD --pid $PID \
    --histo-at $HISTO_AT --histo-cmd "$HISTO" --log $R/stall.jsonl > $R/stall.out 2>&1
  log "attacker end: $(cat $R/stall.out)"
fi
for i in $(seq 30); do [ -e /proc/$PID ] || break; sleep 1; done
if [ -e /proc/$PID ]; then log "victim alive at end"; VICTIM=alive; else log "victim exited"; VICTIM=exited; fi
sleep 2
kill $PROBE $SAMP $JST 2>/dev/null; pkill -f "NnProbe hdfs://$H" 2>/dev/null
if [ $DAEMON = nn ]; then hdfs --daemon stop datanode; [ -e /proc/$PID ] && hdfs --daemon stop namenode
else [ -e /proc/$PID ] && yarn --daemon stop resourcemanager; fi
sleep 2
pkill -9 -f "$R/conf" 2>/dev/null
# endpoint evidence
L=$(ls $R/logs/hadoop-*-$( [ $DAEMON = nn ] && echo namenode || echo resourcemanager )-*.log)
O=${L%.log}.out
{ echo "victim=$VICTIM"
  echo "--- first OOM in log (with 25 lines)"; grep -n -m1 -A25 'OutOfMemoryError' $L
  echo "--- markers"; grep -n -E 'Bug in read selector|Exiting with status|SHUTDOWN_MSG|longer than maximum configured RPC length|OutOfMemoryError' $L | head -20
  echo "--- .out"; grep -v '^ulimit\|^core file\|^data seg\|^scheduling\|^file size\|^pending\|^max \|^open files\|^pipe\|^POSIX\|^real-time\|^stack\|^cpu time\|^virtual\|^file locks' $O | head -30
  echo "--- dumps"; ls -la $R/*.hprof 2>/dev/null
  echo "--- dmesg oom"; sudo -n dmesg -T | tail -n +$(( $(cat $R/dmesg.start) + 1 )) | grep -i -E 'oom|killed process' | tail -5
} > $R/endpoint.txt 2>&1
log "done; leftover: $(ps -eo pid,args | grep -E '[N]ameNode|[D]ataNode|[R]esourceManager|[N]nProbe|[s]tall.py' | grep -c .)"
