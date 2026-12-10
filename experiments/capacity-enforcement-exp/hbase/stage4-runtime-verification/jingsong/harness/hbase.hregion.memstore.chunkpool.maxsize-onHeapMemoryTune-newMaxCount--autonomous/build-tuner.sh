#!/usr/bin/env bash
# Build the scripted tuner (B3a) into the run's distribution copy. Runs ON the node.
set -euo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64; export PATH=$JAVA_HOME/bin:/usr/bin:/bin; unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount-run1
rm -rf $R/tuner-classes; mkdir -p $R/tuner-classes
CP=$($R/hbase/bin/hbase --internal-classpath classpath)
javac -cp "$CP" -d $R/tuner-classes $R/harness/tuner/s4/FileScriptedTuner.java
jar cf $R/hbase/lib/s4-tuner.jar -C $R/tuner-classes .
unzip -l $R/hbase/lib/s4-tuner.jar; sha256sum $R/hbase/lib/s4-tuner.jar
