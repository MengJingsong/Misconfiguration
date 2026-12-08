#!/usr/bin/env bash
# Unit tier (B2, as amended A1-A3) for hbase.lru.max.block.size-cacheBlock-maxBlockSize-2--autonomous, order 26.
# Runs ON the node (pc75). Usage: unit-run.sh precheck|run
#   precheck: copies the test class into the per-case source copy and test-compiles hbase-server (no reading).
#   run:      runs the test once in a surefire fork (online Maven, -Dhadoop.profile=3.0), copies outputs to $U.
set -uo pipefail
MODE=${1:?precheck|run}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
unset HADOOP_HOME
B=/mydata/jingsong-s4-hbase/hbase.lru.max.block.size-cacheBlock-maxBlockSize-2-run1
H=$B/harness
SRC=$B/src; U=$B/unit; mkdir -p "$U"
MOD=hbase-server
CLS=TestLruAdaptiveMaxBlockSizeCap
LOG=$U/unit-run-$MODE.log
exec > >(tee -a "$LOG") 2>&1
echo "=== unit-run.sh $MODE start $(date '+%F %T %Z') epoch $(date +%s) ($(date -u '+%T UTC')) host $(hostname -s)"
grep -q ' o26 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o26: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
java -version 2>&1; mvn -v 2>&1 | head -3
T=$SRC/$MOD/src/test/java/org/apache/hadoop/hbase/io/hfile/$CLS.java
run() { echo "+ $*"; "$@"; local rc=$?; echo "rc=$rc"; return $rc; }
case $MODE in
  precheck)
    run cp "$H/$CLS.java" "$T"
    md5sum "$T" "$H/$CLS.java"
    (cd "$SRC" && git status --short)
    cd "$SRC" && run mvn -B -pl $MOD test-compile -Dhadoop.profile=3.0 > "$U/precheck-test-compile.log" 2>&1
    grep -E 'BUILD|ERROR|Total time' "$U/precheck-test-compile.log" | tail -12
    ls -la "$SRC/$MOD/target/test-classes/org/apache/hadoop/hbase/io/hfile/$CLS.class"
    ;;
  run)
    cmp "$H/$CLS.java" "$T" || { echo "test class copy differs"; exit 4; }
    md5sum "$T"
    cd "$SRC"
    rm -rf $MOD/target/surefire-reports/*$CLS* $MOD/target/test-data
    echo "--- test start epoch $(date +%s) $(date -u '+%T UTC')"
    run mvn -B -pl $MOD test -Dtest="$CLS" -Dhadoop.profile=3.0 -DfailIfNoTests=false \
        -Dsurefire.failIfNoSpecifiedTests=false > "$U/mvn-test.log" 2>&1
    echo "--- test end epoch $(date +%s) $(date -u '+%T UTC')"
    grep -E 'Tests run:|BUILD|ERROR\]' "$U/mvn-test.log" | head -12
    mkdir -p "$U/reports"
    cp $MOD/target/surefire-reports/*$CLS* "$U/reports/" 2>/dev/null
    ls -la "$U/reports"
    grep -h '^MAXBLK' "$U/reports"/*-output.txt > "$U/unit-MAXBLK.txt" 2>/dev/null
    grep -h 'Trying to cache too large a block' "$U/reports"/*-output.txt | cut -c1-400 > "$U/unit-warn.txt" 2>/dev/null
    grep -h 'Tests run:' "$U/reports"/*$CLS.txt > "$U/unit-counts.txt" 2>/dev/null
    cat "$U/unit-MAXBLK.txt" "$U/unit-warn.txt" "$U/unit-counts.txt"
    echo "--- java left: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l)"
    ;;
esac
echo "=== unit-run.sh $MODE end $(date '+%F %T %Z') epoch $(date +%s)"
