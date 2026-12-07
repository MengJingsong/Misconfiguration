#!/bin/bash
# B10 one run on pc75 (case file §2.5-§2.8). Env:
#   RUN ARM HEAP(512m|1g|2g|3g|3584m|4g|8g|16g|def) MODE(r0|seq|burst|policyW|replay)
#   [PLAN=<PlantJob spec> TAGS=<fetch tags> POSTTAGS=<tags fetched 120 s after> FROM=<fetch log> SKIPLEGIT=1
#    LEGIT=4 REDUCES=32 RW=1 AMMB=4096 AMOPTS=-Xmx3276m HOLD=600 VICTIM=1 KILLSTEP=1 HDIR=<dist copy> WAIT=120]
set -u
RUN=${RUN:?}; ARM=${ARM:?}; HEAP=${HEAP:?}; MODE=${MODE:?}
PLAN=${PLAN:-}; TAGS=${TAGS:-}; POSTTAGS=${POSTTAGS:-}; FROM=${FROM:-}; SKIPLEGIT=${SKIPLEGIT:-}
LEGIT=${LEGIT:-4}; REDUCES=${REDUCES:-32}; RW=${RW:-}; AMMB=${AMMB:-}; AMOPTS=${AMOPTS:-}
HOLD=${HOLD:-600}; VICTIM=${VICTIM:-}; KILLSTEP=${KILLSTEP:-}; WAIT=${WAIT:-120}
BASE=/mydata/jingsong-oom/B10; HD=${HDIR:-$BASE/hadoop}; HN=$BASE/harness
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
  echo '</configuration>'; } > $R/conf/yarn-site.xml
{ echo '<?xml version="1.0"?><configuration>'; p mapreduce.framework.name yarn
  for k in yarn.app.mapreduce.am.env mapreduce.map.env mapreduce.reduce.env; do p $k HADOOP_MAPRED_HOME=$HD; done
  echo '</configuration>'; } > $R/conf/mapred-site.xml
echo 'log4j.logger.org.apache.hadoop.mapred.IndexCache=DEBUG' >> $R/conf/log4j.properties
diff -r $HD/etc/hadoop $R/conf > $R/conf-diff.txt
log "RUN=$RUN ARM=$ARM HEAP=$HEAP MODE=$MODE PLAN='$PLAN' TAGS='$TAGS' POSTTAGS='$POSTTAGS' FROM='$FROM' SKIPLEGIT=$SKIPLEGIT LEGIT=$LEGIT REDUCES=$REDUCES RW=$RW AMMB=$AMMB HOLD=$HOLD VICTIM=$VICTIM VARGS='${VARGS:-}' KILLSTEP=$KILLSTEP HD=$HD"
for w in $(seq 120); do busy=""; for pt in 8020 9870 9864 9866 9867 8088 8030 8031 8032 8033 8040 8042 13562; do ss -ltn | grep -q ":$pt " && busy=$pt; done; [ -z "$busy" ] && break; sleep 1; done
[ -n "$busy" ] && { log "ABORT port $busy busy after 120 s"; exit 2; }

hdfs namenode -format -nonInteractive > $R/format.log 2>&1 || { log "ABORT format"; exit 2; }
HADOOP_HEAPSIZE_MAX=2g hdfs --daemon start namenode
HADOOP_HEAPSIZE_MAX=2g hdfs --daemon start datanode
HADOOP_HEAPSIZE_MAX=2g yarn --daemon start resourcemanager
INSTR="-Xloggc:$R/gc-nm.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime"
case $HEAP in 2g|4g) INSTR="$INSTR -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$R/";; esac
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
log "NM pid $PID; RUNNING nodes=$n; $(grep -m1 'IndexCache created' $R/logs/nm.log | cut -c1-200)"
hdfs dfs -mkdir -p /tmp/hadoop-yarn/staging /user/mallory /user/victim
hdfs dfs -chmod -R 1777 /tmp; hdfs dfs -chown -R mallory /user/mallory; hdfs dfs -chown victim /user/victim
sudo -n dmesg | wc -l > $R/dmesg.start 2>/dev/null
jcmd $PID VM.flags > $R/vmflags.txt 2>&1
tr '\0' ' ' < /proc/$PID/cmdline > $R/cmdline.txt
CG=$(cut -d: -f3 /proc/$PID/cgroup)
{ echo "cgroup $CG"; echo "memory.max $(cat /sys/fs/cgroup$CG/memory.max 2>&1)"; swapon --show; free -m; uname -r; java -version 2>&1; nproc; df -h /mydata; findmnt -no FSTYPE -T /mydata; } > $R/env.txt 2>&1
curl -s "http://$H:8042/conf" > $R/nm-conf.xml
python3 -I - $R/nm-conf.xml > $R/getconf.txt <<'EOF'
import sys, xml.etree.ElementTree as ET
keys = """mapreduce.reduce.shuffle.indexcache.mb mapreduce.shuffle.max.connections mapreduce.shuffle.max.threads
mapreduce.shuffle.pathcache.max-weight mapreduce.shuffle.mapoutput-info.meta.cache.size mapreduce.shuffle.connection-keep-alive.enable
mapreduce.shuffle.port yarn.nodemanager.resource.memory-mb yarn.scheduler.maximum-allocation-mb yarn.nodemanager.vmem-check-enabled
hadoop.security.authentication yarn.acl.enable yarn.nodemanager.aux-services""".split()
c = {p.findtext("name"): (p.findtext("value"), p.findtext("source")) for p in ET.parse(sys.argv[1]).getroot().iter("property")}
for k in keys: print(f"{k}={c.get(k, ('<unset>',''))[0]}   [{c.get(k, ('',''))[1]}]")
EOF
log "victim pid $PID; $(grep -o -E '(MaxHeapSize|MaxNewSize|OldSize|NewSize)=[0-9]*|UseParallelGC' $R/vmflags.txt | tr '\n' ' ')"

# instruments: jstat 100 ms; RSS 200 ms; NM web probe 1 s; RM node state 10 s
jstat -gc -t $PID 100 > $R/jstat.log 2>&1 &
JST=$!
( while [ -e /proc/$PID ]; do echo "$(now) $(awk '/VmRSS/{r=$2} /VmHWM/{h=$2} /Threads/{t=$2} END{print r, h, t}' /proc/$PID/status 2>/dev/null)"; sleep 0.2; done ) > $R/rss.log 2>&1 &
SAMP=$!
( i=0; while true; do t=$(now); c=$(curl -s -o /dev/null -m 5 -w '%{http_code}' "http://$H:8042/ws/v1/node/info"); echo "$t nm $c $(( $(now) - t ))"
  [ $((i % 10)) = 0 ] && echo "$(now) rm $(curl -s -m 5 "http://$H:8088/ws/v1/cluster/nodes" | grep -o '"state":"[A-Z]*"' | head -1)"
  i=$((i+1)); sleep 1; done ) > $R/probe.log 2>&1 &
PROBE=$!
CP=$(hadoop classpath)
histo() { jcmd $PID GC.class_histogram > $R/histo-$1.txt 2>&1
  log "histo $1: [B=$(awk '$4=="[B"{print $2" "$3}' $R/histo-$1.txt) SpillRecord=$(awk '/mapred.SpillRecord$/{print $2}' $R/histo-$1.txt) IndexInformation=$(awk '/IndexCache\$IndexInformation$/{print $2}' $R/histo-$1.txt) Total=$(awk '/^Total/{print $2" "$3}' $R/histo-$1.txt)"; }
alive() { [ -e /proc/$PID ] && ! [ -e $R/nm.exit ]; }
fetch() { log "fetch $*"; HADOOP_USER_NAME=mallory java -Xmx1g -cp $HN/b10.jar:$CP Fetch "$@" --state $R/state --host $H --nmpid $PID --rundir $R >> $R/fetch.log 2>> $R/fetch.err
  log "fetch end: $(grep -E 'BURST RESULT|REPLAY RESULT|WPHASE fill done|END K' $R/fetch.log | tail -2 | cut -d' ' -f2- | tr '\n' ' ')"; }
app_state() { curl -s -m 5 "http://$H:8088/ws/v1/cluster/apps/$1" | python3 -I -c 'import json,sys; print(json.load(sys.stdin)["app"]["state"])' 2>/dev/null; }

SUBARGS="--state $R/state --nmlocal $R/nm-local --legit $LEGIT --reduces $REDUCES --plan ${PLAN:-none}"
[ -n "$RW" ] && SUBARGS="$SUBARGS --rw"
log "submit attacker job"
if [ -n "$AMMB" ]; then
  HADOOP_USER_NAME=mallory timeout 2400 java -Xmx2g -cp $HN/b10.jar:$CP PlantJob submit $SUBARGS --am-mb $AMMB --am-opts "$AMOPTS" > $R/submit.log 2>&1
else
  HADOOP_USER_NAME=mallory timeout 2400 java -Xmx2g -cp $HN/b10.jar:$CP PlantJob submit $SUBARGS > $R/submit.log 2>&1
fi
SRC=$?
APP=$(grep -o 'app=application_[0-9_]*' $R/submit.log | head -1 | cut -d= -f2)
log "submit rc=$SRC app=$APP $(grep -E 'legit maps done|b10-ready' $R/submit.log | cut -d' ' -f2- | tr '\n' ' ')"
AD=$R/nm-local/usercache/mallory/appcache/$APP/output
[ -s $R/state ] || log "INVALID: no state file"
log "planted: $(ls $AD 2>/dev/null | grep -c '_m_9') fabricated dirs; one file: $(f=$(ls -d $AD/*_m_900000_0 2>/dev/null | head -1); [ -n "$f" ] && echo "ls=$(stat -c %s $f/file.out.index) du=$(du -k $f/file.out.index | cut -f1)KiB")"
log "baseline 30 s"; sleep 30
histo base

case $MODE in
r0)
  fetch seq --tags L1
  sleep 5; histo r0a
  fetch seq --tags sel:S1:1
  sleep 5; histo r0b
  fetch seq --tags sel:S256:1
  sleep 5; histo r0c ;;
seq|burst)
  ( sleep 3; jstack $PID > $R/jstack-attack.txt 2>&1 ) &
  fetch $MODE --tags "$TAGS"
  for i in $(seq $WAIT); do alive || break; sleep 1; done
  if alive && [ -n "$POSTTAGS" ]; then fetch seq --tags "$POSTTAGS"; fi
  alive && histo end ;;
policyW)
  fetch policyW
  if alive; then log "hold $HOLD s"; for i in $(seq $HOLD); do alive || break; sleep 1; done; fi
  alive && histo end-hold ;;
replay)
  if [ -n "$SKIPLEGIT" ]; then fetch replay --from $FROM --skip-legit; else fetch replay --from $FROM; fi
  if alive; then log "hold $HOLD s"; for i in $(seq $HOLD); do alive || break; sleep 1; done; fi
  alive && histo end-hold ;;
esac
log "NM alive after load+hold: $(alive && echo yes || echo no)"
# end of the attacker's application: release the holder (kill step: kill it instead)
if [ -n "$KILLSTEP" ] && alive; then
  yarn application -kill $APP > /dev/null 2>&1; log "kill step: attacker app killed; histogram in 300 s"
  for i in $(seq 300); do alive || break; sleep 1; done
  alive && histo kill-300s
else
  touch $AD/b10-release 2>/dev/null
  for i in $(seq 30); do s=$(app_state $APP); case "$s" in FINISHED|FAILED|KILLED) break;; esac; alive || break; sleep 2; done
  yarn application -kill $APP > /dev/null 2>&1
fi
# A2: the victim job runs after the attacker's application has ended (one AM at a time under the default AM limit)
if [ -n "$VICTIM" ] && alive; then
  t=$(now)
  HADOOP_USER_NAME=victim timeout 300 yarn jar $HD/share/hadoop/mapreduce/hadoop-mapreduce-client-jobclient-3.4.2-tests.jar sleep $(echo ${VARGS:--m,2,-r,2,-mt,1000,-rt,1000} | tr , " ") > $R/victim.log 2>&1
  log "victim job rc=$? in $(( $(now) - t )) ms: $(grep -o -E 'Job job_[0-9_]* (completed successfully|failed[^ ]*)' $R/victim.log | tr '\n' ' ')"
fi
log "attacker app $APP state=$(app_state $APP)"
if alive; then VICTIMNM=alive; else VICTIMNM=exited; fi
log "victim NM=$VICTIMNM $(cat $R/nm.exit 2>/dev/null)"
kill $PROBE $SAMP $JST 2>/dev/null
yarn --daemon stop resourcemanager; hdfs --daemon stop datanode; hdfs --daemon stop namenode
kill $PID 2>/dev/null; sleep 5
for q in $(ps -ww -u $ME -o pid=,args= | awk -v c="$R/" 'index($0,c) && !/awk/ && !/run\.sh/ && !/batch\.sh/ {print $1}'); do kill -9 $q 2>/dev/null; done
sleep 1
L=$R/logs/nm.log
{ echo "victim NM=$VICTIMNM"; echo "nm.exit: $(cat $R/nm.exit 2>/dev/null)"
  echo "--- first OutOfMemoryError in NM log (with 30 lines)"; grep -n -m1 -B3 -A30 'OutOfMemoryError' $L
  echo "--- markers"; grep -n -E 'OutOfMemoryError|FATAL|Halting|SHUTDOWN_MSG|Shuffle error|Error in dispatcher|IndexCache created' $L | cut -c1-300 | head -60
  echo "--- OOM count by thread"; grep -E 'OutOfMemoryError' $L | grep -o '\[[^]]*\]' | sort | uniq -c | sort -rn | head
  echo "--- MISS lines"; grep -c 'IndexCache MISS' $L
  echo "--- nm.out (tail)"; tail -20 $R/nm.out
  echo "--- dumps"; ls -la $R/*.hprof 2>/dev/null
  echo "--- dmesg oom"; sudo -n dmesg -T 2>/dev/null | tail -n +$(( $(cat $R/dmesg.start 2>/dev/null || echo 0) + 1 )) | grep -i -E 'oom|killed process' | tail -5
} > $R/endpoint.txt 2>&1
mkdir -p $BASE/dumps
for d in $R/*.hprof; do [ -e "$d" ] && mv $d $BASE/dumps/$RUN.hprof; done
rm -rf $R/nm-local $R/dn $R/nn $R/tmp
log "done; leftover processes: $(ps -ww -u $ME -o pid=,args= | awk -v c="$R/" 'index($0,c) && !/awk/ && !/run\.sh/ && !/batch\.sh/' | grep -c .)"
