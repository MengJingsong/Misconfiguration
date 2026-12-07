#!/bin/bash
# C7 one run on pc82 (design §2.5-§2.8). Env:
#   RUN ARM HEAP(2g|4g|8g|16g|def) MODE(r0|fresh|ring64|cb|as|rse|rsi)
#   [FILES (cap) KS (rse/rsi/cb fill) THREADS AFTEROOM HOLD HOLD2 DUMP MAXOBJ XOFF QUOTA ROUNDS HDIR]
set -u
RUN=${RUN:?}; ARM=${ARM:?}; HEAP=${HEAP:?}; MODE=${MODE:?}; FILES=${FILES:-5000}; KS=${KS:-0}; THREADS=${THREADS:-16}
AFTEROOM=${AFTEROOM:-5}; HOLD=${HOLD:-600}; HOLD2=${HOLD2:-300}; DUMP=${DUMP:-0}; MAXOBJ=${MAXOBJ:-}; XOFF=${XOFF:-0}
QUOTA=${QUOTA:-0}; ROUNDS=${ROUNDS:-30}
BASE=/mydata/jingsong-oom/C7; HD=${HDIR:-$BASE/hadoop}; HC=$BASE/harness/classes
J8=/usr/lib/jvm/java-8-openjdk-amd64
H=$(hostname -f)
R=$BASE/runs/$RUN
[ -e "$R" ] && { echo "run dir $R exists"; exit 2; }
mkdir -p $R/{conf,logs,pids,tmp,name,data}
cp -r $HD/etc/hadoop/. $R/conf/
export JAVA_HOME=$J8 HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/logs HADOOP_PID_DIR=$R/pids
export PATH=$HD/bin:$J8/bin:/usr/bin:/bin:/usr/sbin:/sbin
export HOOK_R=$R
log() { echo "$(date +%s.%N | cut -c1-14) $(date +%H:%M:%S) $*" | tee -a $R/run.log; }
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
${MAXOBJ:+<property><name>dfs.namenode.max.objects</name><value>$MAXOBJ</value></property>}
$( [ "$XOFF" = 1 ] && echo '<property><name>dfs.namenode.xattrs.enabled</name><value>false</value></property>' )
</configuration>
EOF
diff -r $HD/etc/hadoop $R/conf > $R/conf-diff.txt
log "RUN=$RUN ARM=$ARM HEAP=$HEAP MODE=$MODE FILES=$FILES KS=$KS THREADS=$THREADS AFTEROOM=$AFTEROOM HOLD=$HOLD HOLD2=$HOLD2 DUMP=$DUMP MAXOBJ=$MAXOBJ XOFF=$XOFF QUOTA=$QUOTA ROUNDS=$ROUNDS HD=$HD FREE=$(df -B1 --output=avail /mydata | tail -1)"

HEAPENV=""; [ "$HEAP" != def ] && HEAPENV="HADOOP_HEAPSIZE_MAX=$HEAP"
# NameNode JVM in a transient scope with swap 0 and no memory limit (as C1/U2)
SCOPE="sudo -n systemd-run --scope -q -p MemorySwapMax=0 --uid=$(id -u) --gid=$(id -g) -- /usr/bin/env JAVA_HOME=$J8 HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/logs HADOOP_PID_DIR=$R/pids PATH=$PATH USER=$(id -un) HOME=$HOME $HEAPENV"
NNJMX="http://$H:9870/jmx?qry=Hadoop:service=NameNode,name=FSNamesystem"
RPCJMX="http://$H:9870/jmx?qry=Hadoop:service=NameNode,name=RpcActivityForPort8020"
PID=""
start_nn() { # $1 = gc log tag; sets PID; returns 0 when out of safe mode, 1 if the process died
  local tag=$1
  local INSTR="-Xloggc:$R/$tag.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime"
  [ "$DUMP" = 1 ] && INSTR="$INSTR -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$R/"
  local t0=$(date +%s.%N)
  $SCOPE HDFS_NAMENODE_OPTS="$INSTR" $HD/bin/hdfs --daemon start namenode
  sleep 2; PID=$(cat $R/pids/hadoop-*-namenode.pid); echo $PID > $R/victim.pid
  log "namenode ($tag) pid $PID"
  local T0=$(date +%s)
  while [ $(( $(date +%s) - T0 )) -lt 1200 ]; do
    [ -e /proc/$PID ] || { log "namenode $PID died during start ($tag)"; return 1; }
    timeout 10 hdfs dfsadmin -safemode get 2>/dev/null | grep -q 'Safe mode is OFF' && break
    sleep 2
  done
  timeout 10 hdfs dfsadmin -safemode get 2>/dev/null | grep -q 'Safe mode is OFF' || { log "namenode ($tag) not out of safe mode after 1200 s"; return 2; }
  log "namenode ($tag) safe mode OFF after $(echo "$(date +%s.%N) - $t0" | bc) s"
  jcmd $PID VM.flags >> $R/vmflags.txt 2>&1; jinfo -flag MaxHeapSize $PID >> $R/vmflags.txt 2>&1
  tr '\0' ' ' < /proc/$PID/cmdline > $R/cmdline-$tag.txt
  jstat -gc -t $PID 1000 > $R/jstat-$tag.log 2>&1 &
  return 0
}
histo() { # $1 = tag (forces a full GC)
  [ -e /proc/$PID ] || return
  local t0=$(date +%s%3N); jcmd $PID GC.class_histogram > $R/histo-$1.txt 2>&1
  log "histogram $1 ($(( $(date +%s%3N) - t0 )) ms): $(grep Total $R/histo-$1.txt)"
}
atk() { # $1 = log tag, rest = XAttrFill args
  local tag=$1; shift
  log "attacker $tag start: $*"
  HADOOP_USER_NAME=mallory java -Xmx1g -cp $HC:$(hadoop classpath) XAttrFill --uri hdfs://$H:8020 --threads $THREADS \
    --after-oom $AFTEROOM --log $R/calls-$tag.csv "$@" > $R/attack-$tag.json 2> $R/attack-$tag.err &
  local AP=$! last=-1 lastT=$(date +%s) n=0
  # watchdog (design §2.7 stopping budget: 15 min after the last call; A3: the last *successful* call, read from the
  # call log, which is flushed every 10 s; timed-out calls do not count)
  while kill -0 $AP 2>/dev/null; do
    sleep 10; n=$(grep -c ',OK$' $R/calls-$tag.csv 2>/dev/null || echo 0)
    if [ "$n" != "$last" ]; then last=$n; lastT=$(date +%s)
    elif [ $(( $(date +%s) - lastT )) -ge 900 ]; then log "watchdog: no call succeeded for 900 s, attacker killed"; kill $AP; sleep 5; kill -9 $AP 2>/dev/null; fi
  done
  LASTOK=$lastT
  wait $AP 2>/dev/null
  log "attacker $tag end: $(cut -c1-600 $R/attack-$tag.json)"
}
hold() { # $1 = seconds; ends early if the NameNode exits, or (A3) 900 s after the attacker's last successful call
  local T0=$(date +%s) H=$1
  [ -n "${LASTOK:-}" ] && [ $(( LASTOK + 900 - T0 )) -lt $H ] && H=$(( LASTOK + 900 - T0 )) && [ $H -lt 0 ] && H=0
  while [ $(( $(date +%s) - T0 )) -lt $H ] && [ -e /proc/$PID ]; do sleep 5; done
  log "hold $H s end (asked $1 s; namenode $( [ -e /proc/$PID ] && echo up || echo exited))"
}
stop_nn() { [ -e /proc/$PID ] && hdfs --daemon stop namenode; for i in $(seq 60); do [ -e /proc/$PID ] || break; sleep 1; done; log "namenode $PID stopped"; }
ms() { [ -e /proc/$PID ] && echo "$(date +%s) $1" >> $R/marks.log; }

hdfs namenode -format -nonInteractive > $R/format.log 2>&1 || { log "format failed"; exit 3; }
FORMAT_T=$(date +%s)
start_nn gc || { log "start failed"; exit 3; }
HADOOP_HEAPSIZE_MAX=1g hdfs --daemon start datanode
for i in $(seq 120); do curl -s -m 2 "http://$H:9870/jmx?qry=Hadoop:service=NameNode,name=FSNamesystemState" | grep -q '"NumLiveDataNodes" : 1' && break; sleep 1; done
hdfs dfs -mkdir -p /user/mallory /user/victim && hdfs dfs -chown mallory /user/mallory && hdfs dfs -chown victim /user/victim
HADOOP_USER_NAME=victim hdfs dfs -touchz /user/victim/q
if [ "$QUOTA" = 1 ]; then hdfs dfsadmin -setQuota 100000 /user/mallory; hdfs dfsadmin -setSpaceQuota 1g /user/mallory; fi
if [ "$MODE" = as ]; then
  HADOOP_USER_NAME=mallory hdfs dfs -mkdir -p /user/mallory/s && hdfs dfsadmin -allowSnapshot /user/mallory/s
fi
{ hdfs dfs -ls -R /user; hdfs dfs -count -q /user/mallory; hdfs lsSnapshottableDir; } > $R/setup.txt 2>&1
sudo -n dmesg | wc -l > $R/dmesg.start
NNLOG=$(ls $R/logs/hadoop-*-namenode-*.log)
CG=$(cut -d: -f3 /proc/$PID/cgroup)
{ echo "cgroup $CG"; echo "memory.max $(cat /sys/fs/cgroup$CG/memory.max)"; echo "memory.swap.max $(cat /sys/fs/cgroup$CG/memory.swap.max)";
  swapon --show; free -m; uname -r; nproc; java -version 2>&1; ulimit -n; } > $R/env.txt 2>&1
for k in dfs.namenode.xattrs.enabled dfs.namenode.fs-limits.max-xattrs-per-inode dfs.namenode.fs-limits.max-xattr-size \
  dfs.namenode.max.objects dfs.namenode.fs-limits.max-directory-items ipc.maximum.data.length ipc.server.max.connections \
  ipc.server.handler.queue.size dfs.namenode.handler.count dfs.namenode.edits.asynclogging dfs.namenode.edits.asynclogging.pending.queue.size \
  dfs.namenode.max.op.size dfs.namenode.enable.retrycache dfs.namenode.retrycache.heap.percent dfs.namenode.retrycache.expirytime.millis \
  dfs.namenode.checkpoint.period dfs.namenode.checkpoint.txns dfs.namenode.edit.log.autoroll.multiplier.threshold \
  dfs.namenode.snapshot.max.limit dfs.namenode.snapshot.filesystem.limit dfs.permissions.enabled fs.trash.interval \
  hadoop.security.authentication dfs.namenode.safemode.extension; do
  echo "$k=$(hdfs getconf -confKey $k 2>/dev/null)"; done > $R/getconf.txt
# sampler (follows the current NameNode pid): epoch_ms pid VmRSS_kB FilesTotal CallQueueLength RpcProcessingTimeAvgTime NumOpenConnections
( while [ ! -e $R/.stop ]; do
    P=$(cat $R/victim.pid); j=$(curl -s -m 1 "$NNJMX"); k=$(curl -s -m 1 "$RPCJMX")
    g() { echo "$1" | grep -o "\"$2\" : [0-9.E-]*" | head -1 | awk '{print $3}'; }
    rss=$(awk '/VmRSS/{print $2}' /proc/$P/status 2>/dev/null)
    echo "$(date +%s%3N) $P ${rss:--} $(g "$j" FilesTotal) $(g "$k" CallQueueLength) $(g "$k" RpcProcessingTimeAvgTime) $(g "$k" NumOpenConnections)"; sleep 1; done ) > $R/sampler.log 2>&1 &
SAMP=$!
HADOOP_USER_NAME=victim java -Xmx256m -cp $HC:$(hadoop classpath) NnProbe hdfs://$H:8020 > $R/probe.log 2> $R/probe.err &
PROBE=$!
log "sampler $SAMP probe $PROBE; baseline 30 s"
sleep 30
histo pre
case $MODE in
  r0)
    atk a --mode r0a --root /user/mallory/r0
    histo b0; jmap -dump:live,format=b,file=$R/b0.hprof $PID > /dev/null   # A1: per-length byte[] counts
    atk b --mode fresh --root /user/mallory/x --files 1000
    histo b1; jmap -dump:live,format=b,file=$R/b1.hprof $PID > /dev/null
    atk c --mode delete --root /user/mallory/x
    sleep 10; histo c1; jmap -dump:live,format=b,file=$R/c1.hprof $PID > /dev/null
    ;;
  fresh)
    ms attack-start; atk main --mode fresh --root /user/mallory/x --files $FILES; ms attack-end
    hold $HOLD ;;
  ring64)
    ms attack-start; atk main --mode ring64 --root /user/mallory/x --files $FILES; ms attack-end
    histo hold0; hold $HOLD ;;
  cb)
    ms attack-start; atk main --mode fresh --root /user/mallory/x --files $KS; ms attack-end
    histo hold0; hold $HOLD; histo hold1
    ms delete-start; atk del --mode delete --root /user/mallory/x; ms delete-end
    sleep 10; histo del0; hold $HOLD2 ;;
  as)
    cat > $R/hook.sh <<EOF
#!/bin/bash
P=\$(cat $R/victim.pid); t0=\$(date +%s%3N); jcmd \$P GC.class_histogram > $R/histo-\$1.txt 2>&1
echo "\$(date +%s.%N | cut -c1-14) \$(date +%H:%M:%S) histogram \$1 (\$(( \$(date +%s%3N) - t0 )) ms): \$(grep Total $R/histo-\$1.txt)" >> $R/run.log
EOF
    chmod +x $R/hook.sh
    ms attack-start; atk main --mode as --root /user/mallory/s --files 256 --rounds $ROUNDS --refill-after 5 --hook $R/hook.sh; ms attack-end
    hold $HOLD ;;
  rse|rsi)
    ms attack-start; atk fill --mode fresh --root /user/mallory/x --files $KS; ms fill-end
    histo prestop
    if [ $MODE = rsi ]; then
      hdfs dfsadmin -safemode enter >> $R/save.log 2>&1; hdfs dfsadmin -saveNamespace >> $R/save.log 2>&1; hdfs dfsadmin -safemode leave >> $R/save.log 2>&1
      ls -la $R/name/current/ >> $R/save.log; log "saveNamespace done: $(ls -la $R/name/current/fsimage_* | awk '{print $5, $9}' | tail -1)"
    fi
    stop_nn
    log "restart 1 at $(( $(date +%s) - FORMAT_T )) s after format"
    if start_nn gc-r1; then
      histo restart1
      ms attack2-start; atk resume --mode fresh --root /user/mallory/x --start-file $KS --files $FILES; ms attack2-end
      if [ $MODE = rse ]; then
        hold 120; [ -e /proc/$PID ] && histo end1; stop_nn
        log "restart 2 at $(( $(date +%s) - FORMAT_T )) s after format"
        if start_nn gc-r2; then
          histo restart2
          atk new --mode fresh --root /user/mallory/y --files 300
          hold 120
        fi
      else hold $HOLD; fi
    fi ;;
esac
VICTIM=exited
if [ -e /proc/$PID ]; then
  VICTIM=alive
  jcmd $PID Thread.print > $R/threads-end.txt 2>&1
  log "live handlers: $(grep -c '^"IPC Server handler' $R/threads-end.txt)"
  histo end
  jstat -gc $PID > $R/jstat-end.txt 2>&1
  { curl -s -m 5 "$NNJMX" | grep -E '"(FilesTotal|BlocksTotal|TotalLoad|CapacityUsed)"'; timeout 60 hdfs dfs -count -q /user/mallory; } > $R/k-end.txt 2>&1
fi
log "victim $VICTIM"
[ "$VICTIM" = exited ] && sleep 30
kill $PROBE 2>/dev/null; touch $R/.stop; sleep 2; kill $SAMP 2>/dev/null
hdfs --daemon stop datanode; stop_nn
sleep 2
pkill -9 -f "$R/conf" 2>/dev/null; pkill -f "jstat -gc -t" -u $(id -un) 2>/dev/null
# K: edits (count of ops by type), then delete name/data dirs
du -sb $R/name/current > $R/edits-size.txt; ls -la $R/name/current >> $R/edits-size.txt
ls $R/name/current/edits_* 2>/dev/null | xargs -P 8 -I{} sh -c 'hdfs oev -p stats -i {} -o {}.stats > /dev/null 2>&1'
cat $R/name/current/*.stats > $R/oev-stats.txt 2>/dev/null
python3 -I - $R/oev-stats.txt > $R/oev-sum.txt <<'PY'
import re, sys, collections
c = collections.Counter()
for l in open(sys.argv[1], errors="replace"):
    m = re.match(r"\s*(OP_\w+)\s*\(\s*-?\d+\):\s*(\d+)", l)
    if m: c[m[1]] += int(m[2])
print(dict(c))
PY
O=${NNLOG%.log}.out
{ echo "victim=$VICTIM"
  echo "--- first OOM in log (with 30 lines)"; grep -n -m1 -B2 -A30 'OutOfMemoryError' $NNLOG | cut -c1-300
  echo "--- OOM count in log: $(grep -c 'OutOfMemoryError' $NNLOG)"
  echo "--- markers"; grep -n -E 'Exception while edit logging|Could not sync enough journals|RedundancyMonitor thread received|Bug in read selector|Exiting with status|SHUTDOWN_MSG|STARTUP_MSG: Starting|GC overhead|Leaving safe mode|Loaded image|Edits file .* loaded|Save namespace|Computing capacity for map NameNodeRetryCache|capacity *=|Exceeded the configured number|budget exceeded|Total time for which|in safe mode' $NNLOG | grep -v 'Total time' | cut -c1-300 | head -60
  echo "--- threads in OOM log lines"; grep -B1 'java.lang.OutOfMemoryError' $NNLOG | grep -o -E '(IPC Server handler [0-9]+|FSEditLogAsync|RedundancyMonitor|Socket Reader #[0-9]+|[A-Za-z]+Monitor[^ ]*)' | sort | uniq -c | head
  echo "--- .out"; grep -v -E '^(ulimit|core file|data seg|scheduling|file size|pending|max |open files|pipe|POSIX|real-time|stack|cpu time|virtual|file locks)' $O | head -40
  echo "--- NN log size"; du -b $NNLOG
  echo "--- dumps"; ls -la $R/*.hprof 2>/dev/null
  echo "--- dmesg oom"; sudo -n dmesg -T | tail -n +$(( $(cat $R/dmesg.start) + 1 )) | grep -i -E 'oom|killed process' | tail -5
} > $R/endpoint.txt 2>&1
rm -rf $R/name $R/data $R/tmp
log "done; edits $(head -1 $R/edits-size.txt | awk '{print $1}') B; leftover: $(ps -u $(id -un) -o pid=,args= | awk '/NameNode|DataNode|NnProbe|XAttrFill/ && !/awk/' | grep -c .)"
