#!/usr/bin/env bash
# Unit tier (B2 as amended A1-A6) on pc75. On the node:
#   setsid -f bash $B/harness/unit-run.sh > $B/logs/unit-run.log 2>&1 < /dev/null
set -uo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64; export PATH=$JAVA_HOME/bin:/usr/local/bin:/usr/bin:/bin; unset HADOOP_HOME
B=/mydata/jingsong-s4-hbase/perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize-run1
S=$B/src; U=$B/unit; mkdir -p $U
log() { echo "[$(date '+%F %T %Z') | $(date -u '+%T UTC')] $*"; }
log "node $(hostname -s); lock: $(cat /mydata/s4/NODE-LOCK/owner)"
log "which hadoop: $(command -v hadoop || echo none)"
java -version 2>&1; mvn -version 2>&1 | head -3
log "java before: [$(ps -eo user,pid,comm | awk '$3=="java"' | tr '\n' ' ')]"
cp -v $B/harness/TestHTableMultiplexerQueueCap.java $S/hbase-client/src/test/java/org/apache/hadoop/hbase/client/
cp -v $B/harness/TestHTableMultiplexerQueueCapStall.java $S/hbase-server/src/test/java/org/apache/hadoop/hbase/client/
md5sum $B/harness/TestHTableMultiplexerQueueCap*.java
cd $S && git status --short
# U1
log "=== U1: mvn -pl hbase-client test -Dtest=TestHTableMultiplexerQueueCap"
rm -rf hbase-client/target/surefire-reports
mvn -B -pl hbase-client test -Dtest=TestHTableMultiplexerQueueCap -Dhadoop.profile=3.0 \
  -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false > $U/U1-mvn.log 2>&1
log "mvn exit $?"
mkdir -p $U/U1; cp hbase-client/target/surefire-reports/*TestHTableMultiplexerQueueCap* $U/U1/ 2>&1
grep -h "Tests run:" $U/U1-mvn.log | tail -3 | tee $U/U1/surefire.txt
grep -hE '^(MUXCAP-JVM|RESULT|CLEAR)' $U/U1/*-output.txt | tee $U/U1/readings.txt
# U2
log "=== U2: mvn -pl hbase-server test -Dtest=TestHTableMultiplexerQueueCapStall"
rm -rf hbase-server/target/surefire-reports
mvn -B -pl hbase-server test -Dtest=TestHTableMultiplexerQueueCapStall -Dhadoop.profile=3.0 \
  -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false > $U/U2-mvn.log 2>&1
log "mvn exit $?"
mkdir -p $U/U2; cp hbase-server/target/surefire-reports/*TestHTableMultiplexerQueueCapStall* $U/U2/ 2>&1
grep -h "Tests run:" $U/U2-mvn.log | tail -3 | tee $U/U2/surefire.txt
grep -hE '^(MUXSTALL-JVM|WAVE1|RESULT|AFTER)' $U/U2/*-output.txt | tee $U/U2/readings.txt
rm -rf $S/hbase-server/target/test-data $S/hbase-client/target/test-data
log "java left: [$(ps -eo user,pid,comm | awk '$3=="java"' | tr '\n' ' ')]"
log "done"
