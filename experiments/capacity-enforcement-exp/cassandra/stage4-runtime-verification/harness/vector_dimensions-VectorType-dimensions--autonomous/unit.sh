#!/bin/bash
# o219-r2 unit tier (B2e), run on ms0611. Logs every command.
set -u
R=/mydata/jingsong-cass-s4/o219-r2; WORK=$R/unit
exec > >(tee -a $R/unit-driver-${UNIT_TAG:-1}.log) 2>&1
set -x
date; hostname; uname -a; java -version; ant -version
mkdir -p $WORK
rm -rf $WORK/src; cp -a /mydata/s4/cassandra-base $WORK/src || exit 1
cd $WORK/src || exit 1
git describe --tags; git status --short | head
cp $R/harness/VectorDimsUdfBypassTest.java test/unit/org/apache/cassandra/db/guardrails/VectorDimsUdfBypassTest.java || exit 1
date +%s%3N
systemd-run --user --scope -p MemorySwapMax=0 ant testsome -Dtest.name=org.apache.cassandra.db.guardrails.VectorDimsUdfBypassTest </dev/null > $WORK/unit.log 2>&1
echo "ant exit=$?"
date +%s%3N
tail -30 $WORK/unit.log
grep 'SubstituteLogger.java:222 - ' $WORK/unit.log | sed 's/^.*SubstituteLogger.java:222 - //' | tr -d '\n' | sed -e 's/RESULT/\nRESULT/g' -e 's/KNOWN/\nKNOWN/g' | grep -E '^(RESULT|KNOWN)' > $WORK/unit-results.txt
cat $WORK/unit-results.txt
ps -eo pid,cmd | grep '[V]ectorDimsUdfBypassTest' || echo "NO_TEST_JVM_LEFT"
echo UNIT_DONE
