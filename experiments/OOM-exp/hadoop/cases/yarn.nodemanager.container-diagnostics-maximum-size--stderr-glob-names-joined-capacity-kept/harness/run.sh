#!/bin/bash
# B13 one run on pc72 (case file §2.5-§2.8). Env:
#   RUN ARM HEAP(2g|4g|8g|16g|def) K(1|7) N DS(s) R(ms; 0 = NEVER_RETRY) MODE(fail|idle)
#   [HDIR=<dist copy> NMEXTRA="<yarn-site props>" DUMP=0|1 (OOM dump) ENDDUMP=0|1 (jmap -dump:live at the end)
#    CYCLES=3 FAILS=0 (stop after this many handled failures) MAXSEC=<cap after files made> X245=0|g]
set -u
RUN=${RUN:?}; ARM=${ARM:?}; HEAP=${HEAP:?}; K=${K:?}; N=${N:?}; DS=${DS:-0}; R=${R:-0}; MODE=${MODE:-fail}
NMEXTRA=${NMEXTRA:-}; DUMP=${DUMP:-0}; ENDDUMP=${ENDDUMP:-0}; CYCLES=${CYCLES:-3}; FAILS=${FAILS:-0}; MAXSEC=${MAXSEC:-2400}; X245=${X245:-0}
BASE=/mydata/jingsong-oom/B13; HD=${HDIR:-$BASE/hadoop}; HN=$BASE/harness
J8=/usr/lib/jvm/java-8-openjdk-amd64
H=$(hostname -f); ME=$(id -un)
R_=$BASE/runs/$RUN
[ -e "$R_" ] && { echo "run dir $R_ exists"; exit 2; }
mkdir -p "$R_"/{conf,logs,pids,tmp,nm-local,nm-logs,nn,dn}
cp -r $HD/etc/hadoop/. $R_/conf/
export JAVA_HOME=$J8 HADOOP_HOME=$HD HADOOP_CONF_DIR=$R_/conf HADOOP_LOG_DIR=$R_/logs HADOOP_PID_DIR=$R_/pids
export PATH=$HD/bin:$J8/bin:/usr/bin:/bin:/usr/sbin:/sbin
unset HADOOP_HEAPSIZE_MAX YARN_NODEMANAGER_HEAPSIZE YARN_NODEMANAGER_OPTS HADOOP_OPTS HADOOP_USER_NAME
ulimit -n 65536 2>/dev/null || ulimit -n 4096
now() { date +%s%3N; }
log() { echo "$(now) $(date +%T) $*" | tee -a $R_/run.log; }
p() { echo "<property><name>$1</name><value>$2</value></property>"; }
{ echo '<?xml version="1.0"?><configuration>'; p fs.defaultFS hdfs://$H:8020; p hadoop.tmp.dir $R_/tmp; echo '</configuration>'; } > $R_/conf/core-site.xml
{ echo '<?xml version="1.0"?><configuration>'; p dfs.replication 1; p dfs.namenode.name.dir $R_/nn; p dfs.datanode.data.dir $R_/dn; echo '</configuration>'; } > $R_/conf/hdfs-site.xml
{ echo '<?xml version="1.0"?><configuration>'; p yarn.resourcemanager.hostname $H
  p yarn.nodemanager.aux-services mapreduce_shuffle; p yarn.nodemanager.aux-services.mapreduce_shuffle.class org.apache.hadoop.mapred.ShuffleHandler
  p yarn.nodemanager.local-dirs $R_/nm-local; p yarn.nodemanager.log-dirs $R_/nm-logs
  [ -n "${VMEMOFF:-}" ] && p yarn.nodemanager.vmem-check-enabled false
  echo "$NMEXTRA"; echo '</configuration>'; } > $R_/conf/yarn-site.xml
diff -r $HD/etc/hadoop $R_/conf > $R_/conf-diff.txt
log "RUN=$RUN ARM=$ARM HEAP=$HEAP K=$K N=$N DS=$DS R=$R MODE=$MODE DUMP=$DUMP ENDDUMP=$ENDDUMP CYCLES=$CYCLES FAILS=$FAILS MAXSEC=$MAXSEC X245=$X245 HD=$HD VMEMOFF=${VMEMOFF:-} NMEXTRA='$NMEXTRA'"
for pt in 8020 9870 9864 9866 9867 8088 8030 8031 8032 8033 8040 8042 13562; do ss -ltn | grep -q ":$pt " && { log "ABORT port $pt busy"; exit 2; }; done
{ df -h /mydata; df -i /mydata; } > $R_/df-start.txt

hdfs namenode -format -nonInteractive > $R_/format.log 2>&1 || { log "ABORT format"; exit 2; }
HADOOP_HEAPSIZE_MAX=2g hdfs --daemon start namenode
HADOOP_HEAPSIZE_MAX=2g hdfs --daemon start datanode
HADOOP_HEAPSIZE_MAX=2g yarn --daemon start resourcemanager
INSTR="-Xloggc:$R_/gc-nm.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime"
[ "$DUMP" = 1 ] && INSTR="$INSTR -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$R_/"
HEAPENV=""; [ "$HEAP" != def ] && HEAPENV="YARN_NODEMANAGER_HEAPSIZE=$HEAP"
# victim NM: foreground under a wrapper that records its exit status, in a user scope with swap off (HANDOFF)
env $HEAPENV YARN_NODEMANAGER_OPTS="$INSTR" HADOOP_ROOT_LOGGER=INFO,RFA HADOOP_LOGFILE=nm.log \
  setsid systemd-run --user --scope -q -p MemorySwapMax=0 bash -c "yarn nodemanager > $R_/nm.out 2>&1; echo \"exit=\$? \$(date +%s%3N)\" > $R_/nm.exit" < /dev/null > /dev/null 2>&1 &
PID=""
for i in $(seq 60); do
  PID=$(ps -ww -u $ME -o pid=,args= | awk -v c="log.dir=$R_/logs" '/proc_nodemanager/ && index($0,c) && !/awk/ {print $1}' | head -1)
  [ -n "$PID" ] && break; sleep 0.5; done
[ -n "$PID" ] || { log "ABORT: NM pid not found"; pkill -f "log.dir=$R_/logs"; exit 4; }
echo $PID > $R_/victim.pid
ps -ww -o pid,args -p $PID > $R_/nm-ps.txt
timeout 120 hdfs dfsadmin -safemode wait > /dev/null 2>&1
n=0; for i in $(seq 90); do n=$(yarn node -list 2>/dev/null | grep -c RUNNING); [ "$n" -ge 1 ] && break; sleep 1; done
log "NM pid $PID; RUNNING nodes=$n"
[ "$n" -ge 1 ] || log "WARN no NM registered"
hdfs dfs -mkdir -p /tmp /user/mallory /user/victim
hdfs dfs -chmod -R 1777 /tmp; hdfs dfs -chown mallory /user/mallory; hdfs dfs -chown victim /user/victim
sudo -n dmesg | wc -l > $R_/dmesg.start 2>/dev/null
jcmd $PID VM.flags > $R_/vmflags.txt 2>&1
tr '\0' ' ' < /proc/$PID/cmdline > $R_/cmdline.txt
CG=$(cut -d: -f3 /proc/$PID/cgroup)
{ echo "cgroup $CG"; echo "memory.max $(cat /sys/fs/cgroup$CG/memory.max 2>&1) memory.swap.max $(cat /sys/fs/cgroup$CG/memory.swap.max 2>&1)"; swapon --show; free -m; uname -r; java -version 2>&1; ulimit -n; nproc; } > $R_/env.txt 2>&1
curl -s "http://$H:8042/conf" > $R_/nm-conf.xml
python3 -I - $R_/nm-conf.xml > $R_/getconf.txt <<'PY'
import sys, xml.etree.ElementTree as ET
keys = """yarn.nodemanager.container-diagnostics-maximum-size yarn.nodemanager.container.stderr.pattern yarn.nodemanager.container.stderr.tail.bytes
yarn.nodemanager.resource.memory-mb yarn.nodemanager.resource.cpu-vcores yarn.scheduler.minimum-allocation-mb yarn.scheduler.maximum-allocation-mb
yarn.nodemanager.container-log-monitor.enable yarn.log-aggregation-enable yarn.nodemanager.recovery.enabled yarn.nodemanager.log.retain-seconds
ipc.maximum.data.length hadoop.security.authentication yarn.acl.enable hadoop.http.authentication.simple.anonymous.allowed
yarn.nodemanager.vmem-check-enabled yarn.nodemanager.pmem-check-enabled yarn.nodemanager.aux-services yarn.nodemanager.resource.detect-hardware-capabilities""".split()
c = {p.findtext("name"): (p.findtext("value"), p.findtext("source")) for p in ET.parse(sys.argv[1]).getroot().iter("property")}
for k in keys: print(f"{k}={c.get(k, ('<unset>',''))[0]!r}   [{c.get(k, ('',''))[1]}]")
PY
log "victim pid $PID; $(grep -o 'MaxHeapSize=[0-9]*' $R_/vmflags.txt) $(grep -o 'MaxNewSize=[0-9]*' $R_/vmflags.txt) $(grep -o 'OldSize=[0-9]*' $R_/vmflags.txt)"

# instruments: jstat 250 ms; RSS 1 s; NM probe 1 s; RM nodes + NM JMX 10 s
jstat -gc -t $PID 250 > $R_/jstat.log 2>&1 & JST=$!
( while [ -e /proc/$PID ]; do echo "$(now) $(awk '/VmRSS/{r=$2} /VmHWM/{h=$2} /Threads/{t=$2} END{print r, h, t}' /proc/$PID/status 2>/dev/null)"; sleep 1; done ) > $R_/sampler.log 2>&1 & SAMP=$!
( i=0; while true; do t=$(now); c=$(curl -s -o /dev/null -m 5 -w '%{http_code}' "http://$H:8042/ws/v1/node/info"); echo "$t nm $c $(( $(now) - t ))"
  if [ $((i % 10)) = 0 ]; then
    echo "$(now) rm $(curl -s -m 5 "http://$H:8088/ws/v1/cluster/nodes" | grep -o '"state":"[A-Z]*"' | head -1)"
    echo "$(now) jmx $(curl -s -m 5 "http://$H:8042/jmx?qry=Hadoop:service=NodeManager,name=NodeManagerMetrics" | python3 -I -c 'import json,sys
b=json.load(sys.stdin)["beans"][0]; print(" ".join("%s=%s"%(k,b.get(k)) for k in ("ContainersRunning","ContainersLaunched","ContainersFailed","ContainersCompleted","ContainersKilled","AllocatedGB","AllocatedContainers")))' 2>/dev/null)"
  fi; i=$((i+1)); sleep 1; done ) > $R_/probe.log 2>&1 & PROBE=$!
L=$R_/logs/nm.log
alive() { [ -e /proc/$PID ] && ! [ -e $R_/nm.exit ]; }
ooms() { cat $L $R_/nm.out 2>/dev/null | grep -c 'OutOfMemoryError'; }
nfail() { grep -c 'Container launch failed' $L; }
nhand() { grep -E 'transitioned from RUNNING to (RELAUNCHING|EXITED_WITH_FAILURE)' $L | grep -v -c '_000001 '; }
app_state() { curl -s -m 5 "http://$H:8088/ws/v1/cluster/apps/$1" | python3 -I -c 'import json,sys; print(json.load(sys.stdin)["app"]["state"])' 2>/dev/null; }
histo() { jcmd $PID GC.class_histogram > $R_/histo-$1.txt 2>&1
  log "histo $1: [C=$(awk '$4=="[C"{print $2" "$3}' $R_/histo-$1.txt) Total=$(awk '/^Total/{print $2" "$3}' $R_/histo-$1.txt)"; }
log "baseline 30 s"; sleep 30
alive && histo base

DSJ=$HD/share/hadoop/yarn/hadoop-yarn-applications-distributedshell-3.4.2.jar
RETRYOPT=""; [ "$R" != 0 ] && RETRYOPT="-container_retry_policy 1 -container_max_retries -1 -container_retry_interval $R"
log "submit attacker (mallory): k=$K N=$N DS=$DS R=$R mode=$MODE"
HADOOP_USER_NAME=mallory setsid yarn jar $DSJ org.apache.hadoop.yarn.applications.distributedshell.Client -jar $DSJ \
  -shell_command "bash $HN/b13-container.sh $N $DS $MODE" -num_containers $K -timeout 14400000 $RETRYOPT > $R_/submit.log 2>&1 < /dev/null &
SUBPID=$!
APP=""; for i in $(seq 120); do APP=$(grep -o 'application_[0-9]*_[0-9]*' $R_/submit.log | head -1); [ -n "$APP" ] && break; sleep 1; done
log "app=$APP"
# wait for every container's B13 MADE (read from the file, not through the NM web)
T_SUB=$(now); MADE=0; MKTO=$(( N / 5000 + 300 ))
while [ $(( ($(now) - T_SUB) / 1000 )) -lt $MKTO ]; do
  MADE=$(cat $R_/nm-logs/$APP/container_*/stdout 2>/dev/null | grep -c '^B13 MADE'); BAD=$(cat $R_/nm-logs/$APP/container_*/stdout 2>/dev/null | grep -c 'MAKE-FAILED')
  [ "$BAD" -gt 0 ] && { log "O8: MAKE-FAILED"; break; }
  [ "$MADE" -ge "$K" ] && break; alive || break; sleep 2; done
T_MADE=$(now)
log "files made: $MADE/$K containers: $(cat $R_/nm-logs/$APP/container_*/stdout 2>/dev/null | grep -h '^B13 MADE' | tr '\n' ' ')"
for f in $R_/nm-logs/$APP/container_*/stdout; do echo "$(basename $(dirname $f)) $(grep -h -E '^B13 (START|MADE|STAGGER)' $f | head -3 | tr '\n' ' ')"; done > $R_/made.txt 2>/dev/null
# stop rule
if [ "$R" != 0 ]; then DEADLINE=$(( T_MADE + ( (K - 1) * DS + CYCLES * R / 1000 + 60 ) * 1000 )); else DEADLINE=$(( T_MADE + MAXSEC * 1000 )); fi
CAP=$(( T_MADE + MAXSEC * 1000 )); [ $DEADLINE -gt $CAP ] && DEADLINE=$CAP
[ "$FAILS" -gt 0 ] && DEADLINE=$CAP   # amendment A1: count-based stop (first failure + 3 cycles per container), MAXSEC is the cap
log "deadline in $(( (DEADLINE - $(now)) / 1000 )) s"
X245PID=""
if [ "$X245" != 0 ]; then
  log "X245: g=$X245 concurrent GET /ws/v1/node/containers for 120 s"
  ( for g in $(seq $X245); do ( e=$(( $(now) + 120000 )); while [ $(now) -lt $e ]; do t=$(now); c=$(curl -s -o /dev/null -m 120 -w '%{http_code} %{size_download}' "http://$H:8042/ws/v1/node/containers"); echo "$t g$g $c $(( $(now) - t ))"; done ) & done; wait ) > $R_/x245.log 2>&1 &
  X245PID=$!
  DEADLINE=$(( $(now) + 150000 ))
fi
T_OOM=""; T_HANDLED=""; LASTK=0
while true; do
  t=$(now)
  if [ -z "$T_OOM" ] && { [ "$(ooms)" -gt 0 ] || ! alive; }; then T_OOM=$t; log "endpoint seen: OOM lines=$(ooms) alive=$(alive && echo yes || echo no)"; fi
  [ -n "$T_OOM" ] && [ $(( t - T_OOM )) -ge 60000 ] && { log "stop: endpoint + 60 s"; break; }
  nf=$(nfail); nh=$(nhand)
  if [ "$R" = 0 ] && [ -z "$T_HANDLED" ] && [ "$nh" -ge "$K" ]; then T_HANDLED=$t; log "all $K failures handled (NEVER_RETRY); +120 s"; DEADLINE=$(( t + 120000 )); fi
  if [ "$FAILS" -gt 0 ] && [ "$nh" -ge "$FAILS" ] && [ "$nf" = "$nh" ]; then log "stop: $nh failures handled"; break; fi
  [ $t -ge $DEADLINE ] && [ -z "$T_OOM" ] && { log "stop: deadline (failures=$nf handled=$nh)"; break; }
  # once per R: RM-side diagnostics lengths of the attacker containers (K, counted side; no NM listing)
  if [ "$R" != 0 ] && [ $(( t - LASTK )) -ge $R ]; then LASTK=$t
    ATT=$(curl -s -m 5 "http://$H:8088/ws/v1/cluster/apps/$APP/appattempts" | grep -o 'appattempt_[0-9_]*' | head -1)
    echo "$t $(curl -s -m 10 "http://$H:8088/ws/v1/cluster/apps/$APP/appattempts/$ATT/containers" | python3 -I -c 'import json,sys
d=json.load(sys.stdin); cs=d.get("container") or d.get("containers",{}).get("container",[])
print(" ".join("%s:%s:%d"%(c["containerId"][-6:],c.get("containerState"),len(c.get("diagnosticsInfo") or "")) for c in cs))' 2>&1 | head -c 600)" >> $R_/rm-diag-len.txt
  fi
  sleep 1
done
[ -n "$X245PID" ] && { wait $X245PID 2>/dev/null; log "X245 done: $(awk '{print $3}' $R_/x245.log | sort | uniq -c | tr '\n' ' ')"; }
log "loop end: OOM lines=$(ooms) alive=$(alive && echo yes || echo no) failures=$(nfail) handled=$(nhand)"
if alive && [ -z "$T_OOM" ] && { [ "$ENDDUMP" = 1 ] || [ "$FAILS" -gt 0 ]; }; then
  # between failure windows: wait until every failure seen is handled
  for i in $(seq 60); do [ "$(nfail)" = "$(nhand)" ] && break; sleep 0.5; done
  histo end
  [ "$ENDDUMP" = 1 ] && { jmap -dump:live,format=b,file=$R_/end.hprof $PID > /dev/null 2>&1; log "end dump $(stat -c %s $R_/end.hprof 2>/dev/null)"; }
fi
# end of the attacker's application, victim check
if alive; then
  yarn application -kill $APP > $R_/kill.log 2>&1; log "attacker app killed rc=$? state=$(app_state $APP)"
  sleep 60
  t=$(now)
  HADOOP_USER_NAME=victim timeout 180 yarn jar $DSJ org.apache.hadoop.yarn.applications.distributedshell.Client -jar $DSJ -shell_command "echo ok" -num_containers 1 > $R_/victim.log 2>&1
  VRC=$?; log "victim check rc=$VRC in $(( $(now) - t )) ms: $(grep -o -E 'Application completed successfully|Application failed to complete successfully|Application did not finish' $R_/victim.log | head -1)"
  alive && histo after-victim
else
  log "NM not alive: $(cat $R_/nm.exit 2>/dev/null)"; yarn application -kill $APP > $R_/kill.log 2>&1
fi
if alive; then VICTIM=alive; else VICTIM=exited; fi
log "victim NM=$VICTIM $(cat $R_/nm.exit 2>/dev/null); app $APP final=$(app_state $APP); jmx $(grep jmx $R_/probe.log | tail -1 | cut -d' ' -f3-)"
kill $PROBE $SAMP $JST 2>/dev/null
kill $SUBPID 2>/dev/null
yarn --daemon stop resourcemanager; hdfs --daemon stop datanode; hdfs --daemon stop namenode
kill $PID 2>/dev/null; sleep 5; kill -9 $PID 2>/dev/null
# containers are session leaders under the DefaultContainerExecutor: kill their sessions
for q in $(ps -ww -u $ME -o pid=,args= | awk -v c="$R_/" '(index($0,c) || /b13-container\.sh/ || /mkfiles\.py/) && !/awk/ && !/run\.sh/ {print $1}'); do
  s=$(ps -o sid= -p $q 2>/dev/null | tr -d ' '); [ -n "$s" ] && [ "$s" != "$$" ] && kill -9 -- -$s 2>/dev/null; kill -9 $q 2>/dev/null; done
sleep 1
{ echo "victim NM=$VICTIM"; echo "nm.exit: $(cat $R_/nm.exit 2>/dev/null)"
  echo "--- first OutOfMemoryError in NM log (with 40 lines)"; grep -n -m1 -B3 -A40 'OutOfMemoryError' $L | cut -c1-400
  echo "--- markers"; grep -n -E 'OutOfMemoryError|FATAL|Halting|SHUTDOWN_MSG|Error in dispatcher|Caught exception in thread|Container launch failed|transitioned from RUNNING to|Relaunching Container' $L | cut -c1-260 | head -80
  echo "--- OOM count by thread"; grep -E 'OutOfMemoryError' $L | grep -o '\[[^]]*\]' | sort | uniq -c | sort -rn | head
  echo "--- nm.out (non-ulimit lines)"; grep -v -E '^(ulimit|core file|data seg|scheduling|file size|pending|max |open files|pipe|POSIX|real-time|stack|cpu time|virtual|file locks)' $R_/nm.out | head -30
  echo "--- dumps"; ls -la $R_/*.hprof 2>/dev/null
  echo "--- dmesg oom"; sudo -n dmesg -T 2>/dev/null | tail -n +$(( $(cat $R_/dmesg.start 2>/dev/null || echo 0) + 1 )) | grep -i -E 'oom|killed process' | tail -5
} > $R_/endpoint.txt 2>&1
# files: count once per container, then delete the made files (timed)
for d in $R_/nm-logs/$APP/container_*; do echo "$(basename $d) files=$(ls -f $d | wc -l)"; done > $R_/files-count.txt 2>/dev/null
t=$(now); find "${R_:?}/nm-logs" -mindepth 3 -maxdepth 3 -name 'stderr.STDERR.*' -delete; log "deleted the made files in $(( $(now) - t )) ms"
# dumps are analysed and deleted by harness/analyzer.sh (note N4), not inline
for d in $R_/*.hprof; do [ -e "$d" ] && touch "$d.ready" && log "queued $(basename $d) for the analyzer"; done
rm -rf -- "${R_:?}/nm-local" "${R_:?}/dn" "${R_:?}/nn" "${R_:?}/tmp"
log "done; leftover processes: $(ps -ww -u $ME -o pid=,args= | awk -v c="$R_/" '(index($0,c) || /b13-container\.sh/ || /mkfiles\.py/) && !/awk/ && !/run\.sh/' | grep -c .)"
