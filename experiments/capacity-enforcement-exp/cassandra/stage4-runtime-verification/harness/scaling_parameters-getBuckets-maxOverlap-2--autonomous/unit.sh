#!/bin/bash
# o239 unit tier (B2e as amended 2026-12-02). Run on the node: bash unit.sh  (logs to $RUN/logs/unit.log)
set -u
RUN=/mydata/jingsong-cass-s4/o239; C=$RUN/cassandra; H=$RUN/harness
exec > >(tee -a $RUN/logs/unit.log) 2>&1
set -x
date; uname -m; java -version 2>&1 | head -1
cd $C
cp $H/UcsMaxOverlapOperandTest.java test/unit/org/apache/cassandra/db/compaction/UcsMaxOverlapOperandTest.java
export UCS_RESULTS=$RUN/unit-results.txt; rm -f $UCS_RESULTS
t0=$(date +%s)
ant testsome -Dno-checkstyle=true -Dtest.name=org.apache.cassandra.db.compaction.UcsMaxOverlapOperandTest </dev/null
echo "ant exit=$? elapsed=$(( $(date +%s)-t0 ))s"
grep RESULT build/test/output/TEST-org.apache.cassandra.db.compaction.UcsMaxOverlapOperandTest.xml > $RUN/unit-results-xml.txt
grep -E 'testsuite |<testcase|failure|error ' build/test/output/TEST-org.apache.cassandra.db.compaction.UcsMaxOverlapOperandTest.xml | head -5
wc -l $UCS_RESULTS $RUN/unit-results-xml.txt
echo "leftover JVMs: $(ps -ef | grep -c '[U]csMaxOverlapOperandTest')"
