#!/bin/bash
# o181 unit tier (B2e), run on the node. Logs every command; stops at the first failed step.
set -u
WORK=/mydata/jingsong-cass-s4/o181
LOG=$WORK/unit-driver.log
exec > >(tee -a $LOG) 2>&1
run() { echo "+ [$(date +%s%3N)] $*"; eval "$@"; rc=$?; echo "  rc=$rc"; return $rc; }
die() { echo "STOP: $*"; exit 1; }
run "hostname; uname -m; java -version 2>&1 | head -1; ant -version" || die env
run "df -h $WORK | tail -1"
run "test ! -e $WORK/stock" || die "stock exists"
run "cp -a /mydata/s4/cassandra-base $WORK/stock" || die copy
run "md5sum $WORK/stock/src/java/org/apache/cassandra/net/AsyncStreamingInputPlus.java $WORK/stock/src/java/org/apache/cassandra/utils/concurrent/BlockingQueues.java"
run "cp $WORK/harness/AsyncStreamingInputPlusCapacityTest.java $WORK/stock/test/unit/org/apache/cassandra/net/" || die save
cd $WORK/stock || die cd
run "ant -Dno-checkstyle=true jar < /dev/null > $WORK/unit-build.log 2>&1; tail -5 $WORK/unit-build.log; grep -q 'BUILD SUCCESSFUL' $WORK/unit-build.log" || die build
run "ant -Dno-checkstyle=true -Dtest.timeout=900000 testsome -Dtest.name=org.apache.cassandra.net.AsyncStreamingInputPlusCapacityTest < /dev/null 2>&1 | tee $WORK/unit-run.log | tail -40"
run "grep -o 'O181 arm=[^<]*' build/test/output/TEST-org.apache.cassandra.net.AsyncStreamingInputPlusCapacityTest.xml > $WORK/unit-results.txt; cat $WORK/unit-results.txt"
run "grep -oE '<testcase [^>]*>|<failure[^>]*>|<skipped[^>]*>|<error[^>]*>' build/test/output/TEST-org.apache.cassandra.net.AsyncStreamingInputPlusCapacityTest.xml > $WORK/unit-testcases.txt; cat $WORK/unit-testcases.txt"
run "pgrep -u $USER -f 'junit|JUnitTestRunner' || echo none"
echo UNIT-DONE
