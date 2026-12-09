#!/usr/bin/env bash
# Unit tier (B2, as amended) for order 59. Runs ON pc89 from the per-case source copy.
# Usage: unit-run.sh <label> <method> [<method> ...]   e.g. unit-run.sh run1 cap0 cap20 cap50 cap1000
# Env for instcheck: O59_IC_C, O59_F, O59_K, O59_IC_CONC. Every method runs in its own mvn/surefire fork.
set -uo pipefail
RUN=/mydata/jingsong-s4-hbase/hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize-2-run1
SRC=$RUN/src
H=$RUN/harness
LABEL=${1:?label}; shift
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
unset HADOOP_HOME
ulimit -n 65536
export O59_LIB=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib
OUTB=$RUN/unit/$LABEL
mkdir -p "$OUTB"
T=$SRC/hbase-server/src/test/java/org/apache/hadoop/hbase/mob/TestMobFileCacheCap.java
cp "$H/TestMobFileCacheCap.java" "$T"
echo "== $(date '+%F %T %Z') label=$LABEL methods=$* ulimit=$(ulimit -n) sha256=$(sha256sum "$T" | cut -c1-16)"
for M in "$@"; do
  export O59_OUT=$OUTB
  echo "== $(date '+%F %T %Z') method=$M"
  cd "$SRC" || exit 1
  mvn -B -pl hbase-server test -Dtest="TestMobFileCacheCap#$M" -Dhadoop.profile=3.0 \
      -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false > "$OUTB/mvn-$M.log" 2>&1
  echo "mvn exit=$? (not used; surefire counts below)"
  grep -E "Tests run:|BUILD|ERROR\]" "$OUTB/mvn-$M.log" | tail -6
  REP=$SRC/hbase-server/target/surefire-reports
  cp "$REP/org.apache.hadoop.hbase.mob.TestMobFileCacheCap-output.txt" "$OUTB/output-$M.txt" 2>/dev/null
  cp "$REP/TEST-org.apache.hadoop.hbase.mob.TestMobFileCacheCap.xml" "$OUTB/TEST-$M.xml" 2>/dev/null
  cp "$REP/org.apache.hadoop.hbase.mob.TestMobFileCacheCap.txt" "$OUTB/summary-$M.txt" 2>/dev/null
  grep -h '^O59 ' "$OUTB/output-$M.txt" 2>/dev/null | tee "$OUTB/lines-$M.txt"
done
echo "== $(date '+%F %T %Z') done"
