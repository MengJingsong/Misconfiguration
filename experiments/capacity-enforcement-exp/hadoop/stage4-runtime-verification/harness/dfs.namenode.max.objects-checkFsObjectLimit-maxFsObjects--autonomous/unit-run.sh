#!/usr/bin/env bash
# Stage-4 unit tier (B2, amended 2026-11-25) for dfs.namenode.max.objects-checkFsObjectLimit-maxFsObjects--autonomous.
# Runs on pc72. Usage: unit-run.sh compile | run <M> | stock
#   compile: copy the test class into the copy and test-compile hadoop-hdfs (instrument check)
#   run M:   mvn -o test -Dtest=TestMaxObjectsCap -Dcap.max=M; save surefire output and the result lines
#   stock:   B2e step 3, TestFileLimit#testFileLimit
# Every command and its output goes to $LOGS/unit-run.log (append).
set -uo pipefail
MODE=${1:?compile|run|stock}
R=/mydata/jingsong-s4/dfs.namenode.max.objects-checkFsObjectLimit-maxFsObjects-run1
H=$R/harness; SRC=$R/src; LOGS=$R/logs/unit
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:$PATH
mkdir -p "$LOGS"
exec > >(tee -a "$LOGS/unit-run.log") 2>&1
run() { echo "+ $*  [$(date '+%F %T %Z')]"; "$@"; local rc=$?; echo "  rc=$rc"; return $rc; }
echo "=== unit-run.sh $* start $(date '+%F %T %Z') host=$(hostname)"
[ -d "$SRC/.git" ] || { echo "STOP: no source copy $SRC"; exit 1; }
T=$SRC/hadoop-hdfs-project/hadoop-hdfs/src/test/java/org/apache/hadoop/hdfs/server/namenode/TestMaxObjectsCap.java
run cp "$H/TestMaxObjectsCap.java" "$T" || exit 1
run md5sum "$H/TestMaxObjectsCap.java" "$T"
cd "$SRC" || exit 1
run git -C "$SRC" status --short
SR=$SRC/hadoop-hdfs-project/hadoop-hdfs/target/surefire-reports
case "$MODE" in
compile)
  run mvn -B -o -pl hadoop-hdfs-project/hadoop-hdfs test-compile -Dmaven.javadoc.skip=true > "$LOGS/compile.log" 2>&1
  echo "compile rc=$?"; grep -E "BUILD (SUCCESS|FAILURE)|ERROR" "$LOGS/compile.log" | head -20 ;;
run)
  M=${2:?M}
  rm -rf "${R:?}/minidfs-${M:?}"
  run mvn -B -o -pl hadoop-hdfs-project/hadoop-hdfs test -Dtest=TestMaxObjectsCap -DfailIfNoTests=false \
    -Dsurefire.fork.timeout=3600 -Dcap.max=$M -Do37.basedir=$R/minidfs-$M -DtrimStackTrace=false -Dmaven.javadoc.skip=true > "$LOGS/test-$M.log" 2>&1
  echo "mvn rc=$? (surefire counts are authoritative, not rc)"
  grep -E "Tests run:|BUILD (SUCCESS|FAILURE)" "$LOGS/test-$M.log" | tail -3
  mkdir -p "$LOGS/surefire-$M"
  run cp "$SR"/*TestMaxObjectsCap* "$LOGS/surefire-$M/"
  O=$(ls "$LOGS/surefire-$M/"*TestMaxObjectsCap-output.txt)
  grep -hE '^CSV,' "$O" > "$LOGS/csv-$M.csv"
  grep -hE '^(SETUP|RESULT|FIRSTREFUSAL|OTHERERROR|FILLED|DEEP|AFTER|RESTARTED|AFTERRELOAD|HEAP|SKIP),' "$O" > "$LOGS/results-$M.txt"
  echo "CSV lines: $(wc -l < "$LOGS/csv-$M.csv")"; cat "$LOGS/results-$M.txt"
  run du -sh "$R/minidfs-$M" ;;
stock)
  run mvn -B -o -pl hadoop-hdfs-project/hadoop-hdfs test -Dtest=TestFileLimit#testFileLimit -DfailIfNoTests=false \
    -Dmaven.javadoc.skip=true > "$LOGS/test-stock-TestFileLimit.log" 2>&1
  echo "mvn rc=$?"; grep -E "Tests run:|BUILD (SUCCESS|FAILURE)" "$LOGS/test-stock-TestFileLimit.log" | tail -3 ;;
esac
echo "=== unit-run.sh $* end $(date '+%F %T %Z')"
