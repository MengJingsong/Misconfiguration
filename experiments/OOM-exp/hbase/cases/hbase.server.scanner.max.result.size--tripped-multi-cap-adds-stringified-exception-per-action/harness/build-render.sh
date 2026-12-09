#!/bin/bash
# B9 amendment A1: diagnostic patch R (diag-r.diff: MonitoredRPCHandlerImpl.generateCallInfoMap no longer renders the
# in-flight RPC param with protobuf TextFormat; it records the class name) compiled outside Maven against the base lib and
# added with jar uf to a copy of a given distribution. Usage: build-render.sh <src dist dir> <dest dist dir>
set -e
SRC=$1; D=$2; B=/mydata/jingsong-oom-hbase/B9; J8=/usr/lib/jvm/java-8-openjdk-amd64
BASE=/mydata/jingsong-s4-hbase/hbase-2.6.7; PB=$B/patch-build-render
rm -rf "${D:?}" "${PB:?}"; mkdir -p $PB/out
cp -a $SRC $D
cp $B/harness/src-render/MonitoredRPCHandlerImpl.java $PB/
cd $PB
$J8/bin/javac -nowarn -source 8 -target 8 -cp "$BASE/lib/*:$BASE/lib/client-facing-thirdparty/*" -d out MonitoredRPCHandlerImpl.java 2>&1 | tail -5
ls out/org/apache/hadoop/hbase/monitoring/ > classes.txt
cd out; $J8/bin/jar uf $D/lib/hbase-server-2.6.7.jar $(sed 's#^#org/apache/hadoop/hbase/monitoring/#' ../classes.txt); cd ..
echo "$D: classes replaced $(wc -l < classes.txt): $(tr '\n' ' ' < classes.txt)"
sha256sum $SRC/lib/hbase-server-2.6.7.jar $D/lib/hbase-server-2.6.7.jar
