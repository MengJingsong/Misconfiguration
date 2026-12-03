#!/bin/bash
# B2e of case 236 (amended 2026-12-02, AM1/AM2). Logs every command.
set -u
W=/mydata/jingsong-cass-s4/o236; C=$W/cassandra; U=$W/unit
mkdir -p $U; cd $C
exec > >(tee -a $U/unit.sh.log) 2>&1
set -x
date +%s%3N
cp $W/harness/UcsMaxOverlapProbeTest.java test/unit/org/apache/cassandra/db/compaction/
rm -f build/test/output/*UcsMaxOverlapProbeTest* build/test/output/*UnifiedCompactionStrategyTest*
ant testsome -Dtest.name=org.apache.cassandra.db.compaction.UcsMaxOverlapProbeTest -Dtest.methods=probeMaxOverlap </dev/null > $U/unit.log 2>&1
echo "ant exit $?"; grep -E "Tests run|BUILD" $U/unit.log
date +%s%3N
ls build/test/output/ | grep -i UcsMaxOverlap
# AM2: rows from the XML system-out and from logger fragments in unit.log
X=$(ls build/test/output/TEST-*UcsMaxOverlapProbeTest*.xml 2>/dev/null | head -1)
[ -n "$X" ] && cp $X $U/
{ [ -n "$X" ] && grep -h -o 'PROBE .*' $X | sed 's/\s*$//'; } > $U/probe-xml.txt
grep -c 'PROBE ' $U/unit.log
grep -E 'SubstituteLogger|INFO|DEBUG' $U/unit.log | grep -m3 'PROBE' 
echo UNIT-PROBE-DONE
# B2h instrument sanity
ant testsome -Dtest.name=org.apache.cassandra.db.compaction.UnifiedCompactionStrategyTest -Dtest.methods=testGetBucketsSameWUniqueArena </dev/null > $U/sanity.log 2>&1
echo "sanity ant exit $?"; grep -E "Tests run|BUILD" $U/sanity.log
date +%s%3N
echo UNIT-DONE
