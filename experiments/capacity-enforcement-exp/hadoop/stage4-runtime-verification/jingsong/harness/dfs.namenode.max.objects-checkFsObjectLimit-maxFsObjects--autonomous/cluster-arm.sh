#!/usr/bin/env bash
# Stage-4 cluster tier (B3, amended 2026-11-25) for dfs.namenode.max.objects-checkFsObjectLimit-maxFsObjects--autonomous.
# Runs on pc72, one invocation per arm (arms run side by side, B3a amendment (b)).
# Usage: cluster-arm.sh <arm> setup|run|stop|teardown
#   arms: w1m0 (workload 1, M=0), w1m100k (workload 1 then 3, M=100000), w1m200k (workload 1 then 4, M=200000),
#         w2m0 (workload 2, M=0), w2m20k (workload 2, M=20000)
# Every command and its output goes to $A/out/arm.log (append).
set -uo pipefail
ARM=${1:?arm}; MODE=${2:?mode}
R=/mydata/jingsong-s4/dfs.namenode.max.objects-checkFsObjectLimit-maxFsObjects-run1
case "$ARM" in
  w1m0)    I=0; M=0;      W=1 ;;
  w1m100k) I=1; M=100000; W=1 ;;
  w1m200k) I=2; M=200000; W=1 ;;
  w2m0)    I=3; M=0;      W=2 ;;
  w2m20k)  I=4; M=20000;  W=2 ;;
  *) echo "bad arm"; exit 1 ;;
esac
A=$R/cluster/$ARM
O=$A/out
DIST=/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2
RPC=4${I}20; HTTP=4${I}70; DNP=4${I}66; DNH=4${I}64; DNI=4${I}67; SNH=4${I}68
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HADOOP_HOME=$A/hadoop HADOOP_CONF_DIR=$A/conf HADOOP_LOG_DIR=$A/logs HADOOP_PID_DIR=$A/pids
export HDFS_NAMENODE_OPTS="-Xms1g -Xmx1g -XX:+UseParallelGC" HDFS_DATANODE_OPTS="-Xmx512m"
export HADOOP_CLIENT_OPTS="-Xmx256m"
export PATH=$HADOOP_HOME/bin:$JAVA_HOME/bin:/usr/bin:/bin
mkdir -p "$O"
exec > >(tee -a "$O/arm.log") 2>&1
run() { echo "+ $*  [$(date '+%F %T %Z')]"; "$@"; local rc=$?; echo "  rc=$rc"; return $rc; }
nnpid() { cat "$A/pids/hadoop-$USER-namenode.pid" 2>/dev/null; }
mine() { ps -u "$(id -un)" -o pid=,args= | awk -v a="$A/" 'index($0, a) && /proc_(namenode|datanode|secondarynamenode)/ && !/awk/' | cut -c1-160; }
stopall() {
  for d in secondarynamenode datanode namenode; do hdfs --daemon stop $d 2>/dev/null; done; sleep 3
  local left; left=$(mine)
  if [ -n "$left" ]; then echo "  WARN daemons left:"; echo "$left"; echo "$left" | awk '{print $1}' | xargs -r kill; sleep 5; mine; else echo "  no daemon of arm $ARM left"; fi; }
die() { echo "STOP: $*"; stopall; exit 1; }
echo "=== cluster-arm.sh $ARM $MODE start $(date '+%F %T %Z') host=$(hostname) M=$M W=$W ports $RPC/$HTTP/$DNP/$DNH/$DNI/$SNH"

prop() { echo "  <property><name>$1</name><value>$2</value></property>"; }
write_conf() {  # $1 = M
  { echo '<?xml version="1.0"?><configuration>'
    prop fs.defaultFS hdfs://localhost:$RPC
    prop hadoop.tmp.dir "$A/tmp"
    echo '</configuration>'; } > "$A/conf/core-site.xml"
  { echo '<?xml version="1.0"?><configuration>'
    prop dfs.replication 1
    prop dfs.namenode.name.dir "$A/nn"
    prop dfs.datanode.data.dir "$A/dn"
    prop dfs.namenode.max.objects "$1"
    prop dfs.blocksize 1048576
    prop dfs.namenode.enable.retrycache false
    prop dfs.namenode.checkpoint.period 86400
    prop dfs.namenode.checkpoint.txns 100000000
    prop dfs.namenode.http-address localhost:$HTTP
    prop dfs.datanode.address localhost:$DNP
    prop dfs.datanode.http.address localhost:$DNH
    prop dfs.datanode.ipc.address localhost:$DNI
    prop dfs.namenode.secondary.http-address localhost:$SNH
    echo '</configuration>'; } > "$A/conf/hdfs-site.xml"
}
startall() {
  run hdfs --daemon start namenode || die "namenode start"
  run hdfs --daemon start datanode || die "datanode start"
  run hdfs --daemon start secondarynamenode || die "snn start"
  sleep 5; run jps | grep -E 'NameNode|DataNode' ; echo "  (jps lists every arm's daemons; this arm's pids: $(cat "$A"/pids/*.pid 2>/dev/null | tr '\n' ' '))"
  run timeout 300 hdfs dfsadmin -safemode wait || die "safemode wait"
  echo "  NN pid $(nnpid): $(ps -o args= -p "$(nnpid)" | tr ' ' '\n' | grep -E '^-Xm[sx]|UseParallelGC' | tr '\n' ' ')"
}
jmx() {  # $1 = label
  local j
  j=$(curl -s "http://localhost:$HTTP/jmx?qry=Hadoop:service=NameNode,name=FSNamesystemState" | python3 -I -c '
import json, sys
b = json.load(sys.stdin)["beans"][0]
print("FilesTotal=%d BlocksTotal=%d T=%d MaxObjects=%d" % (b["FilesTotal"], b["BlocksTotal"], b["FilesTotal"] + b["BlocksTotal"], b["MaxObjects"]))')
  echo "JMX arm=$ARM label=$1 ts=$(date '+%F %T %Z') $j" | tee -a "$O/jmx.csv"
}
heap() {  # $1 = label
  local p; p=$(nnpid)
  jcmd "$p" GC.class_histogram > "$O/hist-$1.txt" 2>&1
  jcmd "$p" GC.run > /dev/null 2>&1
  jstat -gc "$p" > "$O/jstat-$1.txt" 2>&1
  local h g
  h=$(awk '$4=="org.apache.hadoop.hdfs.server.namenode.INodeFile"{f=$2","$3}
           $4=="org.apache.hadoop.hdfs.server.namenode.INodeDirectory"{d=$2","$3}
           $4=="[B"{b=$2","$3}
           $4=="org.apache.hadoop.hdfs.server.blockmanagement.BlockInfoContiguous"{c=$2","$3}
           $1=="Total"{t=$2","$3}
           END{printf "INodeFile=%s INodeDirectory=%s byteArr=%s BlockInfoContiguous=%s histTotal=%s", (f?f:"0,0"), (d?d:"0,0"), (b?b:"0,0"), (c?c:"0,0"), t}' "$O/hist-$1.txt")
  g=$(awk 'NR==1{for(i=1;i<=NF;i++)c[$i]=i} NR==2{printf "U_KB=%.1f OU=%s EU=%s S0U=%s S1U=%s FGC=%s", $c["OU"]+$c["EU"]+$c["S0U"]+$c["S1U"], $c["OU"], $c["EU"], $c["S0U"], $c["S1U"], $c["FGC"]}' "$O/jstat-$1.txt")
  local j; j=$(jmx "$1" | sed 's/.*ts=[^ ]* [^ ]* [^ ]* //')
  echo "HEAP arm=$ARM label=$1 ts=$(date '+%F %T %Z') $j $h $g" | tee -a "$O/heap.csv"
}

case "$MODE" in
setup)
  [ -x "$DIST/bin/hadoop" ] || { echo "STOP: no distribution"; exit 1; }
  [ -e "$A/nn" ] && { echo "STOP: $A already set up"; exit 1; }
  mkdir -p "$A"
  run cp -a "$DIST" "$A/hadoop"
  mkdir -p "$A/conf"; cp -r "$DIST/etc/hadoop/." "$A/conf/"
  write_conf "$M"
  run ss -ltn "( sport = :$RPC or sport = :$HTTP or sport = :$DNP or sport = :$DNH or sport = :$DNI or sport = :$SNH )"
  run hdfs namenode -format -nonInteractive > "$O/format.log" 2>&1 || die "format"
  grep -E "has been successfully formatted" "$O/format.log" ;;
run)
  startall
  jmx start
  MO=$(tail -1 "$O/jmx.csv" | sed 's/.*MaxObjects=//')
  [ "$MO" = "$M" ] || die "MaxObjects $MO != $M"
  for k in a b c; do heap base-$k; [ $k = c ] || sleep 30; done
  if [ "$W" = 1 ]; then
    run hdfs dfs -mkdir -p $(seq -w 0 299 | sed 's|^|/w/d|') 2> "$O/mkdir-$M.err"
    jmx dirs
    for n in $(seq 1 300); do
      d=$(printf %03d $((n - 1)))
      seq -f "/w/d$d/f%04g" 0 999 | xargs -n 1000 hdfs dfs -touchz 2>> "$O/touchz-$M.err"
      [ $((n % 10)) = 0 ] && jmx dir$n
      [ $((n % 50)) = 0 ] && heap dir$n
    done
    echo "TOUCHZ arm=$ARM M=$M errLines=$(wc -l < "$O/touchz-$M.err") exceeded=$(grep -c 'Exceeded the configured number of objects' "$O/touchz-$M.err") other=$(grep -vc 'Exceeded the configured number of objects' "$O/touchz-$M.err")" | tee -a "$O/counts.txt"
    if [ "$ARM" = w1m100k ]; then
      run hdfs dfs -rm -skipTrash /w/d000/f0000
      jmx w3-afterrm
      run hdfs dfs -mkdir -p "/deep/$(seq -s/ -f 'd%g' 1 50)" 2> "$O/w3-deep.err"; cat "$O/w3-deep.err"
      jmx w3-afterdeep
      run hdfs dfs -touchz /after 2> "$O/w3-after.err"; cat "$O/w3-after.err"
      jmx w3-afterafter
      run hdfs dfs -ls -d /deep/$(seq -s/ -f 'd%g' 1 50) /after
      heap w3
    fi
    if [ "$ARM" = w1m200k ]; then
      stopall
      write_conf 100000
      run grep -A0 max.objects "$A/conf/hdfs-site.xml"
      startall
      jmx w4-start
      heap w4
      run hdfs dfs -touchz /x 2> "$O/w4-x.err"; cat "$O/w4-x.err"
      jmx w4-afterx
    fi
  else
    mkdir -p "$A/small"
    for i in $(seq 1 15000); do printf x > "$A/small/s$i"; done
    echo "small files: $(ls "$A/small" | wc -l), bytes: $(du -sb "$A/small" | cut -f1)"
    jmx w2-before
    run hdfs dfs -Ddfs.client.block.write.locateFollowingBlock.initial.delay.ms=10 -Ddfs.client.block.write.locateFollowingBlock.retries=10 -put "$A/small" /b 2>> "$O/put-$M.err"
    jmx w2-after
    heap w2-after
    echo "PUT arm=$ARM M=$M errLines=$(wc -l < "$O/put-$M.err") exceeded=$(grep -c 'Exceeded the configured number of objects' "$O/put-$M.err") other=$(grep -vc 'Exceeded the configured number of objects' "$O/put-$M.err") lsCount=$(hdfs dfs -count /b)" | tee -a "$O/counts.txt"
  fi
  echo "--- NN log: Exceeded lines $(grep -c 'Exceeded the configured number of objects' "$A"/logs/hadoop-*-namenode-*.log), ERROR lines:"
  grep ' ERROR ' "$A"/logs/hadoop-*-namenode-*.log | cut -c1-200 | tail -5
  stopall ;;
stop) stopall ;;
teardown)
  stopall
  run du -sh "$A"
  rm -rf "${A:?}/nn" "${A:?}/dn" "${A:?}/tmp" "${A:?}/hadoop" "${A:?}/small"
  run du -sh "$A" ;;
esac
echo "=== cluster-arm.sh $ARM $MODE end $(date '+%F %T %Z')"
