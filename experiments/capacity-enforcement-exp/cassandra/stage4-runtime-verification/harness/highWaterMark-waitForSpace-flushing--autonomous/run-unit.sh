#!/bin/bash
# Stage-4 unit tier B2 for order 180. Runs on pc82. Logs every command.
set -u
WORK=/mydata/jingsong-cass-s4/o180
LOG=$WORK/logs/unit2; mkdir -p $LOG
exec > >(tee -a $LOG/run-unit.log) 2>&1
set -x
date; hostname; uname -m; java -version 2>&1 | head -1; ant -version
cd $WORK/src || exit 1
cp $WORK/harness/S4WaterMarkCapTest.java test/unit/org/apache/cassandra/net/S4WaterMarkCapTest.java
: > $WORK/unit-results.txt
for rep in 1 2 3; do
  echo "=== repeat $rep $(date +%s%3N)"
  ant testsome -Dtest.name=org.apache.cassandra.net.S4WaterMarkCapTest </dev/null > $LOG/testsome-rep$rep.log 2>&1
  echo "ant exit $?"
  grep -E "Tests run|BUILD" $LOG/testsome-rep$rep.log
  X=build/test/output/TEST-org.apache.cassandra.net.S4WaterMarkCapTest.xml
  cp $X $LOG/TEST-rep$rep.xml
  O=build/test/logs/_jdk11/TEST-org.apache.cassandra.net.S4WaterMarkCapTest.log
  cp $O $LOG/TEST-rep$rep.log
  grep -o 'S4UNIT.*' $O | sed "s/^/rep$rep /" | tee -a $WORK/unit-results.txt
  grep -E '<failure|<error' $X | head -20
done
date
