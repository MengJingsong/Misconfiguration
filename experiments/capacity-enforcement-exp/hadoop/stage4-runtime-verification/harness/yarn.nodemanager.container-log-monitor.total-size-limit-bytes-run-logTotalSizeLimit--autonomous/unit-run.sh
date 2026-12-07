#!/usr/bin/env bash
# Unit tier of order 64 (case file B2 + A1-A4). Run on pc72. Usage: unit-run.sh [--compile-only]
set -uo pipefail
R=/mydata/jingsong-s4/yarn.nodemanager.container-log-monitor.total-size-limit-bytes-run-logTotalSizeLimit-run1
REPO=/proj/misconfiguration-PG0/git-repos/Misconfiguration
NM=hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager
TP=src/test/java/org/apache/hadoop/yarn/server/nodemanager/containermanager/monitor
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:$PATH
OUT=$R/unit; mkdir -p $OUT
LOG=$OUT/unit-run.log
log() { echo "[$(date '+%F %T %Z')] $*" | tee -a $LOG; }
run() { log "\$ $*"; "$@" 2>&1 | tee -a $LOG; local rc=${PIPESTATUS[0]}; log "rc=$rc"; return $rc; }

if [ ! -d $R/src ]; then
  run git -C $REPO status --short systems/hadoop/source
  run $REPO/experiments/capacity-enforcement-exp/hadoop/stage4-runtime-verification/jingsong/copy-source.sh $R/src || exit 1
fi
run cp $R/harness/TestLogTotalLimitProbe.java $R/src/$NM/$TP/ || exit 1
cd $R/src/$NM || exit 1
if [ "${1:-}" = "--compile-only" ]; then
  run mvn -B test-compile -Dmaven.javadoc.skip=true > $OUT/compile.log; exit $?
fi
log "probe start"
run timeout 1800 mvn -B test -Dtest=TestLogTotalLimitProbe -Dmaven.javadoc.skip=true > $OUT/mvn-probe.log
cp target/surefire-reports/*TestLogTotalLimitProbe* $OUT/ 2>/dev/null
log "sanity start"
run timeout 900 mvn -B test -Dtest='TestContainersMonitor#testContainerKillOnExcessTotalLogs' -Dmaven.javadoc.skip=true > $OUT/mvn-sanity.log
cp target/surefire-reports/*TestContainersMonitor* $OUT/ 2>/dev/null
grep -h '^LTL' $OUT/*TestLogTotalLimitProbe-output.txt > $OUT/ltl-lines.txt
grep -h 'Tests run' $OUT/*.txt | tee -a $LOG
log "unit done"
