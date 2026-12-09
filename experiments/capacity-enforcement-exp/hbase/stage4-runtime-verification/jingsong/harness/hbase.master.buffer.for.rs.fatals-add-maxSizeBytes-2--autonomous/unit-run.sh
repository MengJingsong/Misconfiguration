#!/usr/bin/env bash
# Unit tier (B2) runner for order 61, on pc91. Usage: unit-run.sh <method> <tag>
#   method: direct | viaMaster1M | viaMaster16M | viaMaster256M | instcheck
# Runs one surefire JVM for TestRsFatalsBound#<method> in the per-case source copy (Maven online, -Dhadoop.profile=3.0,
# default ${hbase-surefire.argLine}; no -DargLine, no install) and copies the readings to $R/unit/<tag>/.
set -euo pipefail
M=${1:?method}; TAG=${2:?tag}
R=/mydata/jingsong-s4-hbase/hbase.master.buffer.for.rs.fatals-add-maxSizeBytes-2-run1
H=$(dirname "$(readlink -f "$0")")
grep -q '^jingsong-hbase-s4 o61 ' /mydata/s4/NODE-LOCK/owner || { echo "node lock not o61" >&2; exit 2; }
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:$PATH
unset HADOOP_HOME
O="$R/unit/$TAG"; mkdir -p "$O"
D="$R/src/hbase-server/src/test/java/org/apache/hadoop/hbase/monitoring"
cp "$H/TestRsFatalsBound.java" "$D/TestRsFatalsBound.java"
sha256sum "$H/TestRsFatalsBound.java" | tee "$O/test-sha256.txt"
cd "$R/src"
echo "[$(date '+%F %T %Z') epoch=$(date +%s)] mvn test -Dtest=TestRsFatalsBound#$M" | tee "$O/unit-run.log"
set +e
mvn -B -pl hbase-server test -Dtest="TestRsFatalsBound#$M" -Dhadoop.profile=3.0 -DfailIfNoTests=false \
  -Dsurefire.failIfNoSpecifiedTests=false >> "$O/unit-run.log" 2>&1
RC=$?
set -e
echo "[$(date '+%F %T %Z') epoch=$(date +%s)] mvn rc=$RC" | tee -a "$O/unit-run.log"
SR=hbase-server/target/surefire-reports
cp "$SR/org.apache.hadoop.hbase.monitoring.TestRsFatalsBound.txt" "$O/" 2>/dev/null || true
cp "$SR/TEST-org.apache.hadoop.hbase.monitoring.TestRsFatalsBound.xml" "$O/" 2>/dev/null || true
OUT="$SR/org.apache.hadoop.hbase.monitoring.TestRsFatalsBound-output.txt"
if [ -f "$OUT" ]; then
  grep -a '^O61 \|O61 ' "$OUT" | grep -a -o 'O61 .*' > "$O/o61-lines.txt" || true
  grep -a -c 'reported a fatal error' "$OUT" > "$O/output-fatal-lines.txt" || true
  ls -l "$OUT" > "$O/output-size.txt"
  gzip -c "$OUT" > "$O/output.full.txt.gz"
  rm -f "$OUT"
fi
grep -a 'Tests run:' "$O/unit-run.log" | tail -3 > "$O/surefire-summary.txt" || true
cat "$O/surefire-summary.txt"
echo "lines: $(wc -l < "$O/o61-lines.txt" 2>/dev/null || echo 0)"
