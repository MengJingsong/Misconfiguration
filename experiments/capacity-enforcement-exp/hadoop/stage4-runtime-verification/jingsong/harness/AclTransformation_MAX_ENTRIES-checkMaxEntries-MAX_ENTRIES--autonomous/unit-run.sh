#!/usr/bin/env bash
# Stage-4 unit tier (B2, as amended 2026-11-25) for AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES--autonomous.
# Runs on pc72. Usage: unit-run.sh stock|patched compile|run|jar
#   compile: copy the test class into the copy and test-compile hadoop-hdfs (instrument check)
#   run:     mvn -o test -Dtest=TestAclMaxEntriesProbe; save surefire output and READING lines
#   jar:     (patched only) mvn -o package -DskipTests in hadoop-hdfs; never install
# Every command and its output goes to $LOGS/unit-run.log (append).
set -uo pipefail
ARM=${1:?stock|patched}; MODE=${2:?compile|run|jar}
R=/mydata/jingsong-s4/AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES-run1
H=$R/harness
case "$ARM" in stock) SRC=$R/src;; patched) SRC=$R/src-patched;; *) echo "bad arm"; exit 1;; esac
LOGS=$R/logs/unit-$ARM
export O32_BASEDIR=$R/minidfs-$ARM
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:$PATH
mkdir -p "$LOGS"
exec > >(tee -a "$LOGS/unit-run.log") 2>&1
run() { echo "+ $*  [$(date '+%F %T %Z')]"; "$@"; local rc=$?; echo "  rc=$rc"; return $rc; }
echo "=== unit-run.sh $ARM $MODE start $(date '+%F %T %Z') host=$(hostname)"
[ -d "$SRC/.git" ] || { echo "STOP: no source copy $SRC"; exit 1; }
T=$SRC/hadoop-hdfs-project/hadoop-hdfs/src/test/java/org/apache/hadoop/hdfs/server/namenode/TestAclMaxEntriesProbe.java
run cp "$H/TestAclMaxEntriesProbe.java" "$T" || exit 1
run md5sum "$H/TestAclMaxEntriesProbe.java" "$T"
cd "$SRC" || exit 1
run git -C "$SRC" status --short
run grep -n 'MAX_ENTRIES = ' hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/AclTransformation.java
case "$MODE" in
compile)
  run mvn -B -o -pl hadoop-hdfs-project/hadoop-hdfs test-compile -Dmaven.javadoc.skip=true > "$LOGS/compile.log" 2>&1
  echo "compile rc=$?"; grep -E "BUILD (SUCCESS|FAILURE)|ERROR" "$LOGS/compile.log" | head -20 ;;
run)
  rm -rf "$O32_BASEDIR"
  run mvn -B -o -pl hadoop-hdfs-project/hadoop-hdfs test -Dtest=TestAclMaxEntriesProbe -DfailIfNoTests=false \
    -DtrimStackTrace=false -Dmaven.javadoc.skip=true > "$LOGS/test.log" 2>&1
  echo "mvn rc=$? (surefire counts are authoritative, not rc)"
  grep -E "Tests run:|BUILD (SUCCESS|FAILURE)" "$LOGS/test.log" | tail -5
  SR=$SRC/hadoop-hdfs-project/hadoop-hdfs/target/surefire-reports
  mkdir -p "$LOGS/surefire"
  run cp "$SR"/*TestAclMaxEntriesProbe* "$LOGS/surefire/"
  grep -h '^READING ' "$LOGS/surefire/"*TestAclMaxEntriesProbe-output.txt > "$LOGS/readings.txt"
  echo "READING lines: $(wc -l < "$LOGS/readings.txt")" ;;
jar)
  [ "$ARM" = patched ] || { echo "STOP: jar only for patched"; exit 1; }
  run mvn -B -o -pl hadoop-hdfs-project/hadoop-hdfs package -DskipTests -Dmaven.javadoc.skip=true > "$LOGS/package.log" 2>&1
  echo "package rc=$?"; grep -E "BUILD (SUCCESS|FAILURE)" "$LOGS/package.log"
  run ls -l hadoop-hdfs-project/hadoop-hdfs/target/hadoop-hdfs-3.4.2.jar ;;
esac
run du -sh "$O32_BASEDIR"
echo "=== unit-run.sh $ARM $MODE end $(date '+%F %T %Z')"
