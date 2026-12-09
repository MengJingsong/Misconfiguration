#!/bin/bash
# hbase:B11 intervention I-1 (design §2.8): a separate copy of the distribution whose lib/hbase-server-2.6.7.jar has the
# MonitoredRPCHandlerImpl*.class files compiled from the pinned source + I-1.diff (JDK 8 javac, -source/-target 8,
# against the distribution's own internal classpath), then `jar uf`. The shared base copy is never edited.
# Input: $B/i1-src/MonitoredRPCHandlerImpl.java (patched). Output: $B/dist-i1 (+ sha256 lines on stdout).
set -eu
B=/mydata/jingsong-oom-hbase/B11
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:/usr/bin:/bin
unset HADOOP_HOME
BASE=/mydata/jingsong-s4-hbase/hbase-2.6.7
rm -rf $B/dist-i1 $B/i1-out; mkdir -p $B/i1-out
cp -a $BASE $B/dist-i1
CP=$(HBASE_CONF_DIR=$B/dist-i1/conf $B/dist-i1/bin/hbase --internal-classpath classpath)
javac -source 8 -target 8 -nowarn -proc:none -cp "$CP" -d $B/i1-out $B/i1-src/MonitoredRPCHandlerImpl.java
ls -la $B/i1-out/org/apache/hadoop/hbase/monitoring/
(cd $B/i1-out && jar uf $B/dist-i1/lib/hbase-server-2.6.7.jar org/apache/hadoop/hbase/monitoring/MonitoredRPCHandlerImpl*.class)
echo "base jar: $(sha256sum $BASE/lib/hbase-server-2.6.7.jar)"
echo "i1 jar:   $(sha256sum $B/dist-i1/lib/hbase-server-2.6.7.jar)"
echo "patched source: $(sha256sum $B/i1-src/MonitoredRPCHandlerImpl.java)"
unzip -l $B/dist-i1/lib/hbase-server-2.6.7.jar | grep 'monitoring/MonitoredRPCHandlerImpl'
javap -c -p -classpath $B/dist-i1/lib/hbase-server-2.6.7.jar org.apache.hadoop.hbase.monitoring.MonitoredRPCHandlerImpl | grep -n -A3 'getClass' | head -8
