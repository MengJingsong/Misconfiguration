#!/bin/bash
# OOM-exp hbase:U12 intervention build (design §2.8): $B/hbase-patched = copy of the base distribution whose
# lib/hbase-server-2.6.7.jar carries NettyRpcServerPreambleHandler.class recompiled from the pinned source + u12-sasl-cap.diff
# (pre-auth SASL frame limit Integer.MAX_VALUE -> rpcServer.maxRequestSize). Run on the node. Inputs:
# $B/src/a/NettyRpcServerPreambleHandler.java (= rel/2.6.7, sha256 763a7f99b585bb3f...; copied from ~/hbase-2.6.7 on the
# session node), $HS/u12-sasl-cap.diff.
set -eu
B=${B:-/mydata/jingsong-oom-hbase/U12}
HS=$(cd "$(dirname "$0")" && pwd)
BASE=/mydata/jingsong-s4-hbase/hbase-2.6.7
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
J=$JAVA_HOME/bin
C=org/apache/hadoop/hbase/ipc
rm -rf $B/src/b $B/src/out $B/hbase-patched
mkdir -p $B/src/b $B/src/out
sha256sum $B/src/a/NettyRpcServerPreambleHandler.java | grep -q '^763a7f99b585bb3f443cfe45517ce0ab27912f6d418e4eec19c28389b4c9ea97' \
  || { echo "pinned source sha256 mismatch"; exit 1; }
cp $B/src/a/NettyRpcServerPreambleHandler.java $B/src/b/
(cd $B/src/b && patch -p0 NettyRpcServerPreambleHandler.java < $HS/u12-sasl-cap.diff)
sha256sum $B/src/a/NettyRpcServerPreambleHandler.java $B/src/b/NettyRpcServerPreambleHandler.java
$J/javac -nowarn -source 8 -target 8 -cp "$BASE/lib/*:$BASE/lib/client-facing-thirdparty/*" -d $B/src/out $B/src/b/NettyRpcServerPreambleHandler.java
ls -la $B/src/out/$C/
cp -a $BASE $B/hbase-patched
(cd $B/src/out && $J/jar uf $B/hbase-patched/lib/hbase-server-2.6.7.jar $C/NettyRpcServerPreambleHandler*.class)
echo "check (expect getfield maxRequestSize before LengthFieldBasedFrameDecoder.<init>):"
$J/javap -c -p -cp $B/hbase-patched/lib/hbase-server-2.6.7.jar $C/NettyRpcServerPreambleHandler | grep -E 'maxRequestSize|LengthFieldBasedFrameDecoder."<init>"|ldc.*2147483647' 
echo "base    hbase-server jar sha256 $(sha256sum $BASE/lib/hbase-server-2.6.7.jar | cut -c1-16)"
echo "patched hbase-server jar sha256 $(sha256sum $B/hbase-patched/lib/hbase-server-2.6.7.jar | cut -c1-16)"
