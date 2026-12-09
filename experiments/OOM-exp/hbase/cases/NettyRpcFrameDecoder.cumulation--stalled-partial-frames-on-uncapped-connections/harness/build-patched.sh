#!/bin/bash
# OOM-exp hbase:C10 intervention build (design §2.8): $B/hbase-patched = copy of the base distribution whose
# lib/hbase-server-2.6.7.jar carries NettyRpcFrameDecoder.class recompiled from the pinned source + c10-stall-close.diff.
# Run on the node. Inputs: $B/src/a/NettyRpcFrameDecoder.java (pinned rel/2.6.7 copy), $B/harness/c10-stall-close.diff.
set -eu
B=/mydata/jingsong-oom-hbase/C10
BASE=/mydata/jingsong-s4-hbase/hbase-2.6.7
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
J=$JAVA_HOME/bin
rm -rf $B/src/b $B/src/out $B/hbase-patched
mkdir -p $B/src/b $B/src/out
cp $B/src/a/NettyRpcFrameDecoder.java $B/src/b/
(cd $B/src/b && patch -p0 NettyRpcFrameDecoder.java < $B/harness/c10-stall-close.diff)
sha256sum $B/src/a/NettyRpcFrameDecoder.java $B/src/b/NettyRpcFrameDecoder.java
$J/javac -nowarn -source 8 -target 8 -cp "$BASE/lib/*:$BASE/lib/client-facing-thirdparty/*" -d $B/src/out $B/src/b/NettyRpcFrameDecoder.java
ls -la $B/src/out/org/apache/hadoop/hbase/ipc/
cp -a $BASE $B/hbase-patched
$J/jar uf $B/hbase-patched/lib/hbase-server-2.6.7.jar -C $B/src/out org/apache/hadoop/hbase/ipc/NettyRpcFrameDecoder.class
$J/javap -p -cp $B/hbase-patched/lib/hbase-server-2.6.7.jar org.apache.hadoop.hbase.ipc.NettyRpcFrameDecoder | grep -i c10
echo "base    hbase-server jar sha256 $(sha256sum $BASE/lib/hbase-server-2.6.7.jar | cut -c1-16)"
echo "patched hbase-server jar sha256 $(sha256sum $B/hbase-patched/lib/hbase-server-2.6.7.jar | cut -c1-16)"
