#!/usr/bin/env bash
# Unit tier (B2 as amended A1-A5) on pc99, three repetitions (B2e step 5).
# Usage on the node: setsid -f bash $R/harness/run-unit.sh > $R/logs/run-unit.out 2>&1 < /dev/null
set -uo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/perRegionServerBufferQueueSize-put-capacity-run1
T=$R/src/hbase-client/src/test/java/org/apache/hadoop/hbase/client
log() { echo "[$(date '+%F %T %Z') | $(date -u '+%T UTC')] $*"; }
log "node $(hostname -s); lock: $(cat /mydata/s4/NODE-LOCK/owner)"
log "which hadoop: $(command -v hadoop || echo none)"
java -version 2>&1; mvn -version 2>&1 | head -3
cp -v $R/harness/TestHTableMultiplexerQueueCap.java $T/
md5sum $R/harness/TestHTableMultiplexerQueueCap.java $T/TestHTableMultiplexerQueueCap.java
git -C $R/src status --short
mkdir -p $R/unit
cd $R/src
for rep in 1 2 3; do
  rm -f hbase-client/target/mtx-readings.txt
  log "rep $rep: mvn start"
  mvn -B -pl hbase-client test -Dtest=TestHTableMultiplexerQueueCap -Dhadoop.profile=3.0 \
    -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false 2>&1 | tee $R/logs/unit-mvn-rep$rep.log
  log "rep $rep: mvn exit ${PIPESTATUS[0]}"
  cp -v hbase-client/target/mtx-readings.txt $R/unit/mtx-readings-rep$rep.txt
  for f in hbase-client/target/surefire-reports/*TestHTableMultiplexerQueueCap*; do cp -v "$f" "$R/unit/rep$rep-$(basename "$f")"; done
  grep -h "Tests run:" $R/logs/unit-mvn-rep$rep.log | tail -3
  log "rep $rep: java left: [$(ps -eo user,pid,comm | awk '$3=="java"' | tr '\n' ' ')]"
done
log "done"
