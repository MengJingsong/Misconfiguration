#!/usr/bin/env bash
# Stage-4 unit tier (B2 + A1-A4 of 2026-12-03) for order 46 on pc91. Usage: unit-run.sh [--compile-only]
set -uo pipefail
R=/mydata/jingsong-s4/mapreduce.task.spill.files.count.limit-incrementNumSpills-spillFilesCountLimit-run1
H=$R/harness
L=$R/logs/unit
MOD=$R/src/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
mkdir -p "$L"
exec > >(tee -a "$L/unit-run.log") 2>&1
log() { echo "[$(date '+%F %T %Z')] $*"; }
log "unit-run start; host $(hostname); java $(java -version 2>&1 | head -1); mvn $(mvn -v 2>/dev/null | head -1)"
[ -d "$MOD" ] || { log "FAIL: no module dir $MOD"; exit 2; }
cp -v "$H/TestSpillCountDisk.java" "$MOD/src/test/java/org/apache/hadoop/mapred/TestSpillCountDisk.java"
md5sum "$H/TestSpillCountDisk.java"
cd "$MOD" || exit 2
if [ "${1:-}" = "--compile-only" ]; then
  log "mvn -B test-compile"
  mvn -B test-compile > "$L/mvn-test-compile.log" 2>&1; rc=$?
  tail -5 "$L/mvn-test-compile.log"; log "test-compile rc=$rc"
  exit $rc
fi
rm -rf "$R/unit-data"; mkdir -p "$R/unit-data"
log "mvn -B test -Dtest=TestSpillCountDisk,TestMapTask argLine='-Xmx1024m -Dspillcap.root=$R/unit-data'"
timeout 1800 mvn -B test -Dtest=TestSpillCountDisk,TestMapTask \
  -Dmaven-surefire-plugin.argLine="-Xmx1024m -Dspillcap.root=$R/unit-data" \
  > "$L/mvn-test.log" 2>&1
log "mvn rc=$? (surefire counts decide, not rc)"
cp target/surefire-reports/*TestSpillCountDisk* target/surefire-reports/*TestMapTask.txt "$L/" 2>/dev/null
grep -h "Tests run:" "$L/"*.txt 2>/dev/null
grep -h "^SPILLCAP" "$L/"*TestSpillCountDisk-output.txt > "$L/spillcap-lines.txt" 2>/dev/null
log "Finished spill lines: $(grep -c 'Finished spill' "$L/"*TestSpillCountDisk-output.txt)"
log "$(grep -c '^SPILLCAP,' "$L/spillcap-lines.txt") SPILLCAP arm lines"
grep -v '^SPILLCAP-SIZES' "$L/spillcap-lines.txt"
log "free on /mydata: $(df -h /mydata | tail -1)"
rm -rf "$R/unit-data"
log "unit-run end"
