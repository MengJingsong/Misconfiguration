#!/bin/bash
# B9 diagnostic builds (design §2.8): patch one source file copy, compile it against the 3.4.2 classpath, update the
# hadoop-hdfs jar of a separate distribution copy dist-<id>. Saves the diff and build log in harness/<id>/.
# Usage: mkdiag.sh i1|i2
set -eu
ID=$1; BASE=/mydata/jingsong-oom/B9; HN=$BASE/harness; J8=/usr/lib/jvm/java-8-openjdk-amd64
SRC=/mydata/jingsong-s4/hadoop-base/hadoop-hdfs-project/hadoop-hdfs/src/main/java
case $ID in
  i1) F=org/apache/hadoop/hdfs/server/blockmanagement/BlockManager.java; PKG=org/apache/hadoop/hdfs/server/blockmanagement; CL=BlockManager;;
  i2) F=org/apache/hadoop/hdfs/server/namenode/FSDirConcatOp.java; PKG=org/apache/hadoop/hdfs/server/namenode; CL=FSDirConcatOp;;
esac
W=$BASE/build-$ID; rm -rf $W; mkdir -p $W/src/$PKG $W/out $HN/$ID
cp $SRC/$F $W/src/$F
python3 -I $HN/$ID/apply-$ID.py $W/src/$F
diff -u $SRC/$F $W/src/$F > $HN/$ID/$ID-$CL.java.diff || true
rm -rf $BASE/dist-$ID; cp -a $BASE/dist-base $BASE/dist-$ID
CP=$(JAVA_HOME=$J8 $BASE/dist-base/bin/hadoop classpath)
{ $J8/bin/javac -nowarn -source 8 -target 8 -cp $CP -d $W/out $W/src/$F 2>&1; ls $W/out/$PKG;
  cd $W/out && $J8/bin/jar uf $BASE/dist-$ID/share/hadoop/hdfs/hadoop-hdfs-3.4.2.jar $PKG/$CL*.class && echo "jar updated";
  sha256sum $BASE/dist-$ID/share/hadoop/hdfs/hadoop-hdfs-3.4.2.jar; } > $HN/$ID/build-$ID.log 2>&1
cat $HN/$ID/build-$ID.log
