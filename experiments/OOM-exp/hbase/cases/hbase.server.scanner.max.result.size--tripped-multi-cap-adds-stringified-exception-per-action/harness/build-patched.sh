#!/bin/bash
# B9 patched builds (design §2.6): compile a patched RSRpcServices.java outside Maven against $BASE/lib/* (+
# lib/client-facing-thirdparty/*), then jar uf the hbase-server jar of a separate copy of the distribution. The base copy
# is never edited. Usage: build-patched.sh patched|diagb   (sources: harness/src-<variant>/RSRpcServices.java, made by
# applying intervention.diff / diag-b.diff to rel/2.6.7). Records jar sha256 and javap counts of buildException calls
# inside doNonAtomicRegionMutation (base 2, patched builds 1).
set -e
V=$1; B=/mydata/jingsong-oom-hbase/B9; J8=/usr/lib/jvm/java-8-openjdk-amd64
BASE=/mydata/jingsong-s4-hbase/hbase-2.6.7
D=$B/dist-$V; PB=$B/patch-build-$V
rm -rf "${D:?}" "${PB:?}"; mkdir -p $PB/out
cp -a $BASE $D
cp $B/harness/src-$V/RSRpcServices.java $PB/   # node only (not in the repo): rel/2.6.7 + intervention.diff / diag-b.diff
cd $PB
$J8/bin/javac -nowarn -source 8 -target 8 -cp "$BASE/lib/*:$BASE/lib/client-facing-thirdparty/*" -d out RSRpcServices.java 2>&1 | tail -5
ls out/org/apache/hadoop/hbase/regionserver/ | grep '^RSRpcServices' > classes.txt
cd out
$J8/bin/jar uf $D/lib/hbase-server-2.6.7.jar $(sed 's#^#org/apache/hadoop/hbase/regionserver/#' ../classes.txt)
cd ..
sha256sum $BASE/lib/hbase-server-2.6.7.jar $D/lib/hbase-server-2.6.7.jar > jar-sha256.txt
cnt() { $J8/bin/javap -c -p -cp "$1" org.apache.hadoop.hbase.regionserver.RSRpcServices | awk '/doNonAtomicRegionMutation\(/{f=1} f&&/^$/{f=0} f' | grep -c 'ResponseConverter.buildException'; }
echo "javap buildException calls in doNonAtomicRegionMutation: base $(cnt $BASE/lib/hbase-server-2.6.7.jar) $V $(cnt $D/lib/hbase-server-2.6.7.jar)" >> jar-sha256.txt
echo "classes replaced: $(wc -l < classes.txt)"; cat jar-sha256.txt
