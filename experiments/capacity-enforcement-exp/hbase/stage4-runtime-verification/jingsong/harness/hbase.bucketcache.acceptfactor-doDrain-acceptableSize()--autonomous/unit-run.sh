#!/usr/bin/env bash
# Unit tier (B2, as amended A1-A3) for hbase.bucketcache.acceptfactor-doDrain-acceptableSize()--autonomous, order 39.
# Runs ON the node (pc72). Usage: unit-run.sh precheck|run
#   precheck: copies the probe class into the per-case source copy and test-compiles hbase-server (no reading).
#   run:      one surefire run (online Maven, -Dhadoop.profile=3.0) per arm, in the B2e order and then in reverse,
#             then the B2e step-4 offheap scope arm; copies each arm's surefire output to $U/<arm>/.
# Everything is logged to $U/unit-run-<mode>.log.
set -uo pipefail
MODE=${1:?precheck|run}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hbase.bucketcache.acceptfactor-doDrain-acceptableSize-run1
H=$R/harness
SRC=$R/src; U=$R/unit; mkdir -p "$U"
LOG=$U/unit-run-$MODE.log
exec > >(tee -a "$LOG") 2>&1
echo "=== unit-run.sh $MODE start $(date '+%F %T %Z') epoch $(date +%s) host $(hostname -s)"
grep -q ' o39 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o39: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
java -version 2>&1; mvn -v 2>&1 | head -3
df -T "$R" | tail -1
CLS=TestAcceptFactorProbe
C1=$SRC/hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/bucket/$CLS.java
run() { echo "+ $*"; "$@"; local rc=$?; echo "rc=$rc"; return $rc; }
# arm label, PROBE_AF, PROBE_CAP_MIB, PROBE_ENGINE  (B2e step 2 order, then reverse; then step 4)
ARMS="U01:0.95:256:file U02:0.30:256:file U03:0.60:256:file U04:1.00:256:file U05:0.95:128:file
U06:0.95:128:file U07:1.00:256:file U08:0.60:256:file U09:0.30:256:file U10:0.95:256:file
U11:0.30:256:offheap"
case $MODE in
  precheck)
    run cp "$H/$CLS.java" "$C1"
    md5sum "$C1" "$H"/*.java
    (cd "$SRC" && git status --short)
    (cd "$SRC" && run mvn -B -pl hbase-server test-compile -Dhadoop.profile=3.0 > "$U/precheck-test-compile.log" 2>&1)
    grep -E 'BUILD|ERROR|Total time' "$U/precheck-test-compile.log" | tail -15
    ;;
  run)
    cmp "$H/$CLS.java" "$C1" || { echo "probe copy differs"; exit 4; }
    md5sum "$C1"
    cd "$SRC"
    for a in $ARMS; do
      IFS=: read -r L AF CAP ENG <<<"$a"
      mkdir -p "$U/$L"; rm -rf "$U/scratch"
      echo "--- arm $L af=$AF cap=$CAP engine=$ENG start epoch $(date +%s) $(date -u '+%T UTC')"
      rm -f hbase-server/target/surefire-reports/*"$CLS"*
      PROBE_LABEL=$L PROBE_AF=$AF PROBE_CAP_MIB=$CAP PROBE_ENGINE=$ENG PROBE_MF=0.25 PROBE_DIR=$U/scratch \
        run mvn -B -pl hbase-server test -Dtest="$CLS" -Dhadoop.profile=3.0 -DfailIfNoTests=false \
        -Dsurefire.failIfNoSpecifiedTests=false > "$U/$L/mvn.log" 2>&1
      echo "--- arm $L end epoch $(date +%s) $(date -u '+%T UTC')"
      cp hbase-server/target/surefire-reports/*"$CLS"*.txt "$U/$L/" 2>/dev/null
      cp hbase-server/target/surefire-reports/TEST-*"$CLS"*.xml "$U/$L/" 2>/dev/null
      grep -h 'Tests run:' "$U/$L/"*"$CLS".txt
      grep -h '^PROBE ' "$U/$L/"*"$CLS"-output.txt | tee -a "$U/probe-lines.txt"
      grep -h 'Instantiating BucketCache with acceptableFactor\|Cache totalSize=' "$U/$L/"*"$CLS"-output.txt | head -2
      echo "freeStartedUsed lines: $(grep -c 'Free started because \"Used=' "$U/$L/"*"$CLS"-output.txt)" \
           "freeStartedFull lines: $(grep -c 'Free started because \"Full!' "$U/$L/"*"$CLS"-output.txt)"
      echo "scratch left: $(ls -A "$U/scratch" 2>/dev/null | wc -l)"
    done
    rm -rf "$U/scratch"
    echo "--- surefire counts"; grep -h 'Tests run:' "$U"/U*/*"$CLS".txt
    echo "--- java left: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l)"
    ;;
esac
echo "=== unit-run.sh $MODE end $(date '+%F %T %Z') epoch $(date +%s)"
