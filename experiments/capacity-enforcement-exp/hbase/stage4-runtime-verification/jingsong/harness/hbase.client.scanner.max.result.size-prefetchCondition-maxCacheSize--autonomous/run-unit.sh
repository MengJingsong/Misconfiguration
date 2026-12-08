#!/usr/bin/env bash
# Unit tier (B2 as amended A1-A4) on pc75.
# On the node: setsid -f bash $R/harness/run-unit.sh [compile|run] > $R/logs/run-unit-<mode>.out 2>&1
# compile = test-compile only (instrument check before the freeze, no test executed); run = run 1.
set -uo pipefail
MODE=${1:-run}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hbase.client.scanner.max.result.size-prefetchCondition-maxCacheSize-run1
HARN=$R/harness
T=$R/src/hbase-server/src/test/java/org/apache/hadoop/hbase/client
log() { echo "[$(date '+%F %T %Z') / $(TZ=UTC date '+%T UTC')] $*"; }
log "mode $MODE; node $(hostname -s); lock: $(cat /mydata/s4/NODE-LOCK/owner)"
log "which hadoop: $(command -v hadoop || echo none)"
java -version 2>&1; mvn -version 2>&1 | head -3
cp -v $HARN/TestAsyncPrefetchCacheBound.java $T/
md5sum $HARN/TestAsyncPrefetchCacheBound.java $T/TestAsyncPrefetchCacheBound.java
cd $R/src
if [ "$MODE" = compile ]; then
  log "mvn test-compile start"
  mvn -B -pl hbase-server test-compile -Dhadoop.profile=3.0 2>&1 | tee $R/logs/unit-compile-mvn.log | tail -30
  log "mvn exit ${PIPESTATUS[0]}"
  ls -l hbase-server/target/test-classes/org/apache/hadoop/hbase/client/TestAsyncPrefetchCacheBound*.class
  log "java left: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l)"
  exit 0
fi
rm -f hbase-server/target/prefetch-readings.txt
log "mvn test start"
mvn -B -pl hbase-server test -Dtest=TestAsyncPrefetchCacheBound -Dhadoop.profile=3.0 \
  -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false -Dsurefire.Xmx=2200m 2>&1 | tee $R/logs/unit-mvn.log
log "mvn exit ${PIPESTATUS[0]}"
mkdir -p $R/unit
cp -v hbase-server/target/prefetch-readings.txt $R/unit/ 2>&1
cp -v hbase-server/target/surefire-reports/*TestAsyncPrefetchCacheBound* $R/unit/ 2>&1
grep -h "Tests run:" $R/unit/*.txt 2>/dev/null
log "java left: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l)"
log "done"
