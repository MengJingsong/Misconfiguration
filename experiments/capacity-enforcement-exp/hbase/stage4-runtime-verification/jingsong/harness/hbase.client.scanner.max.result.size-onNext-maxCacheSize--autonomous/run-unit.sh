#!/usr/bin/env bash
# Unit tier (B2 as amended A1-A4) on pc99. On the node: setsid -f bash $R/harness/run-unit.sh > $R/logs/run-unit.out 2>&1
set -uo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hbase.client.scanner.max.result.size-onNext-maxCacheSize-run1
HARN=$R/harness
T=$R/src/hbase-server/src/test/java/org/apache/hadoop/hbase/client
log() { echo "[$(date '+%F %T %Z') / $(TZ=UTC date '+%T UTC')] $*"; }
log "node $(hostname -s); lock: $(cat /mydata/s4/NODE-LOCK/owner)"
log "which hadoop: $(command -v hadoop || echo none)"
$JAVA_HOME/bin/java -version 2>&1; mvn -version 2>&1 | head -3
cp -v $HARN/TestAsyncScanCacheCap.java $T/
md5sum $HARN/TestAsyncScanCacheCap.java $T/TestAsyncScanCacheCap.java
rm -f $R/src/hbase-server/target/scancap-readings.txt
cd $R/src
log "mvn start"
mvn -B -pl hbase-server test -Dtest=TestAsyncScanCacheCap -Dhadoop.profile=3.0 \
  -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false -Dsurefire.Xmx=2200m 2>&1 | tee $R/logs/unit-mvn.log
log "mvn exit ${PIPESTATUS[0]}"
mkdir -p $R/unit
cp -v hbase-server/target/scancap-readings.txt $R/unit/ 2>&1
cp -v hbase-server/target/surefire-reports/*TestAsyncScanCacheCap* $R/unit/ 2>&1
grep -h "Tests run:" $R/unit/*.txt 2>/dev/null
log "java left: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l)"
log "done"
