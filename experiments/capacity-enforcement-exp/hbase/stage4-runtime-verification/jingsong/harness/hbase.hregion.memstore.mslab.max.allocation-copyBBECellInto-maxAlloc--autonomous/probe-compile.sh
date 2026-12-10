#!/usr/bin/env bash
# recompile only the probe class into the case copy's test-classes (javac, same classpath)
set -euo pipefail
RUN=/mydata/jingsong-s4-hbase/hbase.hregion.memstore.mslab.max.allocation-copyBBECellInto-maxAlloc-run1
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:$PATH
cd "$RUN/src"
cp "$RUN/harness/MslabMaxAllocProbe.java" hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/
javac -nowarn -d hbase-server/target/test-classes -cp "hbase-server/target/test-classes:hbase-server/target/classes:$(cat "$RUN/cp.txt")" hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/MslabMaxAllocProbe.java
sha256sum hbase-server/target/test-classes/org/apache/hadoop/hbase/regionserver/MslabMaxAllocProbe.class "$RUN/harness/MslabMaxAllocProbe.java"
