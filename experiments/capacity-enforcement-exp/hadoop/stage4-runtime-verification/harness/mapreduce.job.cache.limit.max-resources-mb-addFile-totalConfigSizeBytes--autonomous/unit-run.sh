#!/usr/bin/env bash
# o49 unit tier (B2 + A1-A3). Usage: unit-run.sh [--compile-only]
set -uo pipefail
R=/mydata/jingsong-s4/mapreduce.job.cache.limit.max-resources-mb-addFile-totalConfigSizeBytes--autonomous-run1
H=$R/harness
M=$R/src/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:$PATH CACHELIM_DATA=$R/unit-data
mkdir -p $R/logs/unit
L=$R/logs/unit/unit-run.log
log(){ echo "[$(date '+%F %T %Z')] $*" | tee -a $L; }
cp $H/TestCacheLimitMbProbe.java $M/src/test/java/org/apache/hadoop/mapreduce/
cd $M
if [ "${1:-}" = "--compile-only" ]; then
  log "mvn -o -B test-compile"
  mvn -o -B test-compile > $R/logs/unit/mvn-test-compile.log 2>&1; rc=$?
  log "rc=$rc $(grep -E 'BUILD (SUCCESS|FAILURE)' $R/logs/unit/mvn-test-compile.log)"
  exit $rc
fi
rm -rf $CACHELIM_DATA; mkdir -p $CACHELIM_DATA
log "mvn -o -B test -Dtest=TestCacheLimitMbProbe"
timeout 1200 mvn -o -B test -Dtest=TestCacheLimitMbProbe -DfailIfNoTests=false > $R/logs/unit/mvn-test.log 2>&1; rc=$?
log "rc=$rc $(grep -E 'Tests run:|BUILD (SUCCESS|FAILURE)' $R/logs/unit/mvn-test.log | tail -2 | tr '\n' ' ')"
cp target/surefire-reports/*TestCacheLimitMbProbe* $R/logs/unit/ 2>/dev/null
grep -h '^CACHELIM' $R/logs/unit/*TestCacheLimitMbProbe-output.txt > $R/logs/unit/cachelim-lines.txt 2>/dev/null
log "CACHELIM lines: $(wc -l < $R/logs/unit/cachelim-lines.txt)"
cat $R/logs/unit/cachelim-lines.txt | tee -a $L
log "jps after: $(jps -l | grep -v Jps | tr '\n' ' ')"
rm -rf $CACHELIM_DATA
log "unit-data removed"
