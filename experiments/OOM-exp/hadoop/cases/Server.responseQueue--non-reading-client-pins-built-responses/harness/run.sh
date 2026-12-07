#!/bin/bash
# U6 one run on pc75 (design §2.5-§2.8). Env:
#   RUN ARM HEAP(2g|4g|8g|16g|def) N MODE(noread|read) [TPATH(/oc28/d) WAIT(s, wait for the endpoint after the last
#   frame; 0 for controls) HOLD(300) RECOV(120) DUMP(0|1) DIST(base|i1|i2) PAUSE_AT(0) DRAIN(0|1) RUNMODE(normal|r0)
#   MAXSEND(s, cap on the sending phase, default 1800)]
set -u
RUN=${RUN:?}; ARM=${ARM:?}; HEAP=${HEAP:?}; N=${N:-0}; MODE=${MODE:-noread}; TPATH=${TPATH:-/oc28/d}
WAIT=${WAIT:-0}; HOLD=${HOLD:-300}; RECOV=${RECOV:-120}; DUMP=${DUMP:-0}; DIST=${DIST:-base}; PAUSE_AT=${PAUSE_AT:-0}
DRAIN=${DRAIN:-0}; RUNMODE=${RUNMODE:-normal}; MAXSEND=${MAXSEND:-1800}
BASE=/mydata/jingsong-oom/U6; HN=$BASE/harness
J8=/usr/lib/jvm/java-8-openjdk-amd64
H=$(hostname -f)
R=$BASE/runs/$RUN
# amendment A3 (2026-12-06): CC dropped for the 6 h budget; T-purge ends its hold 120 s after the server closes the connection
[ "$ARM" = CC ] && [ -e $BASE/SKIP-CC ] && { echo "$(date) CC skipped (amendment A3)"; exit 0; }
PURGE_END=${PURGE_END:-0}; [ "$ARM" = T-purge ] && { PURGE_END=1; RECOV=30; }
[ -e "$R" ] && { echo "run dir $R exists"; exit 2; }
mkdir -p $R/{conf,logs,pids,tmp,name,data}
cp -a $BASE/dist-$DIST $R/hadoop
HD=$R/hadoop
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
</configuration>
EOC
diff -r $HD/etc/hadoop $R/conf > $R/conf-diff.txt
log "RUN=$RUN ARM=$ARM HEAP=$HEAP N=$N MODE=$MODE TPATH=$TPATH WAIT=$WAIT HOLD=$HOLD RECOV=$RECOV DUMP=$DUMP DIST=$DIST PAUSE_AT=$PAUSE_AT DRAIN=$DRAIN RUNMODE=$RUNMODE"
sha256sum $HD/share/hadoop/common/hadoop-common-3.4.2.jar | cut -c1-16 > $R/common-jar.sha

INSTR="-Xloggc:$R/gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime"
[ "$DUMP" = 1 ] && INSTR="$INSTR -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$R/"
HEAPENV=""; [ "$HEAP" != def ] && HEAPENV="HADOOP_HEAPSIZE_MAX=$HEAP"
# measured JVM in a transient scope with swap 0 and no memory limit (as C1/U2)
SCOPE="sudo -n systemd-run --scope -q -p MemorySwapMax=0 --uid=$(id -u) --gid=$(id -g) -- /usr/bin/env JAVA_HOME=$J8 HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/logs HADOOP_PID_DIR=$R/pids PATH=$PATH USER=$(id -un) HOME=$HOME $HEAPENV"
hdfs namenode -format -nonInteractive > $R/format.log 2>&1 || { log "format failed"; exit 3; }
$SCOPE HDFS_NAMENODE_OPTS="$INSTR" $HD/bin/hdfs --daemon start namenode
sleep 3; PID=$(cat $R/pids/hadoop-*-namenode.pid)
HADOOP_HEAPSIZE_MAX=1g hdfs --daemon start datanode
timeout 180 hdfs dfsadmin -safemode wait > $R/safemode.log 2>&1
CP=$HN:$(hadoop classpath)
java -cp $CP MkTree hdfs://$H:8020 > $R/mktree.txt 2>&1 || { log "MkTree failed: $(tail -3 $R/mktree.txt)"; }
echo $PID > $R/victim.pid
sudo -n dmesg | wc -l > $R/dmesg.start
NNLOG=$(ls $R/logs/hadoop-*-namenode-*.log); NNOUT=${NNLOG%.log}.out
log "victim pid $PID; mktree: $(tr '\n' ' ' < $R/mktree.txt)"
jcmd $PID VM.flags > $R/vmflags.txt 2>&1
jinfo -flag MaxHeapSize $PID >> $R/vmflags.txt 2>&1; jinfo -flag MaxDirectMemorySize $PID >> $R/vmflags.txt 2>&1
tr '\0' ' ' < /proc/$PID/cmdline > $R/cmdline.txt
CG=$(cut -d: -f3 /proc/$PID/cgroup)
{ echo "cgroup $CG"; echo "memory.max $(cat /sys/fs/cgroup$CG/memory.max)"; echo "memory.swap.max $(cat /sys/fs/cgroup$CG/memory.swap.max)";
  swapon --show; free -m; uname -r; java -version 2>&1; sysctl net.ipv4.tcp_rmem net.ipv4.tcp_wmem net.core.rmem_max net.core.wmem_max; } > $R/env.txt 2>&1
for k in ipc.server.max.response.size ipc.server.purge.interval dfs.ls.limit dfs.namenode.fs-limits.max-component-length \
  dfs.namenode.handler.count ipc.server.handler.queue.size ipc.callqueue.impl ipc.scheduler.impl ipc.backoff.enable \
  ipc.server.read.threadpool.size ipc.maximum.data.length ipc.server.max.connections ipc.client.idlethreshold \
  ipc.client.kill.max hadoop.security.authentication dfs.permissions.enabled fs.permissions.umask-mode \
  dfs.namenode.service.rpc-address dfs.namenode.lifeline.rpc-address ipc.client.async.calls.max; do
  echo "$k=$(hdfs getconf -confKey $k 2>/dev/null)"; done > $R/getconf.txt
# sampler (1 s): epoch_ms VmRSS_kB ReceivedBytes SentBytes RpcProcessingTimeNumOps CallQueueLength NumOpenConnections NumDroppedConnections GetListingOps
J1="http://$H:9870/jmx?qry=Hadoop:service=NameNode,name=RpcActivityForPort8020"
J2="http://$H:9870/jmx?qry=Hadoop:service=NameNode,name=NameNodeActivity"
( while [ -e /proc/$PID ]; do
    j=$(curl -s -m 1 "$J1"); k=$(curl -s -m 1 "$J2")
    g() { echo "$1" | grep -o "\"$2\" : [0-9.E-]*" | head -1 | awk '{print $3}'; }
    rss=$(awk '/VmRSS/{print $2}' /proc/$PID/status 2>/dev/null)
    echo "$(date +%s%3N) ${rss:--} $(g "$j" ReceivedBytes) $(g "$j" SentBytes) $(g "$j" RpcProcessingTimeNumOps) $(g "$j" CallQueueLength) $(g "$j" NumOpenConnections) $(g "$j" NumDroppedConnections) $(g "$k" GetListingOps)"
    sleep 1; done ) > $R/sampler.log 2>&1 &
SAMP=$!
( while [ -e /proc/$PID ]; do echo "### $(date +%s%3N)"; ss -tni '( sport = :8020 or dport = :8020 )'; sleep 5; done ) > $R/ss.log 2>&1 &
SSS=$!
jstat -gc -t $PID 1000 > $R/jstat.log 2>&1 &
JST=$!
HADOOP_USER_NAME=victim java -Xmx256m -cp $CP NnProbe hdfs://$H:8020 > $R/probe.log 2> $R/probe.err &
PROBE=$!
log "sampler $SAMP ss $SSS jstat $JST probe $PROBE; baseline 30 s"
sleep 30
histo() { jcmd $PID GC.class_histogram > $R/histo-$1.txt 2>&1; log "histo-$1 total $(tail -1 $R/histo-$1.txt)"; }
atk() { # $1 tag, rest args; runs in background, sets APID
  local tag=$1; shift
  java -Xmx1g -cp $CP PipeList --host $H --port 8020 --close-file $R/CLOSE-$tag "$@" > $R/attack-$tag.jsonl 2> $R/attack-$tag.err &
  APID=$!
}
oom_seen() { grep -q OutOfMemoryError $NNLOG $NNOUT 2>/dev/null || [ ! -e /proc/$PID ]; }
evt() { grep -c "\"ev\":\"$2\"" $R/attack-$1.jsonl 2>/dev/null; }
evt_t() { grep -m1 "\"ev\":\"$2\"" $R/attack-$1.jsonl 2>/dev/null | sed 's/{"t":\([0-9]*\).*/\1/'; }

if [ $RUNMODE = r0 ]; then
  histo base
  log "R0 (a) read n=100"; atk a --path $TPATH --n 100 --mode read --hold 3600
  for i in $(seq 120); do [ "$(evt a recv_done)$(evt a recv_error)" != "00" ] && break; sleep 1; done
  touch $R/CLOSE-a; wait $APID; log "R0 (a): $(grep -E 'first_response|recv_done|recv_error|"end"' $R/attack-a.jsonl | tr '\n' ' ')"
  sleep 5; histo a
  log "R0 (b) noread n=400 hold 120"; atk b --path $TPATH --n 400 --mode noread --hold 3600
  for i in $(seq 120); do [ "$(evt b sent_done)$(evt b send_error)" != "00" ] && break; sleep 1; done
  TL=$(( $(date +%s) )); sleep 30
  ss -tni '( sport = :8020 or dport = :8020 )' > $R/ss-b1.txt; histo b1
  while [ $(( $(date +%s) - TL )) -lt 120 ]; do sleep 2; done
  touch $R/CLOSE-b; wait $APID; log "R0 (b) closed"
  sleep 30; histo c1; sleep 5; histo c2
  log "R0 done"
elif [ $RUNMODE = r0d ]; then
  # amendment A1 (2026-12-06): what keeps a closed connection's queue live, and what releases it
  histo base
  log "R0d (1) noread n=400"; atk b --path $TPATH --n 400 --mode noread --hold 3600
  for i in $(seq 120); do [ "$(evt b sent_done)$(evt b send_error)" != "00" ] && break; sleep 1; done
  sleep 30; histo d0; touch $R/CLOSE-b; wait $APID; log "R0d (1) closed"
  sleep 30; histo d1
  jmap -dump:live,format=b,file=$R/after-close.hprof $PID > $R/jmap.txt 2>&1; log "dump after close: $(tail -1 $R/jmap.txt)"
  histo d1b
  log "R0d (2) second connection noread n=20 (a partial write wakes the Responder)"; atk c --path $TPATH --n 20 --mode noread --hold 3600
  for i in $(seq 60); do [ "$(evt c sent_done)$(evt c send_error)" != "00" ] && break; sleep 1; done
  sleep 30; histo d2; touch $R/CLOSE-c; wait $APID; log "R0d (2) closed"
  sleep 30; histo d3
  log "R0d (3) reading client n=20"; atk e --path $TPATH --n 20 --mode read --hold 3600
  for i in $(seq 60); do [ "$(evt e recv_done)$(evt e recv_error)" != "00" ] && break; sleep 1; done
  touch $R/CLOSE-e; wait $APID; sleep 30; histo d4
  log "R0d done"
else
  PA=""; [ "$PAUSE_AT" -gt 0 ] && PA="--pause-at $PAUSE_AT --resume-file $R/RESUME"
  DR=""; [ "$DRAIN" = 1 ] && DR="--drain-at-end"
  log "attacker start"; TS=$(date +%s)
  atk main --path $TPATH --n $N --mode $MODE --hold 99999 $PA $DR
  TL=""; TE=""; CLOSE_AT=""; HISTO_PAUSE=0
  while true; do
    NOW=$(date +%s)
    if [ -z "$TE" ] && oom_seen; then TE=$NOW; log "endpoint seen (OOM in NN log/.out or NN exited)"; fi
    if [ -z "$TL" ] && [ "$(evt main sent_done)$(evt main send_error)" != "00" ]; then TL=$NOW; log "sending ended: $(grep -E 'sent_done|send_error' $R/attack-main.jsonl | head -1)"; fi
    if [ "$PAUSE_AT" -gt 0 ] && [ $HISTO_PAUSE = 0 ] && [ "$(evt main pause)" = 1 ]; then
      TP=$(( $(evt_t main pause) / 1000 ))
      if [ $(( NOW - TP )) -ge 30 ]; then
        ss -tni '( sport = :8020 or dport = :8020 )' > $R/ss-pause.txt; histo pause; touch $R/RESUME; HISTO_PAUSE=1
      fi
    fi
    if [ -n "$TE" ]; then
      B=$TE; [ -n "$TL" ] && [ $TL -gt $B ] && B=$TL
      [ -z "$TL" ] && [ $NOW -lt $(( TE + HOLD + 300 )) ] && { sleep 1; continue; }
      CLOSE_AT=$(( B + HOLD )); [ -z "$TL" ] && CLOSE_AT=$NOW
    elif [ -n "$TL" ]; then
      [ $NOW -lt $(( TL + WAIT )) ] && { sleep 1; continue; }
      CLOSE_AT=$(( TL + WAIT + HOLD ))
    elif [ $NOW -gt $(( TS + MAXSEND )) ]; then
      log "sending phase cap $MAXSEND s reached without endpoint"; CLOSE_AT=$(( NOW + HOLD ))
    fi
    [ -n "$CLOSE_AT" ] && break
    sleep 1
  done
  log "close planned at $CLOSE_AT (TL=${TL:-none} TE=${TE:-none})"
  LP=$(grep -m1 '"ev":"start"' $R/attack-main.jsonl | grep -o '"lport":[0-9]*' | cut -d: -f2); PCLOSED=""
  while [ $(date +%s) -lt $CLOSE_AT ]; do
    if [ -z "$TE" ] && oom_seen; then TE=$(date +%s); log "endpoint seen during hold"; fi
    if [ "$PURGE_END" = 1 ] && [ -z "$PCLOSED" ] && [ -n "$LP" ] && [ $(( $(date +%s) % 5 )) = 0 ] &&        [ $(ss -Htn state established "( sport = :8020 and dport = :$LP )" | grep -c .) = 0 ]; then
      PCLOSED=$(date +%s); log "server closed the attacker connection (lport $LP): $(ss -tn "( sport = :8020 and dport = :$LP )" | tail -n +2 | tr -s ' ' | cut -c1-80)"
      [ $(( PCLOSED + 120 )) -lt $CLOSE_AT ] && CLOSE_AT=$(( PCLOSED + 120 ))
    fi
    sleep 1; done
  if [ -e /proc/$PID ]; then
    ss -tni '( sport = :8020 or dport = :8020 )' > $R/ss-holdend.txt
    jcmd $PID Thread.print > $R/threads-holdend.txt 2>&1
    echo "live handlers at hold end: $(grep -c '^"IPC Server handler' $R/threads-holdend.txt)" >> $R/run.log
    histo holdend
  fi
  touch $R/CLOSE-main; sleep 2; kill $APID 2>/dev/null; wait $APID 2>/dev/null
  log "attacker closed: $(tail -2 $R/attack-main.jsonl | tr '\n' ' ')"
  T0=$(date +%s)
  while [ $(( $(date +%s) - T0 )) -lt $RECOV ] && [ -e /proc/$PID ]; do sleep 2; done
  log "recovery window end"
fi
if [ -e /proc/$PID ]; then
  VICTIM=alive
  jcmd $PID Thread.print > $R/threads-end.txt 2>&1
  echo "live handlers at end: $(grep -c '^"IPC Server handler' $R/threads-end.txt)" >> $R/run.log
  histo end
  jstat -gc $PID > $R/jstat-end.txt 2>&1
  # amendment A1: a new client connection replaces the Listener accept key's attachment (Server.java:1636)
  if [ $RUNMODE = normal ]; then
    hdfs dfs -ls -d /oc28/e > $R/newconn.txt 2>&1; sleep 5; histo afteraccept
  fi
else VICTIM=exited; fi
log "victim $VICTIM"
kill $PROBE $SAMP $SSS $JST 2>/dev/null
hdfs --daemon stop datanode; [ -e /proc/$PID ] && hdfs --daemon stop namenode
sleep 3
pkill -9 -f "$R/conf" 2>/dev/null
{ echo "victim=$VICTIM"
  echo "--- first OOM in log (with 40 lines)"; grep -n -m1 -B2 -A40 'OutOfMemoryError' $NNLOG | cut -c1-400
  echo "--- OOM counts: log $(grep -c OutOfMemoryError $NNLOG) .out $(grep -c OutOfMemoryError $NNOUT)"
  echo "--- markers"; grep -n -E 'Bug in read selector|Exiting with status|SHUTDOWN_MSG|Error serializing call response|Out of Memory in server select|DIAG-I1|Large response size|output error|GC overhead|Requested array' $NNLOG | cut -c1-300 | head -40
  echo "--- OOM call lines (first 10)"; grep -E 'OutOfMemoryError' $NNLOG | grep -o -E 'IPC Server handler [0-9]+ on default port 8020, call Call#[0-9]+ Retry#[-0-9]+ [A-Za-z.]+' | head -10
  echo "--- .out"; grep -v -E '^(ulimit|core file|data seg|scheduling|file size|pending|max |open files|pipe|POSIX|real-time|stack|cpu time|virtual|file locks)' $NNOUT | head -40
  echo "--- NN log size"; du -b $NNLOG
  echo "--- dumps"; ls -la $R/*.hprof 2>/dev/null
  echo "--- dmesg oom"; sudo -n dmesg -T | tail -n +$(( $(cat $R/dmesg.start) + 1 )) | grep -i -E 'oom|killed process' | tail -5
} > $R/endpoint.txt 2>&1
python3 -I $HN/gcstw.py $R > $R/gcstw.txt 2>&1
rm -rf $R/hadoop $R/data $R/name $R/tmp
log "done; leftover: $(ps -u $(id -un) -o pid=,args= | grep -E '[N]ameNode|[D]ataNode|[N]nProbe|[P]ipeList' | grep -c .)"
