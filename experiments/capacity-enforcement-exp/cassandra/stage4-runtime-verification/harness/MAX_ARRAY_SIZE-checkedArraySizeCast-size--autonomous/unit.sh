#!/bin/bash
# Unit tier (B2e) for o173, run on the node. Logs every command.
set -u
O=/mydata/jingsong-cass-s4/o173; W=$O/u; H=$O/harness
exec > >(tee -a $O/unit-driver.log) 2>&1
run(){ echo "+ [$(date +%s%3N)] $*"; eval "$@"; rc=$?; echo "  rc=$rc"; return $rc; }
run "mkdir -p $W/probe-src/org/apache/cassandra/io/util $W/probe $W/patch-src/org/apache/cassandra/io/util $W/patched"
run "cp -a /mydata/s4/cassandra-base $W/src" || exit 1
run "cd $W/src && ant jar </dev/null > $W/ant-jar.log 2>&1; tail -3 $W/ant-jar.log" || exit 1
grep -q "BUILD SUCCESSFUL" $W/ant-jar.log || { echo "STOP: ant jar failed"; exit 1; }
cd $W
export JOPTS="$(grep -E '^--add-(exports|opens)' $W/src/conf/jvm11-clients.options | tr '\n' ' ')"
export CP="$W/probe:$W/src/build/classes/main:$W/src/lib/*"
echo "JOPTS=$JOPTS"
run "cp $H/org/apache/cassandra/io/util/DobCapProbe.java $W/probe-src/org/apache/cassandra/io/util/ && cp $H/JfrDob.java $W/probe-src/"
run "javac -cp \"$W/src/build/classes/main:$W/src/lib/*\" -d $W/probe $W/probe-src/org/apache/cassandra/io/util/DobCapProbe.java" || exit 1
# patched constant
run "cp $W/src/src/java/org/apache/cassandra/io/util/DataOutputBuffer.java $W/patch-src/org/apache/cassandra/io/util/"
run "sed -i 's/Integer.MAX_VALUE - 8;/256 * 1024 * 1024 - 8;/' $W/patch-src/org/apache/cassandra/io/util/DataOutputBuffer.java"
run "diff $W/src/src/java/org/apache/cassandra/io/util/DataOutputBuffer.java $W/patch-src/org/apache/cassandra/io/util/DataOutputBuffer.java"
run "javac -cp \"$W/src/build/classes/main:$W/src/lib/*\" -d $W/patched $W/patch-src/org/apache/cassandra/io/util/DataOutputBuffer.java" || exit 1
run "ls $W/patched/org/apache/cassandra/io/util/"
run "javap -cp $W/patched -constants -p org.apache.cassandra.io.util.DataOutputBuffer | grep MAX_ARRAY_SIZE"
J="java -Xms10g -Xmx10g -XX:+UseG1GC -XX:MaxDirectMemorySize=6g $JOPTS"
# instrument check (known answer) for JfrDob, not part of B2e
run "cp $H/org/apache/cassandra/io/util/JfrKnownAnswer.java $W/probe-src/org/apache/cassandra/io/util/ && mkdir -p $W/check && javac -cp \"$W/src/build/classes/main:$W/src/lib/*\" -d $W/check $W/probe-src/org/apache/cassandra/io/util/JfrKnownAnswer.java" || exit 1
run "java -Xmx1g $JOPTS -XX:StartFlightRecording=settings=profile,filename=$W/check.jfr -cp \"$W/check:$W/src/build/classes/main:$W/src/lib/*\" org.apache.cassandra.io.util.JfrKnownAnswer > $W/check.log 2>&1; grep -v '^\\[' $W/check.log | tail -3"
run "java $W/probe-src/JfrDob.java $W/check.jfr | tail -4 | tee -a $W/check.log"
run "$J -XX:StartFlightRecording=settings=profile,filename=$W/u1.jfr -cp \"$CP\" org.apache.cassandra.io.util.DobCapProbe heap > $W/u1.log 2>&1; cat $W/u1.log"
run "java $W/probe-src/JfrDob.java $W/u1.jfr | tail -3 | tee -a $W/u1.log"
run "$J -cp \"$CP\" org.apache.cassandra.io.util.DobCapProbe direct > $W/u2.log 2>&1; cat $W/u2.log"
run "$J -Dcassandra.DOB_DOUBLING_THRESHOLD_MB=4096 -cp \"$CP\" org.apache.cassandra.io.util.DobCapProbe heap > $W/u3.log 2>&1; cat $W/u3.log"
run "$J -XX:StartFlightRecording=settings=profile,filename=$W/u4.jfr -cp \"$W/patched:$CP\" org.apache.cassandra.io.util.DobCapProbe heap > $W/u4.log 2>&1; cat $W/u4.log"
run "java $W/probe-src/JfrDob.java $W/u4.jfr | tail -3 | tee -a $W/u4.log"
run "$J -cp \"$W/patched:$CP\" org.apache.cassandra.io.util.DobCapProbe direct > $W/u5.log 2>&1; cat $W/u5.log"
run "pgrep -f DobCapProbe || echo 'no probe JVM left'"
echo "UNIT_DONE $(date +%s%3N)"
