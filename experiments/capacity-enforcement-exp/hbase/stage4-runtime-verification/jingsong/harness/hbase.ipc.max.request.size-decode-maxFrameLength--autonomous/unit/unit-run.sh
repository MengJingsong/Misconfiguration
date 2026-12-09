#!/usr/bin/env bash
# Unit tier (B2 as amended A1-A4), order 48, hbase.ipc.max.request.size-decode-maxFrameLength--autonomous.
# Runs ON the node (pc99). Usage: unit-run.sh precheck | instcheck | run
#   precheck:  copies the probe files into the per-case source copy and test-compiles hbase-server (no reading).
#   instcheck: O48_MODE=instcheck (KA check, warm-up, one accepted and one rejected case at K=1) before the freeze.
#   run:       O48_MODE=run, one surefire run of the probe (module argLine as shipped: -Xmx2200m, no -DargLine).
set -uo pipefail
MODE=${1:?precheck|instcheck|run}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hbase.ipc.max.request.size-decode-maxFrameLength-run1
H=$R/harness/unit; SRC=$R/src; U=$R/unit; mkdir -p "$U"
LOG=$U/unit-run-$MODE.log
exec > >(tee -a "$LOG") 2>&1
echo "=== unit-run.sh $MODE start $(date '+%F %T %Z') epoch $(date +%s) host $(hostname -s)"
grep -q ' o48 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o48: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
java -version 2>&1; mvn -v 2>&1 | head -3
CLS=TestMaxRequestSizeMemory
D=$SRC/hbase-server/src/test/java/org/apache/hadoop/hbase/ipc
FILES="TestMaxRequestSizeMemory.java MeteredPooledAllocator.java SlowFrameSender.java"
REP=$SRC/hbase-server/target/surefire-reports
run() { echo "+ $*"; "$@"; local rc=$?; echo "rc=$rc"; return $rc; }
same() { for f in $FILES; do cmp "$H/$f" "$D/$f" || { echo "probe copy differs: $f"; exit 4; }; done; }
onetest() {   # $1 = output subdir
  local O=$U/$1; mkdir -p "$O/samples"
  rm -rf "$REP"
  export O48_OUT=$O/samples
  echo "--- hbase-server $CLS -> $1 start epoch $(date +%s) $(date -u '+%T UTC')"
  (cd "$SRC" && run mvn -B -pl hbase-server test -Dtest="$CLS" -Dhadoop.profile=3.0 -DfailIfNoTests=false \
      -Dsurefire.failIfNoSpecifiedTests=false > "$O/mvn-$CLS.log" 2>&1)
  echo "--- hbase-server $CLS -> $1 end epoch $(date +%s) $(date -u '+%T UTC')"
  grep -E 'Tests run:|BUILD|ERROR\]' "$O/mvn-$CLS.log" | head -12
  cp "$REP"/*"$CLS"*.txt "$O/" 2>/dev/null; cp "$REP"/TEST-*"$CLS"*.xml "$O/" 2>/dev/null
  grep -hE '^O48-' "$O"/*"$CLS"-output.txt > "$O/lines.txt" 2>/dev/null
  grep -h 'RPC data length of' "$O"/*"$CLS"-output.txt > "$O/warn.txt" 2>/dev/null
  echo "O48 lines: $(wc -l < "$O/lines.txt" 2>/dev/null); WARN lines: $(wc -l < "$O/warn.txt" 2>/dev/null); samples: $(ls "$O/samples" | wc -l)"
  grep -h 'Tests run:' "$O"/org.*"$CLS".txt 2>/dev/null
}
case $MODE in
  precheck)
    for f in $FILES; do run cp "$H/$f" "$D/$f"; done
    same; md5sum "$H"/*.java
    (cd "$SRC" && git status --short)
    (cd "$SRC" && run mvn -B -pl hbase-server test-compile -Dhadoop.profile=3.0 > "$U/precheck-test-compile.log" 2>&1)
    grep -E 'BUILD|ERROR|Total time' "$U/precheck-test-compile.log" | tail -15
    ;;
  instcheck)
    same; export O48_MODE=instcheck; onetest instcheck
    cut -c1-400 "$U/instcheck/lines.txt"
    ;;
  run)
    same; md5sum "$D"/*.java | grep -E "$(echo $FILES | tr ' ' '|')"
    export O48_MODE=run; onetest run
    run rm -rf "$SRC/hbase-server/target/test-data"
    ;;
esac
echo "--- java left: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l)"
echo "=== unit-run.sh $MODE end $(date '+%F %T %Z') epoch $(date +%s)"
