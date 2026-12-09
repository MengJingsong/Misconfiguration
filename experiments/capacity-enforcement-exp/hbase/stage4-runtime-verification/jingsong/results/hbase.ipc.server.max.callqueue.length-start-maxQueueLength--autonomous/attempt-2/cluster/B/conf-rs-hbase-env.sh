# stage-4 o45 attempt 2 conf-rs (attempt-2-design B3a). HBASE_LOG_DIR / HBASE_PID_DIR are exported by cluster-run.sh.
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HBASE_MANAGES_ZK=true
export HBASE_HEAPSIZE=6g
export HBASE_OPTS="-XX:+UseParallelGC"
export HBASE_REGIONSERVER_OPTS="-Xms6g -Xmx6g -XX:+UseParallelGC -XX:NativeMemoryTracking=summary -Xloggc:${HBASE_LOG_DIR}/gc-rs.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"
