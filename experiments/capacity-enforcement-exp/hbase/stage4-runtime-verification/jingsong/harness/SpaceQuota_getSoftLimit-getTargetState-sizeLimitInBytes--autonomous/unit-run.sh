#!/usr/bin/env bash
# Unit tier (B2 as amended A1-A4) on pc85. Usage on the node:
#   setsid -f bash $B/harness/unit-run.sh <precheck|instcheck|run> > $B/unit/unit-run-<mode>.nohup 2>&1 < /dev/null
# precheck  = copy the test class in, test-compile only (parse check, before the freeze)
# instcheck = run TestNamespaceSpaceQuotaCapProbe#instcheck (pre-freeze instrument check, A4)
# run       = run TestNamespaceSpaceQuotaCapProbe#probe (the frozen probe)
set -uo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:/usr/local/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_OPTS
B=/mydata/jingsong-s4-hbase/SpaceQuota_getSoftLimit-getTargetState-sizeLimitInBytes-run1
S=$B/src; MODE=${1:?mode}; O=$B/unit/$MODE; mkdir -p "$O"
exec > >(tee -a "$O/unit-run-$MODE.log") 2>&1
log() { echo "[$(date '+%F %T %Z') | $(date -u '+%T UTC') | $(date +%s)] $*"; }
log "mode $MODE; node $(hostname -s); lock: $(cat /mydata/s4/NODE-LOCK/owner)"
grep -q 'jingsong-hbase-s4 o62' /mydata/s4/NODE-LOCK/owner || { log "lock not o62: stop"; exit 1; }
log "which hadoop: $(command -v hadoop || echo none); java: $(java -version 2>&1 | head -1); $(mvn -v 2>&1 | head -1)"
md5sum "$B"/harness/*
D=$S/hbase-server/src/test/java/org/apache/hadoop/hbase/quotas
cp "$B/harness/TestNamespaceSpaceQuotaCapProbe.java" "$D/"
(cd "$S" && git status --short)
if [ "$MODE" = precheck ]; then
  log "mvn test-compile start"
  (cd "$S" && timeout 2400 mvn -B -pl hbase-server test-compile -Dhadoop.profile=3.0) > "$O/precheck-test-compile.log" 2>&1
  log "mvn exit $?"; grep -E 'BUILD|ERROR' "$O/precheck-test-compile.log" | head -20
  log "precheck done"; exit 0
fi
case $MODE in instcheck) M=instcheck ;; run) M=probe ;; *) log "bad mode"; exit 1 ;; esac
RP=$S/hbase-server/target/surefire-reports
if [ "$MODE" = run ]; then   # B2e step 2: the in-tree boundary test (SmallTests: default groups)
  log "mvn test TestNamespaceQuotaViolationStore start"
  (cd "$S" && timeout 1800 mvn -B -pl hbase-server test -Dtest=TestNamespaceQuotaViolationStore -Dhadoop.profile=3.0 \
    -DfailIfNoTests=false) > "$O/mvn-test-boundary.log" 2>&1
  log "mvn exit $?"
  grep -E 'Tests run:|BUILD|ERROR\]|FAIL' "$O/mvn-test-boundary.log" | tail -8 | tee "$O/mvn-test-boundary-summary.txt"
  cp "$RP"/*TestNamespaceQuotaViolationStore* "$O/" 2>/dev/null
fi
rm -f "$RP"/*TestNamespaceSpaceQuotaCapProbe* 2>/dev/null
log "mvn test start (#$M, -PrunLargeTests)"
(cd "$S" && timeout 3000 mvn -B -pl hbase-server test -PrunLargeTests -Dtest="TestNamespaceSpaceQuotaCapProbe#$M" \
  -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.firstPartForkCount=1 -Dsurefire.secondPartForkCount=1) \
  > "$O/mvn-test.log" 2>&1
log "mvn exit $?"
grep -E 'Tests run:|BUILD|ERROR\]|FAIL' "$O/mvn-test.log" | tail -20 | tee "$O/mvn-test-summary.txt"
ls -la "$RP" | grep -i NamespaceSpaceQuotaCapProbe
cp "$RP"/*TestNamespaceSpaceQuotaCapProbe* "$O/" 2>/dev/null
grep -hE '^(ENV|NSQSTART|NSQ|NSQEND)[ ,]' "$RP"/*TestNamespaceSpaceQuotaCapProbe-output.txt > "$O/unit-lines.txt"
grep -hE 'moving into (violation|observance) of namespace space quota' "$RP"/*TestNamespaceSpaceQuotaCapProbe-output.txt \
  | grep -E 'capns|freens|icns|icfree' | awk '!seen[$0]++' > "$O/master-decisions-unit.txt"
wc -l "$O/unit-lines.txt" "$O/master-decisions-unit.txt"
python3 -I "$B/harness/analyze_unit.py" "$O/unit-lines.txt" "$M" | tee "$O/analyze-unit.txt"
log "java left: [$(ps -eo user,pid,comm | awk '$3=="java"' | tr '\n' ' ')]"
log "unit $MODE done"
