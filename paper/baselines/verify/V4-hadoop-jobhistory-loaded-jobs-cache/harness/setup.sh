#!/bin/bash
# V4 one-time setup on pc89: distribution copy, base conf (bring-up settings only), HDFS format.
# Usage: setup.sh dist|conf|format|hdfs-start|hdfs-stop|yarn-start|yarn-stop
set -u
. $(dirname $0)/env.sh
prop() { echo "  <property><name>$1</name><value>$2</value></property>"; }
site() { local f=$1; shift; { echo '<?xml version="1.0"?>'; echo '<configuration>'
  while [ $# -gt 0 ]; do prop "$1" "$2"; shift 2; done; echo '</configuration>'; } > $f; }
dlog() { echo "$(now) $*" | tee -a $BASE/setup.log; }
case $1 in
dist)
  mkdir -p $BASE/dist
  cp -a /mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2 $HD
  sha256sum $HD/share/hadoop/mapreduce/hadoop-mapreduce-client-hs-3.4.2.jar $HD/share/hadoop/mapreduce/hadoop-mapreduce-client-core-3.4.2.jar | tee -a $BASE/setup.log
  $HD/bin/hadoop version | tee -a $BASE/setup.log ;;
conf)
  rm -rf $CB; mkdir -p $CB; cp -r $HD/etc/hadoop/. $CB/
  site $CB/core-site.xml fs.defaultFS hdfs://$FQ:9000 hadoop.tmp.dir $BASE/tmp
  site $CB/hdfs-site.xml dfs.replication 1 dfs.namenode.name.dir $BASE/hdfs/name dfs.datanode.data.dir $BASE/hdfs/data
  site $CB/mapred-site.xml mapreduce.framework.name yarn \
    mapreduce.jobhistory.address $FQ:10020 mapreduce.jobhistory.webapp.address $FQ:19888 \
    mapreduce.application.classpath '$HADOOP_MAPRED_HOME/share/hadoop/mapreduce/*:$HADOOP_MAPRED_HOME/share/hadoop/mapreduce/lib/*' \
    yarn.app.mapreduce.am.env HADOOP_MAPRED_HOME=$HD mapreduce.map.env HADOOP_MAPRED_HOME=$HD mapreduce.reduce.env HADOOP_MAPRED_HOME=$HD
  site $CB/yarn-site.xml yarn.resourcemanager.hostname $FQ \
    yarn.nodemanager.local-dirs $BASE/nm-local yarn.nodemanager.log-dirs $BASE/nm-logs \
    yarn.nodemanager.aux-services mapreduce_shuffle \
    yarn.nodemanager.env-whitelist JAVA_HOME,HADOOP_COMMON_HOME,HADOOP_HDFS_HOME,HADOOP_CONF_DIR,CLASSPATH_PREPEND_DISTCACHE,HADOOP_YARN_HOME,HADOOP_HOME,PATH,LANG,TZ,HADOOP_MAPRED_HOME \
    yarn.nodemanager.resource.memory-mb 98304 yarn.nodemanager.resource.cpu-vcores 32
  diff -r $HD/etc/hadoop $CB > $BASE/conf-base-diff.txt; dlog "conf-base written" ;;
format)
  export HADOOP_CONF_DIR=$CB HADOOP_LOG_DIR=$BASE/daemon-logs HADOOP_PID_DIR=$BASE/pids
  hdfs namenode -format -nonInteractive -force > $BASE/format.log 2>&1; dlog "format exit $?" ;;
hdfs-start)
  export HADOOP_CONF_DIR=$CB HADOOP_LOG_DIR=$BASE/daemon-logs HADOOP_PID_DIR=$BASE/pids
  HDFS_NAMENODE_OPTS=-Xmx4g hdfs --daemon start namenode
  HDFS_DATANODE_OPTS=-Xmx4g hdfs --daemon start datanode
  for i in $(seq 120); do hdfs dfsadmin -safemode get 2>/dev/null | grep -q OFF && break; sleep 1; done
  hdfs dfsadmin -report 2>/dev/null | grep -E 'Live datanodes|DFS Remaining' | head -2; dlog "hdfs started" ;;
hdfs-stop)
  export HADOOP_CONF_DIR=$CB HADOOP_LOG_DIR=$BASE/daemon-logs HADOOP_PID_DIR=$BASE/pids
  hdfs --daemon stop datanode; hdfs --daemon stop namenode; dlog "hdfs stopped" ;;
yarn-start)   # generation only: RM + 1 NM (+ a staging JHS at 8 GiB, started separately by stage-jhs)
  export HADOOP_CONF_DIR=$CB HADOOP_LOG_DIR=$BASE/daemon-logs HADOOP_PID_DIR=$BASE/pids
  YARN_RESOURCEMANAGER_HEAPSIZE=4g yarn --daemon start resourcemanager
  yarn --daemon start nodemanager; sleep 15; yarn node -list 2>/dev/null | tail -2; dlog "yarn started" ;;
yarn-stop)
  export HADOOP_CONF_DIR=$CB HADOOP_LOG_DIR=$BASE/daemon-logs HADOOP_PID_DIR=$BASE/pids
  yarn --daemon stop nodemanager; yarn --daemon stop resourcemanager; dlog "yarn stopped" ;;
stage-jhs-start)   # non-measured JHS (8 GiB) that moves done_intermediate -> done and answers job clients
  export HADOOP_CONF_DIR=$CB HADOOP_LOG_DIR=$BASE/daemon-logs HADOOP_PID_DIR=$BASE/pids
  HADOOP_JOB_HISTORYSERVER_HEAPSIZE=8g mapred --daemon start historyserver; dlog "staging jhs started" ;;
stage-jhs-stop)
  export HADOOP_CONF_DIR=$CB HADOOP_LOG_DIR=$BASE/daemon-logs HADOOP_PID_DIR=$BASE/pids
  mapred --daemon stop historyserver; dlog "staging jhs stopped" ;;
esac
