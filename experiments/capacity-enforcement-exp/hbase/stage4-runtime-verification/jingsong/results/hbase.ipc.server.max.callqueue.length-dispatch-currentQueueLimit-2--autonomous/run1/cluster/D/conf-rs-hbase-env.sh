# stage-4 o54 conf-rs (B3a as filed). HBASE_LOG_DIR / HBASE_PID_DIR are exported by cluster-run.sh.
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HBASE_MANAGES_ZK=true
export HBASE_REGIONSERVER_OPTS="-Xms2g -Xmx2g -XX:MaxDirectMemorySize=2g -XX:NativeMemoryTracking=summary"
