#!/bin/bash
# o181 unit tier (B2e), run on the node. Logs every command; stops at the first failed step.
set -u
WORK=/mydata/jingsong-cass-s4/o181
S=${S:-$WORK/stock}   # source copy for this pass
LOG=$WORK/unit-driver.log
exec > >(tee -a $LOG) 2>&1
run() { echo "+ [$(date +%s%3N)] $*"; eval "$@"; rc=$?; echo "  rc=$rc"; return $rc; }
die() { echo "STOP: $*"; exit 1; }
run "hostname; uname -m; java -version 2>&1 | head -1; ant -version" || die env
run "df -h $WORK | tail -1"
run "test ! -e $S" || die "$S exists"
run "cp -a /mydata/s4/cassandra-base $S" || die copy
run "md5sum $S/src/java/org/apache/cassandra/net/AsyncStreamingInputPlus.java $S/src/java/org/apache/cassandra/utils/concurrent/BlockingQueues.java"
run "cp $WORK/harness/AsyncStreamingInputPlusCapacityTest.java $S/test/unit/org/apache/cassandra/net/" || die save
cd $S || die cd
run "ant -Dno-checkstyle=true jar < /dev/null > $WORK/unit-build.log 2>&1; tail -5 $WORK/unit-build.log; grep -q 'BUILD SUCCESSFUL' $WORK/unit-build.log" || die build
run "ant -Dno-checkstyle=true -Dtest.timeout=900000 testsome -Dtest.name=org.apache.cassandra.net.AsyncStreamingInputPlusCapacityTest < /dev/null 2>&1 | tee $WORK/unit-run.log | tail -40"
# amended 2026-11-29 (defect 4): the readings are in build/test/logs/<tag>/TEST-<class>.log, not the XML
run "grep -ho 'O181 arm=.*' build/test/logs/*/TEST-org.apache.cassandra.net.AsyncStreamingInputPlusCapacityTest.log > $WORK/unit-results.txt; cat $WORK/unit-results.txt"
run "grep -oE '<testcase [^>]*>|<failure[^>]*>|<skipped[^>]*>|<error[^>]*>' build/test/output/TEST-org.apache.cassandra.net.AsyncStreamingInputPlusCapacityTest.xml > $WORK/unit-testcases.txt; cat $WORK/unit-testcases.txt"
run "pgrep -u $USER -f 'junit|JUnitTestRunner' || echo none"
echo UNIT-DONE
