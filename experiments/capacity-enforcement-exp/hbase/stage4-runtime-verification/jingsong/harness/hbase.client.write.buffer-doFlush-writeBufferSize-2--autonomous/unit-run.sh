#!/usr/bin/env bash
# Unit tier (B2 as amended A1) on pc99. Usage on the node: setsid -f bash unit-run.sh > $R/unit/unit-run.nohup 2>&1
set -uo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:$PATH
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hbase.client.write.buffer-doFlush-writeBufferSize-2-run1
S=$R/src; O=$R/unit; mkdir -p $O
exec > >(tee -a $O/unit-run.log) 2>&1
log() { echo "[$(date '+%F %T %Z') | $(date -u '+%T UTC')] $*"; }
log "node $(hostname -s); lock: $(cat /mydata/s4/NODE-LOCK/owner)"
log "which hadoop: $(command -v hadoop || echo none); java: $(java -version 2>&1 | head -1); $(mvn -v 2>&1 | head -1)"
md5sum $R/harness/*
T=$S/hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestBufferedMutatorWriteBufferCap.java
cp $R/harness/TestBufferedMutatorWriteBufferCap.java $T
(cd $S && git status --short)
log "mvn test start"
(cd $S && timeout 3600 mvn -B -pl hbase-server test -Dtest=TestBufferedMutatorWriteBufferCap -Dhadoop.profile=3.0 -DfailIfNoTests=false) > $O/mvn-test.log 2>&1
log "mvn exit $?"
grep -E 'Tests run:|BUILD|ERROR\]' $O/mvn-test.log | tail -20
RP=$S/hbase-server/target/surefire-reports
ls -la $RP | grep -i BufferedMutatorWriteBufferCap
cp $RP/*TestBufferedMutatorWriteBufferCap* $O/ 2>/dev/null
grep -h BMCAP $RP/org.apache.hadoop.hbase.client.TestBufferedMutatorWriteBufferCap-output.txt > $O/BMCAP-lines.txt
cat $O/BMCAP-lines.txt
log "java left: [$(ps -eo user,pid,comm | awk '$3=="java"' | tr '\n' ' ')]"
log "unit done"
