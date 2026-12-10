#!/usr/bin/env bash
# Unit tier (B2 as amended A1-A2) on pc75, queue order 103.
# On the node: setsid -f bash "$R/harness/run-unit.sh" <compile|instcheck|run> > "$R/logs/run-unit-<mode>.out" 2>&1
# compile = test-compile only; instcheck = pre-freeze instrument check (CAPPROBE_MODE=instcheck, small data);
# run = run 1 (after the freeze).
set -uo pipefail
MODE=${1:-run}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
unset HADOOP_HOME
R="/mydata/jingsong-s4-hbase/replication.total.buffer.quota-checkBufferQuota-totalBufferLimit-run1"
HARN="$R/harness"
T="$R/src/hbase-server/src/test/java/org/apache/hadoop/hbase/replication/regionserver"
C=TestTotalBufferQuotaCap
log() { echo "[$(date '+%F %T %Z') / $(TZ=UTC date '+%T UTC') / $(date +%s)] $*"; }
log "mode $MODE; node $(hostname -s); lock: $(cat /mydata/s4/NODE-LOCK/owner)"
log "which hadoop: $(command -v hadoop || echo none)"
java -version 2>&1; mvn -version 2>&1 | head -3
cp -v "$HARN/$C.java" "$T/"
md5sum "$HARN/$C.java" "$T/$C.java"
cd "$R/src"
if [ "$MODE" = compile ]; then
  log "mvn test-compile start"
  mvn -B -pl hbase-server test-compile -Dhadoop.profile=3.0 2>&1 | tee "$R/logs/unit-compile-mvn.log" | tail -30
  log "mvn exit ${PIPESTATUS[0]}"
  ls -l hbase-server/target/test-classes/org/apache/hadoop/hbase/replication/regionserver/$C*.class
  log "java left: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l)"
  exit 0
fi
REP=${2:-1}
if [ "$MODE" = instcheck ]; then export CAPPROBE_MODE=instcheck; else unset CAPPROBE_MODE; fi
log "CAPPROBE_MODE=${CAPPROBE_MODE:-unset}"
OUTD="$R/unit/$MODE-rep$REP"; mkdir -p "$OUTD"
rm -f hbase-server/target/surefire-reports/*$C*
log "mvn test start (rep $REP)"
mvn -B -pl hbase-server test -Dtest=$C -Dhadoop.profile=3.0 -Dsurefire.Xmx=3g \
  -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false 2>&1 | tee "$R/logs/unit-mvn-$MODE-rep$REP.log"
log "mvn exit ${PIPESTATUS[0]}"
cp -v hbase-server/target/surefire-reports/*$C* "$OUTD/" 2>&1
grep -h "Tests run:" "$OUTD"/*.txt 2>/dev/null
OUT=$(ls "$OUTD"/*$C-output.txt)
grep -h "^RESULT \|^CASE-START \|^CASE-END " "$OUT" > "$OUTD/result-lines.txt"
grep -o "peer=[A-Za-z0-9]*-p[0-9], can't read more edits from WAL as buffer usage [0-9]*B exceeds limit [0-9]*B" "$OUT" > "$OUTD/warn-lines.txt"
log "warn lines: $(wc -l < "$OUTD/warn-lines.txt")"
gzip -k "$OUT"
python3 -I "$HARN/check-unit.py" "$OUTD/result-lines.txt" "$OUTD/warn-lines.txt" $MODE | tee "$OUTD/check-unit.out"
log "java left: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l)"
log "done"
