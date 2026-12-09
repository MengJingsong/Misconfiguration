#!/usr/bin/env bash
# Unit tier (B2 as amended A1-A3), order 42, hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous.
# Runs ON the node (pc75). Usage: unit-run.sh precheck|run
#   precheck: copies the probe class into the per-case source copy and test-compiles hbase-server (no reading).
#   run:      runs the probe with surefire (online Maven, -Dhadoop.profile=3.0, -Dsurefire.Xmx=3g as filed (B2a): argLine -Xmx3g -Xms1000m),
#             then upstream TestSimpleRpcScheduler as a regression check; copies outputs to $U; removes target/test-data.
set -uo pipefail
MODE=${1:?precheck|run}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-offer-capacity-run1
H=$R/harness; SRC=$R/src; U=$R/unit; mkdir -p "$U"
LOG=$U/unit-run-$MODE.log
exec > >(tee -a "$LOG") 2>&1
echo "=== unit-run.sh $MODE start $(date '+%F %T %Z') epoch $(date +%s) host $(hostname -s)"
grep -q ' o42 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o42: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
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
  run)
    cmp "$H/$CLS.java" "$C1" || { echo "probe copy differs"; exit 4; }
    md5sum "$C1"
    cd "$SRC"
    for T in $CLS TestSimpleRpcScheduler; do
      echo "--- hbase-server $T start epoch $(date +%s) $(date -u '+%T UTC')"
      run mvn -B -pl hbase-server test -Dtest="$T" -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.Xmx=3g \
          -Dsurefire.failIfNoSpecifiedTests=false > "$U/mvn-$T.log" 2>&1
      echo "--- hbase-server $T end epoch $(date +%s) $(date -u '+%T UTC')"
      grep -E 'Tests run:|BUILD|ERROR\]' "$U/mvn-$T.log" | head -12
      cp hbase-server/target/surefire-reports/*"$T"*.txt "$U/" 2>/dev/null
      cp hbase-server/target/surefire-reports/TEST-*"$T"*.xml "$U/" 2>/dev/null
    done
    ls -la "$U"
    grep -hE '^O42-' "$U"/*"$CLS"-output.txt > "$U/lines-$CLS.txt" 2>/dev/null
    wc -l "$U/lines-$CLS.txt"
    grep -h 'Requested soft limit' "$U"/*"$CLS"-output.txt > "$U/warn-lines.txt"; echo "WARN lines: $(wc -l < "$U/warn-lines.txt")"
    echo "--- surefire counts"; grep -h 'Tests run:' "$U"/org.*.txt
    run rm -rf "$SRC/hbase-server/target/test-data"
    echo "--- java left: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l)"
    ;;
esac
echo "=== unit-run.sh $MODE end $(date '+%F %T %Z') epoch $(date +%s)"
