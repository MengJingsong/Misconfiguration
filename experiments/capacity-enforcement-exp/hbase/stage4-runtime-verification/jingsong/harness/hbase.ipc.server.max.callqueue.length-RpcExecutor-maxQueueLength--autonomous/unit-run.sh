#!/usr/bin/env bash
# Unit tier (B2 as amended A1-A4, 2026-12-08), order 53, hbase.ipc.server.max.callqueue.length-RpcExecutor-maxQueueLength--autonomous.
# Adapted from the order-51 unit-run.sh. Runs ON the node (pc72). Usage: unit-run.sh precheck|instcheck|run
#   precheck : copy the probe class into the per-case source copy and test-compile hbase-server (no reading).
#   instcheck: run the probe with O53_MODE=instcheck (S = 64 KiB, 2 race repeats) -> $U/instcheck/ (pre-freeze).
#   run      : run the probe (S = 1 MiB, 20 race repeats) -> $U/main/.
# Maven online, -Dhadoop.profile=3.0, -Dsurefire.Xmx=3g (B2a as filed; a property inside ${hbase-surefire.argLine},
# not -DargLine). Never mvn install.
set -uo pipefail
MODE=${1:?precheck|instcheck|run}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-RpcExecutor-maxQueueLength-run1
H=$R/harness; SRC=$R/src; U=$R/unit; mkdir -p "$U"
LOG=$U/unit-run-$MODE.log
exec > >(tee -a "$LOG") 2>&1
echo "=== unit-run.sh $MODE start $(date '+%F %T %Z') epoch $(date +%s) host $(hostname -s)"
grep -q ' o53 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o53: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
java -version 2>&1; mvn -v 2>&1 | head -3
CLS=TestCallQueueLengthCap
C1=$SRC/hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/$CLS.java
run() { echo "+ $*"; "$@"; local rc=$?; echo "rc=$rc"; return $rc; }
runprobe() {   # $1 = output subdir
  local O=$U/$1; rm -rf "$O"; mkdir -p "$O"
  cmp "$H/$CLS.java" "$C1" || { echo "probe copy differs"; exit 4; }
  md5sum "$C1"
  (cd "$SRC" && git status --short)
  cd "$SRC"
  echo "--- hbase-server $CLS start epoch $(date +%s) $(date -u '+%T UTC') O53_MODE=${O53_MODE:-}"
  run mvn -B -pl hbase-server test -Dtest="$CLS" -Dhadoop.profile=3.0 -Dsurefire.Xmx=3g -DfailIfNoTests=false \
      -Dsurefire.failIfNoSpecifiedTests=false > "$O/mvn-$CLS.log" 2>&1
  echo "--- hbase-server $CLS end epoch $(date +%s) $(date -u '+%T UTC')"
  grep -E 'Tests run:|BUILD|ERROR\]|Changes detected|Compiling' "$O/mvn-$CLS.log" | head -14
  cp hbase-server/target/surefire-reports/*"$CLS"*.txt "$O/" 2>/dev/null
  cp hbase-server/target/surefire-reports/TEST-*"$CLS"*.xml "$O/" 2>/dev/null
  grep -hE '^O53-' "$O"/*"$CLS"-output.txt > "$O/lines.txt" 2>/dev/null
  grep -h 'Requested soft limit' "$O"/*"$CLS"-output.txt > "$O/warn-lines.txt"
  echo "O53 lines: $(wc -l < "$O/lines.txt"); WARN lines: $(wc -l < "$O/warn-lines.txt")"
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
    O53_MODE=instcheck; export O53_MODE; runprobe instcheck ;;
  run)
    unset O53_MODE; runprobe main ;;
esac
echo "--- java left: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l)"
echo "=== unit-run.sh $MODE end $(date '+%F %T %Z') epoch $(date +%s)"
