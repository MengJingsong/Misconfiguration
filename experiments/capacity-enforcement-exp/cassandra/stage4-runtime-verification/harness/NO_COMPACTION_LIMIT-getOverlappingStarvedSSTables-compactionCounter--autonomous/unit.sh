#!/bin/bash
# B2e of case 235 (amended 2026-12-02). Logs every command. Usage: unit.sh
set -u
W=/mydata/jingsong-cass-s4/o235/cassandra; U=/mydata/jingsong-cass-s4/o235/unit
LM=src/java/org/apache/cassandra/db/compaction/LeveledManifest.java
cd $W
exec > >(tee -a $U/unit.log) 2>&1
set -x
cp /mydata/jingsong-cass-s4/o235/harness/NoCompactionLimitProbeTest.java test/unit/org/apache/cassandra/db/compaction/
for N in 5 25 100; do
  date +%s%3N
  sed -i -E "s/NO_COMPACTION_LIMIT = [0-9]+;/NO_COMPACTION_LIMIT = $N;/" $LM
  grep -n "NO_COMPACTION_LIMIT =" $LM
  rm -f build/test/output/*NoCompactionLimitProbeTest*
  ant testsome -Dtest.name=org.apache.cassandra.db.compaction.NoCompactionLimitProbeTest </dev/null > $U/ant-N$N.log 2>&1
  echo "ant exit $?"; grep -E "Tests run|BUILD" $U/ant-N$N.log
  javap -constants -p -cp build/classes/main org.apache.cassandra.db.compaction.LeveledManifest | grep NO_COMPACTION_LIMIT
  ls build/test/output/ | grep NoCompactionLimitProbeTest
  grep -h '^PROBE' build/test/output/*NoCompactionLimitProbeTest* | sed "s/^/N=$N,/" > $U/probe-N$N.csv
  wc -l $U/probe-N$N.csv
done
sed -i -E 's/NO_COMPACTION_LIMIT = [0-9]+;/NO_COMPACTION_LIMIT = 25;/' $LM
grep -n "NO_COMPACTION_LIMIT =" $LM
echo UNIT-DONE
