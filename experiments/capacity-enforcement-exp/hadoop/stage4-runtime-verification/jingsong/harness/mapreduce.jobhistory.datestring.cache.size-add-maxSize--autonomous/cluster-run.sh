#!/bin/bash
# Stage-4 cluster tier for o55 (B3a-B3e + A4/A5). Logs every command; stops at the first failed bring-up check.
# Usage: cluster-run.sh   |   cluster-run.sh --teardown-only
set -uo pipefail
R=/mydata/jingsong-s4/mapreduce.jobhistory.datestring.cache.size-add-maxSize-run1
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$R/hadoop/bin:$R/hadoop/sbin:/usr/bin:/bin
export HADOOP_HOME=$R/hadoop HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/logs/daemons HADOOP_PID_DIR=$R/pids
export HADOOP_JOB_HISTORYSERVER_HEAPSIZE=1g HDFS_NAMENODE_OPTS=-Xmx1g
L_=$R/logs/cluster; mkdir -p $L_ $HADOOP_LOG_DIR $HADOOP_PID_DIR
EX=$R/hadoop/share/hadoop/mapreduce/hadoop-mapreduce-examples-3.4.2.jar
JHSPID=$HADOOP_PID_DIR/hadoop-$USER-historyserver.pid
ts() { date '+%F %T %Z'; }
log() { echo "[$(ts)] $*"; }
run() { log "+ $*"; "$@"; local rc=$?; log "rc=$rc"; return $rc; }
die() { log "FATAL: $*"; teardown; exit 1; }
prop() { echo "<property><name>$1</name><value>$2</value></property>"; }

write_mapred() {  # $1 = cap
  { echo '<configuration>'; prop mapreduce.framework.name yarn
    prop mapreduce.jobhistory.done-dir /o55/done; prop mapreduce.jobhistory.intermediate-done-dir /o55/inter
    prop mapreduce.jobhistory.cleaner.enable false
    prop mapreduce.jobhistory.address localhost:10020; prop mapreduce.jobhistory.webapp.address localhost:19888
    prop mapreduce.jobhistory.admin.address localhost:10033
    prop mapreduce.jobhistory.datestring.cache.size $1
    prop mapreduce.am.max-attempts 1
    prop yarn.app.mapreduce.am.env HADOOP_MAPRED_HOME=$R/hadoop; prop mapreduce.map.env HADOOP_MAPRED_HOME=$R/hadoop
    prop mapreduce.reduce.env HADOOP_MAPRED_HOME=$R/hadoop; echo '</configuration>'; } > $R/conf/mapred-site.xml
}

setup() {
  ulimit -n 65536; log "ulimit -n $(ulimit -n)"
  [ -d $R/hadoop ] || run cp -a /mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2 $R/hadoop || die copy
  rm -rf $R/conf; cp -r $R/hadoop/etc/hadoop $R/conf
  { echo '<configuration>'; prop fs.defaultFS hdfs://localhost:9000; prop hadoop.tmp.dir $R/tmp; echo '</configuration>'; } > $R/conf/core-site.xml
  { echo '<configuration>'; prop dfs.replication 1; prop dfs.namenode.name.dir $R/nn; prop dfs.datanode.data.dir $R/dn; echo '</configuration>'; } > $R/conf/hdfs-site.xml
  { echo '<configuration>'; prop yarn.nodemanager.aux-services mapreduce_shuffle
    prop yarn.nodemanager.resource.memory-mb 4096; prop yarn.nodemanager.local-dirs $R/nm-local
    prop yarn.nodemanager.log-dirs $R/nm-logs; prop yarn.nodemanager.vmem-check-enabled false
    echo '</configuration>'; } > $R/conf/yarn-site.xml
  write_mapred 200000
  printf 'export JAVA_HOME=%s\nexport HADOOP_LOG_DIR=%s\nexport HADOOP_PID_DIR=%s\n' $JAVA_HOME $HADOOP_LOG_DIR $HADOOP_PID_DIR >> $R/conf/hadoop-env.sh
  cp $R/conf/*-site.xml $L_/
  run hdfs namenode -format -nonInteractive > $L_/format.log 2>&1 || die format
  run hdfs --daemon start namenode; run hdfs --daemon start datanode
  sleep 5; jps -l > $L_/jps-hdfs.txt; cat $L_/jps-hdfs.txt
  for c in namenode.NameNode datanode.DataNode; do grep -q "$c\$" $L_/jps-hdfs.txt || die "daemon $c not up"; done
  run timeout 120 hdfs dfsadmin -safemode wait || die safemode
  run hdfs dfs -mkdir -p /o55/done /o55/inter /user/$USER || die mkdir
}

jhslog() { ls $HADOOP_LOG_DIR/hadoop-*-historyserver-*.log 2>/dev/null | head -1; }

# start_jhs ARM CAP -> sets JPID, READY_T; returns 1 on failure
start_jhs() {
  local A=$1 C=$2; JPID=""; READY_T=""
  write_mapred $C
  log "arm $A: conf cap = $(hdfs getconf -confKey mapreduce.jobhistory.datestring.cache.size 2>/dev/null)"
  cp $R/conf/mapred-site.xml $L_/mapred-site-$A.xml
  run mapred --daemon start historyserver
  JPID=$(cat $JHSPID 2>/dev/null); log "JHS pid ${JPID:-none}"
  [ -z "$JPID" ] && return 1
  local t0=$(date +%s)
  until grep -q 'Existing job initialization finished' "$(jhslog)" 2>/dev/null; do
    kill -0 $JPID 2>/dev/null || { log "JHS died before ready"; return 1; }
    [ $(( $(date +%s) - t0 )) -ge 1200 ] && { log "JHS ready TIMEOUT (1200 s)"; return 1; }
    sleep 5
  done
  READY_T=$(date +%s); log "arm $A: JHS ready after $(( READY_T - t0 )) s"
  grep -E 'Found [0-9]+ directories to load|Existing job initialization finished|Initializing Existing Jobs' "$(jhslog)" | sed 's/^/  /'
  return 0
}

stop_jhs() {  # $1 = arm
  local A=$1
  run mapred --daemon stop historyserver
  for t in $(seq 1 120); do kill -0 ${JPID:-0} 2>/dev/null || break; sleep 1; done
  kill -0 ${JPID:-0} 2>/dev/null && { log "JHS still alive; kill -9 $JPID"; kill -9 $JPID; }
  local LG=$(jhslog)
  [ -n "$LG" ] && mv "$LG" $R/logs/jhs-$A.log
  for f in $HADOOP_LOG_DIR/hadoop-*-historyserver-*.out*; do [ -e "$f" ] && mv "$f" $R/logs/jhs-$A.${f##*.}; done
  log "arm $A: JHS log -> logs/jhs-$A.log ($(wc -l < $R/logs/jhs-$A.log) lines)"
}

sample() {  # $1 arm, $2 sample index
  local A=$1 i=$2 now
  timeout 120 jcmd $JPID GC.class_histogram > $L_/.h 2>&1
  now=$(date +%s)
  local OU=$(timeout 30 jstat -gc $JPID 2>/dev/null | awk 'NR==1{for(k=1;k<=NF;k++) if($k=="OU") c=k} NR==2{print $c}')
  python3 -I - $L_/.h "$A" $i $now "$OU" >> $L_/samples.txt <<'PY'
import sys
c={'java.util.HashSet':0,'java.util.TreeMap$Entry':0}
tot=None
for l in open(sys.argv[1]):
    f=l.split()
    if len(f)>=4 and f[0].endswith(':') and f[3] in c: c[f[3]]=int(f[1])
    if len(f)>=3 and f[0]=='Total': tot=int(f[2])
print('SAMPLE', sys.argv[2], sys.argv[3], sys.argv[4], 'HashSet=%d' % c['java.util.HashSet'],
      'TreeMapEntry=%d' % c['java.util.TreeMap$Entry'], 'Total=%s' % tot, 'OU_KB=%s' % sys.argv[5])
PY
  grep -E ' java\.util\.HashSet$| java\.util\.TreeMap\$Entry$|^Total' $L_/.h | sed "s/^/$A $i $now /" >> $L_/histo-raw.txt
  head -14 $L_/.h > $L_/histo-top-$A-$i.txt
  tail -1 $L_/samples.txt
}

heap_arm() {  # ARM CAP
  local A=$1 C=$2
  log "=== heap arm $A cap=$C"
  start_jhs $A $C || die "arm $A JHS not ready"
  sleep 60
  sample $A 1; sleep 30; sample $A 2; sleep 30; sample $A 3
  local LG=$(jhslog)
  echo "COUNTS $A cap=$C evictions=$(grep -c 'from the SerialNumberIndex' $LG) found=\"$(grep -o 'Found [0-9]* directories to load' $LG | head -1)\" occupied=\"$(grep -o '[0-9.]*% of cache is occupied' $LG | head -1)\"" | tee -a $L_/counts.txt
  stop_jhs $A
  jps -l | grep -q JobHistoryServer && die "JobHistoryServer still in jps after arm $A"
}

create_dirs() {
  log "=== creating 250000 serial directories"
  local t0=$(date +%s)
  log "+ seq -f '/o55/done/2026/12/03/%06g' 1 250000 | xargs -n 2000 hdfs dfs -mkdir -p"
  timeout 2400 bash -c "seq -f '/o55/done/2026/12/03/%06g' 1 250000 | xargs -n 2000 hdfs dfs -mkdir -p" > $L_/mkdir.log 2>&1
  log "rc=$? after $(( $(date +%s) - t0 )) s"
  hdfs dfs -count /o55/done/2026/12/03 | tee $L_/count-done.txt
  hdfs dfs -ls /o55/done/2026/12/03 2>/dev/null | awk 'NR>1{print $NF}' | sed -n '1p;$p' | tee -a $L_/count-done.txt
}

# step 9: ARM CAP
step9_arm() {
  local A=$1 C=$2
  log "=== step-9 arm $A cap=$C"
  start_jhs $A $C || die "arm $A JHS not ready"
  local RL=$(wc -l < "$(jhslog)")
  log "+ yarn jar \$EX pi 2 10"
  timeout 600 yarn jar $EX pi 2 10 > $L_/$A-pi.log 2>&1; log "pi rc=$?"
  grep -E 'Running job|Job job_.* completed|Estimated value|final status' $L_/$A-pi.log | sed 's/^/  /'
  local JOB=$(grep -o 'Running job: job_[0-9_]*' $L_/$A-pi.log | awk '{print $3}' | head -1)
  log "job ${JOB:-none}; date $(date +%Y/%m/%d); waiting 240 s"
  sleep 240
  local LG=$(jhslog)
  { echo "# $A cap=$C job=$JOB ready-line-count=$RL"
    echo "dropping-after-ready: $(tail -n +$((RL+1)) $LG | grep -c 'from the SerialNumberIndex')"
    tail -n +$((RL+1)) $LG | grep 'from the SerialNumberIndex' | cut -c1-220 | sort | uniq -c | head -5
    echo "move-errors: $(grep -c 'Error while trying to move a job to done' $LG)"
    grep -A4 'Error while trying to move a job to done' $LG | head -12
    echo "--- /o55/inter"; hdfs dfs -ls -R /o55/inter 2>&1
    echo "--- /o55/done/2026/12/03/000000"; hdfs dfs -ls -R /o55/done/2026/12/03/000000 2>&1
    echo "--- /o55/done (other dates)"; hdfs dfs -ls /o55/done 2>&1; hdfs dfs -ls -R /o55/done/2026/12 2>&1 | grep -v '/2026/12/03/[0-9]\{6\}$' | head
  } > $L_/$A-step9.txt 2>&1
  cat $L_/$A-step9.txt
  echo "COUNTS $A cap=$C evictions=$(grep -c 'from the SerialNumberIndex' $LG)" | tee -a $L_/counts.txt
  stop_jhs $A
}

teardown() {
  log "teardown"
  [ -s $JHSPID ] && mapred --daemon stop historyserver
  for a in $(yarn application -list 2>/dev/null | awk '/^application_/{print $1}'); do run yarn application -kill $a; done
  yarn --daemon stop nodemanager; yarn --daemon stop resourcemanager
  hdfs --daemon stop datanode; hdfs --daemon stop namenode
  sleep 5
  ps -eo pid,cmd | grep -E "[N]ameNode|[D]ataNode|[R]esourceManager|[N]odeManager|[M]RAppMaster|[Y]arnChild|[J]obHistoryServer" | grep "$R" > $L_/leftover-after-stop.txt
  cat $L_/leftover-after-stop.txt
  awk '{print $1}' $L_/leftover-after-stop.txt | xargs -r kill -9
  log "teardown done"
}

if [ "${1:-}" = --teardown-only ]; then teardown; exit 0; fi
log "cluster-run start on $(hostname)"
setup
heap_arm B0 200000
create_dirs
heap_arm C1M 1000000
heap_arm C200K 200000
heap_arm C100K 100000
heap_arm C25K 25000
log "=== step 9: starting YARN"
run yarn --daemon start resourcemanager; run yarn --daemon start nodemanager
t=0; until yarn node -list 2>/dev/null | awk -F'\t' 'NR>2 && $2 ~ /^ *RUNNING *$/' | grep -q .; do
  t=$((t+5)); [ $t -ge 180 ] && die "NM not registered"; sleep 5; done
yarn node -list 2>/dev/null
step9_arm S9-C25K 25000
step9_arm S9-C1M 1000000
teardown
log "cluster-run end"
