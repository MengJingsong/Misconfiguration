#!/bin/bash
# Stage-4 unit tier restart after D1 (B2e), fresh copy src-u2 for data_disk_usage_percentage_fail_threshold-compare-value--autonomous, order 158.
# Runs on the node; every command and its output is logged (set -x + tee by the caller via `script`).
set -euo pipefail
set -x
W=/mydata/jingsong-cass-s4/o158
cd $W/src-u2
java -version 2>&1; ant -version
# B2e step 1: the test file, verbatim from the case file
cp $W/harness/DiskUsageCapProbeTest.java test/unit/org/apache/cassandra/db/guardrails/DiskUsageCapProbeTest.java
# B2e step 2
ant build-test </dev/null > $W/u2-build-test.log 2>&1 || { tail -40 $W/u2-build-test.log; exit 1; }
tail -3 $W/u2-build-test.log
rm -f build/test/probe-*.tsv
# B2e step 3: one JVM per method
for m in probeFail50 probeFail80 probeDisabled; do
  rc=0
  ant testsome -Dtest.name=org.apache.cassandra.db.guardrails.DiskUsageCapProbeTest -Dtest.methods=$m -Dno-build-test=true </dev/null > $W/u2-$m.antlog 2>&1 || rc=$?
  echo "method $m ant rc=$rc"
  grep -E 'Tests run|BUILD|FAILED|junit\] Test ' $W/u2-$m.antlog | head -10
done
# B2e step 4
grep -h '^\(PROBE\|BYPASS\|EDGE\|#\)' build/test/probe-*.tsv > $W/u2-collected.txt || true
grep -h 'EDGE' $W/u2-*.antlog build/test/output/TEST-*DiskUsageCapProbeTest* 2>/dev/null | sort -u >> $W/u2-collected.txt || true
wc -l $W/u2-collected.txt
echo UNIT-DONE
