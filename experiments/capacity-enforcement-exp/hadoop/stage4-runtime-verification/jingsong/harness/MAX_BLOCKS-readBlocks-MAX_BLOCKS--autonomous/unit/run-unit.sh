#!/usr/bin/env bash
# Stage-4 unit tier (B2, amendments A1-A3) for MAX_BLOCKS-readBlocks-MAX_BLOCKS--autonomous. Runs ON pc72.
# Usage: run-unit.sh <run-dir> <harness-dir>
# Logs every command to <run-dir>/unit/run-unit.log; stops at the first failed step; always restores
# FSEditLogOp.java (git checkout) on exit.
set -euo pipefail
R=${1:?run dir}; H=${2:?harness dir}
SRC=$R/src; U=$R/unit; mkdir -p "$U"; LOG=$U/run-unit.log
exec > >(tee -a "$LOG") 2>&1
step() { echo; echo "=== $(date -Is) STEP: $*"; }
run() { echo "+ $*"; "$@"; }
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 YARN_IGNORE_ENGINES=true
export PATH=$JAVA_HOME/bin:$PATH
MOD=hadoop-hdfs-project/hadoop-hdfs
F=$MOD/src/main/java/org/apache/hadoop/hdfs/server/namenode/FSEditLogOp.java
T=$MOD/src/test/java/org/apache/hadoop/hdfs/server/namenode/TestReadBlocksMaxBlocks.java
OUT=$MOD/target/surefire-reports/org.apache.hadoop.hdfs.server.namenode.TestReadBlocksMaxBlocks-output.txt
XML=$MOD/target/surefire-reports/TEST-org.apache.hadoop.hdfs.server.namenode.TestReadBlocksMaxBlocks.xml
restore() {
  echo "=== $(date -Is) exit: restoring $F"
  (cd "$SRC" && git checkout -- "$F" && git status --short)
}
trap restore EXIT

step "environment"
run hostname; run uname -r; run java -version; run mvn -version
cd "$SRC"
run git log --oneline -1
echo "git status before:"; git status --short
run sed -n 687p "$F"

step "install test file (A2)"
run cp "$H/TestReadBlocksMaxBlocks.java" "$T"

mvntest() {  # $1 tag, $2 argLine
  local tag=$1 al=$2
  step "mvn test tag=$tag argLine=$al"
  rm -f "$OUT" "$XML"
  set +e
  mvn -o -B -pl $MOD test -Dtest=TestReadBlocksMaxBlocks -DfailIfNoTests=false \
      -Dmaven-surefire-plugin.argLine="$al" -Dmaven.javadoc.skip=true > "$U/mvn-$tag.log" 2>&1
  local rc=$?; set -e
  echo "mvn exit=$rc"; grep -E "Tests run:|BUILD|ERROR\]" "$U/mvn-$tag.log" | head -20 || true
  [ -f "$OUT" ] || { echo "no surefire output for $tag"; exit 1; }
  cp "$OUT" "$U/output-$tag.txt"; cp "$XML" "$U/surefire-$tag.xml" || true
  grep S3RESULT "$OUT" | tee "$U/s3result-$tag.txt"
  ls "$MOD"/*.hprof "$MOD"/target/*.hprof 2>/dev/null && echo "hprof present" || echo "no hprof"
}

mvntest x1g "-Xmx1g"
mvntest x200m "-Xmx200m"

step "A3 mutation: MAX_BLOCKS = 1024 * 1024"
run sed -i '687s/1024 \* 1024 \* 64;/1024 * 1024;/' "$F"
run sed -n 687p "$F"
grep -q 'MAX_BLOCKS = 1024 \* 1024;' <(sed -n 687p "$F") || { echo "sed did not apply"; exit 1; }
mvntest mut-x1g "-Xmx1g -Ds4.extraN=1048576,1048577"
run javap -constants -cp "$MOD/target/classes" 'org.apache.hadoop.hdfs.server.namenode.FSEditLogOp$AddCloseOp' | grep MAX_BLOCKS | tee "$U/javap-mutated.txt"

step "A3 mutated jar for B3e.9 (package, never install)"
set +e
mvn -o -B -pl $MOD package -DskipTests -Dmaven.javadoc.skip=true > "$U/mvn-package-mutated.log" 2>&1; rc=$?; set -e
echo "package exit=$rc"; grep -E "BUILD|Building jar" "$U/mvn-package-mutated.log" | tail -5
[ $rc = 0 ] || exit 1
run cp "$MOD/target/hadoop-hdfs-3.4.2.jar" "$R/hadoop-hdfs-3.4.2-MUTATED-MAX_BLOCKS-1048576.jar"
run unzip -o -q "$R/hadoop-hdfs-3.4.2-MUTATED-MAX_BLOCKS-1048576.jar" 'org/apache/hadoop/hdfs/server/namenode/FSEditLogOp$AddCloseOp.class' -d "$U/jarcheck"
run javap -constants -cp "$U/jarcheck" 'org.apache.hadoop.hdfs.server.namenode.FSEditLogOp$AddCloseOp' | grep MAX_BLOCKS | tee "$U/javap-mutated-jar.txt"
run sha256sum "$R/hadoop-hdfs-3.4.2-MUTATED-MAX_BLOCKS-1048576.jar"

step "restore source and recompile"
run git checkout -- "$F"
run sed -n 687p "$F"
set +e
mvn -o -B -pl $MOD compile -Dmaven.javadoc.skip=true > "$U/mvn-recompile.log" 2>&1; rc=$?; set -e
echo "recompile exit=$rc"; [ $rc = 0 ] || exit 1
run javap -constants -cp "$MOD/target/classes" 'org.apache.hadoop.hdfs.server.namenode.FSEditLogOp$AddCloseOp' | grep MAX_BLOCKS
run rm -f "$T"
echo "git status after (test file removed, main restored):"; git status --short
ps -u "$(id -un)" -o pid=,args= | awk '/surefire/ && !/awk/' || true
trap - EXIT
echo "=== $(date -Is) DONE"
