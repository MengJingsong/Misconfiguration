#!/usr/bin/env bash
# Stage-4 unit tier (B2 + A1-A4 of 2026-12-03) for order 50 on pc72. Usage: unit-run.sh [--compile-only]
set -uo pipefail
R=/mydata/jingsong-s4/mapreduce.job.cache.limit.max-resources-addFile-maxNumOfResources-run1
H=$R/harness
L=$R/logs/unit
MOD=$R/src/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
mkdir -p "$L"
exec > >(tee -a "$L/unit-run.log") 2>&1
log() { echo "[$(date '+%F %T %Z') / $(date -u '+%T UTC')] $*"; }
log "unit-run start; host $(hostname); java $(java -version 2>&1 | head -1); mvn $(mvn -v 2>/dev/null | head -1)"
[ -d "$MOD" ] || { log "FAIL: no module dir $MOD"; exit 2; }
cp -v "$H/TestMaxResourcesBytes.java" "$MOD/src/test/java/org/apache/hadoop/mapreduce/TestMaxResourcesBytes.java"
md5sum "$H/TestMaxResourcesBytes.java"
cd "$MOD" || exit 2
if [ "${1:-}" = "--compile-only" ]; then
  log "mvn -B test-compile"
  timeout 1200 mvn -B test-compile > "$L/mvn-test-compile.log" 2>&1; rc=$?
  tail -5 "$L/mvn-test-compile.log"; log "test-compile rc=$rc"
  exit $rc
fi
rm -rf "$R/unit-data"; mkdir -p "$R/unit-data"
log "mvn -B test -Dtest=TestMaxResourcesBytes argLine='-Xmx2048m -Do50.root=$R/unit-data'"
timeout 1800 mvn -B test -Dtest=TestMaxResourcesBytes \
  -Dmaven-surefire-plugin.argLine="-Xmx2048m -Do50.root=$R/unit-data" > "$L/mvn-test.log" 2>&1
log "mvn rc=$? (surefire counts decide, not rc)"
cp target/surefire-reports/*TestMaxResourcesBytes* "$L/" 2>/dev/null
grep -h "Tests run:" "$L/"*.txt 2>/dev/null
grep -h "^O50" "$L/"*TestMaxResourcesBytes-output.txt > "$L/o50-lines.txt" 2>/dev/null
log "$(grep -c '^O50,' "$L/o50-lines.txt") O50 arm lines"
cat "$L/o50-lines.txt"
log "free on /mydata: $(df -h /mydata | tail -1)"
rm -rf "$R/unit-data" target/test-dir/dfs
log "unit-run end"
