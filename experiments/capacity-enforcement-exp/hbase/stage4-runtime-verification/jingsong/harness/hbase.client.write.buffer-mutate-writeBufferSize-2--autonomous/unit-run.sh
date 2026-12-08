#!/bin/bash
# Unit tier (B2, A1/A2) for hbase.client.write.buffer-mutate-writeBufferSize-2--autonomous. Runs ON the node (pc75).
# usage: unit-run.sh <harness-dir>   (harness dir readable on the node, e.g. the NFS path or a copy)
set -uo pipefail
R=/mydata/jingsong-s4-hbase/hbase.client.write.buffer-mutate-writeBufferSize-2-run1
H=${1:?harness dir}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
unset HADOOP_HOME
mkdir -p $R/unit
LOG=$R/unit/unit-run.log
exec > >(tee -a $LOG) 2>&1
echo "=== unit-run start $(date '+%F %T %Z') host=$(hostname -s)"
set -x
cd $R/src || exit 1
git status --short | head
T=hbase-client/src/test/java/org/apache/hadoop/hbase/client/TestAsyncBufferedMutatorWriteBufferCap.java
cp $H/TestAsyncBufferedMutatorWriteBufferCap.java $T
md5sum $H/TestAsyncBufferedMutatorWriteBufferCap.java $T
$JAVA_HOME/bin/java -version
mvn -v
mvn -B -pl hbase-client test -Dtest=TestAsyncBufferedMutatorWriteBufferCap -Dhadoop.profile=3.0 \
  -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false > $R/unit/mvn-test.log 2>&1
echo "mvn exit=$?"
set +x
grep -E "Tests run:|BUILD|ERROR" $R/unit/mvn-test.log | tail -8
OUT=hbase-client/target/surefire-reports/org.apache.hadoop.hbase.client.TestAsyncBufferedMutatorWriteBufferCap-output.txt
ls -l hbase-client/target/surefire-reports/ | grep -i WriteBufferCap
cp hbase-client/target/surefire-reports/*TestAsyncBufferedMutatorWriteBufferCap* $R/unit/ 2>/dev/null
grep -hE "^(ENV|RESULT)" $R/unit/*WriteBufferCap*output.txt $R/unit/mvn-test.log 2>/dev/null | sort -u > $R/unit/RESULT-lines.txt
cat $R/unit/RESULT-lines.txt
echo "=== unit-run end $(date '+%F %T %Z')"
