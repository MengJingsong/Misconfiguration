#!/usr/bin/env bash
# Unit tier (B2 as amended A1-A4, 2026-12-10), order 74, hbase.server.keyvalue.maxsize-checkCellSizeLimit-r.maxCellSize--autonomous.
# Runs ON the node (pc75). Usage: unit-run.sh precheck|instcheck|run
#   precheck : copy the probe into the per-case source copy and test-compile hbase-server (no reading).
#   instcheck: probe with lsmall=8192 lmid=262144 lover=1048576 n=2 (pre-freeze, other workload) -> $U/instcheck/
#   run      : probe as frozen (65536 / 1048576 / 4194304, n=5) -> $U/main/
# Maven online, -Dhadoop.profile=3.0, module-default argLine (no -DargLine). Never mvn install.
set -uo pipefail
MODE=${1:?precheck|instcheck|run}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hbase.server.keyvalue.maxsize-checkCellSizeLimit-r.maxCellSize-run1
H=$R/harness; SRC=$R/src; U=$R/unit; mkdir -p "$U"
LOG=$U/unit-run-$MODE.log
exec > >(tee -a "$LOG") 2>&1
echo "=== unit-run.sh $MODE start $(date '+%F %T %Z') epoch $(date +%s) host $(hostname -s)"
grep -q ' o74 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o74: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
java -version 2>&1; mvn -v 2>&1 | head -3
CLS=TestCellSizeLimitVerification
C1=$SRC/hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/$CLS.java
run() { echo "+ $*"; "$@"; local rc=$?; echo "rc=$rc"; return $rc; }
runprobe() {   # $1 = output subdir, rest = extra -D
  local O=$U/$1; shift; rm -rf "${O:?}"; mkdir -p "$O"
  cmp "$H/$CLS.java" "$C1" || { echo "probe copy differs"; exit 4; }
  md5sum "$C1"
  cd "$SRC"
  rm -f hbase-server/target/surefire-reports/*"$CLS"*
  echo "--- hbase-server $CLS start epoch $(date +%s) $(date -u '+%T UTC')"
  run mvn -B -pl hbase-server test -Dtest="$CLS" -Dhadoop.profile=3.0 -DfailIfNoTests=false \
      -Dsurefire.failIfNoSpecifiedTests=false -Dsurefire.firstPartForkCount=1 -Dsurefire.secondPartForkCount=1 \
      -Dcap.out="$O/readings.txt" "$@" > "$O/mvn-$CLS.log" 2>&1
  echo "--- hbase-server $CLS end epoch $(date +%s) $(date -u '+%T UTC')"
  grep -E 'Tests run:|BUILD|ERROR\]|Changes detected|Compiling' "$O/mvn-$CLS.log" | head -14
  cp hbase-server/target/surefire-reports/*"$CLS"*.txt "$O/" 2>/dev/null
  cp hbase-server/target/surefire-reports/TEST-*"$CLS"*.xml "$O/" 2>/dev/null
  grep -h "^TABLE\|^JVM\|^START\|^END\|^BATCH\|^APPEND\|^FLUSH" "$O/readings.txt" 2>/dev/null | cut -c1-400
  echo "PUT lines: $(grep -c '^PUT ' "$O/readings.txt" 2>/dev/null)"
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
    runprobe instcheck -Dcap.lsmall=8192 -Dcap.lmid=262144 -Dcap.lover=1048576 -Dcap.n=2 ;;
  run)
    runprobe main ;;
esac
echo "=== unit-run.sh $MODE end $(date '+%F %T %Z') epoch $(date +%s)"
