#!/bin/bash
# Build the I1 and I2 diagnostic hadoop-mapreduce-client-core jars on the copy-source.sh copy and make two
# distribution copies with the jar replaced (case file §2.8). Saves diffs and build logs in harness/i1, harness/i2.
set -e
B=/mydata/jingsong-oom/B10; S=$B/src; HC=${1:?case harness dir}
M=hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core
F=$M/src/main/java/org/apache/hadoop/mapred/IndexCache.java
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 YARN_IGNORE_ENGINES=true
for v in i1 i2; do
  cd $S; git checkout -q -- $F
  python3 -I $HC/$v/apply-$v.py $S/$F
  git diff > $HC/$v/indexcache-$v.diff
  mvn -o -B -q -pl $M package -DskipTests -Dmaven.javadoc.skip=true > $HC/$v/build-$v.log 2>&1 || { echo "build $v failed"; tail -30 $HC/$v/build-$v.log; exit 1; }
  rm -rf $B/hadoop-$v; cp -a $B/hadoop $B/hadoop-$v
  cp $S/$M/target/hadoop-mapreduce-client-core-3.4.2.jar $B/hadoop-$v/share/hadoop/mapreduce/hadoop-mapreduce-client-core-3.4.2.jar
  echo "$v jar sha256 $(sha256sum $S/$M/target/hadoop-mapreduce-client-core-3.4.2.jar | cut -c1-16)" | tee -a $HC/$v/build-$v.log
done
cd $S; git checkout -q -- $F
