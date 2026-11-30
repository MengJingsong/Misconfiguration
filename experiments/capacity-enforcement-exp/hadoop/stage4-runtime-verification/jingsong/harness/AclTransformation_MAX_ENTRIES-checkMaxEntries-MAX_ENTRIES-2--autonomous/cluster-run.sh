#!/bin/bash
# Cluster tier (B3e steps 1-7b) for order 33 on pc82, pseudo-distributed HDFS. Logs every command.
# Usage: cluster-run.sh <run-dir> <harness-dir>
set -u
R=${1:?run dir}; H=${2:?harness dir}
C=$R/cluster; mkdir -p $C
echo $$ > /mydata/s4/DRIVER-jingsong-h33.pid
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$R/hadoop/bin:$PATH
export HADOOP_HOME=$R/hadoop HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$C/logs HADOOP_PID_DIR=$C/pids
export HADOOP_HEAPSIZE_MAX=1g HDFS_NAMENODE_OPTS="-Xms1g -Xmx1g"
LOG=$C/cluster-run.log; SUM=$C/phases.txt
log() { echo "[$(date '+%F %T %Z')] $*" | tee -a $LOG; }
run() { log "+ $*"; "$@" >> $LOG 2>&1; rc=$?; log "rc=$rc"; [ $rc = 0 ] || { log "STOP: step failed"; exit 1; }; }
try() { log "+ $*"; "$@" >> $LOG 2>&1; rc=$?; log "rc=$rc"; return $rc; }
U=$(id -un)
# 2026-11-25 rerun fix (cluster attempt 1 stopped here): wait until the NameNode RPC port answers
# and safe mode is OFF; a bare "safemode wait" right after a start can hit "Connection refused".
nnwait() { log "+ nnwait (hdfs dfsadmin -safemode wait, retried up to 120 s)"; for i in $(seq 1 60); do
  if hdfs dfsadmin -safemode wait >> $LOG 2>&1; then log "rc=0 (attempt $i)"; return 0; fi; sleep 2; done
  log "rc=1 nnwait gave up"; return 1; }

# ---- Step 1: distribution copy, configs, format, start.
if [ ! -d $R/hadoop ]; then
  run cp -a /mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2 $R/hadoop
fi
rm -rf $R/conf; run cp -r $R/hadoop/etc/hadoop $R/conf
cat > $R/conf/core-site.xml <<EOF
<?xml version="1.0"?>
<configuration>
<property><name>fs.defaultFS</name><value>hdfs://localhost:9000</value></property>
<property><name>hadoop.tmp.dir</name><value>$C/tmp</value></property>
</configuration>
EOF
cat > $R/conf/hdfs-site.xml <<EOF
<?xml version="1.0"?>
<configuration>
<property><name>dfs.replication</name><value>1</value></property>
<property><name>dfs.namenode.name.dir</name><value>file://$C/name</value></property>
<property><name>dfs.datanode.data.dir</name><value>file://$C/data</value></property>
<property><name>dfs.namenode.acls.enabled</name><value>true</value></property>
<property><name>dfs.webhdfs.enabled</name><value>true</value></property>
<property><name>dfs.namenode.checkpoint.dir</name><value>file://$C/snn</value></property>
</configuration>
EOF
cp $R/conf/*-site.xml $C/ 2>/dev/null
log "host=$(hostname) java=$(java -version 2>&1 | head -1) hadoop=$(hadoop version | head -1)"
run hdfs namenode -format -nonInteractive
run hdfs --daemon start namenode
run hdfs --daemon start datanode
nnwait || { log "STOP: step failed"; exit 1; }
NN=$(jps | awk '/ NameNode$/{print $1}'); log "NN pid=$NN"
log "NN acls line: $(grep -h 'ACLs enabled?' $C/logs/*namenode*.log | tail -1)"
log "NN JVM heap args: $(tr '\0' ' ' < /proc/$NN/cmdline | grep -o -- '-Xm[sx][0-9a-z]*' | tr '\n' ' ')"

spec() { python3 -I -c "import sys; print(','.join('default:user:u%d:r-x'%i for i in range(int(sys.argv[1]))))" $1; }

# ---- Step 2: CLI boundary points.
boundary() {  # $1 = parent prefix, $2.. = k values
  local P=$1; shift
  for k in "$@"; do
    try hdfs dfs -mkdir -p $P/k$k
    log "+ hdfs dfs -setfacl -m <spec k=$k> $P/k$k"
    hdfs dfs -setfacl -m "$(spec $k)" $P/k$k > $C/setfacl$(echo $P | tr / _)-k$k.out 2> $C/setfacl$(echo $P | tr / _)-k$k.err
    rc=$?
    hdfs dfs -getfacl $P/k$k > $C/getfacl$(echo $P | tr / _)-k$k.txt 2>&1
    log "BOUNDARY $P/k$k setfacl_rc=$rc stderr=\"$(grep -v '^$' $C/setfacl$(echo $P | tr / _)-k$k.err | head -1 | cut -c1-300)\" getfacl_default_lines=$(grep -c '^default:' $C/getfacl$(echo $P | tr / _)-k$k.txt)"
  done
}
boundary /b 28 29 32 33

# ---- Step 3/4: bulk phases.
newest_fsimage() { ls -1 $C/name/current/fsimage_* | grep -v md5 | sort | tail -1; }
measure() {  # $1 = label
  local L=$1
  jcmd $NN GC.class_histogram > $C/histo-$L.txt 2>&1
  local h=$(python3 -I $H/histo.py $C/histo-$L.txt)
  local ou=$(jstat -gc $NN | awk 'NR==2{print $8}')
  local jmx=$(curl -s 'http://localhost:9870/jmx?qry=java.lang:type=Memory' | python3 -I -c "import sys,json; print(json.load(sys.stdin)['beans'][0]['HeapMemoryUsage']['used'])")
  local rss=$(awk '/VmRSS/{print $2}' /proc/$NN/status)
  local du=$(du -sb $C/name/current | cut -f1)
  try hdfs dfsadmin -safemode enter
  try hdfs dfsadmin -saveNamespace
  try hdfs dfsadmin -safemode leave
  local fi=$(newest_fsimage); local fs=$(stat -c %s $fi)
  echo "PHASE $L $h OU_kB=$ou jmxHeapUsed=$jmx VmRSS_kB=$rss duNameCurrent=$du fsimage=$(basename $fi) fsimageBytes=$fs" | tee -a $SUM >> $LOG
}
M=20000
for k in 0 8 16 28 29 32 33; do
  try hdfs dfs -mkdir -p /acl/k$k
  log "+ drive /acl/k$k $k $M mkdir"; t0=$(date +%s)
  python3 -I $H/drive.py /acl/k$k $k $M mkdir $U > $C/drive-k$k-mkdir.out 2>&1
  log "DRIVE k=$k mkdir secs=$(( $(date +%s) - t0 )) $(cat $C/drive-k$k-mkdir.out | tr '\n' ' ' | cut -c1-500)"
  measure k$k-mkdir
  if [ $k -gt 0 ]; then
    log "+ drive /acl/k$k $k $M acl"; t0=$(date +%s)
    python3 -I $H/drive.py /acl/k$k $k $M acl $U > $C/drive-k$k-acl.out 2>&1
    log "DRIVE k=$k acl secs=$(( $(date +%s) - t0 )) $(cat $C/drive-k$k-acl.out | tr '\n' ' ' | cut -c1-500)"
    measure k$k-acl
  fi
done
try hdfs dfs -mkdir -p /acl/k28same
python3 -I $H/drive.py /acl/k28same 28 $M mkdir $U > $C/drive-k28same-mkdir.out 2>&1
log "DRIVE k=28same mkdir $(cat $C/drive-k28same-mkdir.out | tr '\n' ' ' | cut -c1-500)"
measure k28same-mkdir
python3 -I $H/drive.py /acl/k28same 28 $M acl-same $U > $C/drive-k28same-acl.out 2>&1
log "DRIVE k=28same acl-same $(cat $C/drive-k28same-acl.out | tr '\n' ' ' | cut -c1-500)"
measure k28same-acl

# ---- Step 5: edits.
try hdfs dfsadmin -rollEdits
mkdir -p $C/oev
for e in $(ls -1 $C/name/current/ | grep -E '^edits_[0-9]+-[0-9]+$'); do
  hdfs oev -i $C/name/current/$e -o $C/oev/$e.xml >> $LOG 2>&1
done
log "edits segments: $(ls $C/oev | wc -l), bytes $(du -sb $C/name/current | cut -f1)"
python3 -I $H/oev_count.py $C/oev/*.xml > $C/oev-count.txt 2>&1; cat $C/oev-count.txt >> $LOG

# ---- Step 6: fsimage.
try hdfs dfsadmin -safemode enter; try hdfs dfsadmin -saveNamespace; try hdfs dfsadmin -safemode leave
FI=$(newest_fsimage); log "final fsimage $(basename $FI) bytes=$(stat -c %s $FI)"
try hdfs oiv -p XML -i $FI -o $C/oiv.xml
python3 -I $H/oiv_count.py $C/oiv.xml > $C/oiv-count.txt 2>&1; cat $C/oiv-count.txt >> $LOG

# ---- Step 7: restart, /b/k28 still 32 default entries.
run hdfs --daemon stop namenode
run hdfs --daemon start namenode
nnwait || { log "STOP: step failed"; exit 1; }
hdfs dfs -getfacl /b/k28 > $C/getfacl-restart-b-k28.txt 2>&1
log "RESTART getfacl /b/k28 default_lines=$(grep -c '^default:' $C/getfacl-restart-b-k28.txt)"

# ---- Step 7b: MAX_ENTRIES = 16 NameNode.
J=$R/hadoop/share/hadoop/hdfs/hadoop-hdfs-3.4.2.jar
run hdfs --daemon stop namenode
run cp $J $R/hadoop-hdfs-3.4.2.jar.orig
run cp $R/jar16/hadoop-hdfs-3.4.2.jar $J
log "jar16 sha256 $(sha256sum $J | cut -c1-16) orig $(sha256sum $R/hadoop-hdfs-3.4.2.jar.orig | cut -c1-16)"
try hdfs --daemon start namenode
nnwait
NN=$(jps | awk '/ NameNode$/{print $1}'); log "NN(16) pid=$NN"
hdfs dfs -getfacl /b/k28 > $C/getfacl-max16-b-k28.txt 2>&1
log "MAX16 getfacl /b/k28 default_lines=$(grep -c '^default:' $C/getfacl-max16-b-k28.txt)"
boundary /b16 12 13
try hdfs --daemon stop namenode
run cp $R/hadoop-hdfs-3.4.2.jar.orig $J
log "jar restored sha256 $(sha256sum $J | cut -c1-16)"
try hdfs --daemon stop datanode
sleep 3
log "left: $(ps -u $U -o pid=,args= | awk '/proc_namenode|proc_datanode/ && !/awk/' | wc -l) daemons"
log "done"
