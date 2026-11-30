#!/bin/bash
# Order 137 stage 4, unit tier (B2e with S4-A1, S4-A2, S4-A6, S4-A8). Runs on pc91. W=/mydata/jingsong-cass-s4/o137
set -u
W=/mydata/jingsong-cass-s4/o137
S=$W/src
OUT=$W/run1/unit
mkdir -p $OUT
exec > >(tee -a $OUT/run-unit.log) 2>&1
log() { echo "[$(date -u +%FT%T.%3NZ) $(date +%s%3N)] $*"; }
run() { log "+ $*"; "$@"; local rc=$?; log "rc=$rc"; return $rc; }
log "node $(hostname) $(uname -m) $(uname -r)"; java -version 2>&1 | head -1; ant -version
if [ ! -d $S ]; then run cp -a /mydata/s4/cassandra-base $S || exit 1; fi
log "md5 check of key files against the repository source"
(cd $S && md5sum -c $W/harness/src-md5-repo.txt) || { log "md5 MISMATCH"; exit 1; }
run cp $W/harness/QueueCapO137Test.java $S/test/unit/org/apache/cassandra/metrics/QueueCapO137Test.java || exit 1
md5sum $W/harness/QueueCapO137Test.java $S/test/unit/org/apache/cassandra/metrics/QueueCapO137Test.java
cd $S || exit 1
run ant build-test </dev/null > $OUT/build-test.log 2>&1
tail -3 $OUT/build-test.log
grep -q "BUILD SUCCESSFUL" $OUT/build-test.log || { log "build-test FAILED"; exit 1; }
for k in 1 2 3; do
  R=$OUT/rep$k; mkdir -p $R
  rm -f $S/build/test/output/TEST-org.apache.cassandra.metrics.QueueCapO137Test* 2>/dev/null
  find $S/build/test/logs -name 'TEST-org.apache.cassandra.metrics.QueueCapO137Test*' -delete 2>/dev/null
  ( for i in $(seq 1 180); do
      L=$(ps -u $(id -un) -o pid=,args= | awk '/JUnitTestRunner/ && /QueueCapO137Test/ && !/awk/')
      if [ -n "$L" ]; then echo "$L" > $R/test-jvm-cmdline.txt; break; fi; sleep 1; done ) &
  PSW=$!
  log "repeat $k start"
  run ant testsome -Dtest.name=org.apache.cassandra.metrics.QueueCapO137Test -Dtest.jvm.args="-Xms1024m" </dev/null > $R/unit.log 2>&1
  kill $PSW 2>/dev/null; wait $PSW 2>/dev/null
  cp $S/build/test/output/TEST-org.apache.cassandra.metrics.QueueCapO137Test* $R/ 2>/dev/null
  find $S/build/test/logs -name 'TEST-org.apache.cassandra.metrics.QueueCapO137Test*' -exec cp {} $R/ \; 2>/dev/null
  ls -la $R
  grep -h "BUILD\|Tests run\|Testcase" $R/unit.log | tail -5
  grep -h -o 'O137[AB] [^<]*' $R/unit.log $R/TEST-* 2>/dev/null | sort -u > $R/o137-lines-all.txt
  grep -h -o 'O137[AB] [^<]*' $R/TEST-*.log 2>/dev/null > $R/o137-lines-testlog.txt
  wc -l $R/o137-lines-all.txt $R/o137-lines-testlog.txt
  cat $R/o137-lines-testlog.txt
  log "repeat $k end"
done
L=$(ps -u $(id -un) -o pid=,args= | awk '/QueueCapO137Test|JUnitTestRunner/ && !/awk/'); log "leftover test JVMs: ${L:-none}"
log "unit done"
