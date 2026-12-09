#!/bin/bash
# B6 intervention build (design §2.6): compile the patched RSRpcServices.java outside Maven against $H/lib/* (+ lib/client-facing-thirdparty/* for slf4j and yetus annotations), then
# jar uf the hbase-server jar of a separate copy of the distribution (dist-patched). The base copy is never edited.
set -e
B=/mydata/jingsong-oom-hbase/B6; J8=/usr/lib/jvm/java-8-openjdk-amd64
BASE=/mydata/jingsong-s4-hbase/hbase-2.6.7
rm -rf $B/dist-patched $B/patch-build; mkdir -p $B/patch-build/out
cp -a $BASE $B/dist-patched
cp $B/harness/RSRpcServices.java $B/patch-build/
cd $B/patch-build
$J8/bin/javac -nowarn -source 8 -target 8 -cp "$BASE/lib/*:$BASE/lib/client-facing-thirdparty/*" -d out RSRpcServices.java 2>&1 | tail -5
ls out/org/apache/hadoop/hbase/regionserver/ | grep '^RSRpcServices' > classes.txt
cd out
$J8/bin/jar uf $B/dist-patched/lib/hbase-server-2.6.7.jar $(sed 's#^#org/apache/hadoop/hbase/regionserver/#' ../classes.txt)
cd ..
sha256sum $BASE/lib/hbase-server-2.6.7.jar $B/dist-patched/lib/hbase-server-2.6.7.jar > jar-sha256.txt
echo "classes replaced: $(wc -l < classes.txt)"; cat jar-sha256.txt
