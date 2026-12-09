#!/usr/bin/env bash
# Unit tier (B2 as amended), order 49, hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold--autonomous.
# Runs ON the node (pc75). Usage: unit-run.sh precheck | instcheck | run
#   precheck:  copies the probe into the per-case source copy and test-compiles hbase-server (no reading).
#   instcheck: O49_MODE=instcheck (every arm, N=24, scaled thresholds) -- instrument check before the freeze.
#   run:       O49_MODE=run (the B2b values), then upstream TestNettyChannelWritability as a regression check.
set -uo pipefail
MODE=${1:?precheck|instcheck|run}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold-run1
H=$R/harness; SRC=$R/src; U=$R/unit; mkdir -p "$U"
LOG=$U/unit-run-$MODE.log
exec > >(tee -a "$LOG") 2>&1
echo "=== unit-run.sh $MODE start $(date '+%F %T %Z') epoch $(date +%s) host $(hostname -s)"
grep -q ' o49 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o49: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
java -version 2>&1; mvn -v 2>&1 | head -3
CLS=TestNettyFatalThresholdCap
C1=$SRC/hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/$CLS.java
REP=$SRC/hbase-server/target/surefire-reports
run() { echo "+ $*"; "$@"; local rc=$?; echo "rc=$rc"; return $rc; }
onetest() {   # $1 = test class, $2 = output subdir
  local T=$1 O=$U/$2; mkdir -p "$O"
  rm -rf "$REP"
  echo "--- hbase-server $T -> $2 start epoch $(date +%s) $(date -u '+%T UTC')"
  (cd "$SRC" && run mvn -B -pl hbase-server test -Dtest="$T" -Dhadoop.profile=3.0 -DfailIfNoTests=false \
      -Dsurefire.failIfNoSpecifiedTests=false > "$O/mvn-$T.log" 2>&1)
  echo "--- hbase-server $T -> $2 end epoch $(date +%s) $(date -u '+%T UTC')"
  grep -E 'Tests run:|BUILD|ERROR\]' "$O/mvn-$T.log" | head -12
  cp "$REP"/*"$T"*.txt "$O/" 2>/dev/null; cp "$REP"/TEST-*"$T"*.xml "$O/" 2>/dev/null
  grep -hE '^O49[A-Z]* |^O49MARK|Closing connection because outbound buffer size|hbase.server.netty.writable.watermark.fatal value|Updated netty outbound write buffer watermarks' \
     "$O"/*"$T"-output.txt > "$O/lines.txt" 2>/dev/null
  echo "O49 lines: $(wc -l < "$O/lines.txt" 2>/dev/null)"
  grep -h 'Tests run:' "$O"/org.*"$T".txt 2>/dev/null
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
    cmp "$H/$CLS.java" "$C1" || { echo "probe copy differs"; exit 4; }
    export O49_MODE=instcheck
    onetest $CLS instcheck
    grep -E '^O49U|^O49P|^O49R|^O49E' "$U/instcheck/lines.txt" | cut -c1-700
    ;;
  run)
    cmp "$H/$CLS.java" "$C1" || { echo "probe copy differs"; exit 4; }
    md5sum "$C1"
    export O49_MODE=run
    onetest $CLS run
    onetest TestNettyChannelWritability regression
    run rm -rf "$SRC/hbase-server/target/test-data"
    ;;
esac
echo "--- java left: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l)"
echo "=== unit-run.sh $MODE end $(date '+%F %T %Z') epoch $(date +%s)"
