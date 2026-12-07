#!/usr/bin/env bash
# Unit tier (B2 + A1/A2). Usage: unit-run.sh <R> [--compile-only]
set -u
R=${1:?R}; MODE=${2:-}
H=$(cd "$(dirname "$0")" && pwd)
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:$PATH
M=$R/src/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core
TD=$M/src/test/java/org/apache/hadoop/mapreduce/counters
OUT=$R/logs/unit; mkdir -p $OUT
log(){ echo "[$(date '+%F %T %Z')] $*"; }
mkdir -p $TD; cp $H/TestGroupsMaxProbe.java $TD/; git -C $R/src status --short
cd $M
log "test-compile"
mvn -B -o test-compile > $OUT/mvn-test-compile.log 2>&1; rc=$?
log "test-compile rc=$rc $(grep -E 'BUILD (SUCCESS|FAILURE)' $OUT/mvn-test-compile.log)"
[ $rc -eq 0 ] || exit 1
[ "$MODE" = "--compile-only" ] && exit 0
BIN=$R/counters-2000.bin
arm(){ # name test ENV=VAL...
  local name=$1 test=$2; shift 2
  log "ARM $name: env $* mvn -B -o test -Dtest=$test"
  rm -rf target/surefire-reports
  env "$@" timeout 900 mvn -B -o test -Dtest=$test > $OUT/mvn-$name.log 2>&1
  log "ARM $name rc=$? $(grep -E 'Tests run:.*Fail' $OUT/mvn-$name.log | tail -1)"
  mkdir -p $OUT/$name; cp target/surefire-reports/*TestGroupsMaxProbe* $OUT/$name/ 2>/dev/null
  grep -h '^PROBE ' $OUT/$name/*-output.txt 2>/dev/null | grep -v 'PROBE exception' | sed "s/^/  $name: /"
  echo "  $name: PROBE exception lines: $(grep -h '^PROBE exception' $OUT/$name/*-output.txt 2>/dev/null | sort | uniq -c | head -3 | tr '\n' ';')"
}
rm -f $BIN
arm W 'TestGroupsMaxProbe#readFieldsPath' PROBE_MODE=write PROBE_GMAX=5000 PROBE_G=2000 PROBE_FILE=$BIN
ls -l $BIN
arm U10   TestGroupsMaxProbe PROBE_GMAX=10   PROBE_G=2000 PROBE_K=2000 PROBE_CMAX=1000000 PROBE_FILE=$BIN
arm U50   TestGroupsMaxProbe PROBE_GMAX=50   PROBE_G=2000 PROBE_K=2000 PROBE_CMAX=1000000 PROBE_FILE=$BIN
arm U500  TestGroupsMaxProbe PROBE_GMAX=500  PROBE_G=2000 PROBE_K=800  PROBE_CMAX=1000000 PROBE_FILE=$BIN
arm U5000 TestGroupsMaxProbe PROBE_GMAX=5000 PROBE_G=2000 PROBE_K=200  PROBE_CMAX=1000000 PROBE_FILE=$BIN
arm CA50  TestGroupsMaxProbe PROBE_GMAX=50   PROBE_G=30   PROBE_K=10000 PROBE_CMAX=1000000
arm CA500 TestGroupsMaxProbe PROBE_GMAX=500  PROBE_G=30   PROBE_K=10000 PROBE_CMAX=1000000
arm CB    TestGroupsMaxProbe PROBE_GMAX=5000 PROBE_G=2000 PROBE_K=200  PROBE_CMAX=100
rm -f $BIN
log "unit tier done"
