#!/bin/bash
# run 2, unit tier: B2a (A1) build, B2e steps 2-5 (with D1). Written by the run-2 session.
B=/mydata/jingsong-cass-s4/o205-run2; U=$B/c509-unit; L=$B/logs
exec > $L/unit-r2.log 2>&1
date -Is; java -version 2>&1 | head -1
test -d $U || cp -a /mydata/s4/cassandra-base $U
cd $U
cp $B/TermSizeCapProbeTest.java test/unit/org/apache/cassandra/index/sai/
sha256sum test/unit/org/apache/cassandra/index/sai/TermSizeCapProbeTest.java
timeout 1800 ant build-test </dev/null > $L/build-test.log 2>&1; echo "build-test rc=$?"; tail -2 $L/build-test.log
for i in 1 2 3; do
  rm -rf build/test/output build/test/logs
  date -Is
  timeout 2400 ant testsome -Dtest.name=org.apache.cassandra.index.sai.TermSizeCapProbeTest </dev/null > $L/testsome-$i.log 2>&1; echo "rep$i rc=$?"
  grep -E 'Tests run' $L/testsome-$i.log | tail -1
  find build/test/logs -name '*.log' | xargs grep -h 'too large and cannot be indexed' 2>/dev/null | wc -l | sed "s/^/rep$i refusal_lines=/"
  find build/test/logs -name '*.log' | xargs grep -h 'too large and cannot be indexed' 2>/dev/null | head -3 | cut -c1-250
done
date -Is; echo UNIT-R2-DONE
