#!/usr/bin/env bash
# Stage-4 unit tier (B2 as amended D1-1..D1-5) for dfs.namenode.resource.du.reserved-isResourceAvailable-duReserved--autonomous
# (queue order 38, Jingsong). Runs on pc91. Usage: unit-run.sh compile|run|umount
#   compile: copy the test class into the case copy and test-compile hadoop-hdfs offline (instrument check)
#   run:     fresh 1 GiB ext4 -m 0 image, mount, df, mvn test, collect O38 lines, unmount
set -uo pipefail
MODE=${1:?mode}
RUNDIR=/mydata/jingsong-s4/dfs.namenode.resource.du.reserved-isResourceAvailable-duReserved-run1
H=$RUNDIR/harness
SRC=$RUNDIR/src
U=$RUNDIR/unit
LOGS=$RUNDIR/logs/unit
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:$PATH
mkdir -p "$LOGS" "$U"
exec > >(tee -a "$LOGS/unit-run.log") 2>&1
run() { echo "+ $*  [$(date '+%F %T %Z')]"; "$@"; local rc=$?; echo "  rc=$rc"; return $rc; }
umount_img() { if mountpoint -q "$U/utvol"; then run sudo umount "$U/utvol"; fi; losetup -a | grep "$U/ut.img" || echo "  no loop device on $U/ut.img"; }
echo "=== unit-run.sh $MODE start $(date '+%F %T %Z') host=$(hostname)"
[ -d "$SRC/.git" ] || { echo "STOP: no source copy $SRC"; exit 1; }
T=$SRC/hadoop-hdfs-project/hadoop-hdfs/src/test/java/org/apache/hadoop/hdfs/server/namenode/TestNNDuReservedBoundary.java
case "$MODE" in
compile)
  run java -version
  run cp "$H/TestNNDuReservedBoundary.java" "$T" || exit 1
  run md5sum "$H/TestNNDuReservedBoundary.java" "$T"
  run git -C "$SRC" status --short
  cd "$SRC" || exit 1
  run mvn -B -o -pl hadoop-hdfs-project/hadoop-hdfs test-compile -Dmaven.javadoc.skip=true > "$LOGS/compile.log" 2>&1
  echo "compile rc=$?"; grep -E "BUILD (SUCCESS|FAILURE)|ERROR|Total time" "$LOGS/compile.log" | head -20 ;;
run)
  trap umount_img EXIT
  run cmp "$H/TestNNDuReservedBoundary.java" "$T" || exit 1
  umount_img
  run rm -rf "$U/utvol" "$U/ut.img"
  run mkdir -p "$U/utvol"
  run truncate -s 1G "$U/ut.img"
  run mkfs.ext4 -q -F -m 0 "$U/ut.img" || exit 1
  run sudo mount -o loop "$U/ut.img" "$U/utvol" || exit 1
  run sudo chown "$(id -u):$(id -g)" "$U/utvol"
  run df -B1 "$U/utvol"
  run stat -f "$U/utvol"
  cd "$SRC" || exit 1
  run mvn -B -o -pl hadoop-hdfs-project/hadoop-hdfs test -Dtest=TestNNDuReservedBoundary -DfailIfNoTests=false \
    -DtrimStackTrace=false -Dnnres.base="$U/utvol" -Dnnres.delta.mb=32 \
    -Dmaven-surefire-plugin.argLine="-Xmx2g -Dnnres.base=$U/utvol -Dnnres.delta.mb=32" \
    -Dsurefire.timeout=1800 -Dmaven.javadoc.skip=true > "$LOGS/test.log" 2>&1
  echo "mvn rc=$? (surefire counts are authoritative, not rc)"
  grep -E "Tests run:|BUILD (SUCCESS|FAILURE)" "$LOGS/test.log" | tail -5
  SR=$SRC/hadoop-hdfs-project/hadoop-hdfs/target/surefire-reports
  mkdir -p "$LOGS/surefire"
  run cp "$SR"/*TestNNDuReservedBoundary* "$LOGS/surefire/"
  OUT=$(ls "$LOGS/surefire/"*TestNNDuReservedBoundary-output.txt)
  grep -h '^O38,' "$OUT" > "$LOGS/o38-readings.csv"
  grep -h '^O38U,' "$OUT" > "$LOGS/o38-usamples.csv"
  echo "O38 lines: $(wc -l < "$LOGS/o38-readings.csv"), U samples: $(wc -l < "$LOGS/o38-usamples.csv")"
  grep -E 'checker|calib|setup|first-Safe|,trip,|summary|recovery|control-ops|end-no-trip|ctl-end|other-exc' "$LOGS/o38-readings.csv"
  grep -h -E 'below the configured reserved amount|NameNode low on available disk space|sufficient available resources|STATE\* Safe mode is ON' "$OUT" | cut -c1-300 > "$LOGS/nn-resource-lines.txt"
  echo "--- resource log lines: $(wc -l < "$LOGS/nn-resource-lines.txt")"; head -4 "$LOGS/nn-resource-lines.txt"
  run df -B1 "$U/utvol"
  run ls -la "$U/utvol" ;;
umount)
  umount_img ;;
esac
echo "=== unit-run.sh $MODE end $(date '+%F %T %Z')"
