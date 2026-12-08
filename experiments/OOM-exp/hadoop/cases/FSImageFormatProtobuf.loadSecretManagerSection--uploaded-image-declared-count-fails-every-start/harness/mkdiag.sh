#!/bin/bash
# U34 diagnostic builds (design §2.8; U31 mkdiag.sh method): mkdiag.sh i1|i2. Copies the class's source from pc85's 3.4.2 tree
# (sha256 checked), patches it with <id>/apply-<id>.py, compiles with JDK 8 (-source/-target 8) against dist-base's classpath,
# and updates share/hadoop/hdfs/hadoop-hdfs-3.4.2.jar of a separate copy dist-<id> with `jar uf`. Saves the diff and build log.
set -eu
ID=$1; BASE=/mydata/jingsong-oom/U34; HN=$BASE/harness; J8=/usr/lib/jvm/java-8-openjdk-amd64
SRC=/mydata/jingsong-s4/hadoop-base/hadoop-hdfs-project/hadoop-hdfs/src/main/java
PKG=org/apache/hadoop/hdfs/server/namenode
case $ID in i1) CL=FSImageFormatProtobuf; SHA=c29449f3;; i2) CL=ImageServlet; SHA=45bd9fd2;; esac
F=$PKG/$CL.java; JAR=share/hadoop/hdfs/hadoop-hdfs-3.4.2.jar
sha256sum $SRC/$F | grep -q "^$SHA" || { echo "source $CL.java sha256 mismatch"; exit 3; }
W=$BASE/build-$ID; rm -rf $W; mkdir -p $W/src/$PKG $W/out $HN/$ID
cp $SRC/$F $W/src/$F
python3 -I $HN/$ID/apply-$ID.py $W/src/$F
diff -u $SRC/$F $W/src/$F > $HN/$ID/$ID-$CL.java.diff || true
rm -rf $BASE/dist-$ID; cp -a $BASE/dist-base $BASE/dist-$ID
CP=$(JAVA_HOME=$J8 $BASE/dist-base/bin/hadoop classpath)
{ $J8/bin/javac -version 2>&1; $J8/bin/javac -nowarn -source 8 -target 8 -cp $CP -d $W/out $W/src/$F 2>&1; ls $W/out/$PKG | wc -l; ls $W/out/$PKG;
  cd $W/out && $J8/bin/jar uf $BASE/dist-$ID/$JAR $PKG/$CL.class $PKG/$CL\$*.class && echo "jar updated";
  sha256sum $BASE/dist-base/$JAR $BASE/dist-$ID/$JAR; } > $HN/$ID/build-$ID.log 2>&1
rm -rf $W
cat $HN/$ID/build-$ID.log
