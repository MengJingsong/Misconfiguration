#!/usr/bin/env bash
# Unit tier (B2) for order 60. Runs ON pc85. Usage: unit-run.sh <label>   (label: instcheck | run1)
# Copies the two harness test classes into the per-case source copy, runs each with Maven online
# (-Dhadoop.profile=3.0, no install, no -DargLine), and keeps the surefire reports per label.
set -uo pipefail
LABEL=${1:?label}
R=/mydata/jingsong-s4-hbase/hbase.master.buffer.for.rs.fatals-add-maxSizeBytes-run1
H=$R/harness
OUT=$R/unit/$LABEL
mkdir -p "$OUT"
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
unset HADOOP_HOME
export MEASURE_LIB=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib
exec > >(tee -a "$OUT/unit-run.log") 2>&1
echo "== unit-run $LABEL start $(date '+%F %T %Z') epoch $(date +%s) host $(hostname -s)"
env | grep '^O60_' || true
T=$R/src/hbase-server/src/test/java/org/apache/hadoop/hbase/monitoring
cp "$H/TestRsFatalsBufferBound.java" "$H/TestRsFatalsKeyThroughMaster.java" "$T/"
sha256sum "$T/TestRsFatalsBufferBound.java" "$T/TestRsFatalsKeyThroughMaster.java"
cd "$R/src"
for C in TestRsFatalsBufferBound TestRsFatalsKeyThroughMaster; do
  echo "== mvn $C $(date '+%T')"
  mvn -B -pl hbase-server test -Dtest=$C -Dhadoop.profile=3.0 -DfailIfNoTests=false > "$OUT/mvn-$C.log" 2>&1
  echo "mvn exit=$? (not the verdict; surefire counts below)"
  grep -E "Tests run:|BUILD|ERROR\]" "$OUT/mvn-$C.log" | tail -8
  mkdir -p "$OUT/surefire-$C"
  cp hbase-server/target/surefire-reports/*$C* "$OUT/surefire-$C/" 2>/dev/null
  grep -h '^READING' hbase-server/target/surefire-reports/*$C*-output.txt > "$OUT/readings-$C.txt" 2>/dev/null
  echo "readings: $(wc -l < "$OUT/readings-$C.txt")"
done
echo "== java left? $(ps -u "$USER" -o pid,comm | awk '$2=="java"' | wc -l)"
echo "== unit-run $LABEL end $(date '+%F %T %Z') epoch $(date +%s)"
