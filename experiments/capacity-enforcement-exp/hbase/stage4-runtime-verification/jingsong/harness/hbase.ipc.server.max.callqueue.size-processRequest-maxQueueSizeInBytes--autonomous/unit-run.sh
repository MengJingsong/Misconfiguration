#!/usr/bin/env bash
# Unit tier (B2 as amended A1-A4), order 55, hbase.ipc.server.max.callqueue.size-processRequest-maxQueueSizeInBytes--autonomous.
# Runs ON the node (pc89). Usage: unit-run.sh precheck | arm <NAME> <CAP> [K]
#   precheck: copies the probe into the per-case source copy and test-compiles hbase-server (no reading).
#   arm:      one surefire fork of TestCallQueueSizeCap with -Dcq.cap=<CAP> -Dcq.calls=<K, default 64> -Dcq.value=4194304
#             (online Maven, -Dhadoop.profile=3.0, default surefire argLine), outputs copied to $U/<NAME>/.
set -uo pipefail
MODE=${1:?precheck|arm}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.size-processRequest-maxQueueSizeInBytes-run1
H=$R/harness; SRC=$R/src; U=$R/unit; mkdir -p "$U"
LOG=$U/unit-run-$MODE${2:+-$2}.log
exec > >(tee -a "$LOG") 2>&1
echo "=== unit-run.sh $* start $(date '+%F %T %Z') epoch $(date +%s) host $(hostname -s)"
grep -q ' o55 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o55: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
CLS=TestCallQueueSizeCap
C1=$SRC/hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/$CLS.java
run() { echo "+ $*"; "$@"; local rc=$?; echo "rc=$rc"; return $rc; }
case $MODE in
  precheck)
    java -version 2>&1; mvn -v 2>&1 | head -3
    run cp "$H/$CLS.java" "$C1"
    md5sum "$C1" "$H/$CLS.java"
    (cd "$SRC" && git status --short)
    (cd "$SRC" && run mvn -B -pl hbase-server test-compile -Dhadoop.profile=3.0 > "$U/precheck-test-compile.log" 2>&1)
    grep -E 'BUILD|ERROR|Total time' "$U/precheck-test-compile.log" | tail -15
    ;;
  arm)
    A=${2:?name}; CAP=${3:?cap}; K=${4:-64}
    cmp "$H/$CLS.java" "$C1" || { echo "probe copy differs"; exit 4; }
    md5sum "$C1"
    O=$U/$A; rm -rf "$O"; mkdir -p "$O"
    [ -z "$(ps -eo user,pid,comm | awk '$3=="java"')" ] || { echo "java running before arm"; ps -eo user,pid,comm,args | awk '$3=="java"' | cut -c1-200; exit 5; }
    cd "$SRC"
    rm -f hbase-server/target/surefire-reports/*"$CLS"*
    echo "--- $A cap=$CAP K=$K start epoch $(date +%s) $(date -u '+%T UTC')"
    run mvn -B -pl hbase-server test -Dtest="$CLS" -Dhadoop.profile=3.0 -DfailIfNoTests=false \
        -Dsurefire.failIfNoSpecifiedTests=false -Dcq.cap="$CAP" -Dcq.calls="$K" -Dcq.value=4194304 -Dcq.arm="$A" \
        > "$O/mvn.log" 2>&1
    echo "--- $A end epoch $(date +%s) $(date -u '+%T UTC')"
    grep -E 'Tests run:|BUILD|ERROR\]' "$O/mvn.log" | head -12
    cp hbase-server/target/surefire-reports/*"$CLS"*.txt "$O/" 2>/dev/null
    cp hbase-server/target/surefire-reports/TEST-*"$CLS"*.xml "$O/" 2>/dev/null
    grep -hE 'CQ(RESULT|INFO|REJECT) ' "$O"/*"$CLS"-output.txt > "$O/cq-lines.txt" 2>/dev/null
    cat "$O/cq-lines.txt" | cut -c1-900
    grep -hE 'Using .* for buffer allocation' "$O"/*"$CLS"-output.txt | head -3 > "$O/allocator-lines.txt"; cat "$O/allocator-lines.txt" | cut -c1-300
    echo "--- surefire counts"; grep -h 'Tests run:' "$O"/org.*.txt
    gzip -f "$O"/*-output.txt
    run rm -rf "$SRC/hbase-server/target/test-data"
    sleep 2
    echo "--- java left: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l)"
    ;;
esac
echo "=== unit-run.sh $* end $(date '+%F %T %Z') epoch $(date +%s)"
