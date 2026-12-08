#!/usr/bin/env bash
# Unit tier (B2, as amended A1-A3) for hbase.bucketcache.size-blockFitsIntoTheCache-acceptableSize--autonomous, order 40.
# Runs ON the node (pc99). Usage: unit-run.sh precheck|run
#   precheck: copies the probe class into the per-case source copy and test-compiles hbase-server (no reading).
#   run:      runs the probe with surefire (online Maven, -Dhadoop.profile=3.0), copies the outputs to $U.
set -uo pipefail
MODE=${1:?precheck|run}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hbase.bucketcache.size-blockFitsIntoTheCache-acceptableSize-run1
H=$R/harness
SRC=$R/src; U=$R/unit; mkdir -p "$U"
LOG=$U/unit-run-$MODE.log
exec > >(tee -a "$LOG") 2>&1
echo "=== unit-run.sh $MODE start $(date '+%F %T %Z') epoch $(date +%s) host $(hostname -s)"
grep -q ' o40 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o40: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
java -version 2>&1; mvn -v 2>&1 | head -3
df -T "$SRC" | tail -1
CLS=TestPrefetchCapacityBound
C1=$SRC/hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/$CLS.java
run() { echo "+ $*"; "$@"; local rc=$?; echo "rc=$rc"; return $rc; }
case $MODE in
  precheck)
    run cp "$H/$CLS.java" "$C1"
    md5sum "$C1" "$H"/*.java
    (cd "$SRC" && git status --short)
    (cd "$SRC" && run mvn -B -pl hbase-server test-compile -Dhadoop.profile=3.0 > "$U/precheck-test-compile.log" 2>&1)
    grep -E 'BUILD|ERROR|Total time' "$U/precheck-test-compile.log" | tail -15
    ;;
  run)
    cmp "$H/$CLS.java" "$C1" || { echo "probe copy differs"; exit 4; }
    md5sum "$C1"
    cd "$SRC"
    rm -rf hbase-server/target/test-data hbase-server/target/surefire-reports
    echo "--- hbase-server $CLS start epoch $(date +%s) $(date -u '+%T UTC')"
    run mvn -B -pl hbase-server test -Dtest="$CLS" -Dhadoop.profile=3.0 -DfailIfNoTests=false \
        -Dsurefire.failIfNoSpecifiedTests=false > "$U/mvn-$CLS.log" 2>&1
    echo "--- hbase-server $CLS end epoch $(date +%s) $(date -u '+%T UTC')"
    grep -E 'Tests run:|BUILD|ERROR\]' "$U/mvn-$CLS.log" | head -12
    cp hbase-server/target/surefire-reports/*"$CLS"*.txt "$U/" 2>/dev/null
    cp hbase-server/target/surefire-reports/TEST-*"$CLS"*.xml "$U/" 2>/dev/null
    ls -la "$U"
    OUT=$(ls "$U"/*"$CLS"-output.txt)
    grep -h 'O40U' "$OUT" > "$U/lines-$CLS.txt"
    grep -h 'Interrupting prefetch for file' "$OUT" > "$U/warn-interrupting.txt"
    grep -h 'Free started because' "$OUT" > "$U/free-started.txt"
    grep -hE 'Cache totalSize=|Allocating cache' "$OUT" > "$U/cache-init.txt"
    wc -l "$U/lines-$CLS.txt" "$U/warn-interrupting.txt" "$U/free-started.txt" "$U/cache-init.txt"
    echo "--- surefire counts"; grep -h 'Tests run:' "$U"/*"$CLS".txt
    echo "--- test-data left:"; du -sh hbase-server/target/test-data 2>/dev/null
    echo "--- java left: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l)"
    ;;
esac
echo "=== unit-run.sh $MODE end $(date '+%F %T %Z') epoch $(date +%s)"
