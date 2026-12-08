#!/usr/bin/env bash
# Unit tier (B2 as amended A1-A5) on pc99. Usage on the node:
#   setsid -f bash $B/harness/unit-run.sh [precheck] > $B/unit/unit-run.nohup 2>&1 < /dev/null
# "precheck" = install the test file and test-compile only (instrument parse check before the freeze).
set -uo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:/usr/local/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_OPTS
B=/mydata/jingsong-s4-hbase/sizeLimit-getTargetState-sizeLimitInBytes-run1
S=$B/src; O=$B/unit; mkdir -p $O
MODE=${1:-run}
exec > >(tee -a $O/unit-run-$MODE.log) 2>&1
log() { echo "[$(date '+%F %T %Z') | $(date -u '+%T UTC')] $*"; }
log "mode $MODE; node $(hostname -s); lock: $(cat /mydata/s4/NODE-LOCK/owner)"
log "which hadoop: $(command -v hadoop || echo none); java: $(java -version 2>&1 | head -1); $(mvn -v 2>&1 | head -1)"
md5sum $B/harness/*
D=$S/hbase-server/src/test/java/org/apache/hadoop/hbase/quotas
cp $B/harness/TestSpaceQuotaLimitCap.java $D/
(cd $S && git status --short)
if [ "$MODE" = precheck ]; then
  log "mvn test-compile start"
  (cd $S && timeout 2400 mvn -B -pl hbase-server test-compile -Dhadoop.profile=3.0) > $O/precheck-test-compile.log 2>&1
  log "mvn exit $?"; grep -E 'BUILD|ERROR' $O/precheck-test-compile.log | head -20
  log "precheck done"; exit 0
fi
log "mvn test start"
(cd $S && timeout 3600 mvn -B -pl hbase-server test -Dtest=TestSpaceQuotaLimitCap -Dhadoop.profile=3.0 \
  -DfailIfNoTests=false -Dsurefire.timeout=2400) > $O/mvn-test.log 2>&1
log "mvn exit $?"
grep -E 'Tests run:|BUILD|ERROR\]|FAIL' $O/mvn-test.log | tail -30
RP=$S/hbase-server/target/surefire-reports
ls -la $RP | grep -i SpaceQuotaLimitCap
cp $RP/*TestSpaceQuotaLimitCap* $O/ 2>/dev/null
grep -hE '^(ENV|TABLE|QUOTA|SNAP|START|POLL|BATCH|STOP|FINAL|POST|RESULT|PRE|FLUSH|RSSNAP|HFILES|BULK) ' \
  $RP/org.apache.hadoop.hbase.quotas.TestSpaceQuotaLimitCap-output.txt > $O/unit-lines.txt
wc -l $O/unit-lines.txt; grep -E '^(ENV|RESULT|FINAL) ' $O/unit-lines.txt
log "java left: [$(ps -eo user,pid,comm | awk '$3=="java"' | tr '\n' ' ')]"
log "unit done"
