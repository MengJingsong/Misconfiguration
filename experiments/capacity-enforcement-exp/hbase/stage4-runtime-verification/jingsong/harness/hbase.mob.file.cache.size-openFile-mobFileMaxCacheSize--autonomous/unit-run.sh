#!/bin/bash
# Unit tier (B2) for order 58. Runs ON pc75. Usage: unit-run.sh <phase> where phase = instcheck | run1
# Each arm: one surefire fork (mvn -pl hbase-server test) with MOBCACHE_SIZE=S; outputs to $RUN/unit-<phase>/<arm>/
set -uo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
unset HADOOP_HOME
ulimit -n 65536   # the fork holds ~200 MOB + 200 .crc + 200 store-file + .crc streams + jars (node soft limit 1024)
RUN=/mydata/jingsong-s4-hbase/hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize-run1
SRC="$RUN/src"
H="$RUN/harness"
PHASE=${1:?phase}
OUTB="$RUN/unit-$PHASE"
mkdir -p "$OUTB"
LOG="$OUTB/unit-run.log"
exec > >(tee -a "$LOG") 2>&1
echo "== unit-run $PHASE start $(date '+%F %T %Z') epoch $(date +%s)"
cp "$H/TestMobFileCacheBound.java" "$SRC/hbase-server/src/test/java/org/apache/hadoop/hbase/mob/TestMobFileCacheBound.java"
sha256sum "$SRC/hbase-server/src/test/java/org/apache/hadoop/hbase/mob/TestMobFileCacheBound.java"
arm() {  # name method S F FW ROUNDS
  local name=$1 method=$2 S=$3 F=$4 FW=$5 RD=$6
  local O="$OUTB/$name"; rm -rf "${O:?}"; mkdir -p "$O"
  echo "-- arm $name method=$method S=$S F=$F FW=$FW ROUNDS=$RD start $(date '+%T') epoch $(date +%s)"
  ( cd "$SRC" && MOBCACHE_SIZE=$S O58_F=$F O58_FW=$FW O58_ROUNDS=$RD O58_OUT="$O" \
      mvn -B -pl hbase-server test -Dhadoop.profile=3.0 -Dtest="TestMobFileCacheBound#$method" \
      -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false ) > "$O/mvn.log" 2>&1
  echo "   mvn exit $? end $(date '+%T')"
  grep -E "Tests run:|BUILD|ERROR\]" "$O/mvn.log" | tail -5
  cp "$SRC"/hbase-server/target/surefire-reports/*TestMobFileCacheBound* "$O/" 2>/dev/null
  local OUTF; OUTF=$(ls "$O"/*TestMobFileCacheBound-output.txt 2>/dev/null | head -1)
  if [ -n "$OUTF" ]; then
    # keep only what the analysis needs from the DEBUG test log, plus a gzip of the whole
    grep -E "O58-|MobFileCache Statistics|MobFileCache disabled|MobFileCache enabled|Exception|ERROR" "$OUTF" \
      | grep -v "Caching key=" > "$O/log-extract.txt"
    gzip -f "$OUTF"
  fi
  grep -h "O58-" "$O"/summary-*.txt 2>/dev/null | sed 's/^/   /'
}
if [ "$PHASE" = instcheck ]; then
  arm ic-serial-S0    serialBound        0    40 12 6
  arm ic-serial-S10   serialBound        10   40 12 6
  arm ic-serial-S1000 serialBound        1000 40 12 6
  arm ic-conc-S10     concurrentOvershoot 10  40 12 1
else
  arm serial-S0     serialBound          0    200 12 6
  arm serial-S10    serialBound          10   200 12 6
  arm serial-S50    serialBound          50   200 12 6
  arm serial-S1000  serialBound          1000 200 12 6
  arm conc-S10-a    concurrentOvershoot  10   200 12 6
  arm conc-S10-b    concurrentOvershoot  10   200 12 6
  arm conc-S10-c    concurrentOvershoot  10   200 12 6
fi
echo "== unit-run $PHASE end $(date '+%F %T %Z') epoch $(date +%s)"
