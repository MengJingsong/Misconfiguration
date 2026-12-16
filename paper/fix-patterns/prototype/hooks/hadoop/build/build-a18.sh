#!/bin/bash
# A18 Hadoop hooks: build the patched NodeManager distribution on one node (DESIGN 4.1).
#   build-a18.sh build      fresh source copy (copy-source.sh) -> git apply every hook diff -> offline Maven build of
#                           ONLY the four changed modules in one reactor (no -rf resume, no install into ~/.m2) ->
#                           assemble $A18_BASE/hadoop-a18 = a copy of /mydata/jingsong-s4/hadoop-base's distribution
#                           with the four jars replaced and a18-ledger.jar in share/hadoop/common/lib -> harness jar
#                           MODULES=<comma list of module paths> builds only those (changed modules only); the
#                           other jars are kept from $A18_BASE/jars (the previous build)
#   build-a18.sh assemble <dir with the 4 jars>
#                           the same distribution from jars built elsewhere (second node: identical jars)
# Inputs on the node: $A18_BASE/hooks/*.diff and build/files.txt (copied from ~/a18/prototype/hooks/hadoop/),
# $A18_BASE/a18-ledger.jar (sha256 0584de3a...), $A18_BASE/harness/ (copied from the harness folder).
# Output: $A18_BASE/hadoop-a18/, $A18_BASE/build-manifest.txt (sha256 of diffs, ledger jar, patched jars).
# /mydata/jingsong-s4/hadoop-base is only read (copied), never changed.
set -euo pipefail
A18_BASE=${A18_BASE:-/mydata/jingsong-oom/a18-proto}
BASEDIST=/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2
REPO=/proj/misconfiguration-PG0/git-repos/Misconfiguration
COPYSRC=$REPO/experiments/capacity-enforcement-exp/hadoop/stage4-runtime-verification/copy-source.sh
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 YARN_IGNORE_ENGINES=true PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:$PATH
LEDGER=$A18_BASE/a18-ledger.jar
LEDGER_SHA=0584de3ac581286cbdb3cb2aa39a9c27a9b0ccf0b372b3e209d04197154c1592
M_COMMON=hadoop-common-project/hadoop-common
M_YCOMMON=hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common
M_MRCORE=hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core
M_NM=hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager
JARS="$M_COMMON/target/hadoop-common-3.4.2.jar:share/hadoop/common/hadoop-common-3.4.2.jar
$M_YCOMMON/target/hadoop-yarn-common-3.4.2.jar:share/hadoop/yarn/hadoop-yarn-common-3.4.2.jar
$M_MRCORE/target/hadoop-mapreduce-client-core-3.4.2.jar:share/hadoop/mapreduce/hadoop-mapreduce-client-core-3.4.2.jar
$M_NM/target/hadoop-yarn-server-nodemanager-3.4.2.jar:share/hadoop/yarn/hadoop-yarn-server-nodemanager-3.4.2.jar"

[ "$(sha256sum $LEDGER | cut -d' ' -f1)" = $LEDGER_SHA ] || { echo "ledger jar hash mismatch"; exit 1; }

assemble() { # $1: directory holding the four jars by base name
  local J=$1
  rm -rf $A18_BASE/hadoop-a18
  cp -a $BASEDIST $A18_BASE/hadoop-a18
  for e in $JARS; do cp $J/$(basename ${e#*:}) $A18_BASE/hadoop-a18/${e#*:}; done
  cp $LEDGER $A18_BASE/hadoop-a18/share/hadoop/common/lib/a18-ledger.jar
  # harness: the open-loop H-B8 attacker, compiled against the distribution's classpath
  local CP; CP=$($A18_BASE/hadoop-a18/bin/hadoop classpath)
  rm -rf $A18_BASE/harness/classes; mkdir -p $A18_BASE/harness/classes
  javac -nowarn -d $A18_BASE/harness/classes -cp "$CP" $A18_BASE/harness/IxFloodOL.java
  (cd $A18_BASE/harness/classes && jar cf ../ixflood-ol.jar .)
  {
    echo "# A18 Hadoop hooks build manifest, $(hostname -f), $(date -Is)"
    echo "## diffs"; (cd $A18_BASE/hooks && sha256sum *.diff)
    echo "## ledger"; sha256sum $LEDGER
    echo "## patched jars (in hadoop-a18)"; for e in $JARS; do sha256sum $A18_BASE/hadoop-a18/${e#*:}; done
    echo "## base distribution jars replaced"; for e in $JARS; do sha256sum $BASEDIST/${e#*:}; done
    echo "## harness"; sha256sum $A18_BASE/harness/ixflood-ol.jar $A18_BASE/harness/*.sh $A18_BASE/harness/*.py $A18_BASE/harness/*.java
  } > $A18_BASE/build-manifest.txt
  cat $A18_BASE/build-manifest.txt
}

case "${1:-}" in
  build)
    S=$A18_BASE/src-build
    rm -rf $S
    bash $COPYSRC $S
    cd $S
    while read -r d f; do
      git apply --check $A18_BASE/hooks/$d && git apply $A18_BASE/hooks/$d
      echo "applied $d -> $f"
    done < $A18_BASE/hooks/files.txt
    git status --short
    MODS=${MODULES:-$M_COMMON,$M_YCOMMON,$M_MRCORE,$M_NM}
    echo "modules: $MODS"
    ( time mvn -o -B -pl $MODS package -DskipTests -Dmaven.javadoc.skip=true \
        -Drat.skip=true -Da18.ledger.jar=$LEDGER ) > $A18_BASE/build.log 2>&1 || { tail -40 $A18_BASE/build.log; exit 1; }
    grep -A7 'Reactor Summary' $A18_BASE/build.log; tail -3 $A18_BASE/build.log
    mkdir -p $A18_BASE/jars
    for e in $JARS; do m=${e%%/target/*}; case ",$MODS," in *",$m,"*) cp $S/${e%%:*} $A18_BASE/jars/; echo "jar from this build: $(basename ${e%%:*})";; *) echo "jar kept from previous build: $(basename ${e%%:*})";; esac; done
    assemble $A18_BASE/jars
    ;;
  assemble)
    assemble ${2:?jar dir}
    ;;
  *) echo "usage: build-a18.sh build | assemble <jar dir>"; exit 2 ;;
esac
