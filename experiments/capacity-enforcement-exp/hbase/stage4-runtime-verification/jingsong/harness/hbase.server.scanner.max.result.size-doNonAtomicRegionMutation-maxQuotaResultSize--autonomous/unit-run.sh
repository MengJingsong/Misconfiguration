#!/usr/bin/env bash
# Unit tier (B2 as amended, 2026-12-09), order 82, hbase.server.scanner.max.result.size-doNonAtomicRegionMutation-maxQuotaResultSize--autonomous.
# Runs ON the node (pc99). Usage: unit-run.sh precheck|instcheck|run
#   precheck : copy the probe into the per-case source copy and test-compile hbase-server (no reading).
#   instcheck: pre-freeze, rows=40, L in {262144, 104857600}, main + restart modes -> $U/instcheck-{main,restart}/
#   run      : as frozen (rows=400, L in {256Ki,1Mi,4Mi,100Mi}), main then restart -> $U/main/, $U/restart/
# Maven online, -Dhadoop.profile=3.0, module-default argLine (no -DargLine). Never mvn install.
set -uo pipefail
MODE=${1:?precheck|instcheck|run}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hbase.server.scanner.max.result.size-doNonAtomicRegionMutation-maxQuotaResultSize-run1
H=$R/harness; SRC=$R/src; U=$R/unit; mkdir -p "$U"
LOG=$U/unit-run-$MODE.log
exec > >(tee -a "$LOG") 2>&1
echo "=== unit-run.sh $MODE start $(date '+%F %T %Z') epoch $(date +%s) host $(hostname -s)"
grep -q ' o82 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o82: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
java -version 2>&1; mvn -v 2>&1 | head -3
CLS=TestO82MultiResponseCap
C1=$SRC/hbase-server/src/test/java/org/apache/hadoop/hbase/client/$CLS.java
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
      -Do82.out="$O/readings.txt" "$@" > "$O/mvn-$CLS.log" 2>&1
  echo "--- hbase-server $CLS end epoch $(date +%s) $(date -u '+%T UTC')"
  grep -E 'Tests run:|BUILD|ERROR\]|Compiling' "$O/mvn-$CLS.log" | head -14
  cp hbase-server/target/surefire-reports/*"$CLS"*.txt "$O/" 2>/dev/null
  cp hbase-server/target/surefire-reports/TEST-*"$CLS"*.xml "$O/" 2>/dev/null
  grep -h 'responseTooLarge' "$O"/*"$CLS"-output.txt 2>/dev/null | grep -c . | sed 's/^/responseTooLarge WARN lines: /'
  grep -h 'responseTooLarge' "$O"/*"$CLS"-output.txt 2>/dev/null | sed 's/.*(responseTooLarge)/(responseTooLarge)/' | cut -c1-400 > "$O/warn-lines.txt"
  echo "ARM lines: $(grep -c '^ARM ' "$O/readings.txt" 2>/dev/null)"
  echo "--- surefire counts"; grep -h 'Tests run:' "$O"/org.*.txt
  [ -f "$O"/*"$CLS"-output.txt ] && gzip -f "$O"/*"$CLS"-output.txt
  rm -rf hbase-server/target/test-data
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
    runprobe instcheck-main -Do82.mode=main -Do82.rows=40 -Do82.lvals=262144,104857600
    runprobe instcheck-restart -Do82.mode=restart -Do82.rows=40 ;;
  run)
    runprobe main -Do82.mode=main
    runprobe restart -Do82.mode=restart ;;
esac
echo "=== unit-run.sh $MODE end $(date '+%F %T %Z') epoch $(date +%s)"
