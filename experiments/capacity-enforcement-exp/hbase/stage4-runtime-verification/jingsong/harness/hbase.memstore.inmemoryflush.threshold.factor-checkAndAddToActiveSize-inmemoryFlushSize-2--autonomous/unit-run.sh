#!/usr/bin/env bash
# Unit tier (B2 as amended A1-A3, 2026-12-10), order 72,
# hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize-2--autonomous.
# Runs ON the node (pc72). Usage: unit-run.sh precheck|instcheck|run
#   precheck : copy the probe into the per-case source copy and test-compile hbase-server (no reading).
#   instcheck: run the probe with N=12000 (pre-freeze) -> $U/instcheck/
#   run      : run the probe as frozen (N=60000, w0 + u1..u9) -> $U/main/
# Maven online, -Dhadoop.profile=3.0, module-default argLine (no -DargLine). Never mvn install.
set -uo pipefail
MODE=${1:?precheck|instcheck|run}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize-2-run1
H=$R/harness; SRC=$R/src; U=$R/unit; mkdir -p "$U"
LOG=$U/unit-run-$MODE.log
exec > >(tee -a "$LOG") 2>&1
echo "=== unit-run.sh $MODE start $(date '+%F %T %Z') epoch $(date +%s) host $(hostname -s)"
grep -q ' o72 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o72: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
java -version 2>&1; mvn -v 2>&1 | head -3
CLS=TestInMemoryFlushThresholdBound
C1=$SRC/hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/$CLS.java
run() { echo "+ $*"; "$@"; local rc=$?; echo "rc=$rc"; return $rc; }
runprobe() {   # $1 = output subdir, rest = extra -D
  local O=$U/$1; shift; rm -rf "$O"; mkdir -p "$O"
  cmp "$H/$CLS.java" "$C1" || { echo "probe copy differs"; exit 4; }
  md5sum "$C1"
  cd "$SRC"
  echo "--- hbase-server $CLS start epoch $(date +%s) $(date -u '+%T UTC')"
  run mvn -B -pl hbase-server test -Dtest="$CLS" -Dhadoop.profile=3.0 -DfailIfNoTests=false \
      -Dsurefire.failIfNoSpecifiedTests=false -Dsurefire.firstPartForkCount=1 -Dsurefire.secondPartForkCount=1 \
      -Dimf.out="$O/readings.txt" "$@" > "$O/mvn-$CLS.log" 2>&1
  echo "--- hbase-server $CLS end epoch $(date +%s) $(date -u '+%T UTC')"
  grep -E 'Tests run:|BUILD|ERROR\]|Changes detected|Compiling' "$O/mvn-$CLS.log" | head -14
  cp hbase-server/target/surefire-reports/*"$CLS"*.txt "$O/" 2>/dev/null
  cp hbase-server/target/surefire-reports/TEST-*"$CLS"*.xml "$O/" 2>/dev/null
  grep -hE 'in-memory flush size threshold' "$O"/*"$CLS"-output.txt > "$O/threshold-lines.txt" 2>/dev/null
  echo "IMF-RESULT lines: $(grep -c '^IMF-RESULT ' "$O/readings.txt" 2>/dev/null); IMF-ERROR lines: $(grep -c '^IMF-ERROR' "$O/readings.txt" 2>/dev/null)"
  echo "--- surefire counts"; grep -h 'Tests run:' "$O"/org.*.txt
  ls -la "$O"
}
case $MODE in
  precheck)
    run cp "$H/$CLS.java" "$C1"
    md5sum "$C1" "$H/$CLS.java"
    (cd "$SRC" && git status --short)
    (cd "$SRC" && run mvn -B -pl hbase-server test-compile -Dhadoop.profile=3.0 > "$U/precheck-test-compile.log" 2>&1)
    grep -E 'BUILD|ERROR|Total time' "$U/precheck-test-compile.log" | tail -15
    ;;
  instcheck)
    runprobe instcheck -Dimf.n=12000 ;;
  run)
    runprobe main ;;
esac
echo "=== unit-run.sh $MODE end $(date '+%F %T %Z') epoch $(date +%s)"
