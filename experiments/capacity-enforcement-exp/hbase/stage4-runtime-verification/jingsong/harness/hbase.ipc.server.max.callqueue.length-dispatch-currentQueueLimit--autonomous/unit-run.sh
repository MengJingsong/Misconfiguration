#!/usr/bin/env bash
# Unit tier (B2 as amended A1-A3, 2026-12-08), order 52, hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit--autonomous.
# Runs ON the node (pc75). Usage: unit-run.sh precheck|instcheck|run
#   instcheck: pre-freeze instrument check: the probe with O52_MODE=instcheck (reduced arms) only; outputs to $U/instcheck/.
#   precheck: copies the probe class into the per-case source copy and test-compiles hbase-server (no reading).
#   run:      runs the probe with surefire (online Maven, -Dhadoop.profile=3.0, module-default argLine: -Xmx2200m -Xms1000m),
#             then upstream TestSimpleRpcScheduler as a regression check; copies outputs to $U; removes target/test-data.
set -uo pipefail
MODE=${1:?precheck|instcheck|run}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit-run1
H=$R/harness; SRC=$R/src; U=$R/unit; [ "$MODE" = instcheck ] && U=$R/unit/instcheck; mkdir -p "$U"
LOG=$U/unit-run-$MODE.log
exec > >(tee -a "$LOG") 2>&1
echo "=== unit-run.sh $MODE start $(date '+%F %T %Z') epoch $(date +%s) host $(hostname -s)"
grep -q ' o52 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o52: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
java -version 2>&1; mvn -v 2>&1 | head -3
CLS=TestCallQueueLengthCap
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
  run|instcheck)
    cmp "$H/$CLS.java" "$C1" || { echo "probe copy differs"; exit 4; }
    md5sum "$C1"
    cd "$SRC"
    TS="$CLS TestSimpleRpcScheduler"; [ "$MODE" = instcheck ] && { TS=$CLS; export O52_MODE=instcheck; }
    echo "O52_MODE=${O52_MODE:-run}"
    for T in $TS; do
      echo "--- hbase-server $T start epoch $(date +%s) $(date -u '+%T UTC')"
      run mvn -B -pl hbase-server test -Dtest="$T" -Dhadoop.profile=3.0 -DfailIfNoTests=false \
          -Dsurefire.failIfNoSpecifiedTests=false > "$U/mvn-$T.log" 2>&1
      echo "--- hbase-server $T end epoch $(date +%s) $(date -u '+%T UTC')"
      grep -E 'Tests run:|BUILD|ERROR\]' "$U/mvn-$T.log" | head -12
      cp hbase-server/target/surefire-reports/*"$T"*.txt "$U/" 2>/dev/null
      cp hbase-server/target/surefire-reports/TEST-*"$T"*.xml "$U/" 2>/dev/null
    done
    ls -la "$U"
    grep -hE '^O52-' "$U"/*"$CLS"-output.txt > "$U/lines-$CLS.txt" 2>/dev/null
    wc -l "$U/lines-$CLS.txt"
    grep -h 'Requested soft limit' "$U"/*"$CLS"-output.txt > "$U/warn-lines.txt"; echo "WARN lines: $(wc -l < "$U/warn-lines.txt")"
    echo "--- surefire counts"; grep -h 'Tests run:' "$U"/org.*.txt
    run rm -rf "$SRC/hbase-server/target/test-data"
    echo "--- java left: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l)"
    ;;
esac
echo "=== unit-run.sh $MODE end $(date '+%F %T %Z') epoch $(date +%s)"
