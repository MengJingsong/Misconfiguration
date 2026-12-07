#!/usr/bin/env bash
# Stage-4 unit tier (B2, A1-A5) for order 43 on pc82. Usage: unit-run.sh [--compile-only]
set -uo pipefail
R=/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserve-availableSize-2-run1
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
cp -v "$H/TestBackupStoreCap.java" "$MOD/src/test/java/org/apache/hadoop/mapred/TestBackupStoreCap.java"
md5sum "$H/TestBackupStoreCap.java"
cd "$MOD" || exit 2
if [ "${1:-}" = "--compile-only" ]; then
  log "mvn -B test-compile"
  mvn -B test-compile > "$L/mvn-test-compile.log" 2>&1; rc=$?
  tail -5 "$L/mvn-test-compile.log"; log "test-compile rc=$rc"; exit $rc
fi
for rep in 1 2; do
  export BSCAP_TMP=$R/unit-tmp/rep$rep
  mkdir -p "$BSCAP_TMP" "$L/rep$rep"
  log "rep $rep: mvn -B test -Dtest=TestBackupStoreCap argLine='-Xmx2048m -XX:+UseParallelGC'"
  mvn -B test -Dtest=TestBackupStoreCap -Dmaven-surefire-plugin.argLine="-Xmx2048m -XX:+UseParallelGC" \
    > "$L/rep$rep/mvn-test.log" 2>&1
  log "rep $rep mvn rc=$? (surefire counts decide, not rc)"
  cp target/surefire-reports/*TestBackupStoreCap* "$L/rep$rep/" 2>/dev/null
  grep -h "Tests run:" "$L/rep$rep/"*TestBackupStoreCap.txt 2>/dev/null
  grep -h "^BSCAP,\|^BSDBG," "$L/rep$rep/"*TestBackupStoreCap-output.txt > "$L/rep$rep/bscap-lines.txt" 2>/dev/null
  grep -h "Created a new BackupStore\|Created file" "$L/rep$rep/"*TestBackupStoreCap-output.txt > "$L/rep$rep/o5-lines.txt" 2>/dev/null
  log "rep $rep: $(grep -c '^BSCAP,[SP]' "$L/rep$rep/bscap-lines.txt") BSCAP arm lines, $(grep -c '^BSDBG,' "$L/rep$rep/bscap-lines.txt") BSDBG lines, $(wc -l < "$L/rep$rep/o5-lines.txt") INFO lines"
  log "free on /mydata: $(df -h /mydata | tail -1)"
done
rm -rf "$R/unit-tmp"
log "unit-run end"
