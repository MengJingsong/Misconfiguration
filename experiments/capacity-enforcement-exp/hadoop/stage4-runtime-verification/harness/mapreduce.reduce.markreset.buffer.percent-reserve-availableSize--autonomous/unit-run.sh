#!/usr/bin/env bash
# Stage-4 unit tier (B2, A1-A5) for order 42 on pc91. Usage: unit-run.sh [--compile-only]
# Builds, in order: orig1, orig2 (unmodified BackupStore), probe (line-601 counters), ablate (lines 601-603 removed).
set -uo pipefail
R=/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserve-availableSize-run1
H=$R/harness
L=$R/logs/unit
MOD=$R/src/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core
BSREL=hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapred/BackupStore.java
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
mkdir -p "$L"
exec > >(tee -a "$L/unit-run.log") 2>&1
log() { echo "[$(date '+%F %T %Z')] $*"; }
log "unit-run start; host $(hostname); java $(java -version 2>&1 | head -1); args: $*"
[ -d "$MOD" ] || { log "FAIL: no module dir $MOD"; exit 2; }
cp -v "$H/TestBackupStoreBudget.java" "$MOD/src/test/java/org/apache/hadoop/mapred/TestBackupStoreBudget.java"
md5sum "$H/TestBackupStoreBudget.java" "$H/patch601.py"
cd "$MOD" || exit 2
restore() { git -C "$R/src" checkout -- "$BSREL"; log "BackupStore.java restored; git status: $(git -C "$R/src" status --short | tr '\n' ' ')"; }
trap restore EXIT
if [ "${1:-}" = "--compile-only" ]; then
  log "mvn test-compile"
  mvn -B test-compile > "$L/mvn-test-compile.log" 2>&1; rc=$?
  tail -5 "$L/mvn-test-compile.log"; log "test-compile rc=$rc"; exit $rc
fi
for build in orig1 orig2 probe ablate; do
  mkdir -p "$L/$build"
  git -C "$R/src" checkout -- "$BSREL"
  case $build in
    probe)  python3 -I "$H/patch601.py" probe  "$R/src/$BSREL" "$R/src/$BSREL" || exit 5 ;;
    ablate) python3 -I "$H/patch601.py" ablate "$R/src/$BSREL" "$R/src/$BSREL" || exit 5 ;;
  esac
  git -C "$R/src" diff --stat; git -C "$R/src" diff > "$L/$build/BackupStore.diff"
  export BSBUD_BUILD=$build BSBUD_TMP=$R/unit-tmp/$build
  mkdir -p "$BSBUD_TMP"
  log "$build: mvn -B test -Dtest=TestBackupStoreBudget argLine='-Xmx2048m -XX:+UseParallelGC'"
  mvn -B test -Dtest=TestBackupStoreBudget -Dmaven-surefire-plugin.argLine="-Xmx2048m -XX:+UseParallelGC" \
    > "$L/$build/mvn-test.log" 2>&1
  log "$build mvn rc=$? (surefire counts decide, not rc)"
  javap -c -p -cp target/classes 'org.apache.hadoop.mapred.BackupStore$BackupRamManager' \
    | awk '/int reserve\(int\);/,/^$/' > "$L/$build/javap-reserve.txt"
  log "$build javap reserve(int): $(wc -l < "$L/$build/javap-reserve.txt") lines, L601 refs: $(grep -c L601 "$L/$build/javap-reserve.txt")"
  cp target/surefire-reports/*TestBackupStoreBudget* "$L/$build/" 2>/dev/null
  grep -h "Tests run:" "$L/$build/"*TestBackupStoreBudget.txt 2>/dev/null
  grep -h "^BSBUD," "$L/$build/"*TestBackupStoreBudget-output.txt > "$L/$build/bsbud-lines.txt" 2>/dev/null
  grep -h "Created a new BackupStore\|Created file\|L601PROBE true" "$L/$build/"*TestBackupStoreBudget-output.txt > "$L/$build/log-lines.txt" 2>/dev/null
  log "$build: $(grep -c "^BSBUD,$build,U" "$L/$build/bsbud-lines.txt") BSBUD arm lines, $(wc -l < "$L/$build/log-lines.txt") log lines"
  if [ "$build" = probe ]; then
    log "probe: mvn -o -B package -Dmaven.test.skip=true (jar for the cluster probe runs; never installed)"
    mvn -o -B package -Dmaven.test.skip=true > "$L/probe/mvn-package.log" 2>&1; log "package rc=$?"
    mkdir -p "$R/probe-jar"; cp -v target/hadoop-mapreduce-client-core-3.4.2.jar "$R/probe-jar/"
    javap -c -p -cp "$R/probe-jar/hadoop-mapreduce-client-core-3.4.2.jar" 'org.apache.hadoop.mapred.BackupStore$BackupRamManager' \
      | grep -c L601 | xargs -I{} echo "probe jar L601 references: {}"
    md5sum "$R/probe-jar/hadoop-mapreduce-client-core-3.4.2.jar"
  fi
  rm -rf "$BSBUD_TMP"
done
rm -rf "$R/unit-tmp"
log "unit-run end"
