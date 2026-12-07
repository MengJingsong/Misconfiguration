#!/bin/bash
# unit-run.sh — case B2 + A1, A5 (order 57): attempt 2, Maven online (A5). Runs on pc75.
set -u
R=/mydata/jingsong-s4/mapreduce.task.userlog.limit.kb-append-maxEvents-run1
H=$R/harness
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:$PATH
mkdir -p $R/unit
exec > >(tee -a $R/unit/unit-run.log) 2>&1
log(){ echo "[$(date '+%F %T %Z')] $*"; }
log "unit-run start host=$(hostname)"
if [ ! -d $R/src ]; then
  log "+ copy-source.sh $R/src"
  /proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/capacity-enforcement-exp/hadoop/stage4-runtime-verification/jingsong/copy-source.sh $R/src || { log "copy-source FAILED"; exit 1; }
fi
M=$R/src/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common
cp $H/TestCLACap.java $M/src/test/java/org/apache/hadoop/yarn/TestCLACap.java
md5sum $H/TestCLACap.java $M/src/test/java/org/apache/hadoop/yarn/TestCLACap.java
cd $M
log "+ mvn -B test -Dtest=TestCLACap (online, A5)"; log "$(java -version 2>&1 | head -1); $(mvn -v 2>/dev/null | head -1)"
timeout 1800 mvn -B test -Dtest=TestCLACap > $R/unit/mvn-test.log 2>&1; log "mvn exit=$?"
grep -E 'Tests run:|BUILD|ERROR' $R/unit/mvn-test.log | head -20
cp target/surefire-reports/*TestCLACap* $R/unit/ 2>/dev/null
grep -h CLACAP $R/unit/*TestCLACap-output.txt > $R/unit/clacap-lines.txt 2>/dev/null || grep -h '^CLACAP' $R/unit/mvn-test.log > $R/unit/clacap-lines.txt
cat $R/unit/clacap-lines.txt
log "unit-run end"
