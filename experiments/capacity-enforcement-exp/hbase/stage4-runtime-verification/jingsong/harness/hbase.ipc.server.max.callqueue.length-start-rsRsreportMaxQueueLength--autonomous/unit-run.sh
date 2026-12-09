#!/usr/bin/env bash
# Unit tier (B2 as amended A1-A4), order 47, hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous.
# Adapted from order 44's unit-run.sh. Runs ON the node (pc75). Usage: unit-run.sh precheck|instcheck|run
#   precheck: copies the probe class into the per-case source copy and test-compiles hbase-server (no reading).
#   run:      runs the probe with surefire (online Maven, -Dhadoop.profile=3.0, module-default argLine: no -DargLine),
#             then upstream TestFifoRpcScheduler as a regression check; copies outputs to $U; removes target/test-data.
set -uo pipefail
MODE=${1:?precheck|instcheck|run}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength-run1
H=$R/harness; SRC=$R/src; U=$R/unit; mkdir -p "$U"
LOG=$U/unit-run-$MODE.log
exec > >(tee -a "$LOG") 2>&1
echo "=== unit-run.sh $MODE start $(date '+%F %T %Z') epoch $(date +%s) host $(hostname -s)"
grep -q ' o47 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o47: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
java -version 2>&1; mvn -v 2>&1 | head -3
CLS=TestMasterFifoRsReportQueueCap
C1=$SRC/hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/$CLS.java
run() { echo "+ $*"; "$@"; local rc=$?; echo "rc=$rc"; return $rc; }
case $MODE in
  precheck)
    run cp "$H/$CLS.java" "$C1"
    md5sum "$C1" "$H/$CLS.java"
    (cd "$SRC" && git status --short)
    (cd "$SRC" && run mvn -B -pl hbase-server test-compile -Dhadoop.profile=3.0 > "$U/precheck-test-compile.log" 2>&1)
    grep -E 'BUILD|ERROR|Total time' "$U/precheck-test-compile.log" | tail -15
    ;;
  instcheck)   # pre-freeze instrument check: O47_MODE=instcheck runs W + arms IU0, IU1 only (no claim reading)
    run cp "$H/$CLS.java" "$C1"; md5sum "$C1"
    mkdir -p "$U/instcheck"; cd "$SRC"
    O47_MODE=instcheck run mvn -B -pl hbase-server test -Dtest="$CLS" -Dhadoop.profile=3.0 -DfailIfNoTests=false \
        -Dsurefire.failIfNoSpecifiedTests=false > "$U/instcheck/mvn-$CLS.log" 2>&1
    grep -E 'Tests run:|BUILD|ERROR\]' "$U/instcheck/mvn-$CLS.log" | head -12
    cp hbase-server/target/surefire-reports/*"$CLS"*.txt "$U/instcheck/" 2>/dev/null
    grep -hE '^O47U' "$U/instcheck/"*"$CLS"-output.txt > "$U/instcheck/lines-$CLS.txt" 2>/dev/null
    cat "$U/instcheck/lines-$CLS.txt"
    run rm -rf "$SRC/hbase-server/target/test-data" "$SRC/hbase-server/target/surefire-reports"
    ;;
  run)
    unset O47_MODE
    cmp "$H/$CLS.java" "$C1" || { echo "probe copy differs"; exit 4; }
    md5sum "$C1"
    cd "$SRC"
    for T in $CLS TestFifoRpcScheduler; do
      echo "--- hbase-server $T start epoch $(date +%s) $(date -u '+%T UTC')"
      run mvn -B -pl hbase-server test -Dtest="$T" -Dhadoop.profile=3.0 -DfailIfNoTests=false \
          -Dsurefire.failIfNoSpecifiedTests=false > "$U/mvn-$T.log" 2>&1
      echo "--- hbase-server $T end epoch $(date +%s) $(date -u '+%T UTC')"
      grep -E 'Tests run:|BUILD|ERROR\]' "$U/mvn-$T.log" | head -12
      cp hbase-server/target/surefire-reports/*"$T"*.txt "$U/" 2>/dev/null
      cp hbase-server/target/surefire-reports/TEST-*"$T"*.xml "$U/" 2>/dev/null
    done
    ls -la "$U"
    grep -hE '^O47U' "$U"/*"$CLS"-output.txt > "$U/lines-$CLS.txt" 2>/dev/null
    wc -l "$U/lines-$CLS.txt"
    echo "--- surefire counts"; grep -h 'Tests run:' "$U"/org.*.txt
    run rm -rf "$SRC/hbase-server/target/test-data"
    echo "--- java left: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l)"
    ;;
esac
echo "=== unit-run.sh $MODE end $(date '+%F %T %Z') epoch $(date +%s)"
