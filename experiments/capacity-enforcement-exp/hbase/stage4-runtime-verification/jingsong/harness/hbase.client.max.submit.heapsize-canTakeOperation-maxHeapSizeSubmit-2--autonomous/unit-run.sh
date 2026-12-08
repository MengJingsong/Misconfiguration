#!/usr/bin/env bash
# Stage-4 harness o12, unit tier (B2 as amended A1-A3) on pc75. Usage on the node:
#   setsid -f bash $B/harness/unit-run.sh > $B/unit/unit-run.nohup 2>&1 < /dev/null
set -uo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:/usr/local/bin:/usr/bin:/bin
unset HADOOP_HOME
B=/mydata/jingsong-s4-hbase/hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit-2-run1
S=$B/src; O=$B/unit; mkdir -p $O
exec > >(tee -a $O/unit-run.log) 2>&1
log() { echo "[$(date '+%F %T %Z') | $(date -u '+%T UTC')] $*"; }
log "node $(hostname -s); lock: $(cat /mydata/s4/NODE-LOCK/owner)"
log "which hadoop: $(command -v hadoop || echo none); java: $(java -version 2>&1 | head -1); $(mvn -v 2>&1 | head -1)"
md5sum $B/harness/*
T=$S/hbase-client/src/test/java/org/apache/hadoop/hbase/client/TestAsyncProcess.java
(cd $S && git checkout -- hbase-client/src/test/java/org/apache/hadoop/hbase/client/TestAsyncProcess.java)
python3 $B/harness/insert-block.py $T $B/harness/TestAsyncProcess-o12-block.java || { log "insert failed"; exit 1; }
(cd $S && git status --short && git diff --stat)
log "mvn test start"
(cd $S && timeout 3600 mvn -B -pl hbase-client test -PrunLargeTests -Dhadoop.profile=3.0 \
   -Dtest=TestAsyncProcess#testSubmittedHeapSizeCap -DfailIfNoTests=false) > $O/mvn-test.log 2>&1
log "mvn exit $?"
grep -E 'Tests run:|BUILD|ERROR\]|FAIL' $O/mvn-test.log | tail -30
RP=$S/hbase-client/target/surefire-reports
ls -la $RP | grep -i TestAsyncProcess
cp $RP/*TestAsyncProcess* $O/ 2>/dev/null
grep -hoE '(ENV|CONF|SUBMIT|SUBMITCAP) .*' $RP/org.apache.hadoop.hbase.client.TestAsyncProcess-output.txt > $O/unit-lines.txt
wc -l $O/unit-lines.txt; grep -E '^(ENV|CONF|SUBMITCAP) ' $O/unit-lines.txt
log "java left: [$(ps -eo user,pid,comm | awk '$3=="java"' | tr '\n' ' ')]"
log "unit done"
