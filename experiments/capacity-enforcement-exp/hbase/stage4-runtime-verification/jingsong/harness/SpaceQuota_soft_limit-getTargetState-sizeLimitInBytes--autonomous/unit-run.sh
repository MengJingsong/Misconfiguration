#!/usr/bin/env bash
# Unit tier (B2 as amended A1-A3) on pc82. Usage on the node:
#   setsid -f bash "$B/harness/unit-run.sh" <precheck|instcheck|run> > "$B/unit/unit-run-<mode>.nohup" 2>&1 < /dev/null
# precheck  = install the test file and test-compile only (parse check, before the freeze)
# instcheck = Step 0 + the class with S4_MODE=instcheck (small arms; analysis end-to-end check, before the freeze)
# run       = Step 0 + the class as frozen (run 1)
set -uo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:/usr/local/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_OPTS
B=/mydata/jingsong-s4-hbase/SpaceQuota_soft_limit-getTargetState-sizeLimitInBytes-run1
S="$B/src"; MODE=${1:?mode}; O="$B/unit/$MODE"; mkdir -p "$O"
exec > >(tee -a "$O/unit-run-$MODE.log") 2>&1
log() { echo "[$(date '+%F %T %Z') | $(date -u '+%T UTC') | $(date +%s)] $*"; }
log "mode $MODE; node $(hostname -s); lock: $(cat /mydata/s4/NODE-LOCK/owner)"
grep -q 'jingsong-hbase-s4 o63' /mydata/s4/NODE-LOCK/owner || { log "lock not o63: stop"; exit 1; }
log "which hadoop: $(command -v hadoop || echo none); java: $(java -version 2>&1 | head -1); $(mvn -v 2>&1 | head -1)"
J=$(ps -eo user,pid,comm | awk '$3=="java"'); [ -z "$J" ] || { log "java running: $J"; exit 1; }
sha256sum "$B"/harness/*.java "$B"/harness/*.sh "$B"/harness/*.py
D="$S/hbase-server/src/test/java/org/apache/hadoop/hbase/quotas"
cp "$B/harness/TestSpaceQuotaCapS4.java" "$D/"
(cd "$S" && git status --short)
RP="$S/hbase-server/target/surefire-reports"
if [ "$MODE" = precheck ]; then
  log "mvn test-compile start"
  (cd "$S" && timeout 2400 mvn -B -pl hbase-server test-compile -Dhadoop.profile=3.0) > "$O/precheck-test-compile.log" 2>&1
  log "mvn exit $?"; grep -E 'BUILD|ERROR' "$O/precheck-test-compile.log" | head -20
  log "precheck done"; exit 0
fi
# Step 0 (B2a/B2e 1): the existing boundary test
log "step0 mvn start"
(cd "$S" && timeout 1800 mvn -B -pl hbase-server test -Dtest='TestTableQuotaViolationStore#testTargetViolationState' \
  -Dhadoop.profile=3.0 -DfailIfNoTests=false) > "$O/step0-mvn.log" 2>&1
log "step0 mvn exit $?"
grep -E 'Tests run:|BUILD' "$O/step0-mvn.log" | tail -5
cp "$RP"/*TestTableQuotaViolationStore*.xml "$RP"/*TestTableQuotaViolationStore*.txt "$O/" 2>/dev/null
# The cap class (B2e 2-3); LargeTests -> -PrunLargeTests (A1)
[ "$MODE" = instcheck ] && export S4_MODE=instcheck || unset S4_MODE
log "class mvn start (S4_MODE=${S4_MODE:-})"
(cd "$S" && timeout 3000 mvn -B -pl hbase-server test -PrunLargeTests -Dtest=TestSpaceQuotaCapS4 -Dhadoop.profile=3.0 \
  -DfailIfNoTests=false -Dsurefire.timeout=2400) > "$O/class-mvn.log" 2>&1
log "class mvn exit $?"
grep -E 'Tests run:|BUILD|ERROR\]|FAIL' "$O/class-mvn.log" | tail -20
ls -la "$RP" | grep -i SpaceQuotaCapS4
cp "$RP"/*TestSpaceQuotaCapS4* "$O/" 2>/dev/null
grep -hE '^(ENV|TABLE|START|CSV|REJ|FINAL) ' "$RP/org.apache.hadoop.hbase.quotas.TestSpaceQuotaCapS4-output.txt" > "$O/unit-lines.txt"
wc -l "$O/unit-lines.txt"; grep -E '^(ENV|START|FINAL|REJ) ' "$O/unit-lines.txt" | cut -c1-300
python3 -I "$B/harness/analyze.py" unit "$O" $([ "$MODE" = instcheck ] && echo instcheck) > "$O/analyze-unit.txt" 2>&1
cat "$O/analyze-unit.txt"
log "java left: [$(ps -eo user,pid,comm | awk '$3=="java"' | tr '\n' ' ')]"
log "unit $MODE done"
