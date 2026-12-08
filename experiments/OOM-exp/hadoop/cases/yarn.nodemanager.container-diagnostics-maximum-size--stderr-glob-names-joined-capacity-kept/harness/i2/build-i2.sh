#!/bin/bash
# B13 I2 diagnostic build (case file §2.8): copy-source.sh copy, one-line trimToSize patch in
# ContainerImpl.addDiagnostics after the delete, rebuild the nodemanager module offline, and make a separate
# distribution copy with the jar replaced. Saves the diff and build log next to this script (on the node: harness/i2).
set -e
B=/mydata/jingsong-oom/B13; S=$B/i2-src; HC=$B/harness/i2
R=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/capacity-enforcement-exp/hadoop/stage4-runtime-verification/jingsong
M=hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager
F=$M/src/main/java/org/apache/hadoop/yarn/server/nodemanager/containermanager/container/ContainerImpl.java
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 YARN_IGNORE_ENGINES=true PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:$PATH
mkdir -p $HC
[ -d $S ] || bash $R/copy-source.sh $S > $HC/copy-source.log 2>&1
cd $S; git checkout -q -- $F
python3 -I - $S/$F <<'PY'
import sys
p = sys.argv[1]; t = open(p).read()
old = "      diagnostics.delete(0, diagnostics.length() - diagnosticsMaxSize);\n"
assert t.count(old) == 1, "anchor not unique"
new = old + "      if (diagnostics.capacity() > 2 * diagnosticsMaxSize + 1024) diagnostics.trimToSize();\n"
open(p, "w").write(t.replace(old, new))
PY
git diff > $HC/containerimpl-trim.diff
( time mvn -o -B -pl $M package -DskipTests -Dmaven.javadoc.skip=true ) > $HC/build-i2.log 2>&1 || { echo "build failed"; tail -30 $HC/build-i2.log; exit 1; }
J=$S/$M/target/hadoop-yarn-server-nodemanager-3.4.2.jar
rm -rf $B/hadoop-i2; cp -a /mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2 $B/hadoop-i2
cp $J $B/hadoop-i2/share/hadoop/yarn/hadoop-yarn-server-nodemanager-3.4.2.jar
echo "i2 jar sha256 $(sha256sum $J | cut -c1-16); shipped $(sha256sum /mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2/share/hadoop/yarn/hadoop-yarn-server-nodemanager-3.4.2.jar | cut -c1-16)" | tee -a $HC/build-i2.log
git checkout -q -- $F
