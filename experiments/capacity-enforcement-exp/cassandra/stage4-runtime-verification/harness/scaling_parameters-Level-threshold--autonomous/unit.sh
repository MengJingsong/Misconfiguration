#!/bin/bash
# Unit tier B2e for o237, run on the node. Logs every command.
set -u
O=/mydata/jingsong-cass-s4/o237; W=$O/src; L=$O/logs; mkdir -p $L
exec > >(tee -a $L/unit.log) 2>&1
set -x
date; hostname; uname -m; java -version
[ -d $W ] || cp -a /mydata/s4/cassandra-base $W
cd $W
git describe --tags; git status --short | head
cp $O/harness/UcsThresholdCapacityTest.java test/unit/org/apache/cassandra/db/compaction/
timeout 1800 ant build-test </dev/null > $L/unit-build-test.log 2>&1; echo "build-test rc=$?"; tail -3 $L/unit-build-test.log
for r in 1 2 3; do
  timeout 1200 ant testsome -Dtest.name=org.apache.cassandra.db.compaction.UcsThresholdCapacityTest -Dtest.methods=levelListGrowsPastThreshold </dev/null > $L/unit-testsome-$r.log 2>&1
  echo "testsome run $r rc=$?"; grep -E "Tests run|BUILD" $L/unit-testsome-$r.log | tail -3
  ls build/test/output/ 2>/dev/null | grep -i Ucs
  cp build/test/output/TEST-org.apache.cassandra.db.compaction.UcsThresholdCapacityTest*.xml $L/unit-TEST-$r.xml 2>/dev/null
done
date
