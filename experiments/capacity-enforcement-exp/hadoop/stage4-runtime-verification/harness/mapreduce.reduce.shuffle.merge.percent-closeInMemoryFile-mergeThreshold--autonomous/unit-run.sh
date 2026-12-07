#!/usr/bin/env bash
# Unit tier (B2 + A1/A2) for order 54 on pc75. Usage: unit-run.sh <run-dir> <harness-dir>
set -uo pipefail
R=${1:?}; HD=${2:?}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:$PATH
mkdir -p $R/logs/unit
exec > >(tee -a $R/logs/unit/unit-run.log) 2>&1
set -x
date +'%F %T %Z'; hostname
REPO=/proj/misconfiguration-PG0/git-repos/Misconfiguration
git -C $REPO status --short systems/hadoop/source | head -3
[ -d $R/src ] || $REPO/experiments/capacity-enforcement-exp/hadoop/stage4-runtime-verification/jingsong/copy-source.sh $R/src || exit 1
CORE=$R/src/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core
cp $HD/TestMergeThresholdProbe.java $CORE/src/test/java/org/apache/hadoop/mapreduce/task/reduce/
md5sum $CORE/src/test/java/org/apache/hadoop/mapreduce/task/reduce/TestMergeThresholdProbe.java
cd $CORE
if [ "${3:-}" = "--compile-only" ]; then mvn -B -o -q test-compile; echo "rc=$?"; exit; fi
mvn -B -o test -Dtest=TestMergeThresholdProbe 2>&1 | tail -40
cp target/surefire-reports/*TestMergeThresholdProbe* $R/logs/unit/
grep -hE '^(JVM|PROBE|MERGE|INVALID)' $R/logs/unit/*TestMergeThresholdProbe-output.txt > $R/logs/unit/probe-lines.txt
grep -E '^(PROBE|INVALID)' $R/logs/unit/probe-lines.txt
date +'%F %T %Z'
