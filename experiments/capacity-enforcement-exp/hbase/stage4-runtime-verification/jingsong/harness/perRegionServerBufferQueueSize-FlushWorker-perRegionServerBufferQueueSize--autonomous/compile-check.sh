#!/usr/bin/env bash
# Instrument check before the freeze: the harness compiles (no test is run here).
set -uo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64; export PATH=$JAVA_HOME/bin:/usr/local/bin:/usr/bin:/bin; unset HADOOP_HOME
B=/mydata/jingsong-s4-hbase/perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize-run1
S=$B/src; HB=$B/hbase
log() { echo "[$(date '+%F %T %Z') | $(date -u '+%T UTC')] $*"; }
log "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
mkdir -p $B/calib/mc && javac -cp "$($HB/bin/hbase classpath)" -d $B/calib/mc $B/harness/MuxCap.java && log "MuxCap compiles"
cp $B/harness/TestHTableMultiplexerQueueCap.java $S/hbase-client/src/test/java/org/apache/hadoop/hbase/client/
cp $B/harness/TestHTableMultiplexerQueueCapStall.java $S/hbase-server/src/test/java/org/apache/hadoop/hbase/client/
cd $S
for m in hbase-client hbase-server; do
  mvn -B -pl $m test-compile -Dhadoop.profile=3.0 > $B/logs/compile-$m.log 2>&1; log "$m test-compile exit $?"
  grep -E "ERROR|BUILD" $B/logs/compile-$m.log | head -10
done
log "java left: [$(ps -eo user,pid,comm | awk '$3=="java"' | tr '\n' ' ')]"
