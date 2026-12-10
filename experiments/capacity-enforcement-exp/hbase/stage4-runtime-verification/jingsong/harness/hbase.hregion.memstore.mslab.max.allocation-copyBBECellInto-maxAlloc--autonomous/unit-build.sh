#!/usr/bin/env bash
# Unit tier build (A1): put the probe into the case copy and compile hbase-server main+test classes from the pinned
# source (Maven online, no install, no -am), then write the test classpath. Run on pc75.
set -euo pipefail
RUN=/mydata/jingsong-s4-hbase/hbase.hregion.memstore.mslab.max.allocation-copyBBECellInto-maxAlloc-run1
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:$PATH
unset HADOOP_HOME
cd "$RUN/src"
cp "$RUN/harness/MslabMaxAllocProbe.java" hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/
mvn -B -pl hbase-server test-compile -Dhadoop.profile=3.0
mvn -B -pl hbase-server dependency:build-classpath -Dmdep.includeScope=test -Dmdep.outputFile="$RUN/cp.txt" -Dhadoop.profile=3.0
ls -la hbase-server/target/test-classes/org/apache/hadoop/hbase/regionserver/MslabMaxAllocProbe.class
echo BUILD-DONE
