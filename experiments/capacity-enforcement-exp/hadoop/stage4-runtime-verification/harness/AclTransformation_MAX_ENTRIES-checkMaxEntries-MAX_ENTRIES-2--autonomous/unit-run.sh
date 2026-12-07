#!/bin/bash
# Unit tier (B2) for order 33. Runs on pc82. Logs every command and its output.
# Usage: unit-run.sh <run-dir> <harness-dir>
set -u
R=${1:?run dir}; H=${2:?harness dir}
SRC=$R/src; MOD=hadoop-hdfs-project/hadoop-hdfs
T=$SRC/$MOD/src/test/java/org/apache/hadoop/hdfs/server/namenode/TestAclMaxEntriesProbe.java
A=$SRC/$MOD/src/main/java/org/apache/hadoop/hdfs/server/namenode/AclTransformation.java
OUT=$R/unit; mkdir -p $OUT
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:$PATH
LOG=$OUT/unit-run.log
echo $$ > /mydata/s4/DRIVER-jingsong-h33.pid
log() { echo "[$(date '+%F %T %Z')] $*" | tee -a $LOG; }
run() { log "+ $*"; "$@" >> $LOG 2>&1; rc=$?; log "rc=$rc"; [ $rc = 0 ] || { log "STOP: step failed"; exit 1; }; }
try() { log "+ $*"; "$@" >> $LOG 2>&1; rc=$?; log "rc=$rc (surefire counts decide, not rc)"; return 0; }

log "host=$(hostname) java=$(java -version 2>&1 | head -1)"
run cp $H/TestAclMaxEntriesProbe.java $T
run grep -n "MAX_ENTRIES = " $A
cd $SRC
trap 'git -C $SRC checkout -- $A' EXIT   # the copy's AclTransformation.java is always restored
REP=$SRC/$MOD/target/surefire-reports/org.apache.hadoop.hdfs.server.namenode.TestAclMaxEntriesProbe

# Arm 32 (shipped): all three tests.
rm -f $REP*.txt
try mvn -B -o -pl $MOD test -Dtest=TestAclMaxEntriesProbe -DfailIfNoTests=false
[ -f $REP.txt ] || { log "STOP: no surefire report"; exit 1; }
cp $REP-output.txt $OUT/output-max32.txt; cp $REP.txt $OUT/summary-max32.txt
grep -h "Tests run" $OUT/summary-max32.txt | tee -a $LOG

# Arms 16 and 8: patch line 64 in the copy only, u1Sweep only, then restore.
for M in 16 8; do
  run sed -i "64s/MAX_ENTRIES = 32;/MAX_ENTRIES = $M;/" $A
  run grep -n "MAX_ENTRIES = " $A
  run git -C $SRC diff --stat
  rm -f $REP*.txt
  try mvn -B -o -pl $MOD test -Dtest='TestAclMaxEntriesProbe#u1Sweep' -DfailIfNoTests=false -Dprobe.u1only=1
  [ -f $REP.txt ] || { log "STOP: no surefire report"; git -C $SRC checkout -- $A; exit 1; }
  cp $REP-output.txt $OUT/output-max$M.txt; cp $REP.txt $OUT/summary-max$M.txt
  grep -h "Tests run" $OUT/summary-max$M.txt | tee -a $LOG
  if [ $M = 16 ]; then
    # Jar for the cluster tier's step 7b (never installed; copied to the run folder only).
    run mvn -B -o -pl $MOD package -DskipTests -Dmaven.javadoc.skip=true
    run mkdir -p $R/jar16
    run cp $SRC/$MOD/target/hadoop-hdfs-3.4.2.jar $R/jar16/
    run unzip -o -q $R/jar16/hadoop-hdfs-3.4.2.jar org/apache/hadoop/hdfs/server/namenode/AclTransformation.class -d $R/jar16/x
    log "javap MAX_ENTRIES in jar16: $(javap -p -constants -cp $R/jar16/x org.apache.hadoop.hdfs.server.namenode.AclTransformation | grep MAX_ENTRIES)"
  fi
  run git -C $SRC checkout -- $A
  run grep -n "MAX_ENTRIES = " $A
done
grep -h "^READING" $OUT/output-max*.txt > $OUT/readings.txt
log "readings lines: $(wc -l < $OUT/readings.txt)"
run rm -rf $SRC/$MOD/target/test/data
log "done"
