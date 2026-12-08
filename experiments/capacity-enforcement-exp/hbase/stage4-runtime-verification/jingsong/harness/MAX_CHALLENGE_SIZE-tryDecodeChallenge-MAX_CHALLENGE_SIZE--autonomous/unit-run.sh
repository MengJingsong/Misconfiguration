#!/usr/bin/env bash
# Unit tier (B2, as amended A1-A5) for MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE--autonomous.
# Runs ON pc75 from the run folder. Usage: unit-run.sh <harness-dir>   (mode: compile | run)
set -uo pipefail
MODE=${2:-run}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64; unset HADOOP_HOME
export PATH=$JAVA_HOME/bin:$(echo "$PATH" | tr ':' '\n' | grep -v hadoop | paste -sd:)
HD=$1; RF=/mydata/jingsong-s4-hbase/MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE-run1; SRC=$RF/src; OUT=$RF/unit
DEC=hbase-client/src/main/java/org/apache/hadoop/hbase/security/SaslChallengeDecoder.java
T=hbase-client/src/test/java/org/apache/hadoop/hbase/security/TestSaslChallengeDecoderCap.java
REP=hbase-client/target/surefire-reports/org.apache.hadoop.hbase.security.TestSaslChallengeDecoderCap-output.txt
mkdir -p "$OUT"; cd "$SRC" || exit 1
echo "== $(date) host $(hostname -s) mode $MODE"; java -version 2>&1 | head -1; mvn -v | head -1
cp "$HD/TestSaslChallengeDecoderCap.java" "$T"; md5sum "$T"
MVN="mvn -B -pl hbase-client -Dhadoop.profile=3.0 -Dsurefire.Xmx=1g"
if [ "$MODE" = compile ]; then
  echo "+ $MVN test-compile"; $MVN test-compile > "$OUT/test-compile.log" 2>&1; echo "exit $?"; grep -E 'BUILD|ERROR' "$OUT/test-compile.log" | head -20; exit 0
fi
patch_limit() {  # $1 = java expression for the constant
  git -C "$SRC" checkout -- "$DEC"
  [ "$1" = "1024 * 1024" ] || sed -i "s/MAX_CHALLENGE_SIZE = 1024 \* 1024;/MAX_CHALLENGE_SIZE = $1;/" "$DEC"
  echo "  constant now: $(grep -n 'private static final int MAX_CHALLENGE_SIZE' "$DEC")"; git -C "$SRC" diff --stat
}
one() {  # $1 = label, $2 = expression
  echo "== run $1 ($(date +%T))"; patch_limit "$2"
  rm -f "$REP"
  echo "+ $MVN test -Dtest=TestSaslChallengeDecoderCap -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false"
  $MVN test -Dtest=TestSaslChallengeDecoderCap -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false > "$OUT/mvn-$1.log" 2>&1
  echo "  mvn exit $? ; $(grep -aE 'Tests run:.*Fail' "$OUT/mvn-$1.log" | tail -1)"
  [ -f "$REP" ] && cp "$REP" "$OUT/output-$1.txt" || echo "  NO surefire output file"
  grep -a '^CAP-' "$OUT/output-$1.txt" 2>/dev/null | tr '\000' '0' > "$OUT/rows-$1.txt"   # NUL -> '0' (RemoteException message bytes)
  echo "  rows: $(wc -l < "$OUT/rows-$1.txt")"
}
one L1M-r1 "1024 * 1024"; one L1M-r2 "1024 * 1024"; one L1M-r3 "1024 * 1024"
one L256K "256 * 1024"; one L4M "4 * 1024 * 1024"
git -C "$SRC" checkout -- "$DEC"; echo "== restored: $(grep -n 'private static final int MAX_CHALLENGE_SIZE' "$DEC")"; git -C "$SRC" status --short
echo "== leftover java: $(ps -eo user,pid,comm | awk -v u=$USER '$1==u && $3=="java"' | wc -l)"
echo "== done $(date)"
