#!/bin/bash
# o110 unit tier (B2 as amended). Runs ON pc72. Usage: run-unit.sh <mode: instcheck|run> [M]
set -uo pipefail
MODE=${1:?mode}; MM=${2:-65536}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
unset HADOOP_HOME
RUN=/mydata/jingsong-s4-hbase/hbase.regionserver.hlog.splitlog.buffersize-getChunkToWrite-maxHeapUsage-run1
SRC="$RUN/src"; H="$RUN/harness"; OUT="$RUN/unit-$MODE"
mkdir -p "$OUT"
exec > >(tee -a "$OUT/run-unit.log") 2>&1
echo "== $(date -u +%FT%TZ) run-unit.sh mode=$MODE M=$MM host=$(hostname)"
T=hbase-server/src/test/java/org/apache/hadoop/hbase/wal
cp "$H/TestBoundedEntryBuffersCap.java" "$SRC/$T/"
sha256sum "$SRC/$T/TestBoundedEntryBuffersCap.java"
cd "$SRC" || exit 1
rm -f hbase-server/target/o110-readings-$MODE.txt
set -x
mvn -B -pl hbase-server test -Dtest=TestBoundedEntryBuffersCap -Dhadoop.profile=3.0 \
  -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false -Denforcer.skip=true -Do110.mode=$MODE -Do110.M=$MM > "$OUT/mvn.log" 2>&1
echo "mvn exit $?"
set +x
grep -E "Tests run:|BUILD|ERROR" "$OUT/mvn.log" | tail -8
cp hbase-server/target/o110-readings-$MODE.txt "$OUT/readings.txt"
cp hbase-server/target/surefire-reports/*TestBoundedEntryBuffersCap*.xml hbase-server/target/surefire-reports/*TestBoundedEntryBuffersCap*.txt "$OUT/" 2>/dev/null
f=$(ls hbase-server/target/surefire-reports/*TestBoundedEntryBuffersCap*-output.txt 2>/dev/null | head -1)
[ -n "$f" ] && { grep -c "Used .* bytes of buffered edits" "$f" > "$OUT/used-lines.count"; grep "Used .* bytes of buffered edits" "$f" | head -20 > "$OUT/used-lines.head"; gzip -c "$f" > "$OUT/surefire-output.txt.gz"; }
ls -la "$OUT"
echo "== $(date -u +%FT%TZ) done"
