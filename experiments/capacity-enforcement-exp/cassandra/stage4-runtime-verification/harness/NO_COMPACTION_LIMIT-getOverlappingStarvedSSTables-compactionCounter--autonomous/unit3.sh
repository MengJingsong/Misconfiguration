#!/bin/bash
# B2e of case 235 (amended 2026-12-02). Logs every command. Usage: unit.sh
set -u
W=/mydata/jingsong-cass-s4/o235/diag; U=/mydata/jingsong-cass-s4/o235/unit
LM=src/java/org/apache/cassandra/db/compaction/LeveledManifest.java
cd $W
exec > >(tee -a $U/unit.log) 2>&1
set -x
cp /mydata/jingsong-cass-s4/o235/harness/NoCompactionLimitProbeTest.java test/unit/org/apache/cassandra/db/compaction/
sed -i "s/new Murmur3Partitioner.LongToken(generation), ByteBufferUtil.EMPTY_BYTE_BUFFER)/new Murmur3Partitioner.LongToken(generation), ByteBufferUtil.bytes(generation))/" test/unit/org/apache/cassandra/schema/MockSchema.java
grep -n -A3 "public static BufferDecoratedKey readerBounds" test/unit/org/apache/cassandra/schema/MockSchema.java
rm -f test/unit/org/apache/cassandra/db/compaction/NoCompactionLimitDiagTest.java
for N in 5 25 100; do
  date +%s%3N
  sed -i -E "s/NO_COMPACTION_LIMIT = [0-9]+;/NO_COMPACTION_LIMIT = $N;/" $LM
  grep -n "NO_COMPACTION_LIMIT =" $LM
  rm -f build/test/output/*NoCompactionLimitProbeTest*
  ant testsome -Dtest.name=org.apache.cassandra.db.compaction.NoCompactionLimitProbeTest </dev/null > $U/ant-N$N.log 2>&1
  echo "ant exit $?"; grep -E "Tests run|BUILD" $U/ant-N$N.log
  javap -constants -p -cp build/classes/main org.apache.cassandra.db.compaction.LeveledManifest | grep NO_COMPACTION_LIMIT
  ls build/test/output/ | grep NoCompactionLimitProbeTest
  # Runbook defect 2: System.out goes through a logger that writes each printf fragment as its own line; reassemble the rows.
  grep 'SubstituteLogger.java:222 - ' $U/ant-N$N.log | sed 's/.*SubstituteLogger.java:222 - //' | tr -d '\n' | sed 's/PROBE,/\nPROBE,/g' | grep '^PROBE,' | sed "s/^/N=$N,/" > $U/probe-N$N.csv
  wc -l $U/probe-N$N.csv
done
sed -i -E 's/NO_COMPACTION_LIMIT = [0-9]+;/NO_COMPACTION_LIMIT = 25;/' $LM
grep -n "NO_COMPACTION_LIMIT =" $LM
echo UNIT-DONE
