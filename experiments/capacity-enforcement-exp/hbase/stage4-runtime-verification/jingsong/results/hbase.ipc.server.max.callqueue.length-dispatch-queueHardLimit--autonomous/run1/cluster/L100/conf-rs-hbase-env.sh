# stage-4 o43 conf-rs (B3a as amended A5). HBASE_LOG_DIR / HBASE_PID_DIR are exported by cluster-run.sh.
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HBASE_MANAGES_ZK=true
export HBASE_HEAPSIZE=2g
export HBASE_OPTS="-XX:+UseG1GC"
export HBASE_CLASSPATH=/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-dispatch-queueHardLimit-run1/cluster/cp/slowput.jar
export HBASE_REGIONSERVER_OPTS="-Xms2g -XX:+UseG1GC -XX:NativeMemoryTracking=summary -Xloggc:${HBASE_LOG_DIR}/gc-rs.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"
