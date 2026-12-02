#!/bin/bash
# Unit-tier driver, order 205 run 1 (B2e + amendments A1-A3). Logs every command.
set -u
B=/mydata/jingsong-cass-s4/o205-r2
U=$B/c509-unit
L=$B/unit-logs-r2
mkdir -p $L
exec > >(tee -a $L/unit-driver.log) 2>&1
set -x
echo $$ > /mydata/s4/DRIVER-jingsong-c205.pid
date -Is; uname -a; java -version; ant -version
test -d $U || cp -a /mydata/s4/cassandra-base $U
cd $U
cp $B/harness/TermSizeCapProbeTest.java test/unit/org/apache/cassandra/index/sai/TermSizeCapProbeTest.java
sha256sum test/unit/org/apache/cassandra/index/sai/TermSizeCapProbeTest.java
ant build-test </dev/null > $L/build-test.log 2>&1; echo "build-test rc=$?"; tail -3 $L/build-test.log
grep -q 'BUILD SUCCESSFUL' $L/build-test.log || { echo STOP build failed; exit 1; }
for i in 1 2 3; do
  rm -rf build/test/output build/test/logs
  date -Is
  ant testsome -Dtest.name=org.apache.cassandra.index.sai.TermSizeCapProbeTest </dev/null > $L/testsome-rep$i.log 2>&1; echo "testsome rep$i rc=$?"
  grep -E 'Tests run|BUILD' $L/testsome-rep$i.log | tail -3
  grep -h 'PROBE arm=' $L/testsome-rep$i.log | sed 's/.* - PROBE /PROBE /' > $L/probe-rep$i.txt
  cat $L/probe-rep$i.txt
  find build/test/logs -name '*.log' | xargs grep -h 'too large and cannot be indexed' 2>/dev/null | cut -c1-300 > $L/refusal-log-rep$i.txt
  wc -l $L/refusal-log-rep$i.txt; head -5 $L/refusal-log-rep$i.txt
  cp build/test/output/TEST-org.apache.cassandra.index.sai.TermSizeCapProbeTest*.xml $L/junit-rep$i.xml 2>/dev/null
done
date -Is; echo UNIT-DONE
