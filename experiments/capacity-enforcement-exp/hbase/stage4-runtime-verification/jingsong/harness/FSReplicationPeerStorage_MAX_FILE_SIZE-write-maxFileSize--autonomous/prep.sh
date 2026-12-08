#!/usr/bin/env bash
# Stage-4 instrument preparation and checks (step 1, before the freeze; A1, A6) for
# FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize--autonomous. Runs ON pc75. No readings are taken here.
# Usage: prep.sh <harness-dir>     log: $R/prep.out
set -uo pipefail
HD=${1:?harness dir}
R=/mydata/jingsong-s4-hbase/FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize-run1
S=$R/src
exec > >(tee -a "$R/prep.out") 2>&1
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
unset HADOOP_HOME
echo "== prep start $(date '+%F %T %Z') on $(hostname -s)"; cat /mydata/s4/NODE-LOCK/owner
# 1. distribution copies (environment.md §4): shipped constant, and the 4 MiB arm
for d in hbase hbase4m; do
  [ -d "$R/$d" ] || cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$R/$d"
done
"$R/hbase/bin/hbase" version 2>&1 | head -1
# 2. patched hbase-replication jar for the 4 MiB arm (B3b optional knob, made mandatory by A6): package only, never install
cd "$S"
F=hbase-replication/src/main/java/org/apache/hadoop/hbase/replication/FSReplicationPeerStorage.java
sed -i 's/MAX_FILE_SIZE = 16 \* 1024 \* 1024/MAX_FILE_SIZE = 4 * 1024 * 1024/' "$F"
git diff -- "$F"
mvn -B -pl hbase-replication package -DskipTests -Dhadoop.profile=3.0 > "$R/mvn-package-4m.log" 2>&1; echo "mvn package exit $?"
grep -E "BUILD|ERROR\]" "$R/mvn-package-4m.log" | head
cp hbase-replication/target/hbase-replication-2.6.7.jar "$R/hbase-replication-4m.jar"
git checkout -- "$F"; rm -rf hbase-replication/target
echo "source restored:"; git status --short; git diff --stat rel/2.6.7
cp "$R/hbase-replication-4m.jar" "$R/hbase4m/lib/hbase-replication-2.6.7.jar"
md5sum "$R/hbase/lib/hbase-replication-2.6.7.jar" "$R/hbase4m/lib/hbase-replication-2.6.7.jar"
for d in hbase hbase4m; do
  echo "$d:"; javap -c -p -classpath "$R/$d/lib/hbase-replication-2.6.7.jar" \
    org.apache.hadoop.hbase.replication.FSReplicationPeerStorage | grep -E 'ldc2_w.*long' | sort | uniq -c
done
# 3. compile checks: unit tests (test-compile) and PeerPad against the distribution's lib/
cp "$HD/TestRotateFileCap.java" hbase-client/src/test/java/org/apache/hadoop/hbase/util/
cp "$HD/TestFSPeerStorageCap.java" hbase-replication/src/test/java/org/apache/hadoop/hbase/replication/
mvn -B -pl hbase-client,hbase-replication test-compile -Dhadoop.profile=3.0 > "$R/mvn-test-compile.log" 2>&1; echo "mvn test-compile exit $?"
grep -E "BUILD|ERROR\]" "$R/mvn-test-compile.log" | head -20
rm -rf hbase-replication/target   # the unit run recompiles from the restored source
mkdir -p "$R/pp-check"
javac -nowarn -cp "$R/hbase/lib/*:$R/hbase/lib/client-facing-thirdparty/*" -d "$R/pp-check" "$HD/PeerPad.java" 2>&1 | grep -v '^Note:'
ls "$R/pp-check"
echo "== java left:"; ps -eo user,pid,comm | awk '$3=="java"'
echo "== prep end $(date '+%F %T %Z')"
