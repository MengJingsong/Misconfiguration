#!/usr/bin/env bash
# Unit tier (B2 + A1/A2). Usage: unit-run.sh <R> [--compile-only]
set -u
R=${1:?R}; MODE=${2:-}
H=$(cd "$(dirname "$0")" && pwd)
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:$PATH
M=$R/src/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core
T=$M/src/test/java/org/apache/hadoop/mapred/TestTaskProgressReporter.java
OUT=$R/logs/unit; mkdir -p $OUT
log(){ echo "[$(date '+%F %T %Z')] $*"; }
if ! grep -q testSingleDiskLimitBoundary $T; then
  log "patching $T"
  python3 -I - "$T" "$H/testSingleDiskLimitBoundary.java" <<'PY'
import sys
p, m = sys.argv[1], sys.argv[2]
s = open(p).read().rstrip()
assert s.endswith("}")
s = s[:-1] + open(m).read()
s = s.replace("import java.io.File;\n", "import java.io.File;\nimport java.io.FileOutputStream;\nimport java.util.concurrent.atomic.AtomicBoolean;\n", 1)
open(p, "w").write(s + "\n")
PY
  git -C $R/src diff --stat
fi
cd $M
log "test-compile"
mvn -B -o test-compile > $OUT/mvn-test-compile.log 2>&1; rc=$?
log "test-compile rc=$rc $(grep -E 'BUILD (SUCCESS|FAILURE)' $OUT/mvn-test-compile.log)"
[ $rc -eq 0 ] || exit 1
[ "$MODE" = "--compile-only" ] && exit 0
run_arm(){ # name test props...
  local name=$1 test=$2; shift 2
  log "ARM $name: mvn -B -o test -Dtest=$test $*"
  rm -rf target/surefire-reports
  mvn -B -o test -Dtest=$test "$@" > $OUT/mvn-$name.log 2>&1
  log "ARM $name rc=$? $(grep -E 'Tests run:.*Fail' $OUT/mvn-$name.log | tail -1)"
  mkdir -p $OUT/$name; cp target/surefire-reports/*TestTaskProgressReporter* $OUT/$name/ 2>/dev/null
  grep -h '^S4 ' $OUT/$name/*-output.txt 2>/dev/null | sed "s/^/  $name: /"
}
run_arm U0 'TestTaskProgressReporter#testScratchDirSize'
run_arm U1 'TestTaskProgressReporter#testSingleDiskLimitBoundary' -Ds4.limit=1048576 -Ds4.kill=true -Ds4.interval=100
run_arm U2 'TestTaskProgressReporter#testSingleDiskLimitBoundary' -Ds4.limit=4194304 -Ds4.kill=true -Ds4.interval=100
run_arm U3 'TestTaskProgressReporter#testSingleDiskLimitBoundary' -Ds4.limit=1048576 -Ds4.kill=true -Ds4.interval=1000 -Ds4.stopmult=8
run_arm U4 'TestTaskProgressReporter#testSingleDiskLimitBoundary' -Ds4.limit=1048576 -Ds4.kill=false -Ds4.interval=100
run_arm U5 'TestTaskProgressReporter#testSingleDiskLimitBoundary' -Ds4.limit=-1 -Ds4.kill=true -Ds4.interval=100
log "unit tier done"
