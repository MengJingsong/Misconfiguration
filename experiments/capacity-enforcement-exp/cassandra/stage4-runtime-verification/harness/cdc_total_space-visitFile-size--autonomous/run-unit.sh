#!/usr/bin/env bash
# o202 stage 4 run 1, unit tier (B2e with S4-A1..A3). Logs every command and its output.
set -uxo pipefail
W=/mydata/jingsong-cass-s4/o202
U=$W/vol/unit
L=$W/logs/unit; mkdir -p $L
cd $U/cassandra
java -version 2>&1 | head -1; id -u; id
T=test/unit/org/apache/cassandra/db/commitlog/CDCCapProbeTest.java
cp $W/harness/CDCCapProbeTest.java $T
sha256sum $T $W/harness/CDCCapProbeTest.java
df -B1 $W/vol
date +%s%3N
ant testsome -Dtest.name=org.apache.cassandra.db.commitlog.CDCCapProbeTest < /dev/null > $L/ant-testsome.log 2>&1
echo "ant rc=$?"
date +%s%3N
tail -30 $L/ant-testsome.log
cp build/test/output/TEST-org.apache.cassandra.db.commitlog.CDCCapProbeTest*.xml $L/ 2>/dev/null
cp build/test/logs/*.log $L/ 2>/dev/null; ls build/test/logs/ | head
grep -h '^PROBE\|PROBE ' build/test/output/TEST-org.apache.cassandra.db.commitlog.CDCCapProbeTest*.xml build/test/logs/*.log 2>/dev/null | sed 's/.*\(PROBE .*\)/\1/' | sort -u | tee $L/probe-lines.txt
grep -o 'testcase [^>]*' build/test/output/TEST-org.apache.cassandra.db.commitlog.CDCCapProbeTest*.xml | tee $L/testcases.txt
grep -c '<failure\|<error' build/test/output/TEST-org.apache.cassandra.db.commitlog.CDCCapProbeTest*.xml
ls -la build/test/cassandra/cdc_raw
pgrep -af CDCCapProbeTest || echo "no CDCCapProbeTest process"
df -B1 $W/vol
