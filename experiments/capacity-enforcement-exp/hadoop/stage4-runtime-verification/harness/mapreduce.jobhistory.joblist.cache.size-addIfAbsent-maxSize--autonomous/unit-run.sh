#!/usr/bin/env bash
# Stage-4 unit tier (B2 + A1-A4 of 2026-12-03) for order 56 on pc82. Usage: unit-run.sh [--compile-only]
# One surefire JVM per arm (A2). Logs to $R/logs/unit/.
set -uo pipefail
R=/mydata/jingsong-s4/mapreduce.jobhistory.joblist.cache.size-addIfAbsent-maxSize-run1
H=$R/harness
L=$R/logs/unit
MOD=$R/src/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-hs
T=org/apache/hadoop/mapreduce/v2/hs
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
mkdir -p "$L"
exec > >(tee -a "$L/unit-run.log") 2>&1
log() { echo "[$(date '+%F %T %Z') / $(date -u '+%T UTC')] $*"; }
log "unit-run start; host $(hostname); $(java -version 2>&1 | head -1); $(mvn -v 2>/dev/null | head -1)"
[ -d "$MOD" ] || { log "FAIL: no module dir $MOD"; exit 2; }
cp -v "$H/TestJobListCacheHeap.java" "$MOD/src/test/java/$T/TestJobListCacheHeap.java"
md5sum "$H/TestJobListCacheHeap.java"
cd "$MOD" || exit 2
log "free memory: $(free -g | awk '/Mem:/{print $7}') GiB available"
if [ "${1:-}" = "--compile-only" ]; then
  log "mvn -B test-compile"
  mvn -B test-compile > "$L/mvn-test-compile.log" 2>&1; rc=$?
  tail -5 "$L/mvn-test-compile.log"; log "test-compile rc=$rc"
  exit $rc
fi
for m in testBaseline testCap1000 testCap10000 testCap100000 testUncapped testIntermediateBypass; do
  log "arm $m: mvn -B test -Dtest=TestJobListCacheHeap#$m argLine='-Xmx3g -XX:+UseSerialGC'"
  timeout 1200 mvn -B test -Dtest="TestJobListCacheHeap#$m" \
    -Dmaven-surefire-plugin.argLine="-Xmx3g -XX:+UseSerialGC" > "$L/mvn-$m.log" 2>&1
  log "arm $m mvn rc=$? (surefire counts decide)"
  cp target/surefire-reports/org.apache.hadoop.mapreduce.v2.hs.TestJobListCacheHeap.txt "$L/$m.txt" 2>/dev/null
  cp target/surefire-reports/org.apache.hadoop.mapreduce.v2.hs.TestJobListCacheHeap-output.txt "$L/$m-output.txt" 2>/dev/null
  grep -h "Tests run:" "$L/$m.txt"
  grep -h '^JLC' "$L/$m-output.txt"
  log "arm $m: IN_INTERMEDIATE warnings after JLC-BEGIN: $(awk '/^JLC-BEGIN/{b=1} b && /Waiting to remove IN_INTERMEDIATE/{n++} END{print n+0}' "$L/$m-output.txt"); MOVE_FAILED warnings: $(grep -c 'Waiting to remove MOVE_FAILED' "$L/$m-output.txt")"
  grep 'Waiting to remove IN_INTERMEDIATE' "$L/$m-output.txt" | tail -1 | sed 's/^/  last warning: /'
done
grep -h '^JLC' "$L"/*-output.txt > "$L/jlc-lines.txt"
log "sanity: mvn -B test -Dtest=TestJobListCache"
timeout 600 mvn -B test -Dtest=TestJobListCache > "$L/mvn-TestJobListCache.log" 2>&1
log "sanity mvn rc=$?"
cp target/surefire-reports/org.apache.hadoop.mapreduce.v2.hs.TestJobListCache.txt "$L/" 2>/dev/null
grep -h "Tests run:" "$L/org.apache.hadoop.mapreduce.v2.hs.TestJobListCache.txt"
ps -eo pid,args | grep '[s]urefire' | grep -c joblist.cache.size | sed 's/^/surefire JVMs left: /'
log "unit-run end"
