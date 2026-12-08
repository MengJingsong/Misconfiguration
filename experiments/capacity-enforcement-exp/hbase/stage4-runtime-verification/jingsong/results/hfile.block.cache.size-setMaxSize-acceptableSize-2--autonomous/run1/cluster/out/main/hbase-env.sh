# stage-4 o30 (B3a as amended A5). HBASE_LOG_DIR and HBASE_PID_DIR are exported by cluster-run.sh.
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HBASE_MANAGES_ZK=true
export HBASE_HEAPSIZE=1g
export HBASE_OPTS="-XX:+UseParallelGC"
export HBASE_MASTER_OPTS="-Xms1g -Xmx1g"
export HBASE_REGIONSERVER_OPTS="-Xms4g -Xmx4g -XX:+UseParallelGC -Xloggc:${HBASE_LOG_DIR}/gc-rs.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"
export HBASE_CLASSPATH=/mydata/jingsong-s4-hbase/hfile.block.cache.size-setMaxSize-acceptableSize-2-run1/cluster/tuner/verify-tuner.jar
