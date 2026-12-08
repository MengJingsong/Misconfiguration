#!/usr/bin/env bash
# Unit tier (B2 as amended A1-A3) on pc99. Usage on the node:
#   setsid -f bash $B/harness/unit-run.sh [precheck] > $B/unit/unit-run.nohup 2>&1 < /dev/null
# "precheck" = apply the patch and test-compile only (instrument parse check before the freeze).
set -uo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:/usr/local/bin:/usr/bin:/bin
unset HADOOP_HOME
B=/mydata/jingsong-s4-hbase/hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit-run1
S=$B/src; O=$B/unit; mkdir -p $O
MODE=${1:-run}
exec > >(tee -a $O/unit-run-$MODE.log) 2>&1
log() { echo "[$(date '+%F %T %Z') | $(date -u '+%T UTC')] $*"; }
log "mode $MODE; node $(hostname -s); lock: $(cat /mydata/s4/NODE-LOCK/owner)"
log "which hadoop: $(command -v hadoop || echo none); java: $(java -version 2>&1 | head -1); $(mvn -v 2>&1 | head -1)"
md5sum $B/harness/*
T=$S/hbase-client/src/test/java/org/apache/hadoop/hbase/client/TestAsyncProcess.java
(cd $S && git checkout -- hbase-client/src/test/java/org/apache/hadoop/hbase/client/TestAsyncProcess.java)
python3 $B/harness/apply-unit-patch.py $T $B/harness/submitcap-snippet.java
(cd $S && git status --short && git diff --stat)
(cd $S && git diff) > $O/TestAsyncProcess-submitcap.diff
if [ "$MODE" = precheck ]; then
  log "mvn test-compile start"
  (cd $S && timeout 1800 mvn -B -pl hbase-client test-compile -Dhadoop.profile=3.0) > $O/precheck-test-compile.log 2>&1
  log "mvn exit $?"; grep -E 'BUILD|ERROR' $O/precheck-test-compile.log | head -20
  log "precheck done"; exit 0
fi
log "mvn test start"
(cd $S && timeout 3600 mvn -B -pl hbase-client test -PrunAllTests -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dtest='TestAsyncProcess#testSubmitCap*') > $O/mvn-test.log 2>&1
log "mvn exit $?"
grep -E 'Tests run:|BUILD|ERROR\]|FAIL' $O/mvn-test.log | tail -30
RP=$S/hbase-client/target/surefire-reports
ls -la $RP | grep -i TestAsyncProcess
cp $RP/*TestAsyncProcess* $O/ 2>/dev/null
grep -hoE '(ENV|CONF|ROUND|SUBMITCAP) .*' $RP/org.apache.hadoop.hbase.client.TestAsyncProcess-output.txt > $O/unit-lines.txt
wc -l $O/unit-lines.txt; grep -E '^(ENV|CONF|SUBMITCAP) ' $O/unit-lines.txt
log "java left: [$(ps -eo user,pid,comm | awk '$3=="java"' | tr '\n' ' ')]"
log "unit done"
