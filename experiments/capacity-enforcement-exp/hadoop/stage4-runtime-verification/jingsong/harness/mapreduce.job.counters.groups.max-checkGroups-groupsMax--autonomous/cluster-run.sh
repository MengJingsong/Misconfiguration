#!/usr/bin/env bash
# Cluster tier (B3 + A4-A6). Usage: cluster-run.sh <R>
set -u
R=${1:?R}; H=$(cd "$(dirname "$0")" && pwd)
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
D=$R/hadoop; OUT=$R/logs/cluster; mkdir -p $OUT $R/pids $R/logs/daemons $R/probe/classes
log(){ echo "[$(date '+%F %T %Z')] $*"; }
[ -d $D ] || { log "cp -a distribution"; cp -a /mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2 $D; }
export HADOOP_HOME=$D HADOOP_CONF_DIR=$R/conf HADOOP_PID_DIR=$R/pids HADOOP_LOG_DIR=$R/logs/daemons
export PATH=$D/bin:$JAVA_HOME/bin:$PATH
ulimit -n 65536 2>/dev/null || ulimit -n $(ulimit -Hn); log "ulimit -n $(ulimit -n)"
prop(){ echo "  <property><name>$1</name><value>$2</value></property>"; }
site(){ echo '<?xml version="1.0"?>'; echo '<configuration>'; while [ $# -gt 0 ]; do prop "$1" "$2"; shift 2; done; echo '</configuration>'; }
mapred_site(){ # groups.max
  site mapreduce.framework.name yarn \
    yarn.app.mapreduce.am.env HADOOP_MAPRED_HOME=$D mapreduce.map.env HADOOP_MAPRED_HOME=$D mapreduce.reduce.env HADOOP_MAPRED_HOME=$D \
    yarn.app.mapreduce.am.resource.mb 1024 yarn.app.mapreduce.am.command-opts -Xmx768m \
    mapreduce.map.memory.mb 512 mapreduce.map.java.opts -Xmx384m mapreduce.reduce.memory.mb 512 mapreduce.reduce.java.opts -Xmx384m \
    mapreduce.job.counters.max 1000000 mapreduce.job.counters.groups.max $1 > $R/conf/mapred-site.xml
}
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
  site yarn.nodemanager.aux-services mapreduce_shuffle yarn.nodemanager.resource.memory-mb 8192 \
       yarn.scheduler.minimum-allocation-mb 512 yarn.nodemanager.local-dirs $R/nm-local \
       yarn.nodemanager.log-dirs $R/nm-logs yarn.nodemanager.vmem-check-enabled false \
       yarn.nodemanager.delete.debug-delay-sec 3600 > $R/conf/yarn-site.xml
  mapred_site 50
fi
cp $R/conf/*-site.xml $OUT/ 2>/dev/null
PAT='[N]ameNode|[D]ataNode|[R]esourceManager|[N]odeManager|[J]obHistoryServer|[M]RAppMaster|[Y]arnChild'
stop_all(){
  log "stopping daemons"
  rm -f $R/sampler.on
  yarn --daemon stop nodemanager; yarn --daemon stop resourcemanager
  hdfs --daemon stop datanode; hdfs --daemon stop namenode; sleep 3
  ps -eo pid,cmd | grep -E "$PAT" | grep "$R" > $OUT/leftover-after-stop.txt
  if [ -s $OUT/leftover-after-stop.txt ]; then log "leftover:"; cut -c1-150 $OUT/leftover-after-stop.txt; awk '{print $1}' $OUT/leftover-after-stop.txt | xargs -r kill -9; fi
}
trap stop_all EXIT
log "format + start"
hdfs namenode -format -nonInteractive > $OUT/format.log 2>&1
hdfs --daemon start namenode; hdfs --daemon start datanode
timeout 180 hdfs dfsadmin -safemode wait > $OUT/safemode.log 2>&1 || { log "safemode wait failed"; exit 1; }
yarn --daemon start resourcemanager; yarn --daemon start nodemanager
ok=0; for i in $(seq 1 60); do
  if yarn node -list 2>/dev/null | grep -qE '\sRUNNING\s'; then ok=1; break; fi; sleep 2; done
[ $ok = 1 ] || { log "NodeManager not RUNNING after 120 s"; exit 1; }
jps > $OUT/jps-start.txt; log "daemons: $(awk '{print $2}' $OUT/jps-start.txt | sort | tr '\n' ' ')"
log "compile probe"
cp $H/GroupsProbe.java $R/probe/
javac -cp "$(hadoop classpath)" -d $R/probe/classes $R/probe/GroupsProbe.java > $OUT/javac.log 2>&1 && jar cf $R/probe/probe.jar -C $R/probe/classes . || { log "probe compile failed"; cat $OUT/javac.log; exit 1; }
printf '%s\n' 1 2 3 4 5 6 7 8 > $R/probe/in.txt; hdfs dfs -mkdir -p /probe && hdfs dfs -put -f $R/probe/in.txt /probe/in
hdfs dfs -ls /probe/in > $OUT/input-ls.txt
noam(){ for i in $(seq 1 60); do ps -eo cmd | grep -qE '[M]RAppMaster|[Y]arnChild' || return 0; sleep 2; done; return 1; }
sampler(){ # $1 = arm name; bounded 900 s
  local end=$((SECONDS+900)) pid h
  while [ -e $R/sampler.on ] && [ $SECONDS -lt $end ]; do
    pid=$(jps -l 2>/dev/null | awk '/MRAppMaster/{print $1}' | head -1)
    if [ -n "$pid" ]; then
      h=$(timeout 30 jmap -histo:live $pid 2>/dev/null)
      echo "$(date +%s.%N) pid=$pid $(echo "$h" | awk '$4=="org.apache.hadoop.mapreduce.Counters$GenericGroup"{gg=$2;ggb=$3} $4=="org.apache.hadoop.mapreduce.counters.GenericCounter"{gc=$2;gcb=$3} $4=="org.apache.hadoop.mapred.Counters$GenericGroup"{og=$2} /^Total/{tot=$3} END{print "GG="gg+0, "GGB="ggb+0, "GC="gc+0, "GCB="gcb+0, "OLDGG="og+0, "TOTAL="tot+0}')"
      { echo "== $(date +%s.%N) pid=$pid"; echo "$h" | grep -E 'Counters|counters\.|^Total'; } >> $OUT/$1-histo-raw.txt
    fi
    sleep 5
  done; }
run(){ # name siteG G [extra -D ...]
  local n=$1 sg=$2 G=$3; shift 3
  mapred_site $sg; cp $R/conf/mapred-site.xml $OUT/$n-mapred-site.xml
  noam || log "WARN: AM/YarnChild still present before $n"
  touch $R/sampler.on; sampler $n > $OUT/$n-am.log & local SP=$!
  log "RUN $n: site groups.max=$sg probe.groups=$G $*"
  timeout 600 yarn jar $R/probe/probe.jar GroupsProbe -D probe.groups=$G -D mapreduce.map.maxattempts=1 -D mapreduce.reduce.maxattempts=1 \
     -D mapreduce.job.reduce.slowstart.completedmaps=1.0 "$@" /probe/in /probe/out-$n > $OUT/$n-client.log 2>&1
  local rc=$?
  local app=$(grep -o 'application_[0-9]*_[0-9]*' $OUT/$n-client.log | head -1); local job=${app/application_/job_}
  log "RUN $n client rc=$rc app=$app $(grep -E 'completed successfully|failed with state|Job failed' $OUT/$n-client.log | head -1)"
  [ $rc = 124 ] && { log "TIMEOUT: killing $app"; yarn application -kill $app; }
  for i in $(seq 1 60); do yarn application -status $app 2>/dev/null | grep -qE 'State : (FINISHED|FAILED|KILLED)' && break; sleep 2; done
  noam || log "WARN: AM/YarnChild still present after $n"
  sleep 6; rm -f $R/sampler.on; wait $SP
  yarn application -status $app > $OUT/$n-appstatus.txt 2>&1
  mkdir -p $OUT/$n-nmlogs; cp -r $R/nm-logs/$app $OUT/$n-nmlogs/ 2>/dev/null
  local jh=$(hdfs dfs -ls -R /tmp/hadoop-yarn/staging/history 2>/dev/null | awk -v j=$job '$NF ~ j && $NF ~ /\.jhist$/{print $NF}' | head -1)
  [ -n "$jh" ] && hdfs dfs -get $jh $OUT/$n.jhist 2>/dev/null
  echo "$app $job $jh" > $OUT/$n-ids.txt
  hdfs dfs -rm -r -f /probe/out-$n > /dev/null 2>&1
  log "RUN $n final=$(grep -E 'Final-State' $OUT/$n-appstatus.txt | awk '{print $NF}') peakGG=$(sed -n 's/.*pid=[0-9]* GG=\([0-9]*\) .*/\1/p' $OUT/$n-am.log | sort -n | tail -1) samples=$(wc -l < $OUT/$n-am.log) made=$(cat $OUT/$n-nmlogs/$app/*/stderr 2>/dev/null | grep -o 'PROBE made=[0-9]*' | sort | uniq -c | tr '\n' ' ')"
}
run B0    50   0
run G5000 5000 2000
run G500  500  2000
run G50   50   2000
run D     50   2000 -D mapreduce.job.counters.groups.max=5000
cp $R/logs/daemons/*nodemanager*.log $R/logs/daemons/*resourcemanager*.log $OUT/ 2>/dev/null
log "cluster tier done"
