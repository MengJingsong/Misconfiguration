#!/usr/bin/env bash
# Stage-4 unit tier (B2e as amended, A1) for FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize--autonomous.
# Runs ON pc75 from the per-case source copy. Usage: unit-run.sh <harness-dir>   (log: $R/unit/unit-run.out)
set -uo pipefail
HD=${1:?harness dir}
R=/mydata/jingsong-s4-hbase/FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize-run1
S=$R/src
U=$R/unit
mkdir -p "$U"
exec > >(tee -a "$U/unit-run.out") 2>&1
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
unset HADOOP_HOME
echo "== unit-run start $(date '+%F %T %Z') on $(hostname -s)"
cat /mydata/s4/NODE-LOCK/owner
java -version 2>&1; mvn -version 2>&1 | head -1
cd "$S"
echo "== git status of the copy before adding the tests"; git status --short | head
cp "$HD/TestRotateFileCap.java" hbase-client/src/test/java/org/apache/hadoop/hbase/util/
cp "$HD/TestFSPeerStorageCap.java" hbase-replication/src/test/java/org/apache/hadoop/hbase/replication/
md5sum hbase-client/src/test/java/org/apache/hadoop/hbase/util/TestRotateFileCap.java \
  hbase-replication/src/test/java/org/apache/hadoop/hbase/replication/TestFSPeerStorageCap.java
git diff --stat rel/2.6.7 -- . ; git status --short
for spec in "hbase-client TestRotateFileCap" "hbase-replication TestFSPeerStorageCap"; do
  set -- $spec
  echo "== mvn $1 -Dtest=$2 $(date '+%T')"
  mvn -B -pl "$1" test -Dtest="$2" -Dhadoop.profile=3.0 -DfailIfNoTests=false \
      -Dsurefire.failIfNoSpecifiedTests=false > "$U/mvn-$2.log" 2>&1
  echo "mvn exit $? (not used; surefire counts below)"
  grep -E "Tests run:|BUILD|ERROR\]" "$U/mvn-$2.log" | head -20
  f=$(ls "$S/$1/target/surefire-reports/"*"$2-output.txt" 2>/dev/null | head -1)
  echo "output file: ${f:-none}"
  if [ -n "$f" ]; then cp "$f" "$U/$2-output.txt"; else grep -aE "^(CAP-|ROW|WARMUP|PEER)" "$U/mvn-$2.log" > "$U/$2-output.txt"; fi
  cp "$S/$1/target/surefire-reports/"*"$2.txt" "$U/" 2>/dev/null
  grep -aE "^(CAP-|ROW|WARMUP|PEER)" "$U/$2-output.txt" > "$U/rows-$2.txt"
  wc -l "$U/rows-$2.txt"
done
echo "== java left:"; ps -eo user,pid,comm | awk '$3=="java"'
echo "== unit-run end $(date '+%F %T %Z')"
