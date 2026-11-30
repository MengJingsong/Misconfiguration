#!/usr/bin/env bash
# o145 unit tier (B2e) on the node. W = run folder, $W/src = build copy (amendment A-1).
# Usage: unit.sh check   -> instrument checks only (rule known-answer, Byteman script type-check)
#        unit.sh run     -> B2e steps 3-5 (static scan, the test, leftover check)
set -uo pipefail
W=${W:-/mydata/jingsong-cass-s4/o145}
MODE=${1:?check|run}
LOG=$W/logs/unit-$MODE.log
exec > >(tee -a "$LOG") 2>&1
run() { echo "+ [$(date +%s%3N)] $*"; "$@"; local rc=$?; echo "  rc=$rc"; return $rc; }
echo "=== unit.sh $MODE start $(date) on $(hostname) $(uname -m)"
cd $W/src
T=test/unit/org/apache/cassandra/cache
if [ "$MODE" = check ]; then
  run cp $W/harness/RcmRuleCheckO145Test.java $T/
  run ant testsome -Dtest.name=org.apache.cassandra.cache.RcmRuleCheckO145Test </dev/null | grep -E 'BUILD|Tests run|junit\]' | tail -20
  run grep -o 'O145 .*' build/test/logs/_jdk11/TEST-org.apache.cassandra.cache.RcmRuleCheckO145Test.log
  BM=$(find $W/src/build -name 'byteman-4.0.20.jar' | head -1); echo "BM=$BM"
  set +u; export CASSANDRA_HOME=$W/src; . $W/src/bin/cassandra.in.sh; set -u
  run java -cp "$BM:$CLASSPATH" org.jboss.byteman.check.TestScript -cp "$CLASSPATH" $W/harness/rcm.btm
  rm -f $T/RcmRuleCheckO145Test.java
  exit 0
fi
# B2e step 3: static reachability check (build/classes = main, stress, fqltool, simulator; not tests)
run bash -c "find build/classes -name '*.class' > $W/classes.txt"; wc -l < $W/classes.txt
run bash -c "xargs -a $W/classes.txt javap -c -p 2>/dev/null > $W/javap.txt"; ls -l $W/javap.txt
for m in 'cache/RefCountedMemory' 'io/util/Memory' 'io/util/SafeMemory'; do
  echo "STATIC $m.copy: $(grep -c "Method org/apache/cassandra/$m.copy:" $W/javap.txt)"
done
grep -n "Method org/apache/cassandra/io/util/SafeMemory.copy:" $W/javap.txt | head -10 > $W/logs/static-safememory-sites.txt
# which classes hold the SafeMemory.copy call sites
awk '/^Compiled from|^(public |final |abstract |class |interface )/{c=$0} /Method org\/apache\/cassandra\/io\/util\/SafeMemory.copy:/{print c}' $W/javap.txt | sort | uniq -c
# B2e step 2/4: the test, verbatim from B2e
run cp $W/harness/RefCountedMemoryCopyO145Test.java $T/
echo "MemAvailable: $(grep MemAvailable /proc/meminfo)  overcommit=$(cat /proc/sys/vm/overcommit_memory)"
MALLOC_MMAP_THRESHOLD_=131072 run ant testsome -Dtest.name=org.apache.cassandra.cache.RefCountedMemoryCopyO145Test </dev/null > $W/logs/unit-ant.log 2>&1
grep -E 'BUILD|Tests run' $W/logs/unit-ant.log
X=build/test/output/TEST-org.apache.cassandra.cache.RefCountedMemoryCopyO145Test.xml
run cp $X $W/logs/
L=build/test/logs/_jdk11/TEST-org.apache.cassandra.cache.RefCountedMemoryCopyO145Test.log; run cp $L $W/logs/
grep -o 'O145 .*' $L | tee $W/logs/unit-O145-lines.txt
grep -E '<testcase|<failure|<error' $X | cut -c1-300
# B2e step 5
echo "LEFTOVER: $(ps -eo pid,cmd | grep -E '[R]efCountedMemoryCopyO145Test' | wc -l)"
echo "=== unit.sh $MODE done $(date)"
