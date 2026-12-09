#!/usr/bin/env bash
# Unit tier (B2 as amended A1-A3), order 46, hbase.ipc.server.max.callqueue.length-start-maxQueueLength-2--autonomous.
# Adapted from order 44's unit-run.sh. Runs ON the node (pc72). Usage: unit-run.sh precheck|run
#   precheck: copies the probe classes into the per-case source copy and test-compiles hbase-server (no reading).
#   run:      runs TestMasterFifoQueueCap (U1/U2/U0, SmallTests), TestMasterFifoQueueCapMini (U3, MediumTests), then
#             upstream TestFifoRpcScheduler as a regression check, with surefire (online Maven, -Dhadoop.profile=3.0, the
#             module-default argLine -Xmx2200m -Xms1000m; no -DargLine); copies outputs to $U; removes target/test-data.
set -uo pipefail
MODE=${1:?precheck|run}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-start-maxQueueLength-2-run1
H=$R/harness; SRC=$R/src; U=$R/unit; mkdir -p "$U"
LOG=$U/unit-run-$MODE.log
exec > >(tee -a "$LOG") 2>&1
echo "=== unit-run.sh $MODE start $(date '+%F %T %Z') epoch $(date +%s) host $(hostname -s)"
grep -q ' o46 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o46: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
java -version 2>&1; mvn -v 2>&1 | head -3
D=$SRC/hbase-server/src/test/java/org/apache/hadoop/hbase/ipc
run() { echo "+ $*"; "$@"; local rc=$?; echo "rc=$rc"; return $rc; }
case $MODE in
  precheck)
    for c in TestMasterFifoQueueCap TestMasterFifoQueueCapMini; do run cp "$H/$c.java" "$D/$c.java"; md5sum "$D/$c.java" "$H/$c.java"; done
    (cd "$SRC" && git status --short)
    (cd "$SRC" && run mvn -B -pl hbase-server test-compile -Dhadoop.profile=3.0 > "$U/precheck-test-compile.log" 2>&1)
    grep -E 'BUILD|ERROR|Total time' "$U/precheck-test-compile.log" | tail -15
    ;;
  run)
    for c in TestMasterFifoQueueCap TestMasterFifoQueueCapMini; do cmp "$H/$c.java" "$D/$c.java" || { echo "probe copy differs: $c"; exit 4; }; md5sum "$D/$c.java"; done
    cd "$SRC"
    for T in TestMasterFifoQueueCap TestMasterFifoQueueCapMini TestFifoRpcScheduler; do
      echo "--- hbase-server $T start epoch $(date +%s) $(date -u '+%T UTC')"
      run mvn -B -pl hbase-server test -Dtest="$T" -Dhadoop.profile=3.0 -DfailIfNoTests=false \
          -Dsurefire.failIfNoSpecifiedTests=false > "$U/mvn-$T.log" 2>&1
      echo "--- hbase-server $T end epoch $(date +%s) $(date -u '+%T UTC')"
      grep -E 'Tests run:|BUILD|ERROR\]' "$U/mvn-$T.log" | head -12
      cp hbase-server/target/surefire-reports/*"$T".txt "$U/" 2>/dev/null
      cp hbase-server/target/surefire-reports/*"$T"-output.txt "$U/" 2>/dev/null
      cp hbase-server/target/surefire-reports/TEST-*"$T".xml "$U/" 2>/dev/null
    done
    ls -la "$U"
    grep -hE '^O46-' "$U"/*TestMasterFifoQueueCap-output.txt "$U"/*TestMasterFifoQueueCapMini-output.txt > "$U/lines-unit.txt" 2>/dev/null
    grep -hE 'Using MasterFifoRpcScheduler as call queue|for buffer allocation|Creating org.apache.hadoop.hbase.ipc.[A-Za-z]*RpcServer' \
      "$U"/*TestMasterFifoQueueCapMini-output.txt | cut -c1-300 > "$U/lines-u3-config.txt" 2>/dev/null
    wc -l "$U/lines-unit.txt" "$U/lines-u3-config.txt"
    echo "--- surefire counts"; grep -h 'Tests run:' "$U"/org.*.txt
    run rm -rf "$SRC/hbase-server/target/test-data"
    echo "--- java left: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l)"
    ;;
esac
echo "=== unit-run.sh $MODE end $(date '+%F %T %Z') epoch $(date +%s)"
