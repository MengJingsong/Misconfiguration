#!/usr/bin/env bash
# Unit tier (B2 as amended A1-A6) on pc75. Usage on the node:
#   setsid -f bash unit-run.sh compile > $R/logs/unit-compile.out 2>&1   (instrument check: test-compile only)
#   setsid -f bash unit-run.sh run     > $R/logs/unit-run.out 2>&1       (run 1)
set -uo pipefail
MODE=${1:?compile|run}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hbase.ipc.client.write.queueSize-sendCall-maxQueueSize-run1
HARN=$R/harness
T=$R/src/hbase-client/src/test/java/org/apache/hadoop/hbase/ipc
log() { echo "[$(date '+%F %T %Z') | $(date -u '+%T UTC')] $*"; }
log "node $(hostname -s); lock: $(cat /mydata/s4/NODE-LOCK/owner)"
log "which hadoop: $(command -v hadoop || echo none); HADOOP_HOME=${HADOOP_HOME:-unset}"
$JAVA_HOME/bin/java -version 2>&1; mvn -version 2>&1 | head -3; uname -r
cp -v $HARN/TestWriteQueueCap.java $T/
md5sum $HARN/TestWriteQueueCap.java $T/TestWriteQueueCap.java
cd $R/src
git status --short
if [ "$MODE" = compile ]; then
  mvn -B -pl hbase-client test-compile -Dhadoop.profile=3.0 2>&1 | tee $R/logs/unit-compile-mvn.log | tail -30
  log "mvn exit ${PIPESTATUS[0]}"
  exit 0
fi
rm -f hbase-client/target/wq-readings.txt
log "mvn test start"
mvn -B -pl hbase-client test -Dtest=TestWriteQueueCap -Dhadoop.profile=3.0 \
  -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false -Dsurefire.Xmx=3g 2>&1 | tee $R/logs/unit-mvn.log
log "mvn exit ${PIPESTATUS[0]}"
mkdir -p $R/unit
cp -v hbase-client/target/wq-readings.txt $R/unit/ 2>&1
cp -v hbase-client/target/surefire-reports/*TestWriteQueueCap* $R/unit/ 2>&1
grep -h "Tests run:" $R/unit/*.txt 2>/dev/null
log "java left: [$(ps -eo user,pid,comm | awk '$3=="java"' | tr '\n' ' ')]"
log "done"
