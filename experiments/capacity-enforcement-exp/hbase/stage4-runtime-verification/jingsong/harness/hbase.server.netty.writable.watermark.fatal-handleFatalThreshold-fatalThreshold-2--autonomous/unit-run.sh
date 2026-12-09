#!/usr/bin/env bash
# Unit tier (B2) runner, executed ON the node (pc99). Usage: unit-run.sh <label> <mode u1|u2> [extra -D...]
# Copies the harness test into the per-case source copy, runs it with surefire (online Maven,
# -Dhadoop.profile=3.0), and copies the surefire reports to $R/unit/<label>/.
set -uo pipefail
R=/mydata/jingsong-s4-hbase/hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold-2-run1
H=$R/harness  # rsynced from pc63:~/writeup-hbase/s4/o50/harness
LABEL=${1:?label}; MODE=${2:?mode}; shift 2
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
unset HADOOP_HOME
OUT=$R/unit/$LABEL; mkdir -p "$OUT"
LOG=$OUT/mvn.log
{
  echo "=== $(date) host=$(hostname -s) label=$LABEL mode=$MODE extra=$*"
  cp -v "$H/TestFatalWatermarkCap.java" "$R/src/hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/"
  sha256sum "$H/TestFatalWatermarkCap.java"
  cd "$R/src" || exit 1
  set -x
  mvn -B -pl hbase-server test -Dtest=TestFatalWatermarkCap -Dhadoop.profile=3.0 -DfailIfNoTests=false \
    -Dsurefire.failIfNoSpecifiedTests=false -Ds4.mode="$MODE" "$@"
  echo "mvn exit=$?"
  set +x
  cp -v hbase-server/target/surefire-reports/*TestFatalWatermarkCap* "$OUT/" 2>&1
  grep -h "Tests run:" hbase-server/target/surefire-reports/*TestFatalWatermarkCap.txt
  echo "=== done $(date)"
} > "$LOG" 2>&1
