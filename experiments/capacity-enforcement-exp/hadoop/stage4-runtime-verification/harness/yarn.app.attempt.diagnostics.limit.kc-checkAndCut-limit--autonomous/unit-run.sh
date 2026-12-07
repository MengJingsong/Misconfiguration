#!/usr/bin/env bash
# Stage-4 unit tier (B2 + A2-A5 of 2026-12-05) for order 58 on pc82. Usage: unit-run.sh [--compile-only]
# One surefire JVM for the whole tier (A3). Logs to $R/logs/unit/.
set -uo pipefail
R=/mydata/jingsong-s4/yarn.app.attempt.diagnostics.limit.kc-checkAndCut-limit-run1
H=$R/harness
L=$R/logs/unit
MOD=$R/src/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager
T=org/apache/hadoop/yarn/server/resourcemanager
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
mkdir -p "$L"
exec > >(tee -a "$L/unit-run.log") 2>&1
log() { echo "[$(date '+%F %T %Z') / $(date -u '+%T UTC')] $*"; }
log "unit-run start; host $(hostname); $(java -version 2>&1 | head -1); $(mvn -v 2>/dev/null | head -1)"
if [ ! -d "$R/src" ]; then
  REPO=/proj/misconfiguration-PG0/git-repos/Misconfiguration
  log "git status systems/hadoop/source: [$(git -C $REPO status --short systems/hadoop/source | head -3)] HEAD $(git -C $REPO rev-parse --short HEAD)"
  log "copy-source.sh $R/src"
  $REPO/experiments/capacity-enforcement-exp/hadoop/stage4-runtime-verification/jingsong/copy-source.sh "$R/src" > "$L/copy-source.log" 2>&1
  log "copy-source rc=$? ($(tail -1 $L/copy-source.log))"
fi
[ -d "$MOD" ] || { log "FAIL: no module dir $MOD"; exit 2; }
cp -v "$H/TestDiagLimitProbe.java" "$MOD/src/test/java/$T/TestDiagLimitProbe.java"
md5sum "$H/TestDiagLimitProbe.java"
cd "$MOD" || exit 2
if [ "${1:-}" = "--compile-only" ]; then
  log "mvn -B test-compile"
  timeout 1800 mvn -B test-compile > "$L/mvn-test-compile.log" 2>&1; rc=$?
  grep -E 'ERROR|BUILD' "$L/mvn-test-compile.log" | head -20; log "test-compile rc=$rc"
  exit $rc
fi
log "mvn -B test -Dtest=TestDiagLimitProbe"
timeout 1800 mvn -B test -Dtest=TestDiagLimitProbe > "$L/mvn-TestDiagLimitProbe.log" 2>&1
log "mvn rc=$? (surefire counts decide)"
P=target/surefire-reports/org.apache.hadoop.yarn.server.resourcemanager.TestDiagLimitProbe
cp "$P.txt" "$L/TestDiagLimitProbe.txt" 2>/dev/null
cp "$P-output.txt" "$L/TestDiagLimitProbe-output.txt" 2>/dev/null
grep -h "Tests run:" "$L/TestDiagLimitProbe.txt"
grep -h '^DIAG' "$L/TestDiagLimitProbe-output.txt" | tee "$L/diag-lines.txt"
log "DIAG-A lines: $(grep -c '^DIAG-A,' $L/diag-lines.txt); DIAG-B lines: $(grep -c '^DIAG-B,' $L/diag-lines.txt)"
ps -eo pid,args | grep '[s]urefire' | grep -c diagnostics.limit | sed 's/^/surefire JVMs left: /'
log "unit-run end"
