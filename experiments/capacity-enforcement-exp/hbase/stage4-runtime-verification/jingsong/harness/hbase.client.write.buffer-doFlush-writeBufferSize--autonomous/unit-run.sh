#!/usr/bin/env bash
# Unit tier (B2 as amended A1-A4), on pc75. Usage on the node:
#   setsid -f bash $R/harness/unit-run.sh > $R/logs/unit-run.log 2>&1 < /dev/null
set -uo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hbase.client.write.buffer-doFlush-writeBufferSize-run1
T=$R/src/hbase-server/src/test/java/org/apache/hadoop/hbase/client
log() { echo "[$(date '+%F %T %Z') | $(date -u '+%T UTC')] $*"; }
log "node $(hostname -s); lock: $(cat /mydata/s4/NODE-LOCK/owner)"
log "which hadoop: $(command -v hadoop || echo none)"
$JAVA_HOME/bin/java -version 2>&1; mvn -version 2>&1 | head -3
cp -v $R/harness/TestWriteBufferCapProbe.java $T/
md5sum $R/harness/TestWriteBufferCapProbe.java $T/TestWriteBufferCapProbe.java
cd $R/src
for i in 1 2 3; do
  log "=== class run $i: mvn start"
  rm -rf hbase-server/target/surefire-reports
  mvn -B -pl hbase-server test -Dtest=TestWriteBufferCapProbe -Dhadoop.profile=3.0 \
    -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false > $R/logs/unit-mvn-run$i.log 2>&1
  log "mvn exit $?"
  mkdir -p $R/unit/run$i
  cp -v hbase-server/target/surefire-reports/*TestWriteBufferCapProbe* $R/unit/run$i/ 2>&1
  grep -h "Tests run:" $R/logs/unit-mvn-run$i.log | tail -3
  grep -h '^WBCAP' $R/unit/run$i/*-output.txt | tee $R/unit/run$i/wbcap.txt
done
rm -rf $R/src/hbase-server/target/test-data
log "java left: [$(ps -eo user,pid,comm | awk '$3=="java"' | tr '\n' ' ')]"
log "done"
