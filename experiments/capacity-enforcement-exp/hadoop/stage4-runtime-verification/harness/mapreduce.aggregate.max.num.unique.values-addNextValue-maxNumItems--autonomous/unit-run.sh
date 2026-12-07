#!/usr/bin/env bash
# Stage-4 unit tier (case B2 + A1/A2). Usage: unit-run.sh <R> [--compile-only]
set -uo pipefail
R=${1:?R}; MODE=${2:-}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:$PATH
H=$R/harness; S=$R/src/hadoop-mapreduce-project/hadoop-mapreduce-client
CORE=$S/hadoop-mapreduce-client-core; JC=$S/hadoop-mapreduce-client-jobclient
L=$R/logs/unit; mkdir -p $L
log(){ echo "[$(date '+%F %T %Z') $(date -u +%T)Z] $*"; }
mkdir -p $CORE/src/test/java/org/apache/hadoop/mapreduce/lib/aggregate $JC/src/test/java/org/apache/hadoop/mapreduce/lib/aggregate
cp -v $H/TestUniqValueCountCap.java $CORE/src/test/java/org/apache/hadoop/mapreduce/lib/aggregate/
cp -v $H/TestUniqValueCountCapJob.java $JC/src/test/java/org/apache/hadoop/mapreduce/lib/aggregate/
if [ "$MODE" = --compile-only ]; then
  log "compile core"; (cd $CORE && mvn -o -B -q test-compile) > $L/compile-core.log 2>&1; log "rc=$?"
  log "compile jobclient"; (cd $JC && mvn -o -B -q test-compile) > $L/compile-jobclient.log 2>&1; log "rc=$?"
  exit 0
fi
log "T1 start"
(cd $CORE && mvn -o -B test -Dtest=TestUniqValueCountCap -Dmaven-surefire-plugin.argLine="-Xmx2048m -XX:+UseSerialGC") > $L/t1-mvn.log 2>&1
log "T1 mvn rc=$?"
cp $CORE/target/surefire-reports/*TestUniqValueCountCap* $L/ 2>/dev/null
grep -h '^UNIQCAP' $CORE/target/surefire-reports/*TestUniqValueCountCap-output.txt > $L/t1-lines.txt; log "T1 lines: $(wc -l < $L/t1-lines.txt)"
grep -E 'Tests run:' $L/t1-mvn.log | tail -1
log "T2 start"
(cd $JC && mvn -o -B test -Dtest=TestUniqValueCountCapJob -Ds4.data=$R/unit-data) > $L/t2-mvn.log 2>&1
log "T2 mvn rc=$?"
cp $JC/target/surefire-reports/*TestUniqValueCountCapJob* $L/ 2>/dev/null
grep -h '^UNIQJOB' $JC/target/surefire-reports/*TestUniqValueCountCapJob-output.txt > $L/t2-lines.txt; log "T2 lines: $(wc -l < $L/t2-lines.txt)"
grep -E 'Tests run:' $L/t2-mvn.log | tail -1
log "leftover surefire JVMs: $(ps -eo pid,args | awk '/[s]urefire/' | wc -l)"
log "unit done"
