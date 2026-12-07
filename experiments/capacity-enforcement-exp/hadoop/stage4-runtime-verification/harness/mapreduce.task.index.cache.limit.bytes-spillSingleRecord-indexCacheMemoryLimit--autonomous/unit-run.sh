#!/usr/bin/env bash
# Stage-4 unit tier (B2, A1-A4 of 2026-11-29) for order 45 on pc82. Usage: unit-run.sh [--compile-only]
set -uo pipefail
R=/mydata/jingsong-s4/mapreduce.task.index.cache.limit.bytes-spillSingleRecord-indexCacheMemoryLimit-run1
H=$R/harness
L=$R/logs/unit
MOD=$R/src/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
mkdir -p "$L"
exec > >(tee -a "$L/unit-run.log") 2>&1
log() { echo "[$(date '+%F %T %Z')] $*"; }
log "unit-run start; host $(hostname); java $(java -version 2>&1 | head -1)"
[ -d "$MOD" ] || { log "FAIL: no module dir $MOD"; exit 2; }
cp -v "$H/TestIndexCacheLimitProbe.java" "$MOD/src/test/java/org/apache/hadoop/mapred/TestIndexCacheLimitProbe.java"
md5sum "$H/TestIndexCacheLimitProbe.java"
cd "$MOD" || exit 2
if [ "${1:-}" = "--compile-only" ]; then
  log "mvn -B test-compile"
  mvn -B test-compile > "$L/mvn-test-compile.log" 2>&1; rc=$?
  tail -5 "$L/mvn-test-compile.log"; log "test-compile rc=$rc"
  mvn -B dependency:build-classpath -Dmdep.includeScope=test -Dmdep.outputFile="$L/test-classpath.txt" > "$L/mvn-cp.log" 2>&1
  log "logging jars on the test classpath: $(tr ':' '\n' < "$L/test-classpath.txt" | grep -oE '(slf4j|reload4j|log4j)[^/]*\.jar' | sort -u | tr '\n' ' ')"
  exit $rc
fi
mkdir -p "$R/unit-tmp"
log "mvn -B test -Dtest=TestIndexCacheLimitProbe argLine='-Xmx2048m -XX:+UseParallelGC -Didxcap.tmp=$R/unit-tmp'"
mvn -B test -Dtest=TestIndexCacheLimitProbe \
  -Dmaven-surefire-plugin.argLine="-Xmx2048m -XX:+UseParallelGC -Didxcap.tmp=$R/unit-tmp" \
  > "$L/mvn-test.log" 2>&1
log "mvn rc=$? (surefire counts decide, not rc)"
cp target/surefire-reports/*TestIndexCacheLimitProbe* "$L/" 2>/dev/null
grep -h "Tests run:" "$L/"*TestIndexCacheLimitProbe.txt 2>/dev/null
grep -h "^IDXCAP" "$L/"*TestIndexCacheLimitProbe-output.txt > "$L/idxcap-lines.txt" 2>/dev/null
grep -c "Record too large for in-memory buffer" "$L/"*TestIndexCacheLimitProbe-output.txt
log "$(grep -c '^IDXCAP,' "$L/idxcap-lines.txt") IDXCAP arm lines"
grep '^IDXCAP,\|^IDXCAP-INIT\|^IDXCAP-JVM' "$L/idxcap-lines.txt"
log "free on /mydata: $(df -h /mydata | tail -1)"
rm -rf "$R/unit-tmp"
log "unit-run end"
