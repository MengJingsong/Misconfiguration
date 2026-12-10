#!/bin/bash
# o102 unit tier (B2 as amended). Runs ON pc72. Usage: run-unit.sh <mode: instcheck|run>
set -uo pipefail
MODE=${1:?mode}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
unset HADOOP_HOME
RUN=/mydata/jingsong-s4-hbase/StoreFileListFile_MAX_FILE_SIZE-load-MAX_FILE_SIZE-run1
SRC="$RUN/src"
H="$RUN/harness"
OUT="$RUN/unit-$MODE"
mkdir -p "$OUT"
exec > >(tee -a "$OUT/run-unit.log") 2>&1
echo "== $(date -u +%FT%TZ) run-unit.sh mode=$MODE host=$(hostname)"
T=hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/storefiletracker
cp "$H/TestStoreFileListFileMaxSize.java" "$SRC/$T/"
sha256sum "$SRC/$T/TestStoreFileListFileMaxSize.java"
cd "$SRC" || exit 1
rm -f hbase-server/target/o102-readings-$MODE.txt
set -x
mvn -B -pl hbase-server test -Dtest=TestStoreFileListFileMaxSize -Dhadoop.profile=3.0 \
  -DfailIfNoTests=false -Dsurefire.Xmx=768m -Dsurefire.Xms=768m -Do102.mode=$MODE > "$OUT/mvn.log" 2>&1
echo "mvn exit $?"
set +x
grep -E "Tests run:|BUILD|ERROR" "$OUT/mvn.log" | tail -8
cp hbase-server/target/o102-readings-$MODE.txt "$OUT/readings.txt"
cp hbase-server/target/surefire-reports/*TestStoreFileListFileMaxSize* "$OUT/" 2>/dev/null
ls -la "$OUT"
echo "== $(date -u +%FT%TZ) done"
