#!/bin/bash
# U31 diagnostic build 1 (design §2.8; S1 mkdiag.sh method adapted to hadoop-common): copy Server.java from the node's
# 3.4.2 source tree (sha256 checked = 78672081...), patch it with i1/apply-i1.py, compile it against the 3.4.2 classpath
# (JDK 8, -source/-target 8), update share/hadoop/common/hadoop-common-3.4.2.jar of a separate distribution copy dist-i1.
# Saves the diff and the build log in harness/i1/.
set -eu
ID=i1; BASE=/mydata/jingsong-oom/U31; HN=$BASE/harness; J8=/usr/lib/jvm/java-8-openjdk-amd64
SRC=/mydata/jingsong-s4/hadoop-base/hadoop-common-project/hadoop-common/src/main/java
PKG=org/apache/hadoop/ipc; CL=Server; F=$PKG/$CL.java
JAR=share/hadoop/common/hadoop-common-3.4.2.jar
sha256sum $SRC/$F | grep -q '^78672081' || { echo "source Server.java sha256 mismatch"; exit 3; }
W=$BASE/build-$ID; rm -rf $W; mkdir -p $W/src/$PKG $W/out $HN/$ID
cp $SRC/$F $W/src/$F
python3 -I $HN/$ID/apply-$ID.py $W/src/$F
diff -u $SRC/$F $W/src/$F > $HN/$ID/$ID-$CL.java.diff || true
rm -rf $BASE/dist-$ID; cp -a $BASE/dist-base $BASE/dist-$ID
CP=$(JAVA_HOME=$J8 $BASE/dist-base/bin/hadoop classpath)
{ $J8/bin/javac -version 2>&1; $J8/bin/javac -nowarn -source 8 -target 8 -cp $CP -d $W/out $W/src/$F 2>&1; ls $W/out/$PKG | wc -l; ls $W/out/$PKG | head -60;
  cd $W/out && $J8/bin/jar uf $BASE/dist-$ID/$JAR $PKG/$CL.class $PKG/$CL\$*.class && echo "jar updated";
  sha256sum $BASE/dist-base/$JAR $BASE/dist-$ID/$JAR; } > $HN/$ID/build-$ID.log 2>&1
cat $HN/$ID/build-$ID.log
