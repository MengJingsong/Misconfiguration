#!/usr/bin/env bash
# Step 1 (instruments): B2a and B3a builds, probe compile, ablation and Byteman checks. Logs every command.
set -uo pipefail
export WORK=/mydata/jingsong-cass-s4/o64/work
H=/mydata/jingsong-cass-s4/o64/harness
L=/mydata/jingsong-cass-s4/o64/run1/build; mkdir -p $L
exec > >(tee -a $L/build.log) 2>&1
run() { echo "+ [$(date -u +%FT%TZ)] $*"; "$@"; rc=$?; echo "  rc=$rc"; [ $rc -eq 0 ] || { echo "BUILD-STEP-FAILED: $*"; exit 1; }; }
cp $H/QueueProbe.java $WORK/probe/; cp $H/s3probe.yaml $H/slow-diskwriter.btm $H/slow-diskwriter-10s.btm $WORK/
run sed -i 's/newBlockingQueue(0);/newBlockingQueue();/' $WORK/c509-unbounded/src/java/org/apache/cassandra/io/sstable/SSTableSimpleUnsortedWriter.java
echo "+ grep -n newBlockingQueue (unbounded)"; grep -n 'newBlockingQueue' $WORK/c509-unbounded/src/java/org/apache/cassandra/io/sstable/SSTableSimpleUnsortedWriter.java
echo "+ grep -n newBlockingQueue (stock)"; grep -n 'newBlockingQueue' $WORK/c509/src/java/org/apache/cassandra/io/sstable/SSTableSimpleUnsortedWriter.java
cd $WORK/c509 && run ant -Dno-checkstyle=true jar </dev/null
cd $WORK/c509-unbounded && run ant -Dno-checkstyle=true jar </dev/null
cd $WORK/c509 && run ant -Dno-checkstyle=true stress-build build-test </dev/null
cd $WORK/c509-unbounded && run ant -Dno-checkstyle=true stress-build </dev/null
cd $WORK
for c in c509 c509-unbounded; do
  echo "== $c: javap of the queue construction (classes dir and jar)"
  javap -c -p -cp $WORK/$c/build/classes/main org.apache.cassandra.io.sstable.SSTableSimpleUnsortedWriter | grep -B2 'newBlockingQueue'
  javap -c -p -cp $(ls $WORK/$c/build/apache-cassandra-*.jar | grep -v -e sources -e javadoc) org.apache.cassandra.io.sstable.SSTableSimpleUnsortedWriter | grep -B2 'newBlockingQueue'
  ls -l $WORK/$c/build/apache-cassandra-*.jar
done
cp_of() { echo "$1/build/classes/main:$1/build/lib/jars/*:$1/lib/*"; }
run javac -cp "$(cp_of $WORK/c509)" -d $WORK/probe-classes $WORK/probe/QueueProbe.java
ls -l $WORK/probe-classes
BYTEMAN=$WORK/c509/build/lib/jars/byteman-4.0.20.jar; ls -l $BYTEMAN
echo "+ Byteman TestScript parse/type check"
for r in slow-diskwriter.btm slow-diskwriter-10s.btm; do
  java -cp "$BYTEMAN:$(cp_of $WORK/c509)" org.jboss.byteman.check.TestScript $WORK/$r 2>&1 | tail -8
done
echo "+ JOPTS"; grep -h '^-' $WORK/c509/conf/jvm-clients.options $WORK/c509/conf/jvm11-clients.options | tr '\n' ' '; echo
df -h /mydata
echo BUILD-DONE
