#!/usr/bin/env bash
# Stage-4 unit tier (B2 + A1-A4 of 2026-12-05) for order 60 on pc75. Usage: unit-run.sh [--compile-only]
# One surefire JVM per arm (A2). Maven online (offline lacks surefire's JUnit Platform provider on pc75). Logs to $R/logs/unit/.
set -uo pipefail
R=/mydata/jingsong-s4/yarn.federation.amrmproxy.allocation.history.max.entry-addAllocationEntry-maxEntryCount-run1
H=$R/harness
L=$R/logs/unit
MOD=$R/src/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-common
T=org/apache/hadoop/yarn/server
C=TestContainerAllocationHistoryCap
ARGLINE="-Xmx1g -Xms1g -XX:+UseSerialGC"
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
mkdir -p "$L"
exec > >(tee -a "$L/unit-run.log") 2>&1
log() { echo "[$(date '+%F %T %Z') / $(date -u '+%T UTC')] $*"; }
log "unit-run start; host $(hostname); $(java -version 2>&1 | head -1); $(mvn -v 2>/dev/null | head -1)"
[ -d "$MOD" ] || { log "FAIL: no module dir $MOD"; exit 2; }
cp -v "$H/$C.java" "$MOD/src/test/java/$T/$C.java"
md5sum "$H/$C.java"
cd "$MOD" || exit 2
log "free memory: $(free -g | awk '/Mem:/{print $7}') GiB available"
if [ "${1:-}" = "--compile-only" ]; then
  log "mvn -B test-compile"
  mvn -B test-compile > "$L/mvn-test-compile.log" 2>&1; rc=$?
  tail -5 "$L/mvn-test-compile.log"; log "test-compile rc=$rc"
  exit $rc
fi
for m in testMax0 testMax100 testMax10000 testMax1000000Below testMax1000000 testUncapped testNonRelaxable; do
  log "arm $m: mvn -B test -Dtest=$C#$m argLine='$ARGLINE'"
  timeout 1200 mvn -B test -Dtest="$C#$m" -Dmaven-surefire-plugin.argLine="$ARGLINE" > "$L/mvn-$m.log" 2>&1
  log "arm $m mvn rc=$? (surefire counts decide)"
  cp target/surefire-reports/org.apache.hadoop.yarn.server.$C.txt "$L/$m.txt" 2>/dev/null
  cp target/surefire-reports/org.apache.hadoop.yarn.server.$C-output.txt "$L/$m-output.txt" 2>/dev/null
  grep -h "Tests run:" "$L/$m.txt"
  grep -h '^CAH' "$L/$m-output.txt" | cut -c1-400
  log "arm $m: 'relax locality is false' lines: $(grep -c 'allocation history ignoring .*relax locality is false' "$L/$m-output.txt")"
done
grep -h '^CAH' "$L"/test*-output.txt > "$L/cah-lines.txt"
log "sanity: mvn -B test -Dtest=TestAMRMClientRelayer"
timeout 900 mvn -B test -Dtest=TestAMRMClientRelayer > "$L/mvn-TestAMRMClientRelayer.log" 2>&1
log "sanity mvn rc=$?"
cp target/surefire-reports/org.apache.hadoop.yarn.server.TestAMRMClientRelayer.txt "$L/" 2>/dev/null
grep -h "Tests run:" "$L/org.apache.hadoop.yarn.server.TestAMRMClientRelayer.txt"
ps -eo pid,args | grep '[s]urefire' | grep -c allocation.history | sed 's/^/surefire JVMs left: /'
log "unit-run end"
