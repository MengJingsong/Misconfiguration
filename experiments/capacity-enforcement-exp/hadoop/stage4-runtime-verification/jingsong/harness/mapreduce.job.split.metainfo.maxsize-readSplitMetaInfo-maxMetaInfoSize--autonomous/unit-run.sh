#!/bin/bash
# Stage-4 unit tier for o53 (B2e + A1/A2). Usage: unit-run.sh [--compile-only]
set -uo pipefail
R=/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:$PATH
M=$R/src/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core
T=$M/src/test/java/org/apache/hadoop/mapreduce/split/TestSplitMetaInfoMaxSize.java
mkdir -p $R/logs/unit $R/testdata
cp $R/harness/TestSplitMetaInfoMaxSize.java $T
echo "[$(date '+%F %T %Z')] md5 $(md5sum $T)"
cd $M
if [ "${1:-}" = --compile-only ]; then
  echo "+ mvn -B -o test-compile"; mvn -B -o test-compile > $R/logs/unit/mvn-compile.log 2>&1; rc=$?
  grep -E 'BUILD|ERROR' $R/logs/unit/mvn-compile.log | head -20; echo "rc=$rc"; exit $rc
fi
echo "+ mvn -B -o test -Dtest=TestSplitMetaInfoMaxSize -Dtest.build.data=$R/testdata -Dmaven-surefire-plugin.argLine=\"-Xmx2048m -XX:+UseParallelGC\""
timeout 1800 mvn -B -o test -Dtest=TestSplitMetaInfoMaxSize -Dtest.build.data=$R/testdata \
  -Dmaven-surefire-plugin.argLine="-Xmx2048m -XX:+UseParallelGC" > $R/logs/unit/mvn-test.log 2>&1; rc=$?
echo "[$(date '+%F %T %Z')] mvn rc=$rc"
grep -E 'Tests run:|BUILD' $R/logs/unit/mvn-test.log | tail -5
cp $M/target/surefire-reports/*TestSplitMetaInfoMaxSize* $R/logs/unit/ 2>/dev/null
grep -hE '^(JVM|FILE|CASE|BYPASS)' $R/logs/unit/*TestSplitMetaInfoMaxSize-output.txt > $R/logs/unit/lines.txt
wc -l $R/logs/unit/lines.txt
