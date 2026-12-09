#!/bin/bash
# C7 one-time setup and data load (design §2.5): distribution copy, conf dirs, harness compile, then the load run
# (RegionServer at the shipped default heap) with C7Load, a clean cluster shutdown, and the golden copy:
# $B/data is renamed to $B/golden (same absolute path inside is not needed: every run restores it to $B/data again),
# its archive/ and oldWALs/ (compacted-away HFiles and old WALs, which the master's cleaners delete after their TTL)
# are removed, and the c7 store files are made read-only.
set -u
source /mydata/jingsong-oom-hbase/C7/harness/lib.sh
RUN=load; R=$B/runs/$RUN
rm -rf $R; mkdir -p $R/logs $R/pids $R/s
note "load.sh start"
if hbase_up; then note "ABORT: HBase JVM or port already up"; exit 1; fi
[ -d $H ] || cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 $H
( cd $H && sha256sum lib/hbase-server-2.6.7.jar lib/hbase-common-2.6.7.jar lib/hbase-client-2.6.7.jar ) > $B/dist-jars.sha256
for c in conf conf-int; do
  rm -rf $B/$c; cp -r $H/conf $B/$c
  sed -i "s#<value>./tmp</value>#<value>$D</value>#" $B/$c/hbase-site.xml
  sed -i '/<name>hbase.cluster.distributed<\/name>/{n;s#<value>false</value>#<value>true</value>#}' $B/$c/hbase-site.xml
done
sed -i 's#</configuration>#  <property>\n    <name>hbase.table.max.rowsize</name>\n    <value>268435456</value>\n  </property>\n</configuration>#' $B/conf-int/hbase-site.xml
diff -r /mydata/jingsong-s4-hbase/hbase-2.6.7/conf $B/conf > $B/conf-diff.txt
diff -r $B/conf $B/conf-int > $B/conf-int-diff.txt
mkdir -p $HS/classes
javac -cp "$(CP $B/conf)" -d $HS/classes $HS/*.java > $R/javac.log 2>&1 || { note "ABORT: javac failed"; cat $R/javac.log; exit 1; }
rm -rf $D; mkdir -p $D
free -g > $R/free-before.txt; cat /proc/swaps >> $R/free-before.txt
RSOPTS="-Xloggc:$R/logs/gc-rs-%p.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime -XX:+UnlockDiagnosticVMOptions -XX:+LogVMOutput -XX:LogFile=$R/logs/rs-vm-%p.log"
start_cluster $B/conf default "$RSOPTS"
T0=$(date +%s)
java -Xmx4g -cp "$(CP $B/conf)" C7Load 8 > $R/load.log 2>&1; LX=$?
note "C7Load exit $LX after $(( $(date +%s) - T0 )) s"
curl -s -m 10 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server' > $R/jmx-server-post.json
du -sb $D > $R/du-data.txt; du -sb $D/hbase/data/default/c7 $D/hbase/archive $D/hbase/oldWALs $D/hbase/WALs >> $R/du-data.txt 2>&1
find $D/hbase/data/default/c7 -path '*/f/*' -type f ! -name '.*' -printf '%s %p\n' | sort -k2 > $R/c7-storefiles.txt
[ $LX = 0 ] || { note "load failed; cluster left for inspection? no: killing"; kill_cluster; exit 2; }
# clean shutdown (what stop-hbase.sh does), then ZooKeeper
export HBASE_CONF_DIR=$B/conf HBASE_LOG_DIR=$R/logs HBASE_PID_DIR=$R/pids
timeout 600 $H/bin/hbase master stop --shutDownCluster > $R/s/stop-master.out 2>&1
for i in $(seq 300); do kill -0 $RSPID 2>/dev/null || kill -0 $MPID 2>/dev/null || break; sleep 1; done
note "master/RS stopped after ${i}s (rs alive: $(kill -0 $RSPID 2>/dev/null && echo yes || echo no))"
$H/bin/hbase-daemon.sh stop zookeeper > $R/s/stop-zk.out 2>&1
sleep 3; kill_cluster
du -sb $D/hbase/archive $D/hbase/oldWALs $D/hbase/WALs $D/hbase/MasterData > $R/du-removed.txt 2>&1
rm -rf $G; mv $D $G
rm -rf $G/hbase/archive $G/hbase/oldWALs
chmod a-w $G/hbase/data/default/c7/*/f/* $G/hbase/data/default/c7/*/f/.[!.]* 2>/dev/null
du -sb $G > $R/du-golden.txt
find $G -type f -printf '%s %p\n' | sort -k2 > $R/golden-files.txt
note "golden copy at $G ($(cut -f1 $R/du-golden.txt) B); load.sh done"
