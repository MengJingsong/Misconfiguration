#!/usr/bin/env bash
# Unit tier (B2 as amended A1-A5, 2026-12-10), order 77,
# hbase.hregion.memstore.flush.size-isFlushSize-getMemStoreFlushSize--autonomous.
# Runs ON the node (pc72). Usage: unit-run.sh precheck | arms <phase> <arm> [<arm> ...]
#   precheck : copy the probe into the per-case source copy and test-compile hbase-server (no reading).
#   arms     : one mvn surefire run per arm (fresh JVM), output under $U/<phase>/<arm>/, readings appended to
#              $U/<phase>/readings.txt. Maven online, -Dhadoop.profile=3.0, module-default argLine (no -DargLine).
set -uo pipefail
MODE=${1:?precheck|arms}; shift
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hbase.hregion.memstore.flush.size-isFlushSize-getMemStoreFlushSize-run1
H=$R/harness; SRC=$R/src; U=$R/unit; mkdir -p "$U"
LOG=$U/unit-run-$MODE${1:+-$1}.log
exec > >(tee -a "$LOG") 2>&1
echo "=== unit-run.sh $MODE $* start $(date '+%F %T %Z') epoch $(date +%s) host $(hostname -s)"
grep -q ' o77 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o77: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
java -version 2>&1; mvn -v 2>&1 | head -3
CLS=TestFlushSizeCap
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
      cd "$SRC"; rm -rf hbase-server/target/test-data
      echo "--- arm $ARM start epoch $(date +%s) $(date -u '+%T UTC')"
      run mvn -B -pl hbase-server test -Dtest="$CLS" -Dhadoop.profile=3.0 -DfailIfNoTests=false \
        -Dsurefire.failIfNoSpecifiedTests=false -Dsurefire.firstPartForkCount=1 -Dsurefire.secondPartForkCount=1 \
        -Dfsc.arm="$ARM" -Dfsc.out="$U/$PH/readings.txt" > "$O/mvn.log" 2>&1
      echo "--- arm $ARM end epoch $(date +%s) $(date -u '+%T UTC')"
      grep -E 'Tests run:|BUILD|ERROR\]' "$O/mvn.log" | head -8
      cp hbase-server/target/surefire-reports/*"$CLS"*.txt "$O/" 2>/dev/null
      cp hbase-server/target/surefire-reports/TEST-*"$CLS"*.xml "$O/" 2>/dev/null
      OUT=$(ls "$O"/*"$CLS"-output.txt 2>/dev/null | head -1)
      if [ -n "$OUT" ]; then
        grep -E 'Flushing [0-9a-f]+ [0-9]+/[0-9]+ column families|Finished flush of|too busy|global|Too many WALs|too many store files' "$OUT" > "$O/flush-log-lines.txt"
        gzip -f "$OUT"
      fi
      echo "readings lines for $ARM: $(grep -c " $ARM " "$U/$PH/readings.txt" 2>/dev/null)"
      echo "--- surefire counts"; grep -h 'Tests run:' "$O"/org.*.txt 2>/dev/null
      rm -rf hbase-server/target/test-data
      ps -eo user,pid,args | awk -v u="$USER" '$1==u && /surefire/ && !/awk/' | head -3
    done
    ;;
esac
echo "=== unit-run.sh $MODE end $(date '+%F %T %Z') epoch $(date +%s)"
