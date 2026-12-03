#!/usr/bin/env bash
# Cluster tier (B3 + A5-A8). Usage: cluster-run.sh <R>
set -u
R=${1:?R}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
D=$R/hadoop; OUT=$R/logs/cluster; mkdir -p $OUT $R/pids $R/logs/daemons
log(){ echo "[$(date '+%F %T %Z')] $*"; }
[ -d $D ] || { log "cp -a distribution"; cp -a /mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2 $D; }
export HADOOP_HOME=$D HADOOP_CONF_DIR=$R/conf HADOOP_PID_DIR=$R/pids HADOOP_LOG_DIR=$R/logs/daemons
export PATH=$D/bin:$JAVA_HOME/bin:$PATH
ulimit -n 65536 2>/dev/null || ulimit -n $(ulimit -Hn); log "ulimit -n $(ulimit -n)"
EX=$D/share/hadoop/mapreduce/hadoop-mapreduce-examples-3.4.2.jar
prop(){ echo "  <property><name>$1</name><value>$2</value></property>"; }
site(){ echo '<?xml version="1.0"?>'; echo '<configuration>'; while [ $# -gt 0 ]; do prop "$1" "$2"; shift 2; done; echo '</configuration>'; }
if [ ! -d $R/conf ]; then
  cp -r $D/etc/hadoop $R/conf
  cat >> $R/conf/hadoop-env.sh <<ENV
export JAVA_HOME=$JAVA_HOME
export HADOOP_HEAPSIZE_MAX=1g
export HADOOP_LOG_DIR=$R/logs/daemons
export HADOOP_PID_DIR=$R/pids
ENV
  site fs.defaultFS hdfs://localhost:9000 hadoop.tmp.dir $R/tmp > $R/conf/core-site.xml
  site dfs.replication 1 dfs.namenode.name.dir $R/nn dfs.datanode.data.dir $R/dn > $R/conf/hdfs-site.xml
  site yarn.nodemanager.aux-services mapreduce_shuffle yarn.nodemanager.local-dirs $R/nm-local \
       yarn.nodemanager.log-dirs $R/nm-logs yarn.nodemanager.resource.memory-mb 8192 \
       yarn.scheduler.minimum-allocation-mb 512 yarn.nodemanager.vmem-check-enabled false \
       yarn.nodemanager.delete.debug-delay-sec 0 > $R/conf/yarn-site.xml
  site mapreduce.framework.name yarn mapreduce.map.memory.mb 1024 mapreduce.reduce.memory.mb 1024 \
       yarn.app.mapreduce.am.resource.mb 1024 mapreduce.map.java.opts -Xmx800m mapreduce.job.ubertask.enable false \
       yarn.app.mapreduce.am.env HADOOP_MAPRED_HOME=$D mapreduce.map.env HADOOP_MAPRED_HOME=$D \
       mapreduce.reduce.env HADOOP_MAPRED_HOME=$D > $R/conf/mapred-site.xml
fi
cp $R/conf/*-site.xml $OUT/ 2>/dev/null
stop_all(){
  log "stopping daemons"
  mapred --daemon stop historyserver; yarn --daemon stop nodemanager; yarn --daemon stop resourcemanager
  hdfs --daemon stop datanode; hdfs --daemon stop namenode; sleep 3
  ps -eo pid,cmd | grep -E '[N]ameNode|[D]ataNode|[R]esourceManager|[N]odeManager|[J]obHistoryServer|[M]RAppMaster|[Y]arnChild' | grep "$R" > $OUT/leftover-after-stop.txt
  if [ -s $OUT/leftover-after-stop.txt ]; then log "leftover:"; cat $OUT/leftover-after-stop.txt; awk '{print $1}' $OUT/leftover-after-stop.txt | xargs -r kill -9; fi
  rm -f $R/sampler.on
}
trap stop_all EXIT
log "format + start"
hdfs namenode -format -nonInteractive > $OUT/format.log 2>&1
hdfs --daemon start namenode; hdfs --daemon start datanode
timeout 180 hdfs dfsadmin -safemode wait > $OUT/safemode.log 2>&1 || { log "safemode wait failed"; exit 1; }
yarn --daemon start resourcemanager; yarn --daemon start nodemanager; mapred --daemon start historyserver
ok=0; for i in $(seq 1 60); do
  if yarn node -list 2>/dev/null | grep -qE '\sRUNNING\s'; then ok=1; break; fi; sleep 2; done
[ $ok = 1 ] || { log "NodeManager not RUNNING after 120 s"; exit 1; }
jps > $OUT/jps-start.txt; log "daemons: $(awk '{print $2}' $OUT/jps-start.txt | sort | tr '\n' ' ')"
log "teragen 20000000 /tg"
timeout 1200 yarn jar $EX teragen 20000000 /tg > $OUT/teragen.log 2>&1; log "teragen rc=$?"
hdfs dfs -du -s /tg > $OUT/tg-du.txt; hdfs fsck /tg -files -blocks > $OUT/tg-fsck.txt 2>&1; cat $OUT/tg-du.txt
sampler(){ while [ -e $R/sampler.on ]; do
  s=$(du -sb --apparent-size $R/nm-local/usercache/$USER/appcache/application_* 2>/dev/null | awk '{s+=$1;n++} END{print s+0, n+0}')
  echo "$(date +%s.%N) $s"; sleep 0.5; done; }
run(){ # name L kill defaults(0/1)
  local n=$1 L=$2 k=$3 def=$4 iv=""
  [ "$def" = 1 ] || iv="-Dmapreduce.job.local-fs.single-disk-limit.check.interval-ms=1000 -Dmapreduce.task.progress-report.interval=1000"
  yarn node -list -all > $OUT/$n-node-before.txt 2>&1
  touch $R/sampler.on; sampler > $OUT/$n-du.log & local SP=$!
  sleep 2
  log "RUN $n: terasort L=$L kill=$k ${iv:+1s-intervals}${iv:-default-intervals}"
  timeout 1200 yarn jar $EX terasort -Dmapreduce.job.reduces=1 -Dmapreduce.job.local-fs.single-disk-limit.bytes=$L \
     -Dmapreduce.job.local-fs.single-disk-limit.check.kill-limit-exceed=$k $iv /tg /ts-$n > $OUT/$n-client.log 2>&1
  local rc=$?; log "RUN $n client rc=$rc; $(grep -E 'completed successfully|failed with state|Job failed' $OUT/$n-client.log | head -2 | tr '\n' ' ')"
  local app=$(grep -o 'application_[0-9]*_[0-9]*' $OUT/$n-client.log | head -1)
  local job=${app/application_/job_}
  [ $rc = 124 ] && { log "timeout: killing $app"; yarn application -kill $app; }
  echo "$app $job" > $OUT/$n-ids.txt
  for i in $(seq 1 360); do ls -d $R/nm-local/usercache/$USER/appcache/$app >/dev/null 2>&1 || break; sleep 0.5; done
  log "RUN $n appDir gone? $(ls -d $R/nm-local/usercache/$USER/appcache/$app 2>/dev/null || echo yes)"
  sleep 2; rm -f $R/sampler.on; wait $SP
  yarn application -status $app > $OUT/$n-appstatus.txt 2>&1
  mapred job -status $job > $OUT/$n-jobstatus.txt 2>&1
  for ty in MAP REDUCE; do for st in failed killed completed; do
    echo "== $ty $st"; mapred job -list-attempt-ids $job $ty $st 2>&1; done; done > $OUT/$n-attempts.txt
  yarn node -list -all > $OUT/$n-node-after.txt 2>&1
  mkdir -p $OUT/$n-nmlogs; cp -r $R/nm-logs/$app $OUT/$n-nmlogs/ 2>/dev/null
  hdfs dfs -rm -r -skipTrash /ts-$n > /dev/null 2>&1
  log "RUN $n peak=$(awk 'BEGIN{m=0} $2>m{m=$2} END{print m}' $OUT/$n-du.log) scratch-lines=$(grep -r 'local scratch dir' $OUT/$n-nmlogs 2>/dev/null | wc -l)"
}
run C0 -1 true 0
run C1 1073741824 true 0
run C2 536870912 true 0
run C3 536870912 false 0
run C4 536870912 true 1
cp $R/logs/daemons/*nodemanager*.log $R/logs/daemons/*resourcemanager*.log $OUT/ 2>/dev/null
log "cluster tier done"
