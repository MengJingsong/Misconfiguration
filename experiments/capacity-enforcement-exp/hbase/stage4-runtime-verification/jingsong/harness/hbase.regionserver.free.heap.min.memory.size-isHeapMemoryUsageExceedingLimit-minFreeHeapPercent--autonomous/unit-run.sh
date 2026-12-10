#!/usr/bin/env bash
# Unit tier (B2 as amended A1-A4, 2026-12-10), order 79,
# hbase.regionserver.free.heap.min.memory.size-isHeapMemoryUsageExceedingLimit-minFreeHeapPercent--autonomous.
# Runs ON the node (pc82). Usage: unit-run.sh precheck|instcheck|run
#   precheck : copy the probe-carrying TestHeapMemoryManager.java into the per-case source copy, test-compile (no reading)
#   instcheck: run the probe (pre-freeze) -> $U/instcheck/
#   run      : run the probe as frozen -> $U/main/, then the regression baseline (whole TestHeapMemoryManager +
#              TestMemorySizeUtil, recorded only) -> $U/main/regression/
# Maven online, -Dhadoop.profile=3.0, module-default argLine (no -DargLine). Never mvn install.
set -uo pipefail
MODE=${1:?precheck|instcheck|run}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hbase.regionserver.free.heap.min.memory.size-isHeapMemoryUsageExceedingLimit-minFreeHeapPercent-run1
H=$R/harness; SRC=$R/src; U=$R/unit; mkdir -p "$U"
LOG=$U/unit-run-$MODE.log
exec > >(tee -a "$LOG") 2>&1
echo "=== unit-run.sh $MODE start $(date '+%F %T %Z') epoch $(date +%s) host $(hostname -s)"
grep -q ' o79 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o79: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
java -version 2>&1; mvn -v 2>&1 | head -3
CLS=TestHeapMemoryManager
C1=$SRC/hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/$CLS.java
run() { echo "+ $*"; "$@"; local rc=$?; echo "rc=$rc"; return $rc; }
mvntest() {   # $1 = output dir, $2 = -Dtest value
  local O=$1 T=$2
  cd "$SRC"
  echo "--- mvn test $T start epoch $(date +%s) $(date -u '+%T UTC')"
  run mvn -B -pl hbase-server test -Dtest="$T" -Dhadoop.profile=3.0 -DfailIfNoTests=false \
      -Dsurefire.failIfNoSpecifiedTests=false -Dsurefire.firstPartForkCount=1 -Dsurefire.secondPartForkCount=1 \
      -Do79.out="$O/readings.txt" > "$O/mvn.log" 2>&1
  echo "--- mvn test $T end epoch $(date +%s) $(date -u '+%T UTC')"
  grep -E 'Tests run:|BUILD|ERROR\]' "$O/mvn.log" | head -14
  cp hbase-server/target/surefire-reports/*.txt "$O/" 2>/dev/null
  cp hbase-server/target/surefire-reports/TEST-*.xml "$O/" 2>/dev/null
  echo "--- surefire counts"; grep -h 'Tests run:' "$O"/org.*.txt
}
runprobe() {   # $1 = output subdir
  local O=$U/$1; rm -rf "$O"; mkdir -p "$O"
  cmp "$H/$CLS.java" "$C1" || { echo "probe copy differs"; exit 4; }
  sha256sum "$C1"
  rm -rf "$SRC/hbase-server/target/surefire-reports"
  mvntest "$O" "$CLS#testO79*"
  echo "O79-A lines: $(grep -c '^O79-A ' "$O/readings.txt")  O79-B lines: $(grep -c '^O79-B ' "$O/readings.txt")"
  # the HeapMemoryManager log lines (stderr of the forked JVM, in the -output.txt)
  grep -hE 'HeapMemoryManager|HeapMemoryTuner' "$O"/*"$CLS"-output.txt > "$O/hmm-lines.txt" 2>/dev/null
  echo "hmm lines: $(wc -l < "$O/hmm-lines.txt")"
  ls -la "$O"
}
case $MODE in
  precheck)
    run cp "$H/$CLS.java" "$C1"
    sha256sum "$C1" "$H/$CLS.java"
    (cd "$SRC" && git status --short)
    (cd "$SRC" && run mvn -B -pl hbase-server test-compile -Dhadoop.profile=3.0 > "$U/precheck-test-compile.log" 2>&1)
    grep -E 'BUILD|ERROR|Total time' "$U/precheck-test-compile.log" | tail -15
    ;;
  instcheck) runprobe instcheck ;;
  run)
    runprobe main
    O=$U/main/regression; mkdir -p "$O"; rm -rf "$SRC/hbase-server/target/surefire-reports"
    mvntest "$O" "TestHeapMemoryManager,TestMemorySizeUtil"
    ;;
esac
echo "=== unit-run.sh $MODE end $(date '+%F %T %Z') epoch $(date +%s)"
