#!/usr/bin/env bash
# Order 63 unit tier (B2 + A1-A4), on pc72. Logs every command to $R/logs/unit-run.log.
R=/mydata/jingsong-s4/yarn.nodemanager.container-log-monitor.dir-size-limit-bytes-run-logDirSizeLimit-run1
REPO=/proj/misconfiguration-PG0/git-repos/Misconfiguration
MOD=hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager
PKG=org/apache/hadoop/yarn/server/nodemanager/containermanager/monitor
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:$PATH
mkdir -p $R/logs $R/unit
exec >> $R/logs/unit-run.log 2>&1
log() { echo "[$(date '+%F %T %Z')] $*"; }
run() { log "+ $*"; "$@"; local rc=$?; log "rc=$rc"; return $rc; }
log "unit-run start pid $$ host $(hostname)"
if [ ! -d $R/src ]; then
  run $REPO/experiments/capacity-enforcement-exp/hadoop/stage4-runtime-verification/jingsong/copy-source.sh $R/src || exit 1
fi
run cp $R/harness/TestLogDirSizeLimitBoundary.java $R/src/$MOD/src/test/java/$PKG/ || exit 1
md5sum $R/src/$MOD/src/test/java/$PKG/TestLogDirSizeLimitBoundary.java
cd $R/src/$MOD || exit 1
run java -version
if [ "$1" = "--compile-only" ]; then
  run timeout 1200 mvn -B test-compile -Dmaven.javadoc.skip=true
  exit $?
fi
run timeout 900 mvn -B test -Dtest=TestContainersMonitor#testContainerKillOnExcessLogDirectory -Dmaven.javadoc.skip=true
grep -h "Tests run" target/surefire-reports/*TestContainersMonitor.txt
run timeout 1500 mvn -B test -Dtest=TestLogDirSizeLimitBoundary -Dsurefire.timeout=900 -Dmaven.javadoc.skip=true
SR=$R/src/$MOD/target/surefire-reports
run ls -la $SR
cp $SR/*TestLogDirSizeLimitBoundary* $R/unit/ 2>/dev/null
grep -h '^LDS' $SR/*TestLogDirSizeLimitBoundary-output.txt > $R/unit/lds-lines.txt
log "LDS lines: $(wc -l < $R/unit/lds-lines.txt)"
grep -h 'Tests run' $SR/*TestLogDirSizeLimitBoundary.txt
log "unit-run end"
