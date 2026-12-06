#!/usr/bin/env bash
# Stage-4 unit tier (B2 + A1-A4 of 2026-12-05) for order 62 on pc82. Usage: unit-run.sh [--compile-only]
# One surefire JVM per arm (A2). Logs to $R/logs/unit/.
set -uo pipefail
R=/mydata/jingsong-s4/yarn.nodemanager.container-diagnostics-maximum-size-addDiagnostics-diagnosticsMaxSize-run1
H=$R/harness
L=$R/logs/unit
MOD=$R/src/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager
TC=$MOD/src/test/java/org/apache/hadoop/yarn/server/nodemanager/containermanager/container/TestContainer.java
CLS=org.apache.hadoop.yarn.server.nodemanager.containermanager.container.TestContainer
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
mkdir -p "$L"
exec > >(tee -a "$L/unit-run.log") 2>&1
log() { echo "[$(date '+%F %T %Z') / $(date -u '+%T UTC')] $*"; }
log "unit-run start; host $(hostname); $(java -version 2>&1 | head -1); $(mvn -v 2>/dev/null | head -1)"
[ -f "$TC" ] || { log "FAIL: no $TC"; exit 2; }
if ! grep -q 'stage-4 harness, order 62' "$TC"; then
  python3 -I - "$TC" "$H/TestContainerDiagMethods.java.part" <<'PY'
import sys
p, part = sys.argv[1], sys.argv[2]
t = open(p).read(); a = open(part).read()
k = '  private class WrappedContainer {'
assert t.count(k) == 1
open(p, 'w').write(t.replace(k, a + k))
PY
  log "inserted harness methods into TestContainer.java"
fi
md5sum "$H/TestContainerDiagMethods.java.part" "$TC"
cd "$MOD" || exit 2
log "free memory: $(free -g | awk '/Mem:/{print $7}') GiB available"
if [ "${1:-}" = "--compile-only" ]; then
  log "mvn -B test-compile"
  mvn -B test-compile > "$L/mvn-test-compile.log" 2>&1; rc=$?
  grep -E 'BUILD|ERROR' "$L/mvn-test-compile.log" | head -20; log "test-compile rc=$rc"
  exit $rc
fi
for m in testDiagMax1000 testDiagMax10000 testDiagMaxDefault testDiagMax1000000 testDiagNeverRetry; do
  log "arm $m: mvn -B test -Dtest=TestContainer#$m argLine='-Xmx2g -XX:+UseSerialGC'"
  timeout 600 mvn -B test -Dtest="TestContainer#$m" \
    -Dmaven-surefire-plugin.argLine="-Xmx2g -XX:+UseSerialGC" > "$L/mvn-$m.log" 2>&1
  log "arm $m mvn rc=$? (surefire counts decide)"
  cp target/surefire-reports/$CLS.txt "$L/$m.txt" 2>/dev/null
  cp target/surefire-reports/$CLS-output.txt "$L/$m-output.txt" 2>/dev/null
  grep -h "Tests run:" "$L/$m.txt"
  grep -h '^DIAG-JVM\|^DIAG-BEGIN\|^DIAGSUM' "$L/$m-output.txt"
done
grep -h '^DIAG' "$L"/*-output.txt > "$L/diag-lines.txt"
grep -h '^DIAGSUM\|^DIAG-' "$L"/*-output.txt > "$L/diag-summary.txt"
ps -eo pid,args | grep '[s]urefire' | grep -c container-diagnostics | sed 's/^/surefire JVMs left: /'
log "unit-run end"
