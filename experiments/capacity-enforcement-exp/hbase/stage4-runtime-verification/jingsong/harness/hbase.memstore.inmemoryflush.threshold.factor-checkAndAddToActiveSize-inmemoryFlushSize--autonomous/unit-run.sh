#!/usr/bin/env bash
# Unit tier (B2 as amended A1-A4, 2026-12-10), order 71,
# hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize--autonomous.
# Runs ON the node (pc99). Usage: unit-run.sh precheck|instcheck|run
#   precheck : copy the probe into the per-case source copy and test-compile hbase-server (no reading).
#   instcheck: run the probe with N=30000 (pre-freeze) -> $U/instcheck/
#   run      : run the probe as frozen (N=50,000) -> $U/main/
# Maven online, -Dhadoop.profile=3.0, module-default argLine (no -DargLine). Never mvn install.
set -uo pipefail
MODE=${1:?precheck|instcheck|run}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize-run1
H=$R/harness; SRC=$R/src; U=$R/unit; mkdir -p "$U"
LOG=$U/unit-run-$MODE.log
exec > >(tee -a "$LOG") 2>&1
echo "=== unit-run.sh $MODE start $(date '+%F %T %Z') epoch $(date +%s) host $(hostname -s)"
grep -q ' o71 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o71: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
java -version 2>&1; mvn -v 2>&1 | head -3
CLS=TestInMemoryFlushThresholdProbe
C1=$SRC/hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/$CLS.java
run() { echo "+ $*"; "$@"; local rc=$?; echo "rc=$rc"; return $rc; }
runprobe() {   # $1 = output subdir, rest = extra -D
  local O=$U/$1; shift; rm -rf "$O"; mkdir -p "$O"
  cmp "$H/$CLS.java" "$C1" || { echo "probe copy differs"; exit 4; }
  md5sum "$C1"
  cd "$SRC"
  rm -rf hbase-server/target/surefire-reports hbase-server/target/test-data
  echo "--- hbase-server $CLS start epoch $(date +%s) $(date -u '+%T UTC')"
  run mvn -B -pl hbase-server test -Dtest="$CLS" -Dhadoop.profile=3.0 -DfailIfNoTests=false \
      -Dsurefire.failIfNoSpecifiedTests=false -Dsurefire.firstPartForkCount=1 -Dsurefire.secondPartForkCount=1 \
      "$@" > "$O/mvn-$CLS.log" 2>&1
  echo "--- hbase-server $CLS end epoch $(date +%s) $(date -u '+%T UTC')"
  grep -E 'Tests run:|BUILD|ERROR\]|Compiling' "$O/mvn-$CLS.log" | head -14
  cp hbase-server/target/surefire-reports/*"$CLS"*.txt "$O/" 2>/dev/null
  cp hbase-server/target/surefire-reports/TEST-*"$CLS"*.xml "$O/" 2>/dev/null
  grep -h '^PROBE ' "$O"/*"$CLS"-output.txt > "$O/probe-lines.txt" 2>/dev/null
  grep -h 'in-memory flush size threshold' "$O"/*"$CLS"-output.txt | sed -E 's/^.*(Store=)/\1/' > "$O/threshold-info-lines.txt" 2>/dev/null
  grep -h 'surefire.argLine\|Xmx' "$O/mvn-$CLS.log" | head -3
  echo "PROBE lines: $(wc -l < "$O/probe-lines.txt")"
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
    runprobe instcheck -Dprobe.n=30000 ;;
  run)
    runprobe main ;;
esac
J=$(ps -eo user,pid,comm | awk -v u="$USER" '$1==u && $3=="java"'); echo "java of $USER left: ${J:-none}"
echo "=== unit-run.sh $MODE end $(date '+%F %T %Z') epoch $(date +%s)"
