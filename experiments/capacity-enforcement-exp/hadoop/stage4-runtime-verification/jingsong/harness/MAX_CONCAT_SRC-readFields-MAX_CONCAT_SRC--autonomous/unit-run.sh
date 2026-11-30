#!/usr/bin/env bash
# Stage-4 unit tier (B2, amended A1-A3, A8) for MAX_CONCAT_SRC-readFields-MAX_CONCAT_SRC--autonomous. Runs on pc91.
# Usage: unit-run.sh patch            : make the no-check copy (delete FSEditLogOp.java:1328-1331 branch), show diff
#        unit-run.sh compile <arm>    : copy the test in, test-compile hadoop-hdfs (instrument check)
#        unit-run.sh run <arm> <label> <Xmx> <oops:+|-> <shapes>
#        unit-run.sh jar              : package the no-check hadoop-hdfs jar (never install), javap check
# Every command and its output goes to $R/logs/unit/unit-run.log (append).
set -uo pipefail
MODE=${1:?mode}
R=/mydata/jingsong-s4/MAX_CONCAT_SRC-readFields-MAX_CONCAT_SRC-run1
H=$R/harness
LOGS=$R/logs/unit
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:/usr/bin:/bin
mkdir -p "$LOGS"
exec > >(tee -a "$LOGS/unit-run.log") 2>&1
run() { echo "+ $*  [$(date '+%F %T %Z')]"; "$@"; local rc=$?; echo "  rc=$rc"; return $rc; }
src() { case "$1" in stock) echo "$R/src";; nocheck) echo "$R/src-nocheck";; *) echo "bad arm" >&2; exit 1;; esac; }
F=hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/FSEditLogOp.java
T=hadoop-hdfs-project/hadoop-hdfs/src/test/java/org/apache/hadoop/hdfs/server/namenode/TestConcatDeleteOpSrcCap.java
echo "=== unit-run.sh $* start $(date '+%F %T %Z') host=$(hostname)"
case "$MODE" in
patch)
  S=$(src nocheck); cd "$S" || exit 1
  run sed -n '1324,1333p' "$F"
  # lines 1328-1331 are the "} else if (srcSize > MAX_CONCAT_SRC) { throw ... }" branch up to (not incl.) the closing
  # brace at 1332; deleting them leaves "if (srcSize < 0) { throw ...; }" (B2a: "delete the else if branch")
  grep -q 'else if (srcSize > MAX_CONCAT_SRC)' <(sed -n '1328p' "$F") || { echo "STOP: line 1328 is not the branch"; exit 1; }
  run sed -i '1328,1331d' "$F"
  run sed -n '1320,1332p' "$F"
  run git -C "$S" diff --stat
  git -C "$S" diff | tee "$LOGS/nocheck.diff" ;;
compile)
  ARM=${2:?arm}; S=$(src "$ARM"); cd "$S" || exit 1
  run cp "$H/TestConcatDeleteOpSrcCap.java" "$S/$T" || exit 1
  run md5sum "$H/TestConcatDeleteOpSrcCap.java" "$S/$T"
  run git -C "$S" status --short
  run mvn -B -o -pl hadoop-hdfs-project/hadoop-hdfs test-compile -Dmaven.javadoc.skip=true > "$LOGS/compile-$ARM.log" 2>&1
  echo "compile rc=$?"; grep -E "BUILD (SUCCESS|FAILURE)|ERROR|Total time" "$LOGS/compile-$ARM.log" | head -20 ;;
run)
  ARM=${2:?arm}; LABEL=${3:?label}; XMX=${4:?xmx}; OOPS=${5:?oops}; SHAPES=${6:?shapes}
  S=$(src "$ARM"); cd "$S" || exit 1
  run md5sum "$H/TestConcatDeleteOpSrcCap.java" "$S/$T"
  run git -C "$S" status --short
  mkdir -p "$R/tmp-$LABEL"
  AL="-Xmx$XMX -XX:${OOPS}UseCompressedOops -Do36.arm=$ARM -Do36.shapes=$SHAPES -Do36.tmp=$R/tmp-$LABEL"
  echo "argLine: $AL"
  run mvn -B -o -pl hadoop-hdfs-project/hadoop-hdfs test -Dtest=TestConcatDeleteOpSrcCap -DfailIfNoTests=false \
    -DtrimStackTrace=false -Dmaven.javadoc.skip=true "-Dmaven-surefire-plugin.argLine=$AL" > "$LOGS/test-$LABEL.log" 2>&1
  echo "mvn rc=$? (surefire counts are authoritative, not rc)"
  grep -E "Tests run:|BUILD (SUCCESS|FAILURE)" "$LOGS/test-$LABEL.log" | tail -4
  SR=$S/hadoop-hdfs-project/hadoop-hdfs/target/surefire-reports
  mkdir -p "$LOGS/surefire-$LABEL"
  run cp "$SR"/*TestConcatDeleteOpSrcCap* "$LOGS/surefire-$LABEL/"
  O=$(ls "$LOGS/surefire-$LABEL/"*TestConcatDeleteOpSrcCap-output.txt)
  grep -E '^(ENV|READING|MEDIAN|CHECK|INFO|SUMMARY|FAILED)' "$O" > "$LOGS/readings-$LABEL.txt"
  echo "lines: $(wc -l < "$LOGS/readings-$LABEL.txt")"; grep -E '^(ENV|SUMMARY)' "$LOGS/readings-$LABEL.txt"
  rm -rf "$R/tmp-$LABEL" ;;
jar)
  S=$(src nocheck); cd "$S" || exit 1
  run mvn -B -o -pl hadoop-hdfs-project/hadoop-hdfs package -DskipTests -Dmaven.javadoc.skip=true > "$LOGS/package-nocheck.log" 2>&1
  echo "package rc=$?"; grep -E "BUILD (SUCCESS|FAILURE)|Total time" "$LOGS/package-nocheck.log"
  J=$S/hadoop-hdfs-project/hadoop-hdfs/target/hadoop-hdfs-3.4.2.jar
  run ls -l "$J"
  echo "--- 'can have at most' in ConcatDeleteOp class (no-check jar, then stock base jar):"
  javap -c -p -constants -cp "$J" 'org.apache.hadoop.hdfs.server.namenode.FSEditLogOp$ConcatDeleteOp' | grep -c 'can have at most'
  javap -c -p -constants -cp /mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2/share/hadoop/hdfs/hadoop-hdfs-3.4.2.jar \
    'org.apache.hadoop.hdfs.server.namenode.FSEditLogOp$ConcatDeleteOp' | grep -c 'can have at most' ;;
esac
echo "=== unit-run.sh $MODE end $(date '+%F %T %Z')"
