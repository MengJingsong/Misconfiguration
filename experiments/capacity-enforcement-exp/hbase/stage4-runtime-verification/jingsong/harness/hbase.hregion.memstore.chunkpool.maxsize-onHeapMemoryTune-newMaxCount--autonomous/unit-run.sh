#!/usr/bin/env bash
# Unit tier (B2 as amended A1-A4, 2026-12-10), order 69,
# hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount--autonomous.
# Runs ON the node (pc75). Usage: unit-run.sh precheck | arm <phase> <rep> <T>
#   precheck : copy the probe into the per-case source copy and test-compile hbase-server (no reading).
#   arm      : one surefire JVM with S4_TARGET_MB=T (both test methods) -> $U/<phase>/<rep>-T<T>/
# Maven online, -Dhadoop.profile=3.0, module-default argLine (no -DargLine). Never mvn install.
set -uo pipefail
MODE=${1:?precheck|arm}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount-run1
H=$R/harness; SRC=$R/src; U=$R/unit; mkdir -p "$U"
CLS=TestChunkPoolShrinkS4
C1=$SRC/hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/$CLS.java
run() { echo "+ $*"; "$@"; local rc=$?; echo "rc=$rc"; return $rc; }
lockcheck() { grep -q ' o69 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o69: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }; }
case $MODE in
  precheck)
    exec > >(tee -a "$U/unit-precheck.log") 2>&1
    echo "=== unit-run.sh precheck start $(date '+%F %T %Z') epoch $(date +%s) host $(hostname -s)"
    lockcheck; command -v hadoop && { echo "hadoop on PATH"; exit 3; }
    java -version 2>&1; mvn -v 2>&1 | head -3
    run cp "$H/$CLS.java" "$C1"
    md5sum "$C1" "$H/$CLS.java"
    (cd "$SRC" && git status --short)
    (cd "$SRC" && run mvn -B -pl hbase-server test-compile -Dhadoop.profile=3.0 > "$U/precheck-test-compile.log" 2>&1)
    grep -E 'BUILD|ERROR|Total time' "$U/precheck-test-compile.log" | tail -15
    ;;
  arm)
    PH=${2:?phase}; REP=${3:?rep}; T=${4:?T}
    O=$U/$PH/$REP-T$T; [ -e "$O" ] && { echo "$O exists"; exit 2; }; mkdir -p "$O"
    exec > >(tee -a "$O/unit-run.log") 2>&1
    echo "=== unit-run.sh arm $PH $REP T=$T start $(date '+%F %T %Z') epoch $(date +%s) host $(hostname -s)"
    lockcheck; command -v hadoop && { echo "hadoop on PATH"; exit 3; }
    cmp "$H/$CLS.java" "$C1" || { echo "probe copy differs"; exit 4; }
    md5sum "$C1"
    cd "$SRC"
    rm -f hbase-server/target/surefire-reports/*"$CLS"*
    export S4_TARGET_MB=$T S4_OUT=$O
    run mvn -B -pl hbase-server test -Dtest="$CLS" -Dhadoop.profile=3.0 -DfailIfNoTests=false \
        -Dsurefire.failIfNoSpecifiedTests=false -Dsurefire.firstPartForkCount=1 -Dsurefire.secondPartForkCount=1 \
        > "$O/mvn.log" 2>&1
    grep -E 'Tests run:|BUILD|ERROR\]' "$O/mvn.log" | head -10
    cp hbase-server/target/surefire-reports/*"$CLS"*.txt "$O/" 2>/dev/null
    cp hbase-server/target/surefire-reports/TEST-*"$CLS"*.xml "$O/" 2>/dev/null
    grep -h '^S4 ' "$O"/*"$CLS"-output.txt > "$O/s4-lines.txt" 2>/dev/null
    grep -h -- '-Xmx\|argLine' "$O/mvn.log" | head -3
    echo "S4 lines: $(wc -l < "$O/s4-lines.txt")"; grep -h 'Tests run:' "$O"/org.*.txt
    echo "=== unit-run.sh arm end $(date '+%F %T %Z') epoch $(date +%s)"
    ;;
esac
