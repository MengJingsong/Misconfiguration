#!/usr/bin/env bash
# B2e step 2-3 on ms0640: ant testsome for AllocatorRefCountTest; logs every command.
set -uo pipefail
S4=/mydata/jingsong-cass-s4/o70; L=$S4/run1/unit; mkdir -p $L
exec >> $L/command.log 2>&1
echo "+ [$(date -u +%FT%TZ)] ant testsome -Dtest.name=org.apache.cassandra.transport.AllocatorRefCountTest"
cd $S4/src && ant -Dno-checkstyle=true testsome -Dtest.name=org.apache.cassandra.transport.AllocatorRefCountTest </dev/null
echo "  rc=$? [$(date -u +%FT%TZ)]"
cp -v build/test/output/TEST-org.apache.cassandra.transport.AllocatorRefCountTest.xml $L/ 2>&1
ls build/test/logs 2>/dev/null | head; cp build/test/logs/_jdk11/TEST-org.apache.cassandra.transport.AllocatorRefCountTest.log $L/ 2>&1
ps -u $(id -un) -o pid=,args= | awk '/junit|AllocatorRefCountTest/ && !/awk/'
echo UNIT-DONE
