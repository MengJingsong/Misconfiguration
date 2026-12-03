#!/bin/bash
# Stage-4 cluster tier for o53 (B3a-B3e + A5/A6). Logs every command; stops at the first failed bring-up check.
# SUPPLEMENTARY (after run 1, not used for any row): N=100 job, top of every AM histogram saved; daemons restarted on run-1 data.
set -uo pipefail
R=/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$R/hadoop/bin:$R/hadoop/sbin:/usr/bin:/bin
export HADOOP_HOME=$R/hadoop HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/logs/daemons HADOOP_PID_DIR=$R/pids
L_=$R/logs/supp; mkdir -p $L_ $HADOOP_LOG_DIR $HADOOP_PID_DIR
JT=$R/hadoop/share/hadoop/mapreduce/hadoop-mapreduce-client-jobclient-3.4.2-tests.jar
STG=/tmp/hadoop-yarn/staging/$USER/.staging
ts() { date '+%F %T %Z'; }
log() { echo "[$(ts)] $*"; }
run() { log "+ $*"; "$@"; local rc=$?; log "rc=$rc"; return $rc; }
die() { log "FATAL: $*"; teardown; exit 1; }

prop() { echo "<property><name>$1</name><value>$2</value></property>"; }
setup() {
  ulimit -n 65536; log "ulimit -n $(ulimit -n)"
  [ -d $R/hadoop ] || run cp -a /mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2 $R/hadoop || die copy
  rm -rf $R/conf; cp -r $R/hadoop/etc/hadoop $R/conf
  { echo '<configuration>'; prop fs.defaultFS hdfs://localhost:9000; prop hadoop.tmp.dir $R/tmp; echo '</configuration>'; } > $R/conf/core-site.xml
  { echo '<configuration>'; prop dfs.replication 1; prop dfs.namenode.name.dir $R/nn; prop dfs.datanode.data.dir $R/dn; echo '</configuration>'; } > $R/conf/hdfs-site.xml
  { echo '<configuration>'; prop yarn.nodemanager.aux-services mapreduce_shuffle
    prop yarn.nodemanager.resource.memory-mb 8192; prop yarn.scheduler.maximum-allocation-mb 8192
    prop yarn.nodemanager.local-dirs $R/nm-local; prop yarn.nodemanager.log-dirs $R/nm-logs
    prop yarn.nodemanager.vmem-check-enabled false; prop yarn.nodemanager.delete.debug-delay-sec 600; echo '</configuration>'; } > $R/conf/yarn-site.xml
  { echo '<configuration>'; prop mapreduce.framework.name yarn; prop mapreduce.am.max-attempts 1
    prop yarn.app.mapreduce.am.env HADOOP_MAPRED_HOME=$R/hadoop; prop mapreduce.map.env HADOOP_MAPRED_HOME=$R/hadoop
    prop mapreduce.reduce.env HADOOP_MAPRED_HOME=$R/hadoop; echo '</configuration>'; } > $R/conf/mapred-site.xml
  printf 'export JAVA_HOME=%s\nexport HADOOP_LOG_DIR=%s\nexport HADOOP_PID_DIR=%s\n' $JAVA_HOME $HADOOP_LOG_DIR $HADOOP_PID_DIR >> $R/conf/hadoop-env.sh
  cp $R/conf/*-site.xml $L_/ 2>/dev/null
  run hdfs namenode -format -nonInteractive > $L_/format.log 2>&1 || die format
  run hdfs --daemon start namenode; run hdfs --daemon start datanode
  run yarn --daemon start resourcemanager; run yarn --daemon start nodemanager
  sleep 5
  jps -l > $L_/jps-start.txt; cat $L_/jps-start.txt
  for c in namenode.NameNode datanode.DataNode resourcemanager.ResourceManager nodemanager.NodeManager; do
    grep -q "$c\$" $L_/jps-start.txt || die "daemon $c not up"
  done
  run timeout 120 hdfs dfsadmin -safemode wait || die safemode
  local t=0
  until yarn node -list 2>/dev/null | grep -qw RUNNING; do t=$((t+5)); [ $t -ge 120 ] && die "NM not registered"; sleep 5; done
  yarn node -list 2>/dev/null
  run hdfs dfs -mkdir -p /user/$USER || die mkdir
}

amsyslog() { ls $R/nm-logs/$1/container_*_000001/syslog 2>/dev/null | head -1; }

# run_arm NAME N L(or 'default') XMX TIMEOUT_S
run_arm() {
  local A=$1 N=$2 L=$3 X=$4 TO=$5
  log "=== arm $A N=$N L=$L Xmx=$X timeout=${TO}s"
  local LD=(); [ "$L" != default ] && LD=(-Dmapreduce.job.split.metainfo.maxsize=$L)
  local start=$(date +%s)
  HADOOP_CLIENT_OPTS=-Xmx2g setsid yarn jar $JT sleep "${LD[@]}" -Dmapreduce.task.files.preserve.failedtasks=true \
    "-Dyarn.app.mapreduce.am.command-opts=-Xmx$X -verbose:gc -XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:<LOG_DIR>/gc.log" \
    -Dyarn.app.mapreduce.am.resource.mb=3072 -m $N -r 0 -mt 1 -rt 1 > $L_/$A-client.log 2>&1 &
  local CP=$!; log "client pid $CP: yarn jar \$JT sleep ${LD[*]} -Dmapreduce.task.files.preserve.failedtasks=true -Dyarn.app.mapreduce.am.command-opts='-Xmx$X -verbose:gc ...' -Dyarn.app.mapreduce.am.resource.mb=3072 -m $N -r 0 -mt 1 -rt 1"
  local APP="" PID="" t
  while [ -z "$APP" ]; do
    APP=$(grep -o 'Submitted application application_[0-9_]*' $L_/$A-client.log | awk '{print $3}')
    kill -0 $CP 2>/dev/null || break; [ $(( $(date +%s) - start )) -ge 300 ] && break; sleep 0.5
  done
  [ -z "$APP" ] && { log "no application id"; kill $CP 2>/dev/null; return 1; }
  local JOB=${APP/application/job}; log "app $APP"
  local k=0
  while [ -z "$PID" ]; do
    PID=$(jps -l | awk '/MRAppMaster/{print $1}' | head -1)
    [ -n "$PID" ] && break
    k=$((k+1)); [ $((k % 30)) = 0 ] && yarn application -status $APP 2>/dev/null | grep -qE 'Final-State : (FAILED|KILLED|SUCCEEDED)' && break
    [ $(( $(date +%s) - start )) -ge $TO ] && break; sleep 0.1
  done
  log "AM pid ${PID:-none}"
  ( sleep 1; { echo "metalen $(hdfs dfs -stat %b $STG/$JOB/job.splitmetainfo 2>&1)"; echo "splitlen $(hdfs dfs -stat %b $STG/$JOB/job.split 2>&1)"
      echo "jobxml $(hdfs dfs -cat $STG/$JOB/job.xml 2>/dev/null | python3 -I -c 'import sys,re; s=sys.stdin.read(); m=re.search(r"<name>mapreduce.job.split.metainfo.maxsize</name><value>([^<]*)</value>", s); print(m.group(1) if m else "ABSENT")')"; } > $L_/$A-staging.txt ) &
  local SP=$!
  echo "# epoch sample TSMI MTI MTAI TOTAL" > $L_/$A-am.log
  local i=0 R_DONE=0 NS_T="" KILLED=0
  while [ -n "$PID" ] && kill -0 $PID 2>/dev/null; do
    i=$((i+1))
    timeout 60 jcmd $PID GC.class_histogram > $L_/.h 2>&1
    { echo "## sample $i $(date +%s)"; sed -n '1,12p' $L_/.h; grep '^Total' $L_/.h; } >> $L_/$A-histo-top.txt
    local now=$(date +%s)
    python3 -I - $L_/.h $now $i >> $L_/$A-am.log <<'PY'
import sys
c={'org.apache.hadoop.mapreduce.split.JobSplit$TaskSplitMetaInfo':0,'org.apache.hadoop.mapreduce.v2.app.job.impl.MapTaskImpl':0,'org.apache.hadoop.mapred.MapTaskAttemptImpl':0}
tot=None
for l in open(sys.argv[1]):
    f=l.split()
    if len(f)>=4 and f[0].endswith(':') and f[3] in c: c[f[3]]=int(f[1])
    if len(f)>=3 and f[0]=='Total': tot=int(f[2])
if tot is not None:
    v=list(c.values()); print(sys.argv[2], sys.argv[3], v[0], v[1], v[2], tot)
PY
    grep -E 'JobSplit\$TaskSplitMetaInfo$|MapTaskImpl$|MapTaskAttemptImpl$|^Total' $L_/.h | sed "s/^/$now $i /" >> $L_/$A-histo-raw.txt
    local SL=$(amsyslog $APP)
    if [ -z "$NS_T" ] && [ -n "$SL" ] && grep -q 'Number of splits' $SL; then NS_T=$now; log "Number of splits seen (sample $i)"; fi
    local last=$(tail -1 $L_/$A-am.log)
    if [ $R_DONE = 0 ] && [ -n "$NS_T" ]; then
      set -- $last
      if [ "$#" = 6 ] && [ "$2" = $i ] && [ "$4" -eq $N ] && [ "$5" -ge $N ]; then
        R_DONE=1; echo "R $last" >> $L_/$A-am.log; log "R sample $i: $last"; continue
      elif [ $((now - NS_T)) -ge 120 ]; then
        R_DONE=1; echo "R_FLAGGED $last" >> $L_/$A-am.log; log "R flagged (120 s): $last"; continue
      fi
    fi
    if [ $R_DONE = 1 ]; then
      log "final sample taken; killing $APP"; run timeout 120 yarn application -kill $APP > $L_/$A-kill.log 2>&1; KILLED=1; break
    fi
    if [ $(( now - start )) -ge $TO ]; then
      log "TIMEOUT ${TO}s; killing $APP"; echo "TIMEOUT" >> $L_/$A-am.log; run timeout 120 yarn application -kill $APP > $L_/$A-kill.log 2>&1; KILLED=1; break
    fi
  done
  log "sampler done after $i samples (AM alive: $(kill -0 ${PID:-0} 2>/dev/null && echo yes || echo no))"
  # wait for AM and client to exit (bounded)
  for t in $(seq 1 120); do kill -0 ${PID:-0} 2>/dev/null || break; sleep 1; done
  kill -0 ${PID:-0} 2>/dev/null && { log "AM still alive after 120 s; kill -9"; kill -9 $PID; }
  for t in $(seq 1 120); do kill -0 $CP 2>/dev/null || break; sleep 1; done
  kill -0 $CP 2>/dev/null && { log "client still alive; kill"; kill $CP; }
  wait $CP; log "client rc=$?"; wait $SP 2>/dev/null
  for t in $(seq 1 120); do jps | grep -q YarnChild || break; sleep 1; done
  jps | grep YarnChild && log "WARNING YarnChild left"
  timeout 120 yarn application -status $APP > $L_/$A-appstatus.txt 2>&1
  grep -E 'Final-State|State :|Diagnostics' -A0 $L_/$A-appstatus.txt
  cat $L_/$A-staging.txt
  mkdir -p $L_/$A-nmlogs; cp -r $R/nm-logs/$APP $L_/$A-nmlogs/ 2>/dev/null
  # keep only the AM container fully; drop task containers' logs beyond 3
  ls -d $L_/$A-nmlogs/$APP/container_* 2>/dev/null | grep -v '_000001$' | tail -n +4 | xargs -r rm -rf
  local SL=$(ls $L_/$A-nmlogs/$APP/container_*_000001/syslog 2>/dev/null | head -1)
  log "AM syslog: $(grep -c 'Number of splits' $SL 2>/dev/null) x 'Number of splits', $(grep -c 'Split metadata size exceeded' $SL 2>/dev/null) x 'Split metadata size exceeded', $(grep -ci 'OutOfMemoryError' $L_/$A-nmlogs/$APP/*_000001/* 2>/dev/null | awk -F: '{s+=$2} END{print s+0}') x OOM"
  run timeout 120 hdfs dfs -rm -r -skipTrash $STG/$JOB > /dev/null 2>&1
  log "=== arm $A done ($(( $(date +%s) - start )) s)"
}

teardown() {
  log "teardown"
  for a in $(yarn application -list 2>/dev/null | awk '/^application_/{print $1}'); do run yarn application -kill $a; done
  yarn --daemon stop nodemanager; yarn --daemon stop resourcemanager
  hdfs --daemon stop datanode; hdfs --daemon stop namenode
  sleep 3
  ps -eo pid,cmd | grep -E "[N]ameNode|[D]ataNode|[R]esourceManager|[N]odeManager|[M]RAppMaster|[Y]arnChild" | grep "$R" > $L_/leftover-after-stop.txt
  cat $L_/leftover-after-stop.txt
  awk '{print $1}' $L_/leftover-after-stop.txt | xargs -r kill -9
  log "teardown done"
}

log "supp start"
ulimit -n 65536
run hdfs --daemon start namenode; run hdfs --daemon start datanode
run yarn --daemon start resourcemanager; run yarn --daemon start nodemanager
run timeout 120 hdfs dfsadmin -safemode wait
t=0; until yarn node -list 2>/dev/null | grep -qw RUNNING; do t=$((t+5)); [ $t -ge 120 ] && die "NM not registered"; sleep 5; done
run_arm SB0 100 default 2048m 300
teardown
log "supp end"
