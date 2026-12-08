#!/bin/bash
# U33 (U12's build-jar.sh): build a diagnostic RM jar. Usage: build-jar.sh i2   (applies harness/<i>/apply.py to the source copy,
# saves the diff, builds the resourcemanager module offline, copies the distribution with the jar replaced,
# then reverts the source file)
set -eu
I=$1; BASE=/mydata/jingsong-oom/U33; S=$BASE/src
M=hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager
case $I in i1) F=$M/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/ClientRMService.java; N=asc-size-cap;;
           i2) F=$M/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/rmapp/RMAppImpl.java; N=release-on-finish;; esac
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:/usr/bin:/bin
cd $S
git checkout -- $M
python3 -I $BASE/harness/$I/apply.py $F
git diff > $BASE/$N.diff
( time mvn -o -q -pl $M package -DskipTests -Dmaven.javadoc.skip=true ) > $BASE/$I-build.log 2>&1
J=$M/target/hadoop-yarn-server-resourcemanager-3.4.2.jar
cp -a $BASE/hadoop $BASE/hadoop-$I
cp $J $BASE/hadoop-$I/share/hadoop/yarn/hadoop-yarn-server-resourcemanager-3.4.2.jar
sha256sum $J $BASE/hadoop/share/hadoop/yarn/hadoop-yarn-server-resourcemanager-3.4.2.jar >> $BASE/$I-build.log
git checkout -- $M
echo "built $I"
