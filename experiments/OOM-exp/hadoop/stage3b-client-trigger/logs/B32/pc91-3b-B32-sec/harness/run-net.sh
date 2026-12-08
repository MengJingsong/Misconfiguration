#!/bin/bash
# B32 stage 3-b confirm run: stage-2 run.sh (design §2.5) with (a) ATKHOST: the attacker runs on another host, started by the
# 3-b coordinator through the handoff files atk.args/atk.ready/atk.done (no Hadoop config on that host); (b) EXTRA_HDFS="k=v ..."
# security properties (B32-sec); (c) OBS s of observation after the attacker ends; (d) CTL: control connections before the attack.
# Env: RUN ARM HEAP(2g|4g|8g|16g|def) MODE(stall|uf|complete|fin|r0) [CAP X GAP TRICKLE POST POSTGAP POSTX HOLD TCAP DUMP
#      HISTO_AT DUMP_AT_HISTO(0|1) END_HISTO(0|1) NAMELEN DNHD(hadoop dir of the DataNode only; I1 = hadoop-i1)]
set -u
RUN=${RUN:?}; ARM=${ARM:?}; HEAP=${HEAP:?}; MODE=${MODE:-stall}
CAP=${CAP:-32}; X=${X:-134217728}; GAP=${GAP:-0.25}; TRICKLE=${TRICKLE:-20}; POST=${POST:-300}; POSTGAP=${POSTGAP:-2}
POSTX=${POSTX:-1048576}; HOLD=${HOLD:-0}; TCAP=${TCAP:-600}; DUMP=${DUMP:-0}; HISTO_AT=${HISTO_AT:-0}
DUMP_AT_HISTO=${DUMP_AT_HISTO:-0}; END_HISTO=${END_HISTO:-0}; NAMELEN=${NAMELEN:-1048576}
# I1 (amendment A2): phase A does not stop at the first server-side close (every connection is refused by the cap)
CONTINUE=${CONTINUE:-0}; [ "$ARM" = I1 ] && CONTINUE=1
NOFILE=16384
BASE=${BASE:-/mydata/s4/3b-B32-net}; HD=$BASE/hadoop; DNHD=${DNHD:-$HD}; HN=$BASE/harness/classes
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
$(for kv in ${EXTRA_HDFS:-}; do echo "<property><name>${kv%%=*}</name><value>${kv#*=}</value></property>"; done)
</configuration>
EOF
diff -r $HD/etc/hadoop $R/conf > $R/conf-diff.txt
ATKHOST=${ATKHOST:-local}; ATKADDR=${ATKADDR:-$H}; OBS=${OBS:-0}; CTL=${CTL:-none}
# on any exit: stop every process this run started (the stage-2 script relied on reaching its end)
cleanup_all() { kill ${PROBE:-} ${SAMP:-} ${FDS:-} ${NNL:-} ${DFL:-} ${JST:-} ${WATCH:-} 2>/dev/null; hdfs --daemon stop datanode >/dev/null 2>&1; hdfs --daemon stop namenode >/dev/null 2>&1; sleep 2; pkill -9 -f "$R/conf" 2>/dev/null; pkill -9 -f "DnProbe hdfs://$H" 2>/dev/null; true; }
trap cleanup_all EXIT
log "HD=$HD DNHD=$DNHD ATKHOST=$ATKHOST ATKADDR=$ATKADDR OBS=$OBS CTL=$CTL EXTRA_HDFS=${EXTRA_HDFS:-}"
log "RUN=$RUN ARM=$ARM HEAP=$HEAP MODE=$MODE CAP=$CAP X=$X GAP=$GAP TRICKLE=$TRICKLE POST=$POST POSTGAP=$POSTGAP POSTX=$POSTX HOLD=$HOLD TCAP=$TCAP DUMP=$DUMP HISTO_AT=$HISTO_AT DUMP_AT_HISTO=$DUMP_AT_HISTO END_HISTO=$END_HISTO NAMELEN=$NAMELEN CONTINUE=$CONTINUE NOFILE=$(ulimit -n)"

INSTR="-Xloggc:$R/gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime"
[ "$DUMP" = 1 ] && INSTR="$INSTR -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$R/"
HEAPENV=""; [ "$HEAP" != def ] && HEAPENV="HADOOP_HEAPSIZE_MAX=$HEAP"
# DataNode JVM in a transient scope: no memory limit, swap 0 (as C5)
SCOPE="sudo -n systemd-run --scope -q -p MemorySwapMax=0 --uid=$(id -u) --gid=$(id -g) -- /usr/bin/env JAVA_HOME=$J8 HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/logs HADOOP_PID_DIR=$R/pids PATH=$DNHD/bin:$J8/bin:/usr/bin:/bin USER=$(id -un) HOME=$HOME $HEAPENV"

hdfs namenode -format -nonInteractive > $R/format.log 2>&1 || { log "format failed"; exit 3; }
HADOOP_HEAPSIZE_MAX=4g hdfs --daemon start namenode
NNPID=$(cat $R/pids/hadoop-*-namenode.pid)
$SCOPE HDFS_DATANODE_OPTS="$INSTR" bash -c "ulimit -n $NOFILE; exec $DNHD/bin/hdfs --daemon start datanode"
sleep 3; PID=$(cat $R/pids/hadoop-*-datanode.pid)
echo $PID > $R/victim.pid
timeout 180 hdfs dfsadmin -safemode wait > $R/safemode.log 2>&1
NNJMX="http://$H:9870/jmx?qry=Hadoop:service=NameNode,name=FSNamesystemState"
for i in $(seq 120); do curl -s -m 2 "$NNJMX" | grep -q '"NumLiveDataNodes" : 1' && break; sleep 1; done
hdfs dfs -mkdir -p /tmp /user/victim && hdfs dfs -chmod 1777 /tmp && hdfs dfs -chown victim /user/victim
BPID=$(ls $R/data/current | grep '^BP-' | head -1)
log "victim (DataNode) pid $PID; namenode pid $NNPID; bpid $BPID; live DNs: $(curl -s -m 2 "$NNJMX" | grep -o '"NumLiveDataNodes" : [0-9]*')"
sudo -n dmesg | wc -l > $R/dmesg.start
jcmd $PID VM.flags > $R/vmflags.txt 2>&1
jinfo -flag MaxDirectMemorySize $PID >> $R/vmflags.txt 2>&1
jcmd $PID VM.system_properties 2>/dev/null | grep -E '^java.class.path=' | tr ':' '\n' | grep -E 'hdfs|client-api' > $R/dn-classpath-hdfs.txt
tr '\0' ' ' < /proc/$PID/cmdline > $R/cmdline.txt
CG=$(cut -d: -f3 /proc/$PID/cgroup)
{ echo "cgroup $CG"; echo "memory.max $(cat /sys/fs/cgroup$CG/memory.max)"; echo "memory.swap.max $(cat /sys/fs/cgroup$CG/memory.swap.max)";
  grep -E 'open files|processes' /proc/$PID/limits; echo "threads-max $(cat /proc/sys/kernel/threads-max)"; echo "ulimit -u $(ulimit -u)"; swapon --show; free -m; uname -r;
  java -version 2>&1 | head -1; df -B1 /mydata | tail -1; } > $R/env.txt 2>&1
for k in dfs.datanode.max.transfer.threads dfs.client.socket-timeout dfs.datanode.socket.reuse.keepalive dfs.datanode.socket.write.timeout \
  io.file.buffer.size dfs.block.access.token.enable dfs.encrypt.data.transfer dfs.data.transfer.protection hadoop.security.authentication \
  dfs.data.transfer.max.packet.size dfs.datanode.address dfs.datanode.handler.count; do
  echo "$k=$(hdfs getconf -confKey $k 2>/dev/null)"; done > $R/getconf.txt

DJ="http://$H:9864/jmx?qry=Hadoop:service=DataNode,name="
g() { echo "$1" | grep -o "\"$2\" : [0-9-]*" | head -1 | grep -o '[0-9-]*$'; }
# sampler (1 s): epoch_ms VmRSS_kB Threads ActiveXceivers ReadActiveXceivers ReadBlockOps BytesRead NetErrors XceiverCount
( while [ -e /proc/$PID ]; do
    a=$(curl -s -m 1 "${DJ}DataNodeActivity-*"); b=$(curl -s -m 1 "${DJ}DataNodeInfo")
    rss=$(awk '/VmRSS/{print $2}' /proc/$PID/status 2>/dev/null); th=$(awk '/Threads/{print $2}' /proc/$PID/status 2>/dev/null)
    echo "$(date +%s%3N) ${rss:--} ${th:--} $(g "$a" DataNodeActiveXceiversCount) $(g "$a" DataNodeReadActiveXceiversCount) $(g "$a" ReadBlockOpNumOps) $(g "$a" BytesRead) $(g "$a" DatanodeNetworkErrors) $(g "$b" XceiverCount)"
    sleep 1; done ) > $R/sampler.log 2>&1 &
SAMP=$!
( while [ -e /proc/$PID ]; do echo "$(date +%s%3N) $(ls /proc/$PID/fd 2>/dev/null | wc -l)"; sleep 5; done ) > $R/fds.log 2>&1 &
FDS=$!
( while true; do j=$(curl -s -m 3 "$NNJMX"); echo "$(date +%s%3N) $(g "$j" NumLiveDataNodes) $(g "$j" NumDeadDataNodes) $([ -e /proc/$PID ] && echo up || echo gone)"; sleep 5; done ) > $R/nnlive.log 2>&1 &
NNL=$!
( while true; do echo "$(date +%s%3N) $(df -B1 --output=used,avail /mydata | tail -1)"; sleep 30; done ) > $R/df.log 2>&1 &
DFL=$!
jstat -gc -t $PID 1000 > $R/jstat.log 2>&1 &
JST=$!
CP=$HN:$($HD/bin/hadoop classpath)   # clients always on the unpatched build
HADOOP_USER_NAME=victim java -Xmx512m -cp $CP DnProbe hdfs://$H:8020 > $R/probe.log 2> $R/probe.err &
PROBE=$!
( while [ -e /proc/$PID ]; do sleep 1; done; echo "$(date +%s%3N) datanode gone" >> $R/run.log; sleep 60; kill $PROBE 2>/dev/null ) &
WATCH=$!
log "sampler $SAMP jstat $JST probe $PROBE; baseline 30 s"
sleep 30
ATT="java -Xmx1g -Xss512k -cp $CP HeaderStall --host $ATKADDR --port 9866"
# remote attacker: write the HeaderStall arguments, wait for the coordinator to run them on ATKHOST and copy att.out/att.jsonl back
ratt() { # $1 tag, rest: HeaderStall args (without --host/--port/--log)
  local tag=$1; shift; echo "--host $ATKADDR --port 9866 $* --log att$tag.jsonl" > $R/atk$tag.args; touch $R/atk$tag.ready
  log "handoff$tag to $ATKHOST: $(cat $R/atk$tag.args)"
  for i in $(seq 7200); do [ -e $R/atk$tag.done ] && { log "handoff$tag done"; return 0; }; sleep 1; done; log "handoff$tag: no result in 7200 s"; return 1; }
heap() { jcmd $PID GC.run > /dev/null 2>&1; sleep 1; jcmd $PID GC.heap_info > $R/heapinfo-$1.txt 2>&1; }
ldump() { jmap -dump:live,format=b,file=$R/$1.hprof $PID > /dev/null 2>&1; log "live dump $1 taken"; }
waitev() { for i in $(seq ${3:-1200}); do grep -q "\"ev\":\"$2\"" $1 2>/dev/null && return 0; sleep 0.5; done; return 1; }
# controls before the attack (3-b): ctl-tok = one complete READ_BLOCK with no block token; ctl-enc = one plain (non-SASL)
# op-header stall against the encrypting DataNode; ctl-enchold = one SASL step-1 stall of 1 MiB, no trickle, held 150 s
runctl() { # $1 tag, rest args
  local tag=$1; shift
  if [ $ATKHOST = local ]; then $ATT "$@" --log $R/att$tag.jsonl > $R/att$tag.out 2> $R/att$tag.err; else ratt $tag "$@"; fi
  log "control $tag end: $(cat $R/att$tag.out 2>/dev/null)"; }
for c in ${CTL//,/ }; do case $c in
  tok) runctl -ctltok --mode complete --cap 1 --bpid $BPID --name-len 1024 --trickle 0 --post 0 --hold 10 --recover 2 ;;
  enc) runctl -ctlenc --mode stall --cap 1 --x 1048576 --trickle 0 --post 0 --hold 10 --recover 2 --continue-on-close 1 ;;
  enchold) runctl -ctlenchold --mode enc --cap 1 --x 1048576 --trickle 0 --post 0 --hold 150 --recover 2 ;;
esac; done
log "attacker start"
AARGS="--mode $MODE --cap $CAP --x $X --gap $GAP --trickle $TRICKLE --post $POST --post-gap $POSTGAP --post-x $POSTX --hold $HOLD --tcap $TCAP --recover 60 --continue-on-close $CONTINUE --name-len $NAMELEN"
if [ $ATKHOST = local ]; then
  $ATT $AARGS --bpid "$BPID" --log $R/att.jsonl > $R/att.out 2> $R/att.err
else
  ratt "" $AARGS
fi
log "attacker end: $(cat $R/att.out)"
if [ "$OBS" -gt 0 ]; then log "observation $OBS s (NameNode live/dead view in nnlive.log)"; sleep $OBS; log "observation end: nnlive $(tail -1 $R/nnlive.log)"; fi
if [ -e /proc/$PID ]; then log "victim alive at end"; VICTIM=alive; else log "victim exited"; VICTIM=exited; fi
# Phase R end: GC.run, GC.run_finalization, live histogram; live dump in dump-enabled arms (§2.5 Phase R)
if [ "$MODE" != r0 ] && [ -e /proc/$PID ]; then
  jcmd $PID GC.run > /dev/null 2>&1; jcmd $PID GC.run_finalization > /dev/null 2>&1; sleep 2
  jcmd $PID GC.class_histogram > $R/histo-R-end.txt 2>&1
  [ "$DUMP" = 1 ] && ldump r-end
fi
jcmd $PID GC.heap_info > $R/heapinfo-end.txt 2>&1
kill $PROBE $SAMP $FDS $NNL $DFL $JST $WATCH 2>/dev/null
[ -e /proc/$PID ] && hdfs --daemon stop datanode
hdfs --daemon stop namenode
sleep 3
pkill -9 -f "$R/conf" 2>/dev/null
pkill -9 -f "DnProbe hdfs://$H" 2>/dev/null
L=$(ls $R/logs/hadoop-*-datanode-*.log); O=${L%.log}.out
{ echo "victim=$VICTIM"
  echo "--- first OOM in DN log (with 40 lines)"; grep -n -m1 -B2 -A40 'OutOfMemoryError' $L | cut -c1-300
  echo "--- marker counts"
  for m in 'OutOfMemoryError' 'Java heap space' 'GC overhead limit exceeded' 'DataXceiver error processing READ_BLOCK' \
    'DataXceiver error processing unknown' 'DataNode is out of memory' 'Unexpected exception in block pool' 'Ending block pool service' \
    'Exiting Datanode' 'SHUTDOWN_MSG' 'Likely the client has stopped reading' 'InvalidProtocolBufferException' 'ended unexpectedly' \
    'missing required fields' 'ReplicaNotFoundException' 'exceeds cap 65536' 'U32-I1 largest' 'exceeds the limit of concurrent xceivers' 'InvalidMagicNumberException' 'Block token verification failed' 'DataXceiver error processing unknown operation'; do
    echo "$m: $(grep -c "$m" $L)"; done
  echo "--- OOM / marker lines (first 40)"; grep -n -E 'OutOfMemoryError|Unexpected exception in block pool|Ending block pool|Exiting Datanode|SHUTDOWN_MSG|DataNode is out of memory|exceeds cap|U32-I1' $L | cut -c1-300 | head -40
  echo "--- Exception in thread (.out)"; grep -n 'Exception in thread\|OutOfMemory' $O | head -10
  echo "--- dumps"; ls -la $R/*.hprof 2>/dev/null
  echo "--- dmesg oom"; sudo -n dmesg -T | tail -n +$(( $(cat $R/dmesg.start) + 1 )) | grep -i -E 'oom|killed process' | tail -5
} > $R/endpoint.txt 2>&1
du -sb $R/data > $R/data-size.txt 2>&1; rm -rf "${R:?}/data" "${R:?}/name" "${R:?}/tmp"
log "done; leftover: $(ps -u $(id -un) -o pid=,args= | grep -E '[N]ameNode|[D]ataNode|[D]nProbe|[H]eaderStall' | grep -c .)"
