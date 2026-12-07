#!/usr/bin/env bash
# Stage-4 unit tier (B2, amended 2026-11-25) for dfs.namenode.snapshot.filesystem.limit-checkSnapshotLimit-limit--autonomous.
# Runs on pc72. Usage: unit-run.sh compile | run
# Every command and its output goes to $LOGS/unit-run.log (append).
set -uo pipefail
MODE=${1:?compile|run}
R=/mydata/jingsong-s4/dfs.namenode.snapshot.filesystem.limit-checkSnapshotLimit-limit-run1
H=$R/harness; SRC=$R/src; LOGS=$R/logs/unit
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:$PATH
mkdir -p "$LOGS"
exec > >(tee -a "$LOGS/unit-run.log") 2>&1
run() { echo "+ $*  [$(date '+%F %T %Z')]"; "$@"; local rc=$?; echo "  rc=$rc"; return $rc; }
echo "=== unit-run.sh $* start $(date '+%F %T %Z') host=$(hostname)"
[ -d "$SRC/.git" ] || { echo "STOP: no source copy $SRC"; exit 1; }
T=$SRC/hadoop-hdfs-project/hadoop-hdfs/src/test/java/org/apache/hadoop/hdfs/server/namenode/snapshot/TestSnapshotLimitUsage.java
run cp "$H/TestSnapshotLimitUsage.java" "$T" || exit 1
run md5sum "$H/TestSnapshotLimitUsage.java" "$T"
cd "$SRC" || exit 1
run git -C "$SRC" status --short
SR=$SRC/hadoop-hdfs-project/hadoop-hdfs/target/surefire-reports
case "$MODE" in
compile)
  run mvn -B -o -pl hadoop-hdfs-project/hadoop-hdfs test-compile -Dmaven.javadoc.skip=true > "$LOGS/compile.log" 2>&1
  echo "compile rc=$?"; grep -E "BUILD (SUCCESS|FAILURE)|ERROR" "$LOGS/compile.log" | head -20 ;;
run)
  run mvn -B -o -pl hadoop-hdfs-project/hadoop-hdfs test -Dtest=TestSnapshotLimitUsage -DfailIfNoTests=false \
    -DtrimStackTrace=false -Dmaven.javadoc.skip=true > "$LOGS/test.log" 2>&1
  echo "mvn rc=$? (surefire counts are authoritative, not rc)"
  grep -E "Tests run:|BUILD (SUCCESS|FAILURE)" "$LOGS/test.log" | tail -4
  mkdir -p "$LOGS/surefire"
  run cp "$SR"/*TestSnapshotLimitUsage* "$LOGS/surefire/"
  O=$(ls "$LOGS/surefire/"*TestSnapshotLimitUsage-output.txt)
  grep -hE '^RESULT ' "$O" > "$LOGS/results.txt"; cat "$LOGS/results.txt"
  grep -hE 'Loaded config .*maxSnapshotFSLimit' "$O" > "$LOGS/loaded-config.txt"; echo "config lines: $(wc -l < "$LOGS/loaded-config.txt")"
  grep -hE 'ERROR.*SnapshotManager.*there are already [0-9]+ snapshot\(s\) and the file system snapshot limit is 20' "$O" > "$LOGS/replay-fs20.txt"
  grep -hE 'ERROR.*SnapshotManager.*there are already [0-9]+ snapshot\(s\) and the per directory snapshot limit is 5' "$O" > "$LOGS/replay-dir5.txt"
  echo "replay fs-20 lines: $(wc -l < "$LOGS/replay-fs20.txt"); replay dir-5 lines: $(wc -l < "$LOGS/replay-dir5.txt")"
  grep -hE 'Failed to create snapshot' "$O" | grep -oE 'there are already [0-9]+ snapshot\(s\) and the [a-z ]+ snapshot limit is [0-9]+' | sort | uniq -c > "$LOGS/server-refusals.txt"
  cat "$LOGS/server-refusals.txt" ;;
esac
echo "=== unit-run.sh $* end $(date '+%F %T %Z')"
