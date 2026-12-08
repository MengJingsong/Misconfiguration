#!/usr/bin/env bash
# Unit tier (B2 as amended A1-A6) of case o23 on the node. Usage: unit-run.sh compile|run
# Expects the harness copied to $RD/harness and the source copy at $RD/src (copy-source.sh).
set -uo pipefail
MODE=${1:?compile|run}
RD=/mydata/jingsong-s4-hbase/hbase.master.procedure.threads-releaseSlot-slotsCache-run1
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:$PATH
unset HADOOP_HOME
LOG=$RD/unit-$MODE.log
exec > >(tee -a "$LOG") 2>&1
echo "== $(date '+%F %T %Z') unit-run.sh $MODE on $(hostname -s)"
grep -q '^jingsong-hbase-s4 o23 ' /mydata/s4/NODE-LOCK/owner || { echo "node lock not o23: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
set -x
cd "$RD/src" || exit 2
java -version 2>&1; mvn -v | head -1
T=hbase-procedure/src/test/java/org/apache/hadoop/hbase/procedure2/store/wal/TestSlotsCacheBound.java
cp "$RD/harness/TestSlotsCacheBound.java" "$T"; md5sum "$T"
if [ "$MODE" = compile ]; then
  mvn -B -pl hbase-procedure test-compile -Dhadoop.profile=3.0
  echo "MVN_EXIT $?"
  exit 0
fi
rm -f hbase-procedure/target/slot-readings.txt
date '+START %F %T %Z'
mvn -B -pl hbase-procedure test -Dtest=TestSlotsCacheBound -Dhadoop.profile=3.0 -Dsurefire.Xmx=3g \
  -Dtest.output.tofile=false -DfailIfNoTests=false
echo "MVN_EXIT $?"
date '+END %F %T %Z'
mkdir -p "$RD/unit"
cp hbase-procedure/target/slot-readings.txt "$RD/unit/" || true
cp hbase-procedure/target/surefire-reports/*TestSlotsCacheBound* "$RD/unit/" 2>/dev/null || true
grep -h "Tests run:" "$LOG" | tail -5
du -sh hbase-procedure/target/test-data 2>/dev/null || echo "no test-data dir"
set +x
echo "java processes left:"; ps -eo user,pid,comm | awk '$3=="java"'
echo "== done $(date '+%F %T %Z')"
