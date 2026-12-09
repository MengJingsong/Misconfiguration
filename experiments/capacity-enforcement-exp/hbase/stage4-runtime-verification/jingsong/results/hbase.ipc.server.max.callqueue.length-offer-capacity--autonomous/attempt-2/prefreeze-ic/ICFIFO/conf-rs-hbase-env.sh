# stage-4 o42 conf-rs (B3a as amended A4). HBASE_LOG_DIR / HBASE_PID_DIR are exported by cluster-run.sh.
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HBASE_MANAGES_ZK=true
export HBASE_HEAPSIZE=2G
export HBASE_OFFHEAPSIZE=2G
export HBASE_REGIONSERVER_OPTS="-Xms2g -XX:NativeMemoryTracking=summary -Xloggc:${HBASE_LOG_DIR}/gc-rs.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"
