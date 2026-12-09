#!/usr/bin/env bash
# Unit tier (B2 as amended A1-A2), order 56, hbase.ipc.max.request.size-decode-maxFrameLength-2--autonomous.
# Runs ON the node (pc72). Usage: unit-run.sh precheck | instcheck | run
#   precheck:  copies the two probe files into the per-case source copy and test-compiles hbase-server (no reading).
#   instcheck: pre-freeze, -Do56.limits=8 (a limit NOT in the run set), all arms once.
#   run:       the frozen run, -Do56.limits=4,16,64 (B2a run command; module argLine as shipped, no -DargLine).
# A1: no `mvn install` from the case copy (shared ~/.m2); the modules are in ~/.m2 from the node build.
set -uo pipefail
MODE=${1:?precheck|instcheck|run}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hbase.ipc.max.request.size-decode-maxFrameLength-2-run1
H=$R/harness/unit; SRC=$R/src; U=$R/unit; mkdir -p "$U"
LOG=$U/unit-run-$MODE.log
exec > >(tee -a "$LOG") 2>&1
echo "=== unit-run.sh $MODE start $(date '+%F %T %Z') epoch $(date +%s) host $(hostname -s)"
grep -q ' o56 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o56: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
java -version 2>&1; mvn -v 2>&1 | head -3
CLS=TestO56MaxRequestSize
D=$SRC/hbase-server/src/test/java/org/apache/hadoop/hbase/ipc
FILES="TestO56MaxRequestSize.java O56StallSender.java"
REP=$SRC/hbase-server/target/surefire-reports
run() { echo "+ $*"; "$@"; local rc=$?; echo "rc=$rc"; return $rc; }
same() { for f in $FILES; do cmp "$H/$f" "$D/$f" || { echo "probe copy differs: $f"; exit 4; }; done; }
onetest() {   # $1 = output subdir, $2 = limits
  local O=$U/$1; mkdir -p "$O"
  rm -rf "$REP"
  echo "--- hbase-server $CLS limits=$2 -> $1 start epoch $(date +%s) $(date -u '+%T UTC')"
  (cd "$SRC" && run mvn -B -pl hbase-server test -Dtest="$CLS" -Dhadoop.profile=3.0 -Do56.limits="$2" \
      -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false > "$O/mvn-$CLS.log" 2>&1)
  echo "--- hbase-server $CLS -> $1 end epoch $(date +%s) $(date -u '+%T UTC')"
  grep -E 'Tests run:|BUILD|ERROR\]' "$O/mvn-$CLS.log" | head -12
  cp "$REP"/*"$CLS"*.txt "$O/" 2>/dev/null; cp "$REP"/TEST-*"$CLS"*.xml "$O/" 2>/dev/null
  # ordered evidence: probe lines and the server WARN / allocator lines, in file order
  grep -hE 'O56 (KA|LIMITS|SERVER|ARM-START|RESULT|RELEASE|DONE)|RPC data length of|for buffer allocation' \
    "$O"/*"$CLS"-output.txt > "$O/lines.txt" 2>/dev/null
  echo "lines: $(wc -l < "$O/lines.txt" 2>/dev/null)"
  grep -h 'Tests run:' "$O"/org.*"$CLS".txt 2>/dev/null | tee "$O/surefire-summary.txt"
}
case $MODE in
  precheck)
    for f in $FILES; do run cp "$H/$f" "$D/$f"; done
    same; sha256sum "$H"/*.java
    (cd "$SRC" && git status --short)
    (cd "$SRC" && run mvn -B -pl hbase-server test-compile -Dhadoop.profile=3.0 > "$U/precheck-test-compile.log" 2>&1)
    grep -E 'BUILD|ERROR|Total time' "$U/precheck-test-compile.log" | tail -15
    ;;
  instcheck)
    same; onetest instcheck 8
    cut -c1-400 "$U/instcheck/lines.txt"
    ;;
  run)
    same; sha256sum "$D"/TestO56MaxRequestSize.java "$D"/O56StallSender.java
    onetest run 4,16,64
    run rm -rf "$SRC/hbase-server/target/test-data"
    ;;
esac
echo "--- java left: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l)"
echo "=== unit-run.sh $MODE end $(date '+%F %T %Z') epoch $(date +%s)"
