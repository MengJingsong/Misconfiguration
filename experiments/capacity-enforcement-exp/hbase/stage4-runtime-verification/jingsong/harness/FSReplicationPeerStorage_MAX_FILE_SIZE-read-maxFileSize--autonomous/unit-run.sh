#!/usr/bin/env bash
# Unit tier (B2, as amended A1-A4) for FSReplicationPeerStorage_MAX_FILE_SIZE-read-maxFileSize--autonomous, order 18.
# Runs ON the node (pc99). Usage: unit-run.sh precheck|run
#   precheck: copies the two probe classes into the per-case source copy and test-compiles the two modules (no reading).
#   run:      runs both probe classes with surefire (online Maven, -Dhadoop.profile=3.0), copies outputs to $U.
# Everything is logged to $U/unit-run-<mode>.log.
set -uo pipefail
MODE=${1:?precheck|run}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/FSReplicationPeerStorage_MAX_FILE_SIZE-read-maxFileSize-run1
H=${HARNESS:-/mydata/jingsong-s4-hbase/FSReplicationPeerStorage_MAX_FILE_SIZE-read-maxFileSize-run1/harness}
SRC=$R/src; U=$R/unit; mkdir -p "$U"
LOG=$U/unit-run-$MODE.log
exec > >(tee -a "$LOG") 2>&1
echo "=== unit-run.sh $MODE start $(date '+%F %T %Z') epoch $(date +%s) host $(hostname -s)"
grep -q 'o18' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o18: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
java -version 2>&1; mvn -v 2>&1 | head -3
C1=$SRC/hbase-client/src/test/java/org/apache/hadoop/hbase/util/TestRotateFileCapProbe.java
C2=$SRC/hbase-replication/src/test/java/org/apache/hadoop/hbase/replication/TestFSPeerStorageCapProbe.java
run() { echo "+ $*"; "$@"; local rc=$?; echo "rc=$rc"; return $rc; }
case $MODE in
  precheck)
    run cp "$H/TestRotateFileCapProbe.java" "$C1"
    run cp "$H/TestFSPeerStorageCapProbe.java" "$C2"
    md5sum "$C1" "$C2" "$H"/*.java
    cd "$SRC" && git status --short
    run mvn -B -pl hbase-client,hbase-replication test-compile -Dhadoop.profile=3.0 > "$U/precheck-test-compile.log" 2>&1
    grep -E 'BUILD|ERROR|Reactor Summary|SUCCESS|FAIL' "$U/precheck-test-compile.log" | tail -15
    ;;
  run)
    cmp "$H/TestRotateFileCapProbe.java" "$C1" && cmp "$H/TestFSPeerStorageCapProbe.java" "$C2" || { echo "probe copy differs"; exit 4; }
    md5sum "$C1" "$C2"
    cd "$SRC"
    for spec in "hbase-client TestRotateFileCapProbe" "hbase-replication TestFSPeerStorageCapProbe"; do
      set -- $spec; mod=$1; cls=$2
      echo "--- $mod $cls start epoch $(date +%s) $(date -u '+%T UTC')"
      run mvn -B -pl "$mod" test -Dtest="$cls" -Dhadoop.profile=3.0 -DfailIfNoTests=false \
          -Dsurefire.failIfNoSpecifiedTests=false > "$U/mvn-$cls.log" 2>&1
      echo "--- $mod $cls end epoch $(date +%s) $(date -u '+%T UTC')"
      grep -E 'Tests run:|BUILD|ERROR\]' "$U/mvn-$cls.log" | head -12
      cp "$mod"/target/surefire-reports/*"$cls"*.txt "$U/" 2>/dev/null
      cp "$mod"/target/surefire-reports/*"$cls"*-output.txt "$U/" 2>/dev/null
      cp "$mod"/target/surefire-reports/TEST-*"$cls"*.xml "$U/" 2>/dev/null
      ls -la "$U" | grep "$cls"
      grep -hE '^(ENV|ROW|FAIL|DONE|WARMUP)' "$U"/*"$cls"*-output.txt > "$U/lines-$cls.txt" 2>/dev/null
      wc -l "$U/lines-$cls.txt"
    done
    echo "--- surefire counts"; grep -h 'Tests run:' "$U"/*CapProbe.txt
    echo "--- java left: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l)"
    ;;
esac
echo "=== unit-run.sh $MODE end $(date '+%F %T %Z') epoch $(date +%s)"
