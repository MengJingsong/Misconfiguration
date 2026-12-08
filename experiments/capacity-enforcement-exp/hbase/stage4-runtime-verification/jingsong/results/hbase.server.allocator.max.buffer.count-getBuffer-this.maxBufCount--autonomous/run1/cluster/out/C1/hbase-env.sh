# stage-4 o20 (B3a as amended A5). HBASE_LOG_DIR, HBASE_PID_DIR and RUNTAG are exported by cluster-run.sh.
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HBASE_MANAGES_ZK=true
export HBASE_HEAPSIZE=2g
export HBASE_OFFHEAPSIZE=1g
export HBASE_REGIONSERVER_OPTS="$HBASE_REGIONSERVER_OPTS -Djdk.nio.maxCachedBufferSize=0 -Dcom.sun.management.jmxremote=false -XX:NativeMemoryTracking=summary -Xloggc:${HBASE_LOG_DIR}/gc-rs.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"
