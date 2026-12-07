#!/bin/bash
# Stage-4 unit tier for o55 (B2e + A1/A2). Usage: unit-run.sh [--compile-only]
set -uo pipefail
R=/mydata/jingsong-s4/mapreduce.jobhistory.datestring.cache.size-add-maxSize-run1
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:$PATH
M=$R/src/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-hs
T=$M/src/test/java/org/apache/hadoop/mapreduce/v2/hs/TestSerialNumberIndexCap.java
mkdir -p $R/logs/unit
cp $R/harness/TestSerialNumberIndexCap.java $T
echo "[$(date '+%F %T %Z')] md5 $(md5sum $T)"
cd $M
if [ "${1:-}" = --compile-only ]; then
  echo "+ mvn -B -o test-compile"; mvn -B -o test-compile > $R/logs/unit/mvn-compile.log 2>&1; rc=$?
  grep -E 'BUILD|ERROR' $R/logs/unit/mvn-compile.log | head -20; echo "rc=$rc"; exit $rc
fi
ARGL="-Xmx1g -XX:+UseParallelGC -Do55.unit.dir=$R/unit-tmp"
echo "+ mvn -B -o test -Dtest=TestSerialNumberIndexCap -Dmaven-surefire-plugin.argLine=\"$ARGL\""
timeout 2400 mvn -B -o test -Dtest=TestSerialNumberIndexCap -Dmaven-surefire-plugin.argLine="$ARGL" > $R/logs/unit/mvn-test.log 2>&1; rc=$?
echo "[$(date '+%F %T %Z')] mvn rc=$rc"
grep -E 'Tests run:|BUILD' $R/logs/unit/mvn-test.log | tail -5
O=$M/target/surefire-reports/org.apache.hadoop.mapreduce.v2.hs.TestSerialNumberIndexCap-output.txt
cp $M/target/surefire-reports/*TestSerialNumberIndexCap.txt $M/target/surefire-reports/*TestSerialNumberIndexCap.xml $R/logs/unit/ 2>/dev/null
grep -E '^(JVM|T0|T1|T2|T3a|T3b) ' $O > $R/logs/unit/lines.txt
# grep cross-check of test 1's drop lines, per cap (between T1-BEGIN and T1-END markers)
awk '/^T1-BEGIN/{c=$2; n=0; on=1; next} /^T1-END/{print "T1GREP " c " grepDrops=" n; on=0; next} on && /from the SerialNumberIndex/{n++}' $O >> $R/logs/unit/lines.txt
echo "output file: $(wc -lc < $O) (lines bytes); total 'from the SerialNumberIndex' lines: $(grep -c 'from the SerialNumberIndex' $O)"
grep -m3 'from the SerialNumberIndex' $O > $R/logs/unit/drop-line-sample.txt
gzip -c $O > $R/logs/unit/surefire-output.txt.gz
rm -rf $R/unit-tmp
cat $R/logs/unit/lines.txt
