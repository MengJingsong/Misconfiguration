#!/usr/bin/env bash
# Stage-4 order 36, unit tier (B2 as amended A1-A4). Runs ON pc99 from $B/harness (copied from pc63).
# usage: unit-run.sh precheck   copy the test class into the per-case source copy and test-compile (no test runs)
#        unit-run.sh run        run TestBucketWriterQueueLengthCap once; readings -> $B/unit/unit-O36.txt
set -uo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME
B=/mydata/jingsong-s4-hbase/hbase.bucketcache.writer.queuelength-BucketCache-writerQLen-run1
S=$B/src; U=$B/unit; HN=$B/harness
MODE=${1:?precheck|run}
mkdir -p "$U"
LOG=$U/unit-run-$MODE.log
exec > >(tee -a "$LOG") 2>&1
ts() { echo "[$(date '+%F %T %Z') epoch=$(date +%s)] $*"; }
ts "unit-run.sh $MODE on $(hostname -s)"
owner=$(cat /mydata/s4/NODE-LOCK/owner 2>/dev/null || echo none)
ts "NODE-LOCK owner: $owner"
case "$owner" in "jingsong-hbase-s4 o36 "*) ;; *) ts "LOCK NOT OURS - stop"; exit 3;; esac
DST=$S/hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/bucket/TestBucketWriterQueueLengthCap.java
cp "$HN/TestBucketWriterQueueLengthCap.java" "$DST"
md5sum "$HN/TestBucketWriterQueueLengthCap.java" "$DST"
cd "$S"
git status --short
java -version 2>&1; mvn -v 2>&1 | head -3
if [ "$MODE" = precheck ]; then
  ts "mvn test-compile (hbase-server)"
  mvn -B -pl hbase-server test-compile -Dhadoop.profile=3.0 > "$U/mvn-test-compile.log" 2>&1; rc=$?
  grep -E "BUILD SUCCESS|BUILD FAILURE|ERROR" "$U/mvn-test-compile.log" | head -20
  ts "test-compile exit $rc"
  exit $rc
fi
if [ "$MODE" = run ]; then
  rm -f "$U/unit-O36.txt"
  export O36_OUT=$U/unit-O36.txt
  ts "mvn test -Dtest=TestBucketWriterQueueLengthCap"
  mvn -B -pl hbase-server test -Dtest=TestBucketWriterQueueLengthCap -Dhadoop.profile=3.0 \
    -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false > "$U/mvn-test.log" 2>&1; rc=$?
  ts "mvn exit $rc"
  grep -E "Tests run:|BUILD SUCCESS|BUILD FAILURE" "$U/mvn-test.log" | tail -5 | tee "$U/unit-counts.txt"
  mkdir -p "$U/surefire"
  cp "$S"/hbase-server/target/surefire-reports/*TestBucketWriterQueueLengthCap* "$U/surefire/" 2>/dev/null
  ls -la "$U/surefire"
  ts "readings:"; cat "$U/unit-O36.txt"
  ts "java processes left: $(ps -eo user,pid,comm | awk -v u=$USER '$1==u && $3=="java"' | wc -l)"
fi
