#!/usr/bin/env bash
# Stage-4 unit tier (B2 + A1-A4 of 2026-12-06) for order 65 on pc82. Usage: unit-run.sh [--compile-only]
# One surefire JVM per test method (A2). Logs to $R/logs/unit/.
set -uo pipefail
R=/mydata/jingsong-s4/yarn.resourcemanager.zk-max-znode-size.bytes-storeApplicationStateInternal-zknodeLimit-run1
H=$R/harness
L=$R/logs/unit
MOD=$R/src/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager
TF=$MOD/src/test/java/org/apache/hadoop/yarn/server/resourcemanager/recovery/TestZKRMStateStore.java
CLS=org.apache.hadoop.yarn.server.resourcemanager.recovery.TestZKRMStateStore
ARGLINE="-Xmx2g -Dzookeeper.4lw.commands.whitelist=*"
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
mkdir -p "$L"
exec > >(tee -a "$L/unit-run.log") 2>&1
log() { echo "[$(date '+%F %T %Z') / $(date -u '+%T UTC')] $*"; }
log "unit-run start; host $(hostname); $(java -version 2>&1 | head -1); $(mvn -v 2>/dev/null | head -1)"
[ -f "$TF" ] || { log "FAIL: no $TF"; exit 2; }
if ! grep -q 'stage-4 order 65 harness' "$TF"; then
  python3 -I - "$TF" "$H/ZnodeLimitMethods.java.txt" <<'PY'
import sys
p, m = sys.argv[1], sys.argv[2]
t = open(p).read(); i = t.rstrip().rfind('}')
open(p, 'w').write(t[:i] + open(m).read() + '\n}\n')
PY
  log "methods inserted: $(grep -c 'public void testZnodeLimit' "$TF") (expect 2)"
fi
md5sum "$H/ZnodeLimitMethods.java.txt" "$TF"
(cd "$R/src" && git diff --stat)
cd "$MOD" || exit 2
if [ "${1:-}" = "--compile-only" ]; then
  log "mvn -B test-compile"
  mvn -B test-compile > "$L/mvn-test-compile.log" 2>&1; rc=$?
  tail -5 "$L/mvn-test-compile.log"; log "test-compile rc=$rc"
  exit $rc
fi
for m in testZnodeLimitBoundary testZnodeLimitDefault testZKNodeLimit; do
  log "method $m: mvn -B test -Dtest=TestZKRMStateStore#$m argLine='$ARGLINE'"
  timeout 1500 mvn -B test -Dtest="TestZKRMStateStore#$m" -Dmaven-surefire-plugin.argLine="$ARGLINE" > "$L/mvn-$m.log" 2>&1
  log "method $m mvn rc=$? (surefire counts decide)"
  cp target/surefire-reports/$CLS.txt "$L/$m.txt" 2>/dev/null
  cp target/surefire-reports/$CLS-output.txt "$L/$m-output.txt" 2>/dev/null
  grep -h "Tests run:" "$L/$m.txt"
  grep -h '^ZNL' "$L/$m-output.txt"
  log "method $m: 'Len error' lines in output: $(grep -c 'Len error' "$L/$m-output.txt" 2>/dev/null)"
done
grep -h '^ZNL' "$L"/testZnodeLimit*-output.txt > "$L/znl-lines.txt"
ps -eo pid,args | grep '[s]urefire' | grep -c zknodeLimit-run1 | sed 's/^/surefire JVMs left: /'
log "unit-run end"
