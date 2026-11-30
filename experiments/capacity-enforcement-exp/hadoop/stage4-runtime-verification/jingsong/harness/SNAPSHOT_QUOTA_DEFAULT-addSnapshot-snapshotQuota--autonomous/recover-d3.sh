#!/bin/bash
# D3 recovery: stop the stuck driver, the Q16 NameNode (DataNode already dead), restore the stock jar,
# start NameNode + DataNode on the stock jar (state as before the Q16 arm). Logged.
R=${1:?run dir}; C=$R/cluster; LOG=$C/recover-d3.log
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:$PATH
export HADOOP_HOME=$R/hadoop HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/logs HADOOP_PID_DIR=$R/pids PATH=$R/hadoop/bin:$PATH
log() { echo "[$(date '+%F %T %Z')] $*" | tee -a $LOG; }
D=$(cat /mydata/s4/DRIVER-jingsong-h39.pid); log "driver pid $D: $(ps -o args= -p $D | cut -c1-120)"
for p in $(ps -u $(id -un) -o pid=,args= | awk '/proc_dfsadmin/ && !/awk/ {print $1}'); do log "kill dfsadmin $p"; kill $p; done
kill $D; sleep 1; log "driver alive: $(ps -o pid= -p $D | wc -l)"
cp $C/cluster-run.log $C/cluster-run-attempt1-upto-D3.log
hdfs --daemon stop namenode >> $LOG 2>&1; sleep 3
cp $R/jar-orig/hadoop-hdfs-3.4.2.jar $R/hadoop/share/hadoop/hdfs/hadoop-hdfs-3.4.2.jar
log "jar: $(sha256sum $R/hadoop/share/hadoop/hdfs/hadoop-hdfs-3.4.2.jar $R/jar-orig/hadoop-hdfs-3.4.2.jar | cut -c1-16 | tr '\n' ' ')"
hdfs --daemon start namenode >> $LOG 2>&1
for i in $(seq 1 60); do ss -ltn | grep -q ':9000 ' && break; sleep 2; done
hdfs --daemon start datanode >> $LOG 2>&1
hdfs dfsadmin -safemode wait >> $LOG 2>&1; log "safemode: $(hdfs dfsadmin -safemode get 2>/dev/null)"
log "lsSnapshottableDir: $(hdfs lsSnapshottableDir 2>/dev/null | tr '\n' ' ')"
log "daemons: $(ps -u $(id -un) -o args= | grep -o 'proc_[a-z]*node' | tr '\n' ' ')"
