#!/usr/bin/env bash
# U7 A11 setup on pc75 (new). Copies the base distribution into the run folder (never modifies /mydata/s4/cassandra-base),
# checks the shipped conf/ md5s against stage 2's (case file §2.3), records the jar sha256, compiles Jmx.java with JDK 11.
set -uo pipefail
W=/mydata/jingsong-oom/a11-U7; H=$W/harness
grep -q "^jingsong-a11 U7" /mydata/s4/NODE-LOCK/owner || { echo "REFUSE: lock does not name U7"; exit 1; }
mkdir -p $W/runs
if [ ! -d $W/cassandra ]; then cp -a /mydata/s4/cassandra-base $W/cassandra; fi
rm -rf $W/cassandra/data $W/cassandra/logs
{
echo "setup $(date -Is) host=$(hostname -s) arch=$(uname -m)"
md5sum $W/cassandra/conf/cassandra.yaml $W/cassandra/conf/jvm11-server.options $W/cassandra/conf/cassandra-env.sh $W/cassandra/conf/jvm-server.options
echo "stage-2 md5 (case §2.3): yaml 714ee9bf58b3bc1710377ac16bcbba03 jvm11 fbad82a853f1b85aea0fa5ea34b6d1bf env 8be0588e87c594a03360751b1dbf4fbf jvm-server 26a957bf004efa3b3d91285fb0975750"
for f in cassandra.yaml jvm11-server.options cassandra-env.sh jvm-server.options; do cmp -s /mydata/s4/cassandra-base/conf/$f $W/cassandra/conf/$f && echo "same-as-base $f" || echo "DIFF-FROM-BASE $f"; done
sha256sum $W/cassandra/build/apache-cassandra-*.jar
java -version 2>&1 | head -2; readlink -f $(which jcmd)
grep MemTotal /proc/meminfo; nproc
} > $W/setup.txt 2>&1
(cd $H && javac Jmx.java) && echo "Jmx compiled" >> $W/setup.txt
cat $W/setup.txt
