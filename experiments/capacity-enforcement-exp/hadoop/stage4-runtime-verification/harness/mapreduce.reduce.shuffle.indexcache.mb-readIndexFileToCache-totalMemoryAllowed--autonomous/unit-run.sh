#!/usr/bin/env bash
# Stage-4 unit tier (B2, A1-A5) for order 44 on pc72. Usage: unit-run.sh [--compile-only]
set -uo pipefail
R=/mydata/jingsong-s4/mapreduce.reduce.shuffle.indexcache.mb-readIndexFileToCache-totalMemoryAllowed-run1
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
cp -v "$H/TestIndexCacheCap.java" "$MOD/src/test/java/org/apache/hadoop/mapred/TestIndexCacheCap.java"
md5sum "$H/TestIndexCacheCap.java"
cd "$MOD" || exit 2
if [ "${1:-}" = "--compile-only" ]; then
  log "mvn -B test-compile"
  mvn -B test-compile > "$L/mvn-test-compile.log" 2>&1; rc=$?
  tail -5 "$L/mvn-test-compile.log"; log "test-compile rc=$rc"; exit $rc
fi
for rep in 1 2; do
  D=$R/unit-tmp/rep$rep; mkdir -p "$D" "$L/rep$rep"
  log "rep $rep: mvn -B test -Dtest=TestIndexCacheCap argLine='-Xmx2048m -XX:+UseParallelGC -Dixcap.data=$D'"
  mvn -B test -Dtest=TestIndexCacheCap -Dmaven-surefire-plugin.argLine="-Xmx2048m -XX:+UseParallelGC -Dixcap.data=$D" \
    > "$L/rep$rep/mvn-test.log" 2>&1
  log "rep $rep mvn rc=$? (surefire counts decide, not rc)"
  cp target/surefire-reports/*TestIndexCacheCap* "$L/rep$rep/" 2>/dev/null
  grep -h "Tests run:" "$L/rep$rep/"*TestIndexCacheCap.txt 2>/dev/null
  grep -h "^IXCAP," "$L/rep$rep/"*TestIndexCacheCap-output.txt > "$L/rep$rep/ixcap-lines.txt" 2>/dev/null
  grep -h "IndexCache created with max memory" "$L/rep$rep/"*TestIndexCacheCap-output.txt > "$L/rep$rep/created-lines.txt" 2>/dev/null
  log "rep $rep: $(grep -c '^IXCAP,part' "$L/rep$rep/ixcap-lines.txt") IXCAP part lines, $(wc -l < "$L/rep$rep/created-lines.txt") 'IndexCache created' lines"
done
rm -rf "$R/unit-tmp"
log "unit-run end"
