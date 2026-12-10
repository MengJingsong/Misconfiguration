#!/bin/bash
# o102 C-patch jar (A6): StoreFileListFile.java:90 MAX_FILE_SIZE -> Integer.MAX_VALUE in a second case copy; package only (no install).
set -uo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64; unset HADOOP_HOME
RUN=/mydata/jingsong-s4-hbase/StoreFileListFile_MAX_FILE_SIZE-load-MAX_FILE_SIZE-run1
cd "$RUN/src-patched" || exit 1
F=hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/storefiletracker/StoreFileListFile.java
sed -i '90s/private static final int MAX_FILE_SIZE = 16 \* 1024 \* 1024;/private static final int MAX_FILE_SIZE = Integer.MAX_VALUE;/' "$F"
git diff | tee "$RUN/patched.diff"
mvn -B -pl hbase-server package -DskipTests -Dmaven.test.skip=true -Dhadoop.profile=3.0 > "$RUN/build-patched.log" 2>&1
echo "mvn exit $?"; grep -E "BUILD|ERROR" "$RUN/build-patched.log" | tail -3
ls -la hbase-server/target/hbase-server-2.6.7.jar
