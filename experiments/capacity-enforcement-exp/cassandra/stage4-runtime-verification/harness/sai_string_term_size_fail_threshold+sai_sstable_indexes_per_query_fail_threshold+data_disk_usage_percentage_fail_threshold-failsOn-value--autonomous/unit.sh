#!/bin/bash
# o207 unit tier (case B2e + S4-A1(a)(b), S4-A2, S4-A3). Runs ON ms0625. Usage: unit.sh check | run
set -u
W=/mydata/jingsong-cass-s4/o207-r2; SRC=$W/cassandra; H=$W/harness; OUT=$W/run1/unit; mkdir -p $OUT
exec > >(tee -a $OUT/unit.log) 2>&1
run() { echo "+ [$(date +%s%3N)] $*"; eval "$@"; rc=$?; echo "  rc=$rc"; return $rc; }
T=org.apache.cassandra.db.guardrails.CapacitySetVerifyTest
D=$SRC/test/unit/org/apache/cassandra/db/guardrails
echo "== unit.sh $1 host $(hostname) $(uname -m) $(date)"
cd $SRC || exit 1
run "cp $H/CapacitySetVerifyTest.java $D/"
run "sha256sum $D/CapacitySetVerifyTest.java $H/CapacitySetVerifyTest.java"
if [ "$1" = check ]; then
  # instrument check: the class compiles against the built main and test classes
  rm -rf /tmp/o207-javac && mkdir -p /tmp/o207-javac
  run "javac -nowarn -cp 'build/classes/main:build/test/classes:build/lib/jars/*:build/test/lib/jars/*:lib/*' -d /tmp/o207-javac $D/CapacitySetVerifyTest.java 2>&1 | tail -5; ls /tmp/o207-javac/org/apache/cassandra/db/guardrails/"
  rm -rf /tmp/o207-javac
  exit 0
fi
run "df -h /mydata; free -g | head -2"
for m in p1TermSize p2IndexesPerQuery p3DiskUsage; do
  run "rm -rf build/test/cassandra"   # fresh test data per method
  run "ant -Dno-checkstyle=true -Dtest.timeout=3600000 testsome -Dtest.name=$T -Dtest.methods=$m </dev/null > $OUT/ant-$m.log 2>&1"
  run "tail -20 $OUT/ant-$m.log"
  run "ls -l build/test/output/ | grep CapacitySetVerifyTest"
  grep -h 'VERIFY,' build/test/output/TEST-$T*$m*.xml > $OUT/xml-$m.csv 2>/dev/null
  python3 -I $H/extract.py $OUT/ant-$m.log > $OUT/unit-$m.csv
  run "wc -l $OUT/xml-$m.csv $OUT/unit-$m.csv"
  cp build/test/output/TEST-$T*$m*.xml $OUT/ 2>/dev/null
  run "du -sh build/test/cassandra 2>/dev/null"
  run "ps -eo pid,cmd | awk '/[C]apacitySetVerifyTest/ {print}'"
done
run "rm -rf build/test/cassandra"
echo "== unit.sh done $(date)"
