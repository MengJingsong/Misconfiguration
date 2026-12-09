#!/usr/bin/env bash
# Unit tier (B2 as amended A1-A5, 2026-12-08), order 57, hbase.master.store.region.flush.size-shouldFlush-flushSize--autonomous.
# Runs ON the node (pc91). Usage: unit-run.sh precheck|instcheck|run
#   precheck : copy the probe class into the per-case source copy and test-compile hbase-server (no reading).
#   instcheck: run the probe with 6 MiB per rep and 1 rep per arm (warm-up 1 MiB) -> $U/instcheck/ (pre-freeze).
#   run      : run the probe as frozen (64 MiB per rep, 3 reps per arm, warm-up 4 MiB) -> $U/main/.
# Maven online, -Dhadoop.profile=3.0, module-default argLine (no -DargLine). Never mvn install.
set -uo pipefail
MODE=${1:?precheck|instcheck|run}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hbase.master.store.region.flush.size-shouldFlush-flushSize-run1
H=$R/harness; SRC=$R/src; U=$R/unit; mkdir -p "$U"
LOG=$U/unit-run-$MODE.log
exec > >(tee -a "$LOG") 2>&1
echo "=== unit-run.sh $MODE start $(date '+%F %T %Z') epoch $(date +%s) host $(hostname -s)"
grep -q ' o57 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o57: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
java -version 2>&1; mvn -v 2>&1 | head -3
CLS=TestMasterRegionFlushSizeCap
C1=$SRC/hbase-server/src/test/java/org/apache/hadoop/hbase/master/region/$CLS.java
run() { echo "+ $*"; "$@"; local rc=$?; echo "rc=$rc"; return $rc; }
runprobe() {   # $1 = output subdir, rest = extra -D
  local O=$U/$1; shift; rm -rf "$O"; mkdir -p "$O"
  cmp "$H/$CLS.java" "$C1" || { echo "probe copy differs"; exit 4; }
  md5sum "$C1"
  cd "$SRC"
  echo "--- hbase-server $CLS start epoch $(date +%s) $(date -u '+%T UTC')"
  run mvn -B -pl hbase-server test -Dtest="$CLS" -Dhadoop.profile=3.0 -DfailIfNoTests=false \
      -Dsurefire.failIfNoSpecifiedTests=false -Dsurefire.firstPartForkCount=1 -Dsurefire.secondPartForkCount=1 \
      -Dcap.out="$O/cap" "$@" > "$O/mvn-$CLS.log" 2>&1
  echo "--- hbase-server $CLS end epoch $(date +%s) $(date -u '+%T UTC')"
  grep -E 'Tests run:|BUILD|ERROR\]|Changes detected|Compiling' "$O/mvn-$CLS.log" | head -14
  cp hbase-server/target/surefire-reports/*"$CLS"*.txt "$O/" 2>/dev/null
  cp hbase-server/target/surefire-reports/TEST-*"$CLS"*.xml "$O/" 2>/dev/null
  grep -hE 'Constructor flushSize=|Injected flushSize=' "$O"/*"$CLS"-output.txt > "$O/constructor-lines.txt" 2>/dev/null
  grep -hE 'Finished flush of|Region is too busy|is too busy\.\.\. retry' "$O"/*"$CLS"-output.txt > "$O/flush-lines.txt" 2>/dev/null
  grep -hE '^(CAP|FLUSHES|ARM-BEGIN|ARM-END) ' "$O"/*"$CLS"-output.txt > "$O/cap-lines-from-output.txt" 2>/dev/null
  echo "CAP lines: $(grep -c '^CAP ' "$O/cap/readings.txt" 2>/dev/null)"
  echo "--- surefire counts"; grep -h 'Tests run:' "$O"/org.*.txt
  ls -la "$O"
  run rm -rf "$SRC/hbase-server/target/test-data"
}
case $MODE in
  precheck)
    run cp "$H/$CLS.java" "$C1"
    md5sum "$C1" "$H/$CLS.java"
    (cd "$SRC" && git status --short)
    (cd "$SRC" && run mvn -B -pl hbase-server test-compile -Dhadoop.profile=3.0 > "$U/precheck-test-compile.log" 2>&1)
    grep -E 'BUILD|ERROR|Total time' "$U/precheck-test-compile.log" | tail -15
    ;;
  instcheck)
    runprobe instcheck -Dcap.totalBytes=6291456 -Dcap.warmBytes=1048576 -Dcap.reps=1 ;;
  run)
    runprobe main ;;
esac
echo "=== unit-run.sh $MODE end $(date '+%F %T %Z') epoch $(date +%s)"
