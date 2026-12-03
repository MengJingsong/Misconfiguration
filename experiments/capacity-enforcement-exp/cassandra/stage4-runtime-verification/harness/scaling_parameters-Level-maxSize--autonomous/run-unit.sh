#!/bin/bash
# Unit tier, B2e (with AM1). Runs on pc72. Logs every command.
set -x
R=/mydata/jingsong-cass-s4/o238
SRC=$R/unit-src
LOG=$R/logs/${ATTEMPT:-u1}; mkdir -p $LOG
rm -rf $SRC && cp -a /mydata/s4/cassandra-base $SRC
cp $R/harness/UCSLevelMaxProbeTest.java $SRC/test/unit/org/apache/cassandra/db/compaction/
cd $SRC
date +%s%3N
ant testsome -Dtest.name=org.apache.cassandra.db.compaction.UCSLevelMaxProbeTest -Dtest.methods=probeLevelMax,controlPickCap </dev/null > $LOG/unit-testsome.antlog 2>&1
echo "ant exit $?"
date +%s%3N
tail -30 $LOG/unit-testsome.antlog
ls -l build/test/output/ | grep UCSLevelMax
bash $R/harness/join-fragments.sh $LOG/unit-testsome.antlog > $LOG/unit-probe-lines.txt
wc -l $LOG/unit-probe-lines.txt
grep -E 'PROBE-SUM|CONTROL' $LOG/unit-probe-lines.txt
cp build/test/output/TEST-org.apache.cassandra.db.compaction.UCSLevelMaxProbeTest*.xml $LOG/
echo "pgrep:"; pgrep -fa UCSLevelMaxProbeTest || echo none
