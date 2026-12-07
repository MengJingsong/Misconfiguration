#!/bin/bash
# Cluster tier (B3, amended S4-A6..A11) for order 39. Runs on pc82. Logs every command and its output.
# Usage: cluster-run.sh <run-dir> <harness-dir>
set -u
R=${1:?run dir}; H=${2:?harness dir}
C=$R/cluster; mkdir -p $C
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64 PATH=/usr/lib/jvm/java-8-openjdk-amd64/bin:$PATH
export HADOOP_HOME=$R/hadoop HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$R/logs HADOOP_PID_DIR=$R/pids
export PATH=$HADOOP_HOME/bin:$PATH
U=$(id -un)
LOG=$C/cluster-run.log; PH=$C/phases.txt
log() { echo "[$(date '+%F %T %Z')] $*" | tee -a $LOG; }
run() { log "+ $*"; "$@" >> $LOG 2>&1; rc=$?; log "rc=$rc"; [ $rc = 0 ] || { log "STOP: step failed"; stopall; exit 1; }; }
try() { log "+ $*"; "$@" >> $LOG 2>&1; rc=$?; log "rc=$rc"; return $rc; }
stopall() { hdfs --daemon stop datanode >> $LOG 2>&1; hdfs --daemon stop namenode >> $LOG 2>&1; sleep 3
  log "left: $(ps -u $U -o pid=,args= | awk '/proc_(namenode|datanode)/ && !/awk/' | wc -l) daemons"; }
nnpid() { cat $R/pids/hadoop-$U-namenode.pid; }
jmx() { python3 -I $H/jmx.py; }
cs() { python3 -I $H/cs.py $1 $U; }
dnf() { find $R/dn/current -name 'blk_*' ! -name '*.meta' | wc -l; }
dnb() { du -sb $R/dn/current | cut -f1; }
settle() { local prev=-1 t0=$(date +%s) bt f b
  while [ $(( $(date +%s) - t0 )) -lt 180 ]; do
    bt=$(jmx | sed 's/.*BlocksTotal=\([0-9]*\).*/\1/'); f=$(dnf); b=$(dnb)
    if [ "$f" = "$bt" ] && [ "$b" = "$prev" ]; then echo settled; return; fi
    prev=$b; sleep 2; done; echo UNSETTLED; }
reading() { local label=$1; shift; local st=$(settle) line="PHASE $label"
  for d in "$@"; do line="$line | $d $(cs $d)"; done
  line="$line | $(jmx) dnBlkFiles=$(dnf) dnBytes=$(dnb) $st | t=$(date '+%T %Z')"
  echo "$line" >> $PH; log "$line"; }
histo() { jcmd $(nnpid) GC.class_histogram > $C/histo-$1.txt 2>&1; local s="HISTO $1 $(python3 -I $H/histo.py $C/histo-$1.txt)"; echo "$s" >> $PH; log "$s"; }
nnwait() { local i; for i in $(seq 1 60); do ss -ltn | grep -q ':9000 ' && break; sleep 2; done
  for i in $(seq 1 60); do hdfs dfsadmin -safemode wait >> $LOG 2>&1 && return 0; sleep 2; done; log "STOP: NameNode not up"; stopall; exit 1; }
nnwait_port() { local i; for i in $(seq 1 60); do ss -ltn | grep -q ':9000 ' && return 0; sleep 2; done; log "STOP: NameNode port not open"; stopall; exit 1; }
dnwait() { local i; for i in $(seq 1 60); do hdfs dfsadmin -report 2>/dev/null | grep -q 'Live datanodes (1)' && return 0; sleep 2; done; log "STOP: no live DataNode"; stopall; exit 1; }
snap() { # dir name -> logs rc and message
  hdfs dfs -createSnapshot $1 $2 > $C/snap.out 2>&1; local rc=$?
  local s="SNAP $1 $2 rc=$rc msg=[$(grep -v WARN $C/snap.out | tr '\n' ' ' | cut -c1-300)]"; echo "$s" >> $PH; log "$s"; }
put() { hdfs dfs -put $1 $2 > $C/put.out 2>&1; local rc=$?
  local s="PUT $1 $2 rc=$rc msg=[$(grep -v WARN $C/put.out | tr '\n' ' ' | cut -c1-300)]"; echo "$s" >> $PH; log "$s"; return $rc; }
STEP=${STEP:-all}

if [ $STEP = all ]; then
# ---- step 1: environment
log "host=$(hostname) java=$(java -version 2>&1 | head -1)"
run df -h /mydata
log "ports in use (9000 9870 9864 9866 9867): [$(ss -ltn | awk '{print $4}' | grep -E ':(9000|9870|9864|9866|9867)$' | tr '\n' ' ')]"
[ -d $R/hadoop ] || run cp -a /mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2 $R/hadoop
run sha256sum $R/hadoop/share/hadoop/hdfs/hadoop-hdfs-3.4.2.jar
rm -rf $R/conf; run cp -r $R/hadoop/etc/hadoop $R/conf
cat > $R/conf/core-site.xml <<XML
<?xml version="1.0"?><configuration>
<property><name>fs.defaultFS</name><value>hdfs://localhost:9000</value></property>
<property><name>hadoop.tmp.dir</name><value>$R/tmp</value></property>
</configuration>
XML
cat > $R/conf/hdfs-site.xml <<XML
<?xml version="1.0"?><configuration>
<property><name>dfs.replication</name><value>1</value></property>
<property><name>dfs.namenode.name.dir</name><value>$R/nn</value></property>
<property><name>dfs.datanode.data.dir</name><value>$R/dn</value></property>
<property><name>dfs.namenode.snapshot.max.limit</name><value>200000</value></property>
<property><name>dfs.namenode.snapshot.filesystem.limit</name><value>200000</value></property>
<property><name>dfs.permissions.enabled</name><value>true</value></property>
<property><name>dfs.heartbeat.interval</name><value>1</value></property>
<property><name>dfs.namenode.redundancy.interval.seconds</name><value>1</value></property>
</configuration>
XML
cat >> $R/conf/hadoop-env.sh <<ENV
export HDFS_NAMENODE_OPTS="-Xms1g -Xmx1g -XX:+UseG1GC"
export HDFS_DATANODE_OPTS="-Xmx512m"
export HADOOP_LOG_DIR=$R/logs HADOOP_PID_DIR=$R/pids
ENV
cp $R/conf/core-site.xml $R/conf/hdfs-site.xml $C/
mkdir -p $R/logs $R/pids $R/tmp
run hdfs namenode -format -nonInteractive
run hdfs --daemon start namenode
nnwait
run hdfs --daemon start datanode
dnwait
log "NameNode args: $(ps -o args= -p $(nnpid) | grep -o -- '-Xm[sx][0-9a-z]*' | tr '\n' ' ')"
for f in 64M:src64 256M:src256 1G:src1g; do [ -f $R/${f#*:} ] || run bash -c "head -c ${f%:*} /dev/urandom > $R/${f#*:}"; done
run ls -l $R/src64 $R/src256 $R/src1g

# ---- step 2: baseline
reading base /
histo base

# ---- step 3: P1
for S in 64 256; do
  D=/r$S; run hdfs dfs -mkdir $D; run hdfs dfsadmin -allowSnapshot $D
  for r in 1 2 3 4; do
    for k in 1 2 3 4; do put $R/src$S $D/f_${r}_$k; done
    snap $D s$r
    try hdfs dfs -rm -skipTrash "$D/f_${r}_*"
    reading P1-S$S-r$r $D
  done
  try hdfs lsSnapshottableDir
done
histo after-P1

# ---- step 4: C1 and no-snapshot control
run hdfs dfs -mkdir /ctl; run hdfs dfsadmin -allowSnapshot /ctl; run hdfs dfsadmin -setSpaceQuota 1g /ctl
for r in 1 2 3; do
  for k in 1 2 3 4; do put $R/src256 /ctl/f_${r}_$k || break; done
  snap /ctl s$r
  try hdfs dfs -rm -f -skipTrash "/ctl/f_${r}_*"
  try hdfs dfs -count -q -v /ctl
  reading C1-r$r /ctl
done
run hdfs dfs -mkdir /plain
for r in 1 2; do
  for k in 1 2 3 4; do put $R/src256 /plain/f_${r}_$k; done
  try hdfs dfs -rm -skipTrash "/plain/f_${r}_*"
  reading plain-r$r /plain
done

# ---- step 5: release control
for D in /r64 /r256; do for r in 1 2 3 4; do try hdfs dfs -deleteSnapshot $D s$r; done; done
for r in 1 2 3; do try hdfs dfs -deleteSnapshot /ctl s$r; done
reading release / /r64 /r256 /ctl

# ---- step 6: P2
run hdfs dfs -mkdir /cap
run bash -c "head -c 1 /dev/zero > $C/one && hdfs dfs -put $C/one /cap/one"
run hdfs dfsadmin -allowSnapshot /cap
reading P2-n0 /cap; histo P2-n0
a=1
for b in 16384 32768 49152 65535; do
  run python3 -I $H/p2drive.py /cap $a $b $U $PH
  reading P2-n$b /cap; histo P2-n$b; a=$((b+1))
done
put $R/src1g /cap/g1
curlsnap() { local code; code=$(curl -s -o $C/curl-$2.json -w '%{http_code}' -X PUT "http://localhost:9870/webhdfs/v1$1?op=CREATESNAPSHOT&snapshotname=$2&user.name=$U")
  local s="WSNAP $1 $2 http=$code body=[$(head -c 400 $C/curl-$2.json)]"; echo "$s" >> $PH; log "$s"; }
curlsnap /cap s065536
try hdfs dfs -rm -skipTrash /cap/g1
reading P2-G1-n65536 /cap; histo P2-n65536
cp $C/curl-s065536.json $C/curl-s065536-G1.json
curlsnap /cap s065537; cp $C/curl-s065537.json $C/curl-s065537-G1.json
put $R/src1g /cap/u1; try hdfs dfs -rm -skipTrash /cap/u1
reading P2-G1-uncaptured /cap; histo P2-refused
try hdfs dfs -deleteSnapshot /cap s065536
reading P2-G4-deleted-s065536 /cap
for k in 1 2 3 4; do put $R/src1g /cap/g4_$k; done
curlsnap /cap s065536; cp $C/curl-s065536.json $C/curl-s065536-G4.json
try hdfs dfs -rm -skipTrash "/cap/g4_*"
reading P2-G4-n65536 /cap
curlsnap /cap s065537; cp $C/curl-s065537.json $C/curl-s065537-G4.json
reading P2-G4-refused /cap; histo P2-G4
hdfs lsSnapshottableDir > $C/lsSnapshottableDir-P2.txt 2>&1; log "lsSnapshottableDir: $(cat $C/lsSnapshottableDir-P2.txt | tr '\n' ' ')"
fi

if [ $STEP = all ] || [ $STEP = p3 ]; then
# ---- step 7: P3 and C2
for N in 50000 100000; do
  D=/h$((N/1000))k; B=$((N/5000))
  run hdfs dfs -mkdir -p $(for i in $(seq 0 $((B-1))); do echo $D/sub$i; done)
  run hdfs dfsadmin -allowSnapshot $D
  reading P3-N$N-empty $D; histo P3-N$N-empty
  for i in $(seq 0 $((B-1))); do try hdfs dfs -touchz $(seq -f "$D/sub$i/f%g" 1 5000); done
  reading P3-N$N-created $D; histo P3-N$N-before-snapshot
  snap $D s1
  try hdfs dfs -rm -r -skipTrash "$D/sub*"
  reading P3-N$N-deleted $D; histo P3-N$N-after-delete
done
reading C2-base /
run hdfs dfs -mkdir /nsq; run hdfs dfsadmin -allowSnapshot /nsq; run hdfs dfsadmin -setQuota 20002 /nsq
run hdfs dfs -mkdir /nsq/sub
for i in 0 1 2 3 4; do hdfs dfs -touchz $(seq -f "/nsq/sub/f%g" $((i*5000+1)) $((i*5000+5000))) > $C/touchz-nsq-$i.out 2>&1; log "touchz nsq batch $i rc=$? errors=$(grep -c -i 'quota' $C/touchz-nsq-$i.out) first=[$(grep -i -m1 quota $C/touchz-nsq-$i.out | cut -c1-300)]"; done
try hdfs dfs -count -q -v /nsq
reading C2-created /nsq
snap /nsq s1
try hdfs dfs -rm -r -skipTrash /nsq/sub
reading C2-deleted /nsq
fi

if [ $STEP = all ] || [ $STEP = p3 ] || [ $STEP = q16 ]; then
# ---- step 7b: Q16 arm (S4-A9)
SRC=$R/src; F=$SRC/hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/snapshot/DirectorySnapshottableFeature.java
if [ ! -f $R/jar16/hadoop-hdfs-3.4.2.jar ]; then
  run sed -i '62s/SNAPSHOT_QUOTA_DEFAULT = 1 << 16;/SNAPSHOT_QUOTA_DEFAULT = 1 << 4;/' $F
  run grep -n "SNAPSHOT_QUOTA_DEFAULT = " $F
  ( cd $SRC && try mvn -B -o -pl hadoop-hdfs-project/hadoop-hdfs package -DskipTests -Dmaven.javadoc.skip=true )
  run mkdir -p $R/jar16
  run cp $SRC/hadoop-hdfs-project/hadoop-hdfs/target/hadoop-hdfs-3.4.2.jar $R/jar16/
  run git -C $SRC checkout -- $F
  run grep -n "SNAPSHOT_QUOTA_DEFAULT = " $F
fi
rm -rf $R/jar16/x; run unzip -o -q $R/jar16/hadoop-hdfs-3.4.2.jar org/apache/hadoop/hdfs/server/namenode/snapshot/DirectorySnapshottableFeature.class -d $R/jar16/x
log "javap jar16: $(javap -p -constants -cp $R/jar16/x org.apache.hadoop.hdfs.server.namenode.snapshot.DirectorySnapshottableFeature | grep SNAPSHOT_QUOTA_DEFAULT)"
J=$R/hadoop/share/hadoop/hdfs/hadoop-hdfs-3.4.2.jar
[ -f $R/jar-orig/hadoop-hdfs-3.4.2.jar ] || { mkdir -p $R/jar-orig; run cp $J $R/jar-orig/; }
run hdfs dfsadmin -safemode enter; run hdfs dfsadmin -saveNamespace; run hdfs dfsadmin -safemode leave
# D3 fix: the DataNode runs from the same jar, so stop it too before the swap (a jar swapped under a
# running DataNode killed it with ClassNotFoundException in the first attempt) and start it again after.
run hdfs --daemon stop datanode; run hdfs --daemon stop namenode; sleep 3
run cp $R/jar16/hadoop-hdfs-3.4.2.jar $J
run sha256sum $J $R/jar-orig/hadoop-hdfs-3.4.2.jar
run hdfs --daemon start namenode
nnwait_port
run hdfs --daemon start datanode
nnwait; dnwait
hdfs lsSnapshottableDir > $C/lsSnapshottableDir-Q16-start.txt 2>&1; log "lsSnapshottableDir: $(cat $C/lsSnapshottableDir-Q16-start.txt | tr '\n' ' ')"
reading Q16-start / 
for S in 64 256; do
  D=/q16$([ $S = 64 ] && echo a || echo b); run hdfs dfs -mkdir $D; run hdfs dfsadmin -allowSnapshot $D
  for r in $(seq 1 18); do
    put $R/src$S $D/f_$r
    snap $D s$r
    try hdfs dfs -rm -skipTrash $D/f_$r
    reading Q16-S$S-r$r $D
  done
  hdfs lsSnapshottableDir > $C/lsSnapshottableDir-Q16-$S.txt 2>&1; log "lsSnapshottableDir: $(cat $C/lsSnapshottableDir-Q16-$S.txt | tr '\n' ' ')"
done
run hdfs --daemon stop datanode; run hdfs --daemon stop namenode; sleep 3
run cp $R/jar-orig/hadoop-hdfs-3.4.2.jar $J
run sha256sum $J
fi

# ---- step 8: stop
stopall
log "done"
