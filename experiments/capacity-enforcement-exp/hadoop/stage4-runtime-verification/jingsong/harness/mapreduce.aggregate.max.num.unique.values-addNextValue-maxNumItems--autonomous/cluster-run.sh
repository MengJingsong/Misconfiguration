#!/usr/bin/env bash
# Stage-4 cluster tier (case B3 + A5-A7). Usage: cluster-run.sh <R>
set -uo pipefail
R=${1:?R}; H=$R/harness; HB=$R/hadoop; D=$R/data; C=$R/conf; L=$R/logs/cluster
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HADOOP_HOME=$HB HADOOP_CONF_DIR=$C HADOOP_LOG_DIR=$R/logs/hadoop HADOOP_PID_DIR=$R/pids
export PATH=$HB/bin:$JAVA_HOME/bin:/usr/bin:/bin
mkdir -p $L $HADOOP_LOG_DIR $HADOOP_PID_DIR
ulimit -n 65536
log(){ echo "[$(date '+%F %T %Z') $(date -u +%T)Z $(date +%s%3N)] $*"; }
daemons(){ ps -eo pid,args | awk '$2 ~ /\/java$/ && /-Dproc_(namenode|datanode|resourcemanager|nodemanager)/ {print $1}'; }
tasks(){ ps -eo pid,args | awk -v r="$R" '$2 ~ /\/java$/ && /(YarnChild|MRAppMaster)/ && index($0, r) {print $1}'; }
teardown(){
  log "teardown"
  yarn --daemon stop nodemanager; yarn --daemon stop resourcemanager
  hdfs --daemon stop datanode; hdfs --daemon stop namenode
  for i in $(seq 1 30); do [ -z "$(daemons)$(tasks)" ] && break; sleep 1; done
  t=$(tasks); [ -n "$t" ] && { log "killing leftover tasks $t"; kill $t; sleep 3; }
  ps -eo pid,args | awk -v r="$R" '$2 ~ /\/java$/ && index($0, r)' > $L/leftover-after-stop.txt
  log "after teardown: [$(daemons | wc -l) daemons] leftover lines: $(wc -l < $L/leftover-after-stop.txt)"
}
die(){ log "STOP: $*"; teardown; exit 1; }
waitfor(){ # name pattern secs
  for i in $(seq 1 $3); do ps -eo pid,args | awk -v p="$2" '$2 ~ /\/java$/ && index($0,p){f=1} END{exit !f}' && { log "$1 up"; return 0; }; sleep 1; done
  return 1; }

log "precheck"
busy=$(ss -ltn | awk '{print $4}' | grep -E ':(9000|9870|9864|9866|9867|8088|8030|8031|8032|8033|8040|8042|13562)$')
[ -n "$busy" ] && { log "ports busy: $busy"; exit 1; }
[ -n "$(daemons)" ] && { log "daemons already running"; exit 1; }

log "setup"
[ -d $HB ] || cp -a /mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2 $HB
rm -rf $C; mkdir -p $C $D; cp -r $HB/etc/hadoop/. $C/
p(){ echo "<property><name>$1</name><value>$2</value></property>"; }
{ echo "<configuration>"; p fs.defaultFS hdfs://localhost:9000; p hadoop.tmp.dir $D/tmp; echo "</configuration>"; } > $C/core-site.xml
{ echo "<configuration>"; p dfs.replication 1; p dfs.namenode.name.dir $D/nn; p dfs.datanode.data.dir $D/dn; echo "</configuration>"; } > $C/hdfs-site.xml
{ echo "<configuration>"; p yarn.nodemanager.aux-services mapreduce_shuffle
  p yarn.nodemanager.resource.memory-mb 8192; p yarn.scheduler.maximum-allocation-mb 4096
  p yarn.nodemanager.local-dirs $D/nm-local; p yarn.nodemanager.log-dirs $D/nm-logs
  p yarn.nodemanager.delete.debug-delay-sec 3600; p yarn.nodemanager.vmem-check-enabled false; echo "</configuration>"; } > $C/yarn-site.xml
{ echo "<configuration>"; p mapreduce.framework.name yarn
  p yarn.app.mapreduce.am.env HADOOP_MAPRED_HOME=$HB; p mapreduce.map.env HADOOP_MAPRED_HOME=$HB; p mapreduce.reduce.env HADOOP_MAPRED_HOME=$HB
  echo "</configuration>"; } > $C/mapred-site.xml
cat >> $C/hadoop-env.sh <<EOT
export JAVA_HOME=$JAVA_HOME
export HADOOP_LOG_DIR=$HADOOP_LOG_DIR
export HADOOP_PID_DIR=$HADOOP_PID_DIR
export HADOOP_HEAPSIZE_MAX=1g
EOT
hdfs namenode -format -nonInteractive > $L/format.log 2>&1 || die "format"
log "format ok"
hdfs --daemon start namenode; waitfor namenode -Dproc_namenode 60 || die namenode
hdfs --daemon start datanode; waitfor datanode -Dproc_datanode 60 || die datanode
yarn --daemon start resourcemanager; waitfor rm -Dproc_resourcemanager 60 || die rm
yarn --daemon start nodemanager; waitfor nm -Dproc_nodemanager 60 || die nm
timeout 120 hdfs dfsadmin -safemode wait > $L/safemode.log 2>&1 || die "safemode"
ok=0; for i in $(seq 1 60); do hdfs dfsadmin -report 2>/dev/null | grep -q 'Live datanodes (1)' && { ok=1; break; }; sleep 2; done; [ $ok = 1 ] || die "no live DN"
ok=0; for i in $(seq 1 60); do [ "$(yarn node -list 2>/dev/null | grep -c RUNNING)" -ge 1 ] && { ok=1; break; }; sleep 2; done; [ $ok = 1 ] || die "no NM RUNNING"
yarn node -list > $L/node-list.txt 2>&1
log "daemons: $(daemons | tr '\n' ' ')"

log "jar"
rm -rf $R/jarbuild; mkdir -p $R/jarbuild
javac -cp "$(hadoop classpath)" -d $R/jarbuild $H/cluster-src/s4/*.java > $L/javac.log 2>&1 || die javac
jar cf $R/uniq.jar -C $R/jarbuild . || die jar
log "inputs"
rm -rf $D/in $D/in10; mkdir -p $D/in $D/in10
awk 'BEGIN{for(i=0;i<4000000;i++) printf "%012d\n", i}' | split -l 500000 - $D/in/part-
awk 'BEGIN{for(i=0;i<4000000;i++) printf "%012d\n", i%10}' | split -l 500000 - $D/in10/part-
ls -l $D/in $D/in10 > $L/inputs.txt; wc -l $D/in/part-* $D/in10/part-* >> $L/inputs.txt
hdfs dfs -mkdir -p /in /in10 && hdfs dfs -put $D/in/part-* /in/ && hdfs dfs -put $D/in10/part-* /in10/ || die put
hdfs dfs -ls /in /in10 >> $L/inputs.txt

run_arm(){ # name c tier input pauses
  local n=$1 c=$2 tier=$3 in=$4 pz=$5
  local a=( -D mapreduce.job.output.group.comparator.class=s4.S4PauseComparator -D s4.pause.ms=8000 )
  [ -n "$pz" ] && a+=( -D s4.pause.at=$pz )
  [ "$c" != unset ] && a+=( -D mapreduce.aggregate.max.num.unique.values=$c )
  if [ $tier = sweep ]; then
    a+=( -D mapreduce.reduce.memory.mb=1536 -D "mapreduce.reduce.java.opts=-Xmx1024m -XX:+UseParallelGC -verbose:gc -XX:+PrintGCDetails -XX:+PrintGCDateStamps" )
  else
    a+=( -D mapreduce.reduce.memory.mb=512 -D "mapreduce.reduce.java.opts=-Xmx256m -verbose:gc -XX:+PrintGCDetails" )
  fi
  a+=( -D mapreduce.map.memory.mb=1536 -D mapreduce.map.java.opts=-Xmx1024m $in /out-$n 1 textinputformat )
  log "=== arm $n c=$c tier=$tier in=$in pauses=$pz"
  local sp=""
  if [ $tier = sweep ]; then rm -f $L/$n.stop; $H/sampler.sh $L/$n.samples $L/$n.stop 1200 & sp=$!; fi
  timeout 900 yarn jar $R/uniq.jar s4.UniqDriver "${a[@]}" > $L/$n.client.log 2>&1; local rc=$?
  local app=$(grep -o 'application_[0-9]*_[0-9]*' $L/$n.client.log | head -1)
  [ $rc = 124 ] && { log "timeout; killing $app"; yarn application -kill $app > /dev/null 2>&1; }
  if [ -n "$sp" ]; then touch $L/$n.stop; for i in $(seq 1 60); do kill -0 $sp 2>/dev/null || break; sleep 1; done; kill $sp 2>/dev/null; fi
  sleep 2
  [ -n "$app" ] && cp -r $D/nm-logs/$app $L/$n.containers 2>/dev/null
  hdfs dfs -cat /out-$n/part-r-00000 > $L/$n.out 2>/dev/null
  log "arm $n rc=$rc app=$app out=[$(tr '\t' ' ' < $L/$n.out 2>/dev/null)] $(grep -E 'Reduce input records|Combine output records' $L/$n.client.log | tr -s ' ' | tr '\n' ' ')"
}
run_arm c1000   1000    sweep /in 4000,8007
run_arm c100000 100000  sweep /in 400000,800007
run_arm c1M     1000000 sweep /in 1000000,2000000,3000000,3999999
run_arm c3M     3000000 sweep /in 1000000,2000000,3000000,3999999
run_arm unset   unset   sweep /in 1000000,2000000,3000000,3999999
run_arm D10     unset   sweep /in10 79
run_arm Bc100000 100000 boundary /in ""
run_arm Bunset  unset   boundary /in ""
yarn application -list -appStates ALL > $L/apps-final.txt 2>&1
teardown
log "cluster done"
