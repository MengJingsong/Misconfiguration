#!/bin/bash
# Unit tier (B2 + A1/A2). Usage: unit-run.sh [--compile-only]
set -u
R=/mydata/jingsong-s4/mapreduce.job.cache.limit.max-single-resource-mb-addFile-currentMaxSizeOfFileBytes-run1
H=$R/harness
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:$PATH
mkdir -p $R/logs/unit
LOG=$R/logs/unit/unit-run.log
exec > >(tee -a $LOG) 2>&1
echo "== $(date '+%F %T %Z') unit-run.sh $*"
M=$R/src/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core
if [ ! -d $R/src ]; then
  echo "+ copy-source.sh $R/src"
  /proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/capacity-enforcement-exp/hadoop/stage4-runtime-verification/jingsong/copy-source.sh $R/src || { echo FAIL copy; exit 1; }
fi
T=$M/src/test/java/org/apache/hadoop/mapreduce/TestSingleResourceLimitProbe.java
cp $H/TestSingleResourceLimitProbe.java $T; md5sum $T
cd $M || exit 1
if [ "${1:-}" = --compile-only ]; then
  echo "+ mvn -B test-compile"
  mvn -B test-compile > $R/logs/unit/mvn-test-compile.log 2>&1; rc=$?
  grep -E "BUILD (SUCCESS|FAILURE)|ERROR" $R/logs/unit/mvn-test-compile.log | head -20; echo "rc=$rc"; exit $rc
fi
echo "+ mvn -B test -Dtest=TestSingleResourceLimitProbe -Dmaven-surefire-plugin.argLine=-Xmx2048m"
timeout 1800 mvn -B test -Dtest=TestSingleResourceLimitProbe -Dmaven-surefire-plugin.argLine=-Xmx2048m > $R/logs/unit/mvn-test.log 2>&1; rc=$?
echo "mvn rc=$rc"
grep -E "Tests run:|BUILD" $R/logs/unit/mvn-test.log | tail -5
SR=$M/target/surefire-reports
cp $SR/*TestSingleResourceLimitProbe*.txt $R/logs/unit/ 2>/dev/null
cp $SR/*TestSingleResourceLimitProbe-output.txt $R/logs/unit/surefire-output.txt 2>/dev/null
grep -h '^S4U' $R/logs/unit/surefire-output.txt $R/logs/unit/mvn-test.log 2>/dev/null | sort -u -t, -k1,2 > /dev/null
grep -h '^S4U' $R/logs/unit/surefire-output.txt 2>/dev/null > $R/logs/unit/s4u-lines.txt || grep -h '^S4U' $R/logs/unit/mvn-test.log > $R/logs/unit/s4u-lines.txt
cat $R/logs/unit/s4u-lines.txt
echo "== unit done $(date '+%F %T %Z')"
