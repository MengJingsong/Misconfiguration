#!/usr/bin/env bash
# Stage-4 unit tier (B2 + A1-A4 of 2026-12-05) for order 59 on pc91. Usage: unit-run.sh [--compile-only]
# One surefire JVM per arm (A2). Logs to $R/logs/unit/.
set -uo pipefail
R=/mydata/jingsong-s4/yarn.ewma.maxUniqueMessages-cleanupMessages-mapTargetSize-run1
H=$R/harness
L=$R/logs/unit
MOD=$R/src/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common
T=org/apache/hadoop/yarn/util
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
mkdir -p "$L"
exec > >(tee -a "$L/unit-run.log") 2>&1
log() { echo "[$(date '+%F %T %Z') / $(date -u '+%T UTC')] $*"; }
log "unit-run start; host $(hostname); $(java -version 2>&1 | head -1); $(mvn -v 2>/dev/null | head -1)"
[ -d "$MOD" ] || { log "FAIL: no module dir $MOD"; exit 2; }
cp -v "$H/TestEwmaCap.java" "$MOD/src/test/java/$T/TestEwmaCap.java"
md5sum "$H/TestEwmaCap.java"
cd "$MOD" || exit 2
if [ "${1:-}" = "--compile-only" ]; then
  log "mvn -B -o test-compile"
  mvn -B -o test-compile > "$L/mvn-test-compile.log" 2>&1; rc=$?
  tail -5 "$L/mvn-test-compile.log"; log "test-compile rc=$rc"
  exit $rc
fi
for m in testBaseline testCap10 testCap250 testCap2000 testControl testRepeatBypass; do
  log "arm $m: mvn -B test -Dtest=TestEwmaCap#$m"
  timeout 600 mvn -B test -Dtest="TestEwmaCap#$m" > "$L/mvn-$m.log" 2>&1
  log "arm $m mvn rc=$? (surefire counts decide)"
  cp target/surefire-reports/org.apache.hadoop.yarn.util.TestEwmaCap.txt "$L/$m.txt" 2>/dev/null
  cp target/surefire-reports/org.apache.hadoop.yarn.util.TestEwmaCap-output.txt "$L/$m-output.txt" 2>/dev/null
  grep -h "Tests run:" "$L/$m.txt"
  grep -h '^EWMA' "$L/$m-output.txt" | grep -v HTOP
done
grep -h '^EWMA' "$L"/*-output.txt | grep -v HTOP > "$L/ewma-lines.txt"
log "sanity: mvn -B test -Dtest=TestLog4jWarningErrorMetricsAppender"
timeout 600 mvn -B test -Dtest=TestLog4jWarningErrorMetricsAppender > "$L/mvn-TestLog4jWarningErrorMetricsAppender.log" 2>&1
log "sanity mvn rc=$?"
cp target/surefire-reports/org.apache.hadoop.yarn.util.TestLog4jWarningErrorMetricsAppender.txt "$L/" 2>/dev/null
grep -h "Tests run:" "$L/org.apache.hadoop.yarn.util.TestLog4jWarningErrorMetricsAppender.txt"
rm -v "$MOD/src/test/java/$T/TestEwmaCap.java"   # B2e step 5
ps -eo pid,args | grep '[s]urefire' | grep -c maxUniqueMessages | sed 's/^/surefire JVMs left: /'
log "unit-run end"
