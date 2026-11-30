#!/bin/bash
# Unit tier (B2) for order 39. Runs on pc82. Logs every command and its output.
# Usage: unit-run.sh <run-dir> <harness-dir>
set -u
R=${1:?run dir}; H=${2:?harness dir}
SRC=$R/src; MOD=hadoop-hdfs-project/hadoop-hdfs
PKG=org/apache/hadoop/hdfs/server/namenode/snapshot
T=$SRC/$MOD/src/test/java/$PKG/TestSnapshotQuotaRetention.java
OUT=$R/unit; mkdir -p $OUT
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:$PATH
LOG=$OUT/unit-run.log
log() { echo "[$(date '+%F %T %Z')] $*" | tee -a $LOG; }
run() { log "+ $*"; "$@" >> $LOG 2>&1; rc=$?; log "rc=$rc"; [ $rc = 0 ] || { log "STOP: step failed"; exit 1; }; }
try() { log "+ $*"; "$@" >> $LOG 2>&1; rc=$?; log "rc=$rc (surefire counts decide, not rc)"; return 0; }

log "host=$(hostname) java=$(java -version 2>&1 | head -1) mvn=$(mvn -v 2>/dev/null | head -1)"
run git -C /proj/misconfiguration-PG0/git-repos/Misconfiguration rev-parse --short HEAD
log "repo source status (must be empty): [$(git -C /proj/misconfiguration-PG0/git-repos/Misconfiguration status --short systems/hadoop/source | head -3)]"
[ -d $SRC ] || run /proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/capacity-enforcement-exp/hadoop/stage4-runtime-verification/jingsong/copy-source.sh $SRC
run cp $H/TestSnapshotQuotaRetention.java $T
run sha256sum $H/* 
run grep -n "SNAPSHOT_QUOTA_DEFAULT = " $SRC/$MOD/src/main/java/$PKG/DirectorySnapshottableFeature.java
cd $SRC
REP=$SRC/$MOD/target/surefire-reports/org.apache.hadoop.hdfs.server.namenode.snapshot.TestSnapshotQuotaRetention
rm -f $REP*.txt
try mvn -B -o -pl $MOD test -Dtest=TestSnapshotQuotaRetention -DfailIfNoTests=false -DtrimStackTrace=false -Dsurefire.fork.timeout=3600
[ -f $REP.txt ] || { log "STOP: no surefire report"; exit 1; }
cp $REP.txt $OUT/summary.txt
gzip -c $REP-output.txt > $OUT/output.txt.gz
grep -h "^READING" $REP-output.txt > $OUT/readings.txt
grep -h "Tests run" $OUT/summary.txt | tee -a $LOG
log "readings lines: $(wc -l < $OUT/readings.txt)"
run rm -rf $SRC/$MOD/target/test/data
log "done"
