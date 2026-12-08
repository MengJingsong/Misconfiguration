#!/bin/bash
# U33 one run on pc72 (U12's run.sh, adapted; U33 case file §2.5). Env:
#   RUN ARM HEAP(2g|4g|8g|16g|def) MODE(normal|r0done) DRV="<SubmitCtx args>"
#   [DUMP=0|1 HISTO=0|N (histogram after every N accepted apps) HOLD=120 ENDHISTO=0|1 CAP=<min> HDIR=<dist copy> REC=0|1
#    SITE_EXTRA="<extra yarn-site property XML>" (I3)  OCC=1|0 (occupier; 0 = none, the probe reads cluster metrics only: A-FIN)
#    LIVEDUMP=0|1 (jmap -dump:live at the end of the hold: CA-done-1)  HOLDHISTO=0|1 (histogram at the start of the hold: CA-done)
#    REPORTS=0|1 (yarn application -status for every crafted app at the end of the hold: I2, I2-ENV)]
set -u
RUN=${RUN:?}; ARM=${ARM:?}; HEAP=${HEAP:?}; MODE=${MODE:-normal}; DRV=${DRV:-}; ST=${ST:-}
DUMP=${DUMP:-0}; HISTO=${HISTO:-0}; HOLD=${HOLD:-120}; ENDHISTO=${ENDHISTO:-0}; CAP=${CAP:-15}; REC=${REC:-0}
SITE_EXTRA=${SITE_EXTRA:-}; OCC=${OCC:-1}; LIVEDUMP=${LIVEDUMP:-0}; HOLDHISTO=${HOLDHISTO:-0}; REPORTS=${REPORTS:-0}
BASE=/mydata/jingsong-oom/U33; HD=${HDIR:-$BASE/hadoop}; HN=$BASE/harness
J8=/usr/lib/jvm/java-8-openjdk-amd64
H=$(hostname -f); ME=$(id -un)
R=$BASE/runs/$RUN
[ -e "$R" ] && { echo "run dir $R exists"; exit 2; }
mkdir -p $R/{conf,logs,pids,tmp,nm-local,nm-logs,staging}
cp -r $HD/etc/hadoop/. $R/conf/
export JAVA_HOME=$J8 HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/logs HADOOP_PID_DIR=$R/pids
export PATH=$HD/bin:$J8/bin:/usr/bin:/bin
unset HADOOP_HEAPSIZE_MAX YARN_RESOURCEMANAGER_HEAPSIZE YARN_RESOURCEMANAGER_OPTS HADOOP_OPTS HADOOP_USER_NAME
now() { date +%s%3N; }
log() { echo "$(now) $*" | tee -a $R/run.log; }

cat > $R/conf/core-site.xml <<EOF
<?xml version="1.0"?>
<configuration>
<property><name>hadoop.tmp.dir</name><value>$R/tmp</value></property>
</configuration>
EOF
cat > $R/conf/yarn-site.xml <<EOF
<?xml version="1.0"?>
<configuration>
<property><name>yarn.resourcemanager.hostname</name><value>$H</value></property>
<property><name>yarn.nodemanager.local-dirs</name><value>$R/nm-local</value></property>
<property><name>yarn.nodemanager.log-dirs</name><value>$R/nm-logs</value></property>
$( [ "$REC" = 1 ] && echo "<property><name>yarn.resourcemanager.recovery.enabled</name><value>true</value></property>" )
$SITE_EXTRA
</configuration>
EOF
diff -r $HD/etc/hadoop $R/conf > $R/conf-diff.txt
log "RUN=$RUN ARM=$ARM HEAP=$HEAP MODE=$MODE DRV='$DRV' DUMP=$DUMP HISTO=$HISTO HOLD=$HOLD ENDHISTO=$ENDHISTO CAP=$CAP REC=$REC OCC=$OCC LIVEDUMP=$LIVEDUMP HOLDHISTO=$HOLDHISTO SITE_EXTRA='$SITE_EXTRA' HD=$HD"

CP=$(yarn classpath)
RMLOG() { echo $R/logs/hadoop-$ME-resourcemanager-rm$1.log; }

start_rm() {  # $1 = tag
  local tag=$1 instr="-Xloggc:$R/gc-rm$1.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime"
  [ "$DUMP" = 1 ] && [ "$tag" = 1 ] && instr="$instr -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$R/"
  local heapenv=""; [ "$HEAP" != def ] && heapenv="YARN_RESOURCEMANAGER_HEAPSIZE=$HEAP"
  env $heapenv YARN_RESOURCEMANAGER_OPTS="$instr" HADOOP_ROOT_LOGGER=INFO,RFA \
    HADOOP_LOGFILE=hadoop-$ME-resourcemanager-rm$tag.log \
    setsid bash -c "yarn resourcemanager > $R/rm$tag.out 2>&1; echo \"exit=\$? \$(date +%s%3N)\" > $R/rm$tag.exit" \
    < /dev/null > /dev/null 2>&1 &
  RMPID=""
  for i in $(seq 60); do
    RMPID=$(ps -ww -u $ME -o pid=,args= | awk -v c="log.dir=$R/logs" '/proc_resourcemanager/ && index($0,c) && !/awk/ {print $1}' | head -1)
    [ -n "$RMPID" ] && break; sleep 0.5; done
  local t0=$(now) up=no
  for i in $(seq 120); do
    ss -ltn | grep -q ":8032 " && curl -sf -m 2 "http://$H:8088/ws/v1/cluster/info" > /dev/null && { up=yes; break; }
    [ -e $R/rm$tag.exit ] && break; sleep 0.5; done
  RMUP_MS=$(( $(now) - t0 ))
  log "rm$tag pid=$RMPID up=$up in $RMUP_MS ms"
}
wait_nodes() {
  local t0=$(now) n=""
  for i in $(seq $(( $1 * 2 ))); do
    n=$(curl -s -m 2 "http://$H:8088/ws/v1/cluster/metrics" | python3 -I -c 'import json,sys; print(json.load(sys.stdin)["clusterMetrics"]["activeNodes"])' 2>/dev/null)
    [ "$n" = 1 ] && { log "active NMs = 1 after $(( $(now) - t0 )) ms"; return 0; }
    sleep 0.5; done
  log "active NMs != 1 after $1 s (last '$n')"; return 1
}
histo() { jcmd $PID GC.class_histogram > $R/histo-$1.txt 2>&1; log "histogram $1: $(awk '/^Total/{print $3}' $R/histo-$1.txt) B"; }
stop_pid() {  # graceful then forced
  local p=$1; kill $p 2>/dev/null
  for i in $(seq 30); do [ -e /proc/$p ] || return 0; sleep 1; done
  log "pid $p still up after SIGTERM + 30 s: SIGKILL"; kill -9 $p 2>/dev/null; sleep 1
}

start_rm 1
PID=$RMPID; echo $PID > $R/victim.pid
[ -n "$PID" ] || { log "ABORT: RM pid not found"; pkill -f "log.dir=$R/logs"; exit 4; }
YARN_NODEMANAGER_HEAPSIZE=1g yarn --daemon start nodemanager
wait_nodes 90 || log "WARN no NM"
sudo -n dmesg | wc -l > $R/dmesg.start
jcmd $PID VM.flags > $R/vmflags.txt 2>&1
tr '\0' ' ' < /proc/$PID/cmdline > $R/cmdline.txt
CG=$(cut -d: -f3 /proc/$PID/cgroup)
{ echo "cgroup $CG"; echo "memory.max $(cat /sys/fs/cgroup$CG/memory.max 2>&1)"; echo "memory.swap.max $(cat /sys/fs/cgroup$CG/memory.swap.max 2>&1)";
  /usr/sbin/swapon --show; free -m; uname -r; java -version 2>&1; nproc; } > $R/env.txt 2>&1
curl -s "http://$H:8088/conf" > $R/rm-conf.xml
python3 -I - $R/rm-conf.xml > $R/getconf.txt <<'EOF'
import sys, xml.etree.ElementTree as ET
keys = """ipc.maximum.data.length yarn.resourcemanager.client.thread-count yarn.scheduler.capacity.maximum-applications
yarn.scheduler.capacity.maximum-am-resource-percent yarn.resourcemanager.max-completed-applications
yarn.resourcemanager.delegation-token.max-conf-size-bytes yarn.scheduler.minimum-allocation-mb yarn.scheduler.maximum-allocation-mb
yarn.nodemanager.resource.memory-mb yarn.nodemanager.resource.detect-hardware-capabilities yarn.resourcemanager.am.max-attempts
yarn.am.liveness-monitor.expiry-interval-ms yarn.resourcemanager.recovery.enabled yarn.resourcemanager.store.class yarn.acl.enable
hadoop.security.authentication yarn.federation.enabled yarn.system-metrics-publisher.enabled yarn.timeline-service.enabled
yarn.resourcemanager.scheduler.class mapreduce.job.cache.limit.max-resources mapreduce.job.cache.limit.max-resources-mb
mapreduce.job.cache.limit.max-single-resource-mb fs.defaultFS yarn.resourcemanager.fs.state-store.uri""".split()
c = {p.findtext("name"): (p.findtext("value"), p.findtext("source")) for p in ET.parse(sys.argv[1]).getroot().iter("property")}
for k in keys: print(f"{k}={c.get(k, ('<unset>',''))[0]}   [{c.get(k, ('',''))[1]}]")
EOF
curl -s "http://$H:8088/ws/v1/cluster/nodes" > $R/nodes.json
log "victim pid $PID"

# occupier (alice): holds the queue's AM share (§2.5); none in A-FIN (OCC=0)
if [ "$OCC" = 1 ]; then
  OCMD="$J8/bin/java -Xmx256m -cp $HN/classes:$CP OccupierAM 1><LOG_DIR>/stdout 2><LOG_DIR>/stderr"
  HADOOP_USER_NAME=alice java -Xmx256m -cp $HN/classes:$CP SubmitCtx --occupier --am-cmd "$OCMD" --out $R/occupier.id >> $R/occupier-submit.log 2>&1
  log "occupier: $(grep occupier $R/occupier-submit.log | tail -1)"
  PROBEARG=$R/occupier.id
else
  log "no occupier (OCC=0)"; PROBEARG=-
fi
curl -s "http://$H:8088/ws/v1/cluster/scheduler" > $R/scheduler-before.json

python3 -I $HN/sampler.py $PID $H $(RMLOG 1) $R/rm1.out $R/oom.flag > $R/sampler.log 2> $R/sampler.err &
SAMP=$!
jstat -gc -t $PID 1000 > $R/jstat.log 2>&1 &
JST=$!
echo "$(now) $(jcmd $PID VM.uptime 2>/dev/null | tail -1)" > $R/jvm-uptime-at.txt
HADOOP_USER_NAME=victim java -Xmx256m -cp $HN/classes:$CP RmProbe $PROBEARG > $R/probe.log 2> $R/probe.err &
PROBE=$!
log "sampler $SAMP jstat $JST probe $PROBE"
histo before
log "baseline 30 s"; sleep 30

watch_driver() {
  local DPID=$1 t0=$(now); DEND=done
  log "driver pid $DPID start"
  while kill -0 $DPID 2>/dev/null; do
    if ! [ -e /proc/$PID ]; then log "RM exited during driver: $(cat $R/rm1.exit 2>/dev/null)"; DEND=rm_exit
      for i in $(seq 15); do kill -0 $DPID 2>/dev/null || break; sleep 1; done; kill $DPID 2>/dev/null; break; fi
    if [ $(( $(now) - t0 )) -gt $(( CAP * 60000 )) ]; then log "CAP $CAP min reached: driver stopped"; DEND=cap; kill $DPID; break; fi
    sleep 1; done
  wait $DPID 2>/dev/null
  log "driver end: $(grep -E 'ENDPOINT|DONE' $R/driver.log | tail -2 | tr '\n' ' ')"
}
drv() {  # SubmitCtx driver with the endpoint/cap watch
  HADOOP_USER_NAME=mallory java -Xmx4g -cp $HN/classes:$CP SubmitCtx --arm $ARM --flag $R/oom.flag "$@" >> $R/driver.log 2>> $R/driver.err &
  watch_driver $!
}
completed_count() {  # the D2 side: completed applications the RM still lists
  curl -s -m 30 "http://$H:8088/ws/v1/cluster/apps?states=KILLED,FINISHED,FAILED" > $R/apps-completed-$1.json
  python3 -I -c 'import json,sys
d=json.load(open(sys.argv[1])); a=(d.get("apps") or {}).get("app") or []
from collections import Counter; print(len(a), dict(Counter(x["state"] for x in a)))' $R/apps-completed-$1.json 2>&1
}

if [ $MODE = r0done ]; then  # R0-done calibration (§2.5), 8 GiB diagnostic
  drv --payload lr --count 2 --kill --seq-start 1; log "2 x LR16 KILLED; wait 30 s"; sleep 30; histo done-lr2
  for id in $(grep -oE 'app=application_[0-9_]+' $R/driver.log | cut -d= -f2 | sort -u); do
    HADOOP_USER_NAME=mallory yarn application -status $id > $R/read-status-$id.txt 2>&1
    curl -s -m 20 "http://$H:8088/cluster/app/$id" > $R/read-webpage-$id.html
    log "read $id: status rc ok, state $(grep -m1 -E 'State :' $R/read-status-$id.txt | tr -s ' '), web page $(stat -c %s $R/read-webpage-$id.html) B"
  done
  curl -s -m 20 "http://$H:8088/ws/v1/cluster/apps" > $R/read-rest-apps.json; log "read REST apps: $(stat -c %s $R/read-rest-apps.json) B"
  histo after-reads
  drv --payload env --count 2 --kill --seq-start 3; log "2 x ENV16 KILLED; wait 30 s"; sleep 30; histo done-env2
  log "hold 300 s (no time-based release?)"; sleep 300; histo hold300
else
  if [ "$HISTO" != 0 ]; then drv $DRV --hook "jcmd $PID GC.class_histogram > $R/histo-after-\$SEQ.txt 2>&1" --hook-every $HISTO
  else drv $DRV; fi
fi
EP=no
grep -q 'ENDPOINT' $R/driver.log && EP=yes
[ -e $R/oom.flag ] && EP=yes
[ "$DEND" = rm_exit ] && EP=yes
log "endpoint=$EP dend=$DEND flag=$(cat $R/oom.flag 2>/dev/null)"
[ "$HOLDHISTO" = 1 ] && [ -e /proc/$PID ] && histo hold-start
if [ $EP = yes ]; then log "hold 120 s after the endpoint"; sleep 120
else log "hold $HOLD s"; sleep $HOLD; fi
[ "$ENDHISTO" = 1 ] && [ -e /proc/$PID ] && histo end
[ -e /proc/$PID ] && log "completed apps listed at the end of the hold: $(completed_count end)"
if [ "$REPORTS" = 1 ] && [ -e /proc/$PID ]; then
  for id in $(grep -oE 'app=application_[0-9_]+' $R/driver.log | cut -d= -f2 | sort -u); do
    HADOOP_USER_NAME=victim yarn application -status $id 2>/dev/null | grep -E 'Application-Id|Application-Name|User :|Queue :|^\s*State :|Final-State' | tr -s ' \t' ' ' | tr '\n' '|' >> $R/reports-end.txt
    echo >> $R/reports-end.txt; done
  log "reports at the end of the hold: $(grep -c . $R/reports-end.txt) apps, $(grep -c '| State : KILLED|' $R/reports-end.txt) State KILLED, $(grep -c 'Application-Name : u33-' $R/reports-end.txt) with name, $(grep -c 'User : mallory' $R/reports-end.txt) user mallory, $(grep -c 'Queue : root.default' $R/reports-end.txt) queue root.default"
fi
[ "$LIVEDUMP" = 1 ] && [ -e /proc/$PID ] && { jmap -dump:live,format=b,file=$R/live-end.hprof $PID > $R/jmap.out 2>&1; log "live dump at the end of the hold: $(tail -1 $R/jmap.out)"; }
curl -s -m 20 "http://$H:8088/ws/v1/cluster/apps" > $R/apps-end.json
if [ -e /proc/$PID ]; then VICTIM=alive; else VICTIM=exited; fi
log "victim(rm1)=$VICTIM"
# restart check after an endpoint (§2.5): stop rm1 if up, restart once at the same heap
if [ $EP = yes ] || [ "$REC" = 1 ]; then
  [ -e /proc/$PID ] && { log "stopping rm1"; stop_pid $PID; }
  log "rm1.exit: $(cat $R/rm1.exit 2>/dev/null)"
  start_rm 2
  wait_nodes 60 || true
  log "restarted RM (up in $RMUP_MS ms) apps: $(curl -s -m 10 "http://$H:8088/ws/v1/cluster/apps" | head -c 300)"
  if [ "$REC" = 1 ]; then
    t0=$(now)
    while [ $(( $(now) - t0 )) -lt 600000 ]; do [ -e $R/rm2.exit ] && { log "rm2 exited: $(cat $R/rm2.exit)"; break; }; sleep 2; done
    log "arec watch end"
  else sleep 20; fi
fi
kill $PROBE $SAMP $JST 2>/dev/null
yarn --daemon stop nodemanager
for p in $(ps -ww -u $ME -o pid=,args= | awk -v c="log.dir=$R/logs" '/proc_resourcemanager/ && index($0,c) && !/awk/ {print $1}'); do stop_pid $p; done
sleep 3
for p in $(ps -ww -u $ME -o pid=,args= | awk -v c="$R" 'index($0,c) && !/awk/ {print $1}'); do kill -9 $p 2>/dev/null; done
sleep 1
L=$(RMLOG 1)
{ echo "victim(rm1)=$VICTIM endpoint=$EP dend=$DEND"; echo "rm1.exit: $(cat $R/rm1.exit 2>/dev/null)"; echo "flag: $(cat $R/oom.flag 2>/dev/null)"
  echo "--- first OutOfMemoryError in RM log (with 25 lines)"; grep -n -m1 -B2 -A25 'OutOfMemoryError' $L
  echo "--- markers"; grep -n -E 'OutOfMemoryError|FATAL|Error in dispatcher|SHUTDOWN_MSG|Halting|Out of Memory in server|InvalidResourceRequest|Bug in read selector|Exiting with status' $L | cut -c1-300 | head -40
  echo "--- D2 eviction lines (in memory / state store): $(grep -c 'kept in memory met' $L) / $(grep -c 'kept in state store met' $L)"
  grep -m3 'kept in memory met' $L | cut -c1-300
  echo "--- rm1.out (non-ulimit lines)"; grep -v -E '^(ulimit|core file|data seg|scheduling|file size|pending|max |open files|pipe|POSIX|real-time|stack|cpu time|virtual|file locks)' $R/rm1.out | head -30
  for f in $R/rm[2-9].exit; do [ -e $f ] && echo "$(basename $f): $(cat $f)"; done
  echo "--- dumps"; ls -la $R/*.hprof 2>/dev/null
  echo "--- dmesg oom"; sudo -n dmesg -T | tail -n +$(( $(cat $R/dmesg.start) + 1 )) | grep -i -E 'oom|killed process' | tail -5
} > $R/endpoint.txt 2>&1
for d in $R/*.hprof; do
  [ -e "$d" ] || continue
  log "dump analysis $(basename $d) $(stat -c %s $d) B"
  bash $HN/dump-analyze.sh $d $R/dump-analysis.txt && \
    { echo "$(basename $d) $(stat -c %s $d) $(sha256sum $d | cut -c1-16)" >> $R/deleted-dumps.txt; rm -f -- "$d"; }
done
rm -rf -- "${R:?}"/nm-local "${R:?}"/tmp "${R:?}"/staging "${R:?}"/pids
log "done; leftover: $(ps -ww -u $ME -o pid=,args= | awk -v c="$R" 'index($0,c) && !/awk/' | grep -c .)"
