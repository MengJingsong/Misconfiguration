#!/usr/bin/env bash
# Unit tier (B2 as amended A1-A2, 2026-12-10), order 85,
# hbase.regionserver.global.memstore.size-isAboveHighWaterMark-globalMemStoreLimit--autonomous.
# Runs ON the node (pc99). Usage: unit-run.sh precheck | arms <phase> <arm> [<arm> ...]
#   precheck : copy the probe into the per-case source copy and test-compile hbase-server (no reading).
#   arms     : one mvn surefire run per arm (fresh JVM, -Dsurefire.Xmx=3g as B2a), output under $U/<phase>/<arm>/,
#              readings appended to $U/<phase>/readings.txt; 'GMC-LOG <arm> blocking=<n> unblocking=<n> ...' lines
#              (counts from the surefire -output.txt) appended to the same file. Maven online, -Dhadoop.profile=3.0.
set -uo pipefail
MODE=${1:?precheck|arms}; shift
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hbase.regionserver.global.memstore.size-isAboveHighWaterMark-globalMemStoreLimit-run1
H=$R/harness; SRC=$R/src; U=$R/unit; mkdir -p "$U"
LOG=$U/unit-run-$MODE${1:+-$1}.log
exec > >(tee -a "$LOG") 2>&1
echo "=== unit-run.sh $MODE $* start $(date '+%F %T %Z') epoch $(date +%s) host $(hostname -s)"
grep -q ' o85 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o85: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
java -version 2>&1; mvn -v 2>&1 | head -3
CLS=TestGlobalMemStoreLimitCap
C1=$SRC/hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/$CLS.java
run() { echo "+ $*"; "$@"; local rc=$?; echo "rc=$rc"; return $rc; }
case $MODE in
  precheck)
    run cp "$H/$CLS.java" "$C1"
    md5sum "$C1" "$H/$CLS.java"
    (cd "$SRC" && git status --short)
    (cd "$SRC" && run mvn -B -pl hbase-server test-compile -Dhadoop.profile=3.0 > "$U/precheck-test-compile.log" 2>&1)
    grep -E 'BUILD|ERROR|Total time' "$U/precheck-test-compile.log" | tail -15
    ;;
  arms)
    PH=${1:?phase}; shift
    for ARM in "$@"; do
      O=$U/$PH/$ARM; [ -e "$O" ] && { echo "$O exists"; exit 2; }; mkdir -p "$O"
      cmp "$H/$CLS.java" "$C1" || { echo "probe copy differs"; exit 4; }
      cd "$SRC"; rm -rf hbase-server/target/test-data hbase-server/target/surefire-reports
      echo "--- arm $ARM start epoch $(date +%s) $(date -u '+%T UTC')"
      run mvn -B -pl hbase-server test -Dtest="$CLS" -Dhadoop.profile=3.0 -DfailIfNoTests=false \
        -Dsurefire.failIfNoSpecifiedTests=false -Dsurefire.firstPartForkCount=1 -Dsurefire.secondPartForkCount=1 \
        -Dsurefire.Xmx=3g -Dgmc.arm="$ARM" -Dgmc.out="$U/$PH/readings.txt" > "$O/mvn.log" 2>&1
      echo "--- arm $ARM end epoch $(date +%s) $(date -u '+%T UTC')"
      grep -E 'Tests run:|BUILD|ERROR\]' "$O/mvn.log" | head -8
      cp hbase-server/target/surefire-reports/*"$CLS"*.txt "$O/" 2>/dev/null
      cp hbase-server/target/surefire-reports/TEST-*"$CLS"*.xml "$O/" 2>/dev/null
      OUT=$(ls "$O"/*"$CLS"-output.txt 2>/dev/null | head -1)
      if [ -n "$OUT" ]; then
        grep -E 'Blocking updates|Unblocking updates|above high water mark|globalMemStoreLimit=|tuneOn=|too busy|Too many WALs|too many store files|MemStoreChunkPool with|OutOfMemory|Finished flush of' "$OUT" > "$O/log-lines.txt"
        B=$(grep -c 'Blocking updates: global memstore heapsize' "$OUT"); UB=$(grep -c 'Unblocking updates for server' "$OUT")
        TB=$(grep -ci 'RegionTooBusyException\|Over memstore limit' "$OUT"); TW=$(grep -c 'Too many WALs' "$OUT")
        TN=$(grep -o 'tuneOn=[a-z]*' "$OUT" | head -1)
        echo "GMC-LOG $ARM blocking=$B unblocking=$UB toobusy_lines=$TB toomanywals=$TW ${TN:-tuneOn=NA}" | tee -a "$U/$PH/readings.txt"
        gzip -f "$OUT"
      else
        echo "GMC-LOG $ARM blocking=NA unblocking=NA toobusy_lines=NA toomanywals=NA tuneOn=NA" | tee -a "$U/$PH/readings.txt"
      fi
      echo "--- surefire counts"; grep -h 'Tests run:' "$O"/org.*.txt 2>/dev/null
      rm -rf hbase-server/target/test-data
      ps -eo user,pid,args | awk -v u="$USER" '$1==u && /surefire/ && !/awk/' | head -3
    done
    ;;
esac
echo "=== unit-run.sh $MODE end $(date '+%F %T %Z') epoch $(date +%s)"
