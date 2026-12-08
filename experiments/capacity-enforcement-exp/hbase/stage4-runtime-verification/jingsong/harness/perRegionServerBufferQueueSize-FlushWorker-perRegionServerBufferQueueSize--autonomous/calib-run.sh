#!/usr/bin/env bash
# Instrument check before the freeze: per-entry heap of a buffered multiplexer entry, both tiers' JVM settings.
set -uo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64; export PATH=$JAVA_HOME/bin:/usr/local/bin:/usr/bin:/bin; unset HADOOP_HOME
B=/mydata/jingsong-s4-hbase/perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize-run1
HB=$B/hbase; mkdir -p $B/calib $B/harness
log() { echo "[$(date '+%F %T %Z') | $(date -u '+%T UTC')] $*"; }
log "node $(hostname -s); lock: $(cat /mydata/s4/NODE-LOCK/owner)"
[ -d $HB ] || cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 $HB
$HB/bin/hbase version 2>&1 | head -1
CP="$($HB/bin/hbase classpath)"
cp $B/harness/HeapCalib.java $B/calib/ && cd $B/calib && javac -cp "$CP" -d . HeapCalib.java || exit 1
L4J=$(ls $HB/lib/client-facing-thirdparty/log4j*.jar | tr '\n' ':')
for S in 8192 10240; do
  log "unit-like JVM (Parallel, -Xmx2200m -Xms1000m) S=$S"
  java -Xmx2200m -Xms1000m -cp "$B/calib:$L4J$CP" org.apache.hadoop.hbase.client.HeapCalib $S a 20000
  log "cluster-like JVM (G1, -Xmx3g) S=$S"
  java -Xmx3g -XX:+UseG1GC -cp "$B/calib:$L4J$CP" org.apache.hadoop.hbase.client.HeapCalib $S r 20000
done
log "java left: [$(ps -eo user,pid,comm | awk '$3=="java"' | tr '\n' ' ')]"
