#!/usr/bin/env bash
# Unit tier (B2) runner, order 101. Runs on pc72. Usage: unit-run.sh <mode: instcheck|run> <outdir>
# Copies the harness test into the per-case source copy and runs it with Maven online.
set -uo pipefail
MODE=${1:?mode}; OUT=${2:?outdir}
R=/mydata/jingsong-s4-hbase/hbase.table.max.rowsize-seekScanners-maxRowSize-run1
HN=$R/harness
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
unset HADOOP_HOME
mkdir -p "$OUT"
exec > >(tee -a "$OUT/unit-run.log") 2>&1
echo "== unit-run $MODE $(date '+%F %T %Z') host=$(hostname -s)"
cp "$HN/TestRowSizeSeekCheck.java" "$R/src/hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestRowSizeSeekCheck.java"
rm -f "$OUT/readings.txt"
cd "$R/src" || exit 1
set -x
ROWSIZE_V=${ROWSIZE_V:-1048576} ROWSIZE_MODE=$MODE ROWSIZE_OUT=$OUT/readings.txt mvn -B -pl hbase-server test -Dtest=TestRowSizeSeekCheck \
  -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.firstPartForkCount=1 -Dsurefire.secondPartForkCount=1 \
  > "$OUT/mvn.log" 2>&1
echo "mvn exit=$?"
set +x
grep -E "Tests run:|BUILD|ERROR\]" "$OUT/mvn.log" | tail -20
mkdir -p "$OUT/surefire-reports"
cp hbase-server/target/surefire-reports/*TestRowSizeSeekCheck* "$OUT/surefire-reports/" 2>/dev/null
ls -la "$OUT/surefire-reports"
rm -rf hbase-server/target/test-data
echo "== done $(date '+%F %T %Z')"
