#!/usr/bin/env bash
# SUPPLEMENTARY (written 2026-12-08 after the frozen unit readings; recorded only). Order 45. Runs ON pc99.
# Same as unit-run.sh run, with the probe TestFifoCallQueueLengthMemoryDirect (adds the Netty DIRECT pool readings).
set -uo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-start-maxQueueLength-run1
H=$R/harness; SRC=$R/src; U=$R/unit-supp; mkdir -p "$U"
exec > >(tee -a "$U/unit-supp.log") 2>&1
echo "=== unit-supp.sh start $(date '+%F %T %Z') epoch $(date +%s)"
grep -q ' o45 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o45"; exit 3; }
CLS=TestFifoCallQueueLengthMemoryDirect
cp "$H/supp/$CLS.java" "$SRC/hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/$CLS.java"
REP=$SRC/hbase-server/target/surefire-reports
export O45_MODE=run
for r in 1 2 3; do
  O=$U/rep$r; mkdir -p "$O"; rm -rf "$REP"
  echo "--- rep$r start epoch $(date +%s)"
  (cd "$SRC" && mvn -B -pl hbase-server test -Dtest=$CLS -Dhadoop.profile=3.0 -DfailIfNoTests=false \
      -Dsurefire.failIfNoSpecifiedTests=false -Dsurefire.Xmx=3g > "$O/mvn-$CLS.log" 2>&1)
  echo "--- rep$r end epoch $(date +%s)"
  cp "$REP"/*"$CLS"*.txt "$O/" 2>/dev/null
  grep -hE '^O45S-' "$O"/*"$CLS"-output.txt > "$O/lines.txt" 2>/dev/null
  grep -h 'Tests run:' "$O"/org.*"$CLS".txt
done
rm -rf "$SRC/hbase-server/target/test-data"
echo "--- java left: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l)"
echo "=== unit-supp.sh end $(date '+%F %T %Z') epoch $(date +%s)"
