# stage-4 o47 conf (B3a as amended A5/A6). HBASE_LOG_DIR / HBASE_PID_DIR are exported by cluster-run.sh.
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HBASE_MANAGES_ZK=true
export HBASE_OPTS="-XX:+UseG1GC"
export HBASE_CLASSPATH=/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength-run1/cluster/o47-hold.jar
export HBASE_MASTER_OPTS="-Xms2g -Xmx2g -XX:+UseG1GC -javaagent:/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength-run1/cluster/byteman/byteman.jar=script:/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength-run1/cluster/hold.btm -Xloggc:${HBASE_LOG_DIR}/gc-master.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"
export HBASE_REGIONSERVER_OPTS="-Xms1g -Xmx1g"
export HBASE_ZOOKEEPER_OPTS="-Xmx512m"
