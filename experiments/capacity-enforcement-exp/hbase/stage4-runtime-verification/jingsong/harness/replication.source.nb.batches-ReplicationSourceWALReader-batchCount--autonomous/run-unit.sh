#!/usr/bin/env bash
# Unit tier (B2 as amended A1-A3) on pc82, queue order 105.
# On the node: setsid -f bash "$R/harness/run-unit.sh" <compile|instcheck|run> > "$R/logs/run-unit-<mode>.out" 2>&1
# compile = test-compile only; instcheck = pre-freeze instrument check (NBB_MODE=instcheck: warm-up, N1, N2hold,
# quota); run = run 1 (after the freeze).
set -uo pipefail
MODE=${1:-run}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
unset HADOOP_HOME
R="/mydata/jingsong-s4-hbase/replication.source.nb.batches-ReplicationSourceWALReader-batchCount-run1"
HARN="$R/harness"
export NBB_LIB=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib
T="$R/src/hbase-server/src/test/java/org/apache/hadoop/hbase/replication/regionserver"
C=TestNbBatchesBound
log() { echo "[$(date '+%F %T %Z') / $(TZ=UTC date '+%T UTC') / $(date +%s)] $*"; }
log "mode $MODE; node $(hostname -s); lock: $(cat /mydata/s4/NODE-LOCK/owner)"
log "which hadoop: $(command -v hadoop || echo none)"
java -version 2>&1; mvn -version 2>&1 | head -3
cp -v "$HARN/$C.java" "$T/"
sha256sum "$HARN/$C.java" "$T/$C.java"
cd "$R/src"
if [ "$MODE" = compile ]; then
  log "mvn test-compile start"
  mvn -B -pl hbase-server test-compile -Dhadoop.profile=3.0 2>&1 | tee "$R/logs/unit-compile-mvn.log" | tail -30
  log "mvn exit ${PIPESTATUS[0]}"
  ls -l hbase-server/target/test-classes/org/apache/hadoop/hbase/replication/regionserver/$C*.class
  exit 0
fi
OUTD="$R/unit/$MODE"; mkdir -p "$OUTD"
if [ "$MODE" = instcheck ]; then export NBB_MODE=instcheck; else export NBB_MODE=run; fi
export NBB_OUT="$OUTD/nbb-readings.txt"
rm -f "$NBB_OUT" hbase-server/target/surefire-reports/*$C*
log "mvn test start"
mvn -B -pl hbase-server test -Dtest=$C -Dhadoop.profile=3.0 \
  -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false 2>&1 | tee "$R/logs/unit-mvn-$MODE.log"
log "mvn exit ${PIPESTATUS[0]}"
cp -v hbase-server/target/surefire-reports/*$C* "$OUTD/" 2>&1
grep -h "Tests run:" "$OUTD"/*.txt 2>/dev/null
python3 -I "$HARN/check-unit.py" "$NBB_OUT" | tee "$OUTD/check-unit.out"
log "java left: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l)"
log "done"
