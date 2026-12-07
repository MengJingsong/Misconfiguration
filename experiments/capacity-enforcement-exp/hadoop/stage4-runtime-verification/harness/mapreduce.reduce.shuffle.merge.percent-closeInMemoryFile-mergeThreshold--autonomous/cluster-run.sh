#!/usr/bin/env bash
# Cluster tier (B3 + A5/A6) for order 54 on pc75. Usage: cluster-run.sh <run-dir> [arm ...]
set -uo pipefail
R=${1:?}; shift
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:$PATH
ulimit -n 65536 || ulimit -n 4096
HB=$R/hadoop; C=$R/conf; L=$R/logs/cluster
export HADOOP_HOME=$HB HADOOP_CONF_DIR=$C HADOOP_LOG_DIR=$R/logs/daemons HADOOP_PID_DIR=$R/pids HADOOP_HEAPSIZE_MAX=1g
mkdir -p $L $R/logs/daemons $R/pids
exec > >(tee -a $L/cluster-run.log) 2>&1
log(){ echo "[$(date +'%F %T %Z') $(date +%s%3N)] $*"; }
run(){ log "+ $*"; "$@"; local rc=$?; log "rc=$rc"; return $rc; }
EX=$HB/share/hadoop/mapreduce/hadoop-mapreduce-examples-3.4.2.jar
ARMS=${*:-"P-0.30 P-0.50 P-0.66 P-0.90 F-0.30 F-0.50 F-0.66 F-0.90 C-0.35 C-0.70 B-0.20"}

daemons_down(){
  for d in nodemanager resourcemanager; do $HB/bin/yarn --daemon stop $d; done
  for d in datanode namenode; do $HB/bin/hdfs --daemon stop $d; done
  sleep 3
  for i in $(seq 1 20); do
    left=$(ps -C java -o pid=,args= | grep -F "$R" | awk '{print $1}')
    [ -z "$left" ] && break
    [ $i -ge 10 ] && kill $left 2>/dev/null; sleep 1
  done
  ps -C java -o pid=,args= | grep -F "$R" | awk '{print $1}' | xargs -r kill -9 2>/dev/null
  pkill -f "$R/harness/sampler.sh" 2>/dev/null
  log "teardown: java left with run dir: $(ps -C java -o pid=,args= | grep -cF "$R")"
}
trap 'log "EXIT trap"; daemons_down' EXIT

setup(){
  [ -d $HB ] || cp -a /mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2 $HB
  rm -rf $C; cp -r $HB/etc/hadoop $C
  p(){ echo "<property><name>$1</name><value>$2</value></property>"; }
  { echo '<?xml version="1.0"?><configuration>'; p fs.defaultFS hdfs://localhost:9000; p hadoop.tmp.dir $R/tmp; echo '</configuration>'; } > $C/core-site.xml
  { echo '<?xml version="1.0"?><configuration>'; p dfs.replication 1; p dfs.namenode.name.dir $R/nn; p dfs.datanode.data.dir $R/dn; echo '</configuration>'; } > $C/hdfs-site.xml
  { echo '<?xml version="1.0"?><configuration>'; p yarn.nodemanager.aux-services mapreduce_shuffle; p yarn.nodemanager.aux-services.mapreduce_shuffle.class org.apache.hadoop.mapred.ShuffleHandler
    p yarn.nodemanager.resource.memory-mb 8192; p yarn.nodemanager.resource.cpu-vcores 8; p yarn.nodemanager.local-dirs $R/nm-local; p yarn.nodemanager.log-dirs $R/nm-logs
    p yarn.nodemanager.vmem-check-enabled false; p yarn.nodemanager.delete.debug-delay-sec 3600; echo '</configuration>'; } > $C/yarn-site.xml
  { echo '<?xml version="1.0"?><configuration>'; p mapreduce.framework.name yarn
    for k in yarn.app.mapreduce.am.env mapreduce.map.env mapreduce.reduce.env; do p $k HADOOP_MAPRED_HOME=$HB; done
    p mapreduce.reduce.memory.mb 1024; p mapreduce.map.memory.mb 1024
    p mapreduce.reduce.java.opts "-Xmx384m -Xmn64m -XX:+UseParallelGC -verbose:gc -XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:&lt;LOG_DIR&gt;/gc.log"
    echo '</configuration>'; } > $C/mapred-site.xml
  for pt in 9000 9870 9864 9866 9867 8088 8030 8031 8032 8033 8040 8042 13562; do ss -ltn | grep -q ":$pt " && { log "port $pt busy"; exit 2; }; done
  [ -d $R/nn ] || run $HB/bin/hdfs namenode -format -nonInteractive || exit 2
  run $HB/bin/hdfs --daemon start namenode; run $HB/bin/hdfs --daemon start datanode
  run $HB/bin/yarn --daemon start resourcemanager; run $HB/bin/yarn --daemon start nodemanager
  for d in namenode datanode resourcemanager nodemanager; do
    ps -C java -o args= | grep -F "$R" | grep -q -- "-Dproc_$d " || { log "daemon $d not up"; exit 2; }; done
  run timeout 120 $HB/bin/hdfs dfsadmin -safemode wait || exit 2
  for i in $(seq 1 60); do n=$($HB/bin/yarn node -list 2>/dev/null | grep -c RUNNING); [ "$n" -ge 1 ] && break; sleep 2; done
  log "NM RUNNING count=$n"; [ "$n" -ge 1 ] || exit 2
  $HB/bin/hdfs dfs -test -e /tg/_SUCCESS || run timeout 900 $HB/bin/hadoop jar $EX teragen -Ddfs.blocksize=16777216 -Dmapreduce.job.maps=8 10000000 /tg > $L/teragen.client.log 2>&1 || exit 2
  $HB/bin/hdfs dfs -du -s /tg; $HB/bin/hdfs dfs -ls /tg | tail -3
}

arm(){
  local a=$1 reg=${1%%-*} p=${1#*-} opts=() pp
  case $reg in
    P) opts=(-Dmapreduce.job.reduce.slowstart.completedmaps=0.05 -Dmapreduce.job.running.map.limit=1); pp=$p;;  # + A9 below
    F) opts=(-Dmapreduce.job.reduce.slowstart.completedmaps=1.0); pp=$p;;
    C) opts=(-Dmapreduce.job.reduce.slowstart.completedmaps=1.0 -Dmapreduce.reduce.shuffle.input.buffer.percent=$p); pp=0.66;;
    B) opts=(-Dmapreduce.job.reduce.slowstart.completedmaps=1.0); pp=$p;;
  esac
  opts+=(-Dmapreduce.job.reducer.unconditional-preempt.delay.sec=-1)  # A9 (runbook defect 1)
  $HB/bin/hdfs dfs -rm -r -f -skipTrash '/ts-*' >/dev/null 2>&1
  local S=$L/$a.sampler.txt; rm -f $S
  [ $reg != B ] && { setsid $R/harness/sampler.sh $S 1500 < /dev/null > /dev/null 2>&1 & echo $! > $R/pids/sampler.pid; }
  log "ARM $a start merge.percent=$pp ${opts[*]}"
  timeout 1200 $HB/bin/hadoop jar $EX terasort -Dmapreduce.job.reduces=1 -Dmapreduce.reduce.shuffle.merge.percent=$pp "${opts[@]}" /tg /ts-$a > $L/$a.client.log 2>&1
  local rc=$?; log "ARM $a client rc=$rc"
  local app=$(grep -o 'application_[0-9]*_[0-9]*' $L/$a.client.log | head -1)
  [ $rc -eq 124 ] && [ -n "$app" ] && $HB/bin/yarn application -kill $app
  for i in $(seq 1 60); do pgrep -f "$R/harness/sampler.sh $S" > /dev/null || break; sleep 1; done
  pkill -f "$R/harness/sampler.sh $S" 2>/dev/null
  mkdir -p $L/$a
  for cd in $R/nm-logs/$app/container_*; do
    if grep -qs "MergerManager:" $cd/syslog* || grep -qs "_r_0" $cd/syslog 2>/dev/null; then
      mkdir -p $L/$a/$(basename $cd); cp $cd/{syslog,syslog.shuffle,gc.log,stderr,stdout} $L/$a/$(basename $cd)/ 2>/dev/null; fi
  done
  local job=${app/application/job}
  $HB/bin/hdfs dfs -get "/tmp/hadoop-yarn/staging/history/done_intermediate/*/${job}_conf.xml" $L/$a/ 2>/dev/null
  log "ARM $a app=$app reduce dirs: $(ls $L/$a | tr '\n' ' ')"
  rm -rf $R/nm-local/usercache/*/appcache/$app
}

setup
for a in $ARMS; do arm $a; done
log "ALL ARMS DONE"
