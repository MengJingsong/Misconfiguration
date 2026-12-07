#!/bin/bash
# B8 one run on pc91 (case file §2.5). Env:
#   RUN ARM HEAP(1g|2g|3g|3584m|4g|def) MODE(r0|attack)
#   [FMODE=variant|same LEN=4000 KEYS=400000 DUMP=1 HOLD=600 POSTHOLD=300 HDIR=<dist copy> NMEXTRA="<yarn-site props>"]
set -u
RUN=${RUN:?}; ARM=${ARM:?}; HEAP=${HEAP:?}; MODE=${MODE:-attack}
FMODE=${FMODE:-variant}; LEN=${LEN:-4000}; KEYS=${KEYS:-400000}; DUMP=${DUMP:-1}
HOLD=${HOLD:-600}; POSTHOLD=${POSTHOLD:-300}; NMEXTRA=${NMEXTRA:-}
BASE=/mydata/jingsong-oom/B8; HD=${HDIR:-$BASE/hadoop}; HN=$BASE/harness
J8=/usr/lib/jvm/java-8-openjdk-amd64
H=$(hostname -f); ME=$(id -un)
R=$BASE/runs/$RUN
[ -e "$R" ] && { echo "run dir $R exists"; exit 2; }
mkdir -p $R/{conf,logs,pids,tmp,nm-local,nm-logs,nn,dn}
cp -r $HD/etc/hadoop/. $R/conf/
export JAVA_HOME=$J8 HADOOP_HOME=$HD HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/logs HADOOP_PID_DIR=$R/pids
export PATH=$HD/bin:$J8/bin:/usr/bin:/bin:/usr/sbin:/sbin
unset HADOOP_HEAPSIZE_MAX YARN_NODEMANAGER_HEAPSIZE YARN_NODEMANAGER_OPTS HADOOP_OPTS HADOOP_USER_NAME
ulimit -n 65536 2>/dev/null || ulimit -n 4096
now() { date +%s%3N; }
log() { echo "$(now) $(date +%T) $*" | tee -a $R/run.log; }
p() { echo "<property><name>$1</name><value>$2</value></property>"; }

{ echo '<?xml version="1.0"?><configuration>'; p fs.defaultFS hdfs://$H:8020; p hadoop.tmp.dir $R/tmp; echo '</configuration>'; } > $R/conf/core-site.xml
{ echo '<?xml version="1.0"?><configuration>'; p dfs.replication 1; p dfs.namenode.name.dir $R/nn; p dfs.datanode.data.dir $R/dn; echo '</configuration>'; } > $R/conf/hdfs-site.xml
{ echo '<?xml version="1.0"?><configuration>'; p yarn.resourcemanager.hostname $H
  p yarn.nodemanager.aux-services mapreduce_shuffle; p yarn.nodemanager.aux-services.mapreduce_shuffle.class org.apache.hadoop.mapred.ShuffleHandler
  p yarn.nodemanager.local-dirs $R/nm-local; p yarn.nodemanager.log-dirs $R/nm-logs
  [ -n "${VMEMOFF:-}" ] && p yarn.nodemanager.vmem-check-enabled false
  echo "$NMEXTRA"; echo '</configuration>'; } > $R/conf/yarn-site.xml
{ echo '<?xml version="1.0"?><configuration>'; p mapreduce.framework.name yarn
  for k in yarn.app.mapreduce.am.env mapreduce.map.env mapreduce.reduce.env; do p $k HADOOP_MAPRED_HOME=$HD; done
  echo '</configuration>'; } > $R/conf/mapred-site.xml
diff -r $HD/etc/hadoop $R/conf > $R/conf-diff.txt
log "RUN=$RUN ARM=$ARM HEAP=$HEAP MODE=$MODE FMODE=$FMODE LEN=$LEN KEYS=$KEYS DUMP=$DUMP HOLD=$HOLD POSTHOLD=$POSTHOLD HD=$HD VMEMOFF=${VMEMOFF:-} NMEXTRA='$NMEXTRA'"
for pt in 8020 9870 9864 9866 9867 8088 8030 8031 8032 8033 8040 8042 13562; do ss -ltn | grep -q ":$pt " && { log "ABORT port $pt busy"; exit 2; }; done

hdfs namenode -format -nonInteractive > $R/format.log 2>&1 || { log "ABORT format"; exit 2; }
HADOOP_HEAPSIZE_MAX=1g hdfs --daemon start namenode
HADOOP_HEAPSIZE_MAX=1g hdfs --daemon start datanode
HADOOP_HEAPSIZE_MAX=1g yarn --daemon start resourcemanager
# the victim NodeManager in the foreground under a wrapper that records its exit status
INSTR="-Xloggc:$R/nm-gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime"
[ "$DUMP" = 1 ] && INSTR="$INSTR -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$R/"
HEAPENV=""; [ "$HEAP" != def ] && HEAPENV="YARN_NODEMANAGER_HEAPSIZE=$HEAP"
env $HEAPENV YARN_NODEMANAGER_OPTS="$INSTR" HADOOP_ROOT_LOGGER=INFO,RFA HADOOP_LOGFILE=nm.log \
  setsid bash -c "yarn nodemanager > $R/nm.out 2>&1; echo \"exit=\$? \$(date +%s%3N)\" > $R/nm.exit" < /dev/null > /dev/null 2>&1 &
PID=""
for i in $(seq 60); do
  PID=$(ps -ww -u $ME -o pid=,args= | awk -v c="log.dir=$R/logs" '/proc_nodemanager/ && index($0,c) && !/awk/ {print $1}' | head -1)
  [ -n "$PID" ] && break; sleep 0.5; done
[ -n "$PID" ] || { log "ABORT: NM pid not found"; pkill -f "log.dir=$R/logs"; exit 4; }
echo $PID > $R/victim.pid
timeout 120 hdfs dfsadmin -safemode wait > /dev/null 2>&1
n=0; for i in $(seq 90); do n=$(yarn node -list 2>/dev/null | grep -c RUNNING); [ "$n" -ge 1 ] && break; sleep 1; done
log "NM pid $PID; RUNNING nodes=$n; IndexCache line: $(grep -m1 'IndexCache' $R/logs/nm.log | cut -c1-200)"
[ "$n" -ge 1 ] || log "WARN no NM registered"
hdfs dfs -mkdir -p /tmp/hadoop-yarn/staging /user/mallory/b8 /user/victim
hdfs dfs -chmod -R 1777 /tmp; hdfs dfs -chown -R mallory /user/mallory; hdfs dfs -chown victim /user/victim
sudo -n dmesg | wc -l > $R/dmesg.start 2>/dev/null
jcmd $PID VM.flags > $R/vmflags.txt 2>&1
tr '\0' ' ' < /proc/$PID/cmdline > $R/cmdline.txt
CG=$(cut -d: -f3 /proc/$PID/cgroup)
{ echo "cgroup $CG"; echo "memory.max $(cat /sys/fs/cgroup$CG/memory.max 2>&1)"; swapon --show; free -m; uname -r; java -version 2>&1; ulimit -n; } > $R/env.txt 2>&1
curl -s "http://$H:8042/conf" > $R/nm-conf.xml
python3 -I - $R/nm-conf.xml > $R/getconf.txt <<'EOF'
import sys, xml.etree.ElementTree as ET
keys = """mapreduce.reduce.shuffle.indexcache.mb mapreduce.shuffle.max.connections mapreduce.shuffle.max.threads
mapreduce.shuffle.pathcache.max-weight mapreduce.shuffle.pathcache.expire-after-access-minutes mapreduce.shuffle.pathcache.concurrency-level
mapreduce.shuffle.mapoutput-info.meta.cache.size mapreduce.shuffle.max.session-open-files mapreduce.shuffle.connection-keep-alive.enable
mapreduce.shuffle.connection-keep-alive.timeout mapreduce.shuffle.transfer.buffer.size mapreduce.shuffle.ssl.enabled mapreduce.shuffle.port
mapreduce.job.reduces yarn.nodemanager.resource.memory-mb yarn.nodemanager.resource.cpu-vcores yarn.scheduler.minimum-allocation-mb
yarn.scheduler.capacity.maximum-am-resource-percent yarn.nodemanager.pmem-check-enabled yarn.nodemanager.vmem-check-enabled
hadoop.security.authentication yarn.acl.enable yarn.nodemanager.aux-services dfs.permissions.enabled""".split()
c = {p.findtext("name"): (p.findtext("value"), p.findtext("source")) for p in ET.parse(sys.argv[1]).getroot().iter("property")}
for k in keys: print(f"{k}={c.get(k, ('<unset>',''))[0]}   [{c.get(k, ('',''))[1]}]")
EOF
log "victim pid $PID; $(grep -o 'MaxHeapSize=[0-9]*' $R/vmflags.txt)"

# sampler (1 s): epoch_ms VmRSS_kB VmHWM_kB threads ; probe (5 s): NM web; RM node state (30 s)
( while [ -e /proc/$PID ]; do echo "$(now) $(awk '/VmRSS/{r=$2} /VmHWM/{h=$2} /Threads/{t=$2} END{print r, h, t}' /proc/$PID/status 2>/dev/null)"; sleep 1; done ) > $R/sampler.log 2>&1 &
SAMP=$!
( i=0; while true; do t=$(now); c=$(curl -s -o /dev/null -m 5 -w '%{http_code}' "http://$H:8042/ws/v1/node/info"); echo "$t nm $c $(( $(now) - t ))"
  [ $((i % 6)) = 0 ] && echo "$(now) rm $(curl -s -m 5 "http://$H:8088/ws/v1/cluster/nodes" | grep -o '"state":"[A-Z]*"' | head -1)"
  i=$((i+1)); sleep 5; done ) > $R/probe.log 2>&1 &
PROBE=$!
jstat -gc -t $PID 1000 > $R/jstat.log 2>&1 &
JST=$!
CP=$(hadoop classpath)
histo() { # $1 tag: class histogram (forces a full GC; never during an attack) -> key lines
  jcmd $PID GC.class_histogram > $R/histo-$1.txt 2>&1
  log "histo $1: IndexInformation=$(awk '/IndexCache\$IndexInformation$/{print $2}' $R/histo-$1.txt) SpillRecord=$(awk '/mapred.SpillRecord$/{print $2}' $R/histo-$1.txt) [C=$(awk '$4=="[C"{print $2" "$3}' $R/histo-$1.txt) Total=$(awk '/^Total/{print $2" "$3}' $R/histo-$1.txt)"
}
alive() { [ -e /proc/$PID ] && ! [ -e $R/nm.exit ]; }
fetch() { log "fetch $*"; HADOOP_USER_NAME=mallory ${FTO:-} java -Xmx2g -cp $HN/ixflood.jar:$CP IxFlood fetch --state $R/state "$@" >> $R/attacker.log 2>> $R/attacker.err; log "fetch end: $(grep TOTAL $R/attacker.log | tail -1)"; }
app_state() { curl -s -m 5 "http://$H:8088/ws/v1/cluster/apps/$1" | python3 -I -c 'import json,sys; print(json.load(sys.stdin)["app"]["state"])' 2>/dev/null; }

log "submit attacker job"
HADOOP_USER_NAME=mallory timeout 900 java -Xmx2g -cp $HN/ixflood.jar:$CP IxFlood submit --state $R/state --hold-job 7200 > $R/submit.log 2>&1; SRC=$?
APP=$(grep -o 'app=application_[0-9_]*' $R/submit.log | head -1 | cut -d= -f2)
log "submit rc=$SRC app=$APP $(grep -E 'map attempt|reducer running' $R/submit.log | cut -d' ' -f2- | tr '\n' ' ')"
[ -s $R/state ] || log "ABORT-ish: no state file"
log "baseline 30 s"; sleep 30

if [ "$MODE" = r0 ]; then
  histo r0-a-before
  fetch --mode suffix --suffix "" --keys 1 --threads 1
  histo r0-a-after
  fetch --mode variant --len 4000 --keys 10 --start 0 --threads 1
  histo r0-b-variants10
  fetch --mode suffix --suffix /x --keys 1 --threads 1
  fetch --mode variant --len 4050 --keys 1 --start 900000 --threads 1
  histo r0-b-x-and-4050
  T0=$(now)
  fetch --mode variant --len 4000 --keys 20000 --start 10 --threads 32
  log "r0-c 20000 keys in $(( $(now) - T0 )) ms"
  histo r0-c-20000
  jmap -dump:live,format=b,file=$R/r0c.hprof $PID > /dev/null 2>&1; log "r0c dump taken $(stat -c %s $R/r0c.hprof)"
  fetch --mode same --len 4000 --keys 20000 --start 0 --threads 32
  histo r0-d-same20000
else
  ( sleep 15; jstack $PID > $R/jstack-attack.txt 2>&1 ) &
  T0=$(now)
  FTO="timeout 2700" fetch --mode $FMODE --len $LEN --keys $KEYS --start 0 --threads 32 --after-oom 2000
  log "attack end after $(( $(now) - T0 )) ms; NM alive=$(alive && echo yes || echo no)"
  grep -c 'ShuffleHandler Netty Worker' $R/jstack-attack.txt > $R/netty-workers.txt 2>/dev/null
  if alive; then
    log "hold $HOLD s"; sleep $HOLD
    alive && histo end-hold
  fi
fi
# end of the attacker's application
HADOOP_USER_NAME=mallory hdfs dfs -touchz /user/mallory/b8/stop
for i in $(seq 90); do s=$(app_state $APP); case "$s" in FINISHED|FAILED|KILLED) break;; esac; alive || break; sleep 2; done
log "attacker app $APP state=$(app_state $APP)"
if alive; then
  [ "$MODE" != r0 ] && { log "post-hold $POSTHOLD s"; sleep $POSTHOLD; }
  alive && histo post-hold
  for v in 1 2; do
    alive || break
    t=$(now)
    HADOOP_USER_NAME=victim timeout 400 yarn jar $HD/share/hadoop/mapreduce/hadoop-mapreduce-client-jobclient-3.4.2-tests.jar sleep -m 4 -r 1 -mt 100 -rt 100 > $R/victim$v.log 2>&1
    log "victim job $v rc=$? in $(( $(now) - t )) ms: $(grep -o -E 'Job job_[0-9_]* (completed successfully|failed[^ ]*)|Shuffled Maps =[ 0-9]*|Failed Shuffles=[0-9]*' $R/victim$v.log | tr '\n' ' ')"
    sleep 60
  done
  alive && histo after-victim
else
  [ -n "$APP" ] && yarn application -kill $APP > /dev/null 2>&1
  log "NM not alive; 30 s"; sleep 30
fi
if alive; then VICTIM=alive; else VICTIM=exited; fi
log "victim NM=$VICTIM $(cat $R/nm.exit 2>/dev/null)"
kill $PROBE $SAMP $JST 2>/dev/null
yarn --daemon stop resourcemanager; hdfs --daemon stop datanode; hdfs --daemon stop namenode
kill $PID 2>/dev/null; sleep 5
for q in $(ps -ww -u $ME -o pid=,args= | awk -v c="$R/" 'index($0,c) && !/awk/ && !/run\.sh/ {print $1}'); do kill -9 $q 2>/dev/null; done
sleep 1
L=$R/logs/nm.log
{ echo "victim NM=$VICTIM"; echo "nm.exit: $(cat $R/nm.exit 2>/dev/null)"
  echo "--- first OutOfMemoryError in NM log (with 30 lines)"; grep -n -m1 -B2 -A30 'OutOfMemoryError' $L
  echo "--- markers"; grep -n -E 'OutOfMemoryError|FATAL|Halting|SHUTDOWN_MSG|Error Reading IndexFile|Shuffle error\. Channel|Error in dispatcher|IndexCache' $L | cut -c1-300 | head -40
  echo "--- OOM count by thread"; grep -E 'OutOfMemoryError' $L | grep -o '\[[^]]*\]' | sort | uniq -c | sort -rn | head
  echo "--- nm.out (non-ulimit lines)"; grep -v -E '^(ulimit|core file|data seg|scheduling|file size|pending|max |open files|pipe|POSIX|real-time|stack|cpu time|virtual|file locks)' $R/nm.out | head -30
  echo "--- dumps"; ls -la $R/*.hprof 2>/dev/null
  echo "--- dmesg oom"; sudo -n dmesg -T 2>/dev/null | tail -n +$(( $(cat $R/dmesg.start 2>/dev/null || echo 0) + 1 )) | grep -i -E 'oom|killed process' | tail -5
} > $R/endpoint.txt 2>&1
for d in $R/*.hprof; do
  [ -e "$d" ] || continue
  log "analysing $(basename $d)"
  bash $HN/dump-analyze.sh $d $R/dump-analysis.txt $LEN && \
    { echo "$(basename $d) $(stat -c %s $d) $(sha256sum $d | cut -c1-16)" >> $R/deleted-dumps.txt; rm -f $d; }
done
rm -rf $R/nm-local $R/dn $R/nn $R/tmp
log "done; leftover processes: $(ps -ww -u $ME -o pid=,args= | awk -v c="$R/" 'index($0,c) && !/awk/ && !/run\.sh/' | grep -c .)"
