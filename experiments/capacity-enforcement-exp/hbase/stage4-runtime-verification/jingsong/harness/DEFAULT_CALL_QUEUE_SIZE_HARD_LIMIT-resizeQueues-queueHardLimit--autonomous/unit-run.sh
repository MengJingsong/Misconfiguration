#!/usr/bin/env bash
# Unit tier (B2 as amended A1-A5, 2026-12-08), order 51, DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT-resizeQueues-queueHardLimit--autonomous.
# Runs ON the node (pc72). Usage: unit-run.sh precheck|instcheck|run|u7|u7instcheck
#   precheck : copy the probe class into the per-case source copy and test-compile hbase-server (no reading).
#   instcheck: run the probe with O51_MODE=instcheck (S = 1 KiB, 2 race repeats) -> $U/instcheck/ (pre-freeze).
#   run      : run the probe on the shipped source (H = 250: arms W, U1-U6) -> $U/main/.
#   u7       : patch RpcExecutor.java:59 to 500 in the copy, run the probe (arms W, U7a-U7d) -> $U/u7/, then revert
#              the patch with git checkout and check that git status is clean apart from the probe.
#   u7instcheck: the u7 sequence with O51_MODE=instcheck -> $U/u7instcheck/ (pre-freeze).
# Maven online, -Dhadoop.profile=3.0, module-default argLine (no -DargLine). Never mvn install.
set -uo pipefail
MODE=${1:?precheck|instcheck|run|u7|u7instcheck}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT-resizeQueues-queueHardLimit-run1
H=$R/harness; SRC=$R/src; U=$R/unit; mkdir -p "$U"
LOG=$U/unit-run-$MODE.log
exec > >(tee -a "$LOG") 2>&1
echo "=== unit-run.sh $MODE start $(date '+%F %T %Z') epoch $(date +%s) host $(hostname -s)"
grep -q ' o51 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o51: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
java -version 2>&1; mvn -v 2>&1 | head -3
CLS=TestCallQueueHardLimitBound
C1=$SRC/hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/$CLS.java
RE=$SRC/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcExecutor.java
run() { echo "+ $*"; "$@"; local rc=$?; echo "rc=$rc"; return $rc; }
runprobe() {   # $1 = output subdir
  local O=$U/$1; rm -rf "$O"; mkdir -p "$O"
  cmp "$H/$CLS.java" "$C1" || { echo "probe copy differs"; exit 4; }
  md5sum "$C1"; grep -n 'DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT = ' "$RE"
  cd "$SRC"
  echo "--- hbase-server $CLS start epoch $(date +%s) $(date -u '+%T UTC') O51_MODE=${O51_MODE:-}"
  run mvn -B -pl hbase-server test -Dtest="$CLS" -Dhadoop.profile=3.0 -DfailIfNoTests=false \
      -Dsurefire.failIfNoSpecifiedTests=false > "$O/mvn-$CLS.log" 2>&1
  echo "--- hbase-server $CLS end epoch $(date +%s) $(date -u '+%T UTC')"
  grep -E 'Tests run:|BUILD|ERROR\]|Changes detected|Compiling' "$O/mvn-$CLS.log" | head -14
  cp hbase-server/target/surefire-reports/*"$CLS"*.txt "$O/" 2>/dev/null
  cp hbase-server/target/surefire-reports/TEST-*"$CLS"*.xml "$O/" 2>/dev/null
  grep -hE '^O51-' "$O"/*"$CLS"-output.txt > "$O/lines.txt" 2>/dev/null
  grep -h 'Requested soft limit' "$O"/*"$CLS"-output.txt > "$O/warn-lines.txt"
  echo "O51 lines: $(wc -l < "$O/lines.txt"); WARN lines: $(wc -l < "$O/warn-lines.txt")"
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
    O51_MODE=instcheck; export O51_MODE; runprobe instcheck ;;
  run)
    unset O51_MODE; runprobe main ;;
  u7|u7instcheck)
    if [ "$MODE" = u7instcheck ]; then O51_MODE=instcheck; export O51_MODE; OUTD=u7instcheck; else unset O51_MODE; OUTD=u7; fi
    (cd "$SRC" && git status --short)
    run sed -i 's/DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT = 250;/DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT = 500;/' "$RE"
    (cd "$SRC" && git diff --stat && git diff | tee "$U/u7-patch.diff")
    grep -q 'DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT = 500;' "$RE" || { echo "patch not applied"; exit 5; }
    runprobe "$OUTD"
    cd "$SRC" && run git checkout -- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcExecutor.java
    grep -n 'DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT = ' "$RE"
    echo "git status after revert:"; git status --short
    ;;
esac
echo "--- java left: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l)"
echo "=== unit-run.sh $MODE end $(date '+%F %T %Z') epoch $(date +%s)"
