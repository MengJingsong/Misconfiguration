#!/usr/bin/env bash
# Unit tier (B2 as amended A1-A3) on pc99. Usage on the node:
#   setsid -f bash $B/harness/unit-run.sh > $B/unit/unit-run.nohup 2>&1 < /dev/null
set -uo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:/usr/local/bin:/usr/bin:/bin
unset HADOOP_HOME
B=/mydata/jingsong-s4-hbase/hbase.client.max.submit.heapsize-canTakeRow-maxHeapSizeSubmit-run1
S=$B/src; O=$B/unit; mkdir -p $O
exec > >(tee -a $O/unit-run.log) 2>&1
log() { echo "[$(date '+%F %T %Z') | $(date -u '+%T UTC')] $*"; }
log "node $(hostname -s); lock: $(cat /mydata/s4/NODE-LOCK/owner)"
log "which hadoop: $(command -v hadoop || echo none); java: $(java -version 2>&1 | head -1); $(mvn -v 2>&1 | head -1)"
md5sum $B/harness/*
T=$S/hbase-client/src/test/java/org/apache/hadoop/hbase/client/TestSubmitHeapSizeCap.java
cp $B/harness/TestSubmitHeapSizeCap.java $T
(cd $S && git status --short)
log "mvn test start"
(cd $S && timeout 3600 mvn -B -pl hbase-client test -Dtest=TestSubmitHeapSizeCap -Dhadoop.profile=3.0 -DfailIfNoTests=false) > $O/mvn-test.log 2>&1
log "mvn exit $?"
grep -E 'Tests run:|BUILD|ERROR\]|FAIL' $O/mvn-test.log | tail -30
RP=$S/hbase-client/target/surefire-reports
ls -la $RP | grep -i SubmitHeapSizeCap
cp $RP/*TestSubmitHeapSizeCap* $O/ 2>/dev/null
grep -hE '^(ENV|CONF|SUBMIT|DONE|U0|U5) ' $RP/org.apache.hadoop.hbase.client.TestSubmitHeapSizeCap-output.txt > $O/unit-lines.txt
wc -l $O/unit-lines.txt; grep -E '^(ENV|CONF|DONE|U0|U5) ' $O/unit-lines.txt
log "java left: [$(ps -eo user,pid,comm | awk '$3=="java"' | tr '\n' ' ')]"
log "unit done"
