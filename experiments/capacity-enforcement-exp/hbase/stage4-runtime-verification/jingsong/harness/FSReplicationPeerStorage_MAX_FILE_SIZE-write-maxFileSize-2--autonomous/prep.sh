#!/usr/bin/env bash
# Stage-4 step 1 (instruments) for FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize-2--autonomous, before the
# freeze (A1, A6, A7, A12). Runs ON pc75. No reading of the measured quantity is taken here.
# Usage: prep.sh <harness-dir>     log: $R/prep.out
set -uo pipefail
HD=${1:?harness dir}
R=/mydata/jingsong-s4-hbase/FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize-2-run1
S=$R/src
exec > >(tee -a "$R/prep.out") 2>&1
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
unset HADOOP_HOME
echo "== prep start $(date '+%F %T %Z') on $(hostname -s)"; cat /mydata/s4/NODE-LOCK/owner
uname -r; java -version 2>&1 | head -1; mvn -version 2>&1 | head -1
# 1. distribution copy (environment.md §4; A6): never run from the shared one
[ -d "$R/hbase" ] || cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$R/hbase"
"$R/hbase/bin/hbase" version 2>&1 | head -1
md5sum "$R/hbase/lib/hbase-replication-2.6.7.jar" "$R/hbase/lib/hbase-client-2.6.7.jar"
javap -c -p -classpath "$R/hbase/lib/hbase-replication-2.6.7.jar" org.apache.hadoop.hbase.replication.FSReplicationPeerStorage \
  | grep -E 'ldc2_w.*long' | sort | uniq -c
ls "$R/hbase/lib/" | grep -i gson
# 2. PeerSizeProbe (A7) against the distribution's lib/
mkdir -p "$R/client"; cp "$HD/PeerSizeProbe.java" "$R/client/"
javac -nowarn -cp "$R/hbase/lib/*:$R/hbase/lib/client-facing-thirdparty/*" -d "$R/client" "$R/client/PeerSizeProbe.java" 2>&1 | grep -v '^Note:'
ls -la "$R/client"
# 3. unit test classes compile (A1), then the copy is restored to the baseline
cd "$S"
cp "$HD/TestRotateFileCapProbe.java" hbase-client/src/test/java/org/apache/hadoop/hbase/util/
cp "$HD/TestFSPeerStorageCapProbe.java" hbase-replication/src/test/java/org/apache/hadoop/hbase/replication/
mvn -B -pl hbase-client,hbase-replication test-compile -Dhadoop.profile=3.0 > "$R/mvn-test-compile.log" 2>&1; echo "mvn test-compile exit $?"
grep -E "BUILD|ERROR\]" "$R/mvn-test-compile.log" | head -20
ls hbase-client/target/test-classes/org/apache/hadoop/hbase/util/TestRotateFileCapProbe.class \
   hbase-replication/target/test-classes/org/apache/hadoop/hbase/replication/TestFSPeerStorageCapProbe.class
rm hbase-client/src/test/java/org/apache/hadoop/hbase/util/TestRotateFileCapProbe.java \
   hbase-replication/src/test/java/org/apache/hadoop/hbase/replication/TestFSPeerStorageCapProbe.java
git status --short
echo "== java left:"; ps -eo user,pid,comm | awk '$3=="java"'
echo "== prep end $(date '+%F %T %Z')"
