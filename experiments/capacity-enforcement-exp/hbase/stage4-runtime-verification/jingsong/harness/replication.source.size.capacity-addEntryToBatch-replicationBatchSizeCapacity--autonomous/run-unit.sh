#!/usr/bin/env bash
# Unit tier (B2 as amended, 2026-12-10) on pc99, queue order 107.
# On the node: setsid -f bash "$R/harness/run-unit.sh" <compile|instcheck|run> > "$R/logs/run-unit-<mode>.out" 2>&1
# compile = test-compile only; instcheck = pre-freeze instrument check (CAPPROBE_MODE=instcheck, small data);
# run = run 1 (after the freeze).
# 2026-12-10 runbook defect D1: the source copy lives in $R/srccopy (run-cluster.sh uses $R/src for the source cluster data and deletes it per arm).
set -uo pipefail
MODE=${1:-run}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
unset HADOOP_HOME
R="/mydata/jingsong-s4-hbase/replication.source.size.capacity-addEntryToBatch-replicationBatchSizeCapacity-run1"
HARN="$R/harness"
T="$R/srccopy/hbase-server/src/test/java/org/apache/hadoop/hbase/replication/regionserver"
C=TestReplicationSourceBatchSizeCapacity
log() { echo "[$(date '+%F %T %Z') / $(TZ=UTC date '+%T UTC') / $(date +%s)] $*"; }
log "mode $MODE; node $(hostname -s); lock: $(cat /mydata/s4/NODE-LOCK/owner)"
log "which hadoop: $(command -v hadoop || echo none)"
java -version 2>&1; mvn -version 2>&1 | head -3
cp -v "$HARN/$C.java" "$T/"
md5sum "$HARN/$C.java" "$T/$C.java"
cd "$R/srccopy" || { log "FATAL no source copy at $R/srccopy"; exit 1; }
if [ "$MODE" = compile ]; then
  log "mvn test-compile start"
  mvn -B -pl hbase-server test-compile -Dhadoop.profile=3.0 2>&1 | tee "$R/logs/unit-compile-mvn.log" | tail -30
  log "mvn exit ${PIPESTATUS[0]}"
  ls -l hbase-server/target/test-classes/org/apache/hadoop/hbase/replication/regionserver/$C*.class
  log "java left: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l)"
  exit 0
fi
if [ "$MODE" = instcheck ]; then export CAPPROBE_MODE=instcheck; else unset CAPPROBE_MODE; fi
log "CAPPROBE_MODE=${CAPPROBE_MODE:-unset}"
OUTD="$R/unit/$MODE"; rm -rf "$OUTD"; mkdir -p "$OUTD"
rm -f hbase-server/target/surefire-reports/*$C*
log "mvn test start"
mvn -B -pl hbase-server test -Dtest=$C -Dhadoop.profile=3.0 -Dsurefire.Xmx=3g \
  -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false 2>&1 | tee "$R/logs/unit-mvn-$MODE.log" | grep -E "Tests run:|BUILD|ERROR" | head -20
log "mvn exit ${PIPESTATUS[0]}"
cp -v hbase-server/target/surefire-reports/*$C* "$OUTD/" 2>&1
grep -h "Tests run:" "$OUTD"/*.txt 2>/dev/null
OUT=$(ls "$OUTD"/*$C-output.txt)
grep -h "^O107-" "$OUT" > "$OUTD/o107-lines.txt"
grep -c "can't read more edits from WAL as buffer usage" "$OUT" > "$OUTD/warn-count.txt"
grep -m3 "can't read more edits from WAL as buffer usage" "$OUT" | cut -c1-400 > "$OUTD/warn-first3.txt"
grep -h "ReplicationSourceWALReaderThread : .* inited" "$OUT" | cut -c1-400 > "$OUTD/inited-lines.txt"
log "warn lines: $(cat "$OUTD/warn-count.txt")"
gzip -k "$OUT"
grep -o "peer=[A-Za-z0-9]*, can't read more edits from WAL" "$OUT" | sed 's/^peer=//; s/,.*//' | sort | uniq -c > "$OUTD/warn-per-peer.txt"
python3 -I "$HARN/check-unit.py" "$OUTD/o107-lines.txt" "$OUTD/inited-lines.txt" "$MODE" "$OUTD/warn-per-peer.txt" | tee "$OUTD/check-unit.out"
log "java left: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l)"
log "done"
