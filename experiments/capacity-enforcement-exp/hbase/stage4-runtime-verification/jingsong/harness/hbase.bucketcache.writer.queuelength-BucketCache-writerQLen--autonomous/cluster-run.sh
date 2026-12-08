#!/usr/bin/env bash
# Stage-4 order 36, cluster tier (B3 as amended A5-A9). Runs ON pc99 from $B/harness (copied from pc63).
# usage: cluster-run.sh precheck              copy the distribution, fetch Byteman, parse-check the rule (no daemons)
#        cluster-run.sh instcheck             throw-away start (Q=8, agent on, no table): log lines, flags, one sample
#        cluster-run.sh load                  start (Q=64, agent off), PE load, flush, major compaction, wait, stop
#        cluster-run.sh run <label> <Q> <on|off>   one measured run (fresh start of ZK, master and RS; 180 s scan loop)
#        cluster-run.sh stopall               stop every daemon of this run folder and check nothing is left
set -uo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin:/usr/sbin:/sbin
unset HADOOP_HOME HBASE_HOME
B=/mydata/jingsong-s4-hbase/hbase.bucketcache.writer.queuelength-BucketCache-writerQLen-run1
C=$B/cluster; H=$C/hbase; BM=$C/byteman; HN=$B/harness
JCMD=$JAVA_HOME/bin/jcmd
T=3; P=53
MODE=${1:?mode}
mkdir -p "$C/out"
LBL=${2:-}
LOG=$C/cluster-run-$MODE${LBL:+-$LBL}.log
exec > >(tee -a "$LOG") 2>&1
ts() { echo "[$(date '+%F %T %Z') epoch=$(date +%s)] $*"; }
ts "cluster-run.sh $* on $(hostname -s); which hadoop: $(command -v hadoop || echo none)"
owner=$(cat /mydata/s4/NODE-LOCK/owner 2>/dev/null || echo none)
ts "NODE-LOCK owner: $owner"
case "$owner" in "jingsong-hbase-s4 o36 "*) ;; *) ts "LOCK NOT OURS - stop"; exit 3;; esac

javas() { ps -eo user,pid,args | awk -v u="$USER" '$1==u && $3 ~ /java$/' ; }
ports() { ss -ltn | grep -E ':(2181|16000|16010|16020|16030)\b' || true; }

write_site() { # $1 = Q
  mkdir -p "$C/conf"
  cp -r "$H/conf/." "$C/conf/"
  cat > "$C/conf/hbase-site.xml" <<EOF
<?xml version="1.0"?>
<configuration>
  <property><name>hbase.cluster.distributed</name><value>true</value></property>
  <property><name>hbase.rootdir</name><value>file://$C/data/hbase</value></property>
  <property><name>hbase.tmp.dir</name><value>$C/data/tmp</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>$C/data/zk</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
  <property><name>hbase.bucketcache.ioengine</name><value>offheap</value></property>
  <property><name>hbase.bucketcache.size</name><value>2048</value></property>
  <property><name>hbase.bucketcache.writer.threads</name><value>3</value></property>
  <property><name>hbase.bucketcache.writer.queuelength</name><value>$1</value></property>
  <property><name>hbase.server.allocator.pool.enabled</name><value>false</value></property>
  <property><name>hbase.rs.cacheblocksonwrite</name><value>false</value></property>
  <property><name>hbase.rs.prefetchblocksonopen</name><value>false</value></property>
  <property><name>hbase.regionserver.handler.count</name><value>30</value></property>
</configuration>
EOF
}

setenv() { # $1 = run dir, $2 = on|off
  export HBASE_CONF_DIR=$C/conf HBASE_LOG_DIR=$1/logs HBASE_PID_DIR=$C/pids HBASE_MANAGES_ZK=true
  export HBASE_HEAPSIZE=1G
  export HBASE_OPTS="-Djava.net.preferIPv4Stack=true"   # non-empty: bin/hbase then adds no CMS flag (A6)
  local agent=""
  [ "$2" = on ] && agent="-javaagent:$BM/byteman.jar=script:$BM/slow-writer.btm -Dorg.jboss.byteman.verbose=true"
  export HBASE_REGIONSERVER_OPTS="-Xms4g -Xmx4g -XX:MaxDirectMemorySize=3g -XX:+UseG1GC -Xloggc:$1/rs-gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps $agent"
  mkdir -p "$1/logs" "$C/pids"
}

wait_gone() { for i in $(seq 1 180); do kill -0 "$1" 2>/dev/null || return 0; sleep 1; done; ts "pid $1 still alive after 180 s"; return 1; }

start_all() { # $1 = run dir
  local t0=$(date +%s)
  for d in zookeeper master regionserver; do "$H/bin/hbase-daemon.sh" start $d; sleep 2; done
  for i in $(seq 1 240); do grep -q 'Master has completed initialization' "$1"/logs/*master*.log 2>/dev/null && break; sleep 1; done
  ts "master initialised after $(( $(date +%s) - t0 )) s"
  MPID=$(cat "$C/pids/hbase-$USER-master.pid"); RSPID=$(cat "$C/pids/hbase-$USER-regionserver.pid"); ZPID=$(cat "$C/pids/hbase-$USER-zookeeper.pid")
  ts "pids zk=$ZPID master=$MPID rs=$RSPID"
}

stop_all() {
  local mp rp zp
  mp=$(cat "$C/pids/hbase-$USER-master.pid" 2>/dev/null); rp=$(cat "$C/pids/hbase-$USER-regionserver.pid" 2>/dev/null); zp=$(cat "$C/pids/hbase-$USER-zookeeper.pid" 2>/dev/null)
  ts "stopping master+rs (shutDownCluster)"; timeout 150 "$H/bin/hbase" master stop --shutDownCluster > "$C/out/last-stop.out" 2>&1
  [ -n "$mp" ] && { wait_gone "$mp" || kill "$mp"; }; [ -n "$rp" ] && { wait_gone "$rp" || kill "$rp"; }
  [ -n "$mp" ] && wait_gone "$mp"; [ -n "$rp" ] && wait_gone "$rp"
  "$H/bin/hbase-daemon.sh" stop zookeeper; [ -n "$zp" ] && { wait_gone "$zp" || kill "$zp"; wait_gone "$zp"; }
  sleep 2
  ts "after stop: java of $USER:"; javas; ts "ports:"; ports
}

rsjmx() { curl -s --max-time 20 "http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server"; }
jget() { python3 -c 'import sys,json
d=json.load(sys.stdin)["beans"][0]
print(" ".join(str(d.get(k,"NA")) for k in sys.argv[1:]))' "$@"; }

wait_regions() { # $1 = expected regionCount
  for i in $(seq 1 300); do
    rc=$(rsjmx | jget regionCount 2>/dev/null); [ "$rc" = "$1" ] && { ts "regionCount=$rc after $i s"; return 0; }; sleep 1
  done; ts "regionCount never reached $1 (last $rc)"; return 1
}

# one sample: histogram (forces a full GC; live objects) + RS JMX. Appends a row to samples.tsv
sample() { # $1 run dir, $2 tag, $3 t_rel
  local f=$1/hist-$2.txt t1 t2
  t1=$(date +%s.%N)
  $JCMD "$RSPID" GC.class_histogram > "$f" 2>&1
  t2=$(date +%s.%N)
  rsjmx > "$1/jmx-$2.json"
  local rqe hfb bb tot
  rqe=$(awk '$4=="org.apache.hadoop.hbase.io.hfile.bucket.BucketCache$RAMQueueEntry"{print $2" "$3}' "$f"); rqe=${rqe:-"0 0"}
  hfb=$(awk '$4=="org.apache.hadoop.hbase.io.hfile.HFileBlock"{print $2" "$3}' "$f"); hfb=${hfb:-"0 0"}
  bb=$(awk '$4=="[B"{print $2" "$3}' "$f"); tot=$(awk '$1=="Total"{print $2" "$3}' "$f")
  local jm; jm=$(jget blockCacheFailedInsertionCount blockCacheCount l2CacheCount l2CacheHitCount l2CacheMissCount blockCacheSize < "$1/jmx-$2.json" 2>/dev/null || echo "NA NA NA NA NA NA")
  printf '%s\t%s\t%.1f\t%s\t%s\t%s\t%s\t%s\t%.2f\n' "$2" "$3" "$t1" "$rqe" "$hfb" "$bb" "$tot" "$jm" "$(awk -v a="$t1" -v b="$t2" 'BEGIN{print b-a}')" | tr ' ' '\t' >> "$1/samples.tsv"
  grep -E 'BucketCache\$RAMQueueEntry$|io\.hfile\.HFileBlock$|\[B$|^Total' "$f" | sed "s/^/  $2 /"
  gzip -f "$f"
}

checks() { # $1 run dir, $2 Q, $3 on|off
  local L=$1/logs
  grep -h 'Started bucket cache' "$L"/*regionserver*.log | tee "$1/check-writerQLen.txt"
  grep -hE 'Allocating BlockCache|BucketCache.*Instantiating|ByteBuffAllocator|pool' "$L"/*regionserver*.log | head -5 >> "$1/check-writerQLen.txt"
  grep -hiE 'inserting trigger|possible trigger|byteman' "$L"/*regionserver*.out | head -10 | tee "$1/check-byteman.txt"
  echo "byteman lines in .out: $(grep -ciE 'byteman|trigger' "$L"/*regionserver*.out)" | tee -a "$1/check-byteman.txt"
  $JCMD "$RSPID" VM.flags > "$1/vmflags.txt" 2>&1; tr ' ' '\n' < "$1/vmflags.txt" | grep -E 'MaxHeapSize|InitialHeapSize|UseG1GC|UseConcMark|MaxDirect' | sed 's/^/  flag /'
  ps -o args= -p "$RSPID" | tr ' ' '\n' | grep -E '^-javaagent|^-Xm|^-XX:\+Use' | sed 's/^/  cmdline /'
  curl -s --max-time 20 "http://localhost:16030/conf" > "$1/conf-full.xml"
  python3 - "$1/conf-full.xml" > "$1/conf-effective.txt" <<'PY'
import sys, xml.etree.ElementTree as E
keys = {"hbase.bucketcache.writer.queuelength","hbase.bucketcache.writer.threads","hbase.bucketcache.ioengine",
        "hbase.bucketcache.size","hbase.server.allocator.pool.enabled","hbase.rs.cacheblocksonwrite",
        "hbase.rs.prefetchblocksonopen","hbase.regionserver.handler.count","hbase.bucketcache.queue.addition.waittime",
        "hbase.regionserver.metahandler.count","hbase.regionserver.replication.handler.count"}
for p in E.parse(sys.argv[1]).getroot().iter("property"):
    n = p.findtext("name")
    if n in keys: print(n, "=", p.findtext("value"))
PY
  sed 's/^/  conf /' "$1/conf-effective.txt"
}

case $MODE in
precheck)
  [ -d "$H" ] || cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H"
  "$H/bin/hbase" version 2>&1 | head -1; ls "$H/lib" | wc -l
  mkdir -p "$BM"
  [ -f "$BM/byteman.jar" ] || curl -fsSL -o "$BM/byteman.jar" https://repo1.maven.org/maven2/org/jboss/byteman/byteman/4.0.23/byteman-4.0.23.jar
  md5sum "$BM/byteman.jar"; ls -la "$BM/byteman.jar"
  cp "$HN/slow-writer.btm" "$BM/slow-writer.btm"; cat "$BM/slow-writer.btm"
  write_site 8; export HBASE_CONF_DIR=$C/conf
  CP="$BM/byteman.jar:$H/lib/*"
  ts "bmcheck (TestScript) of slow-writer.btm against the distribution's classes"
  java -cp "$CP" org.jboss.byteman.check.TestScript -v "$BM/slow-writer.btm" 2>&1 | tail -15
  ts "ports busy:"; ports; ts "java of $USER:"; javas; free -g | head -2; df -h /mydata | tail -1
  ;;
instcheck)
  write_site 8; RD=$C/out/instcheck; rm -rf "$RD"; mkdir -p "$RD"; setenv "$RD" on
  start_all "$RD"; wait_regions 2
  checks "$RD" 8 on
  sample "$RD" S0 -1; cat "$RD/samples.tsv"
  stop_all
  ;;
load)
  write_site 64; RD=$C/out/load; mkdir -p "$RD"; setenv "$RD" off
  start_all "$RD"; wait_regions 2
  ts "PE sequentialWrite 10 x 400000 rows"
  "$H/bin/hbase" pe --nomapred --presplit=10 --valueSize=1000 --rows=400000 --writeToWAL=false --blockSize=65536 \
     --splitPolicy=org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy sequentialWrite 10 > "$RD/pe-load.log" 2>&1
  ts "PE exit $?"; grep -E 'Finished|rows|ERROR|Exception' "$RD/pe-load.log" | tail -15
  echo "flush 'TestTable'" | "$H/bin/hbase" shell -n > "$RD/flush.out" 2>&1; ts "flush exit $?"
  sleep 10
  echo "major_compact 'TestTable'" | "$H/bin/hbase" shell -n > "$RD/compact.out" 2>&1; ts "major_compact exit $?"
  stable=0
  for i in $(seq 1 120); do
    sleep 10
    read -r sf cq rc < <(rsjmx | jget storeFileCount compactionQueueLength regionCount)
    nf=$(find "$C/data/hbase/data/default/TestTable" -path '*/info0/*' -type f | wc -l)
    ts "storeFileCount=$sf compactionQueueLength=$cq regionCount=$rc filesOnDisk=$nf"
    if [ "$cq" = 0 ] && [ "$nf" = 10 ]; then stable=$((stable+1)); else stable=0; fi
    [ $stable -ge 3 ] && break
  done
  echo "describe 'TestTable'" | "$H/bin/hbase" shell -n > "$RD/describe.out" 2>&1; grep -E "NAME|BLOCKSIZE|SPLIT" "$RD/describe.out" | head
  find "$C/data/hbase/data/default/TestTable" -path '*/info0/*' -type f -printf '%s %p\n' | sort -k2 | tee "$RD/files.txt"
  du -sh "$C/data/hbase"
  stop_all
  ;;
run)
  LABEL=${2:?label}; Q=${3:?Q}; AG=${4:?on|off}
  RD=$C/out/run-$LABEL; [ -e "$RD" ] && { ts "$RD exists - refusing to overwrite"; exit 4; }
  mkdir -p "$RD"; write_site "$Q"; setenv "$RD" "$AG"
  echo "label=$LABEL Q=$Q agent=$AG T=$T P=$P bound=$(( T*(2*Q+1)+P ))" | tee "$RD/run.txt"
  printf 'tag\tt_rel\tepoch\trqe\trqe_bytes\thfb\thfb_bytes\tB_count\tB_bytes\ttotal_count\ttotal_bytes\tfailed\tblockCacheCount\tl2CacheCount\tl2Hit\tl2Miss\tblockCacheSize\thist_secs\n' > "$RD/samples.tsv"
  start_all "$RD"; wait_regions 12 || { stop_all; exit 5; }
  ts "settle 30 s"; sleep 30
  checks "$RD" "$Q" "$AG"
  sample "$RD" S0 -1
  ts "scan loop start (180 s)"
  T0=$(date +%s)
  setsid timeout 180 bash -c "while true; do '$H/bin/hbase' pe --nomapred --rows=400000 scan 10 >> '$RD/pe-scan.log' 2>&1; echo \"pe-iteration-end \$(date +%s)\" >> '$RD/pe-scan.log'; done" &
  LOOP=$!
  for k in $(seq 1 12); do
    now=$(date +%s); tgt=$((T0 + 15*k)); [ $tgt -gt $now ] && sleep $((tgt - now))
    sample "$RD" "S$k" "$(( $(date +%s) - T0 ))"
  done
  wait $LOOP; ts "scan loop ended (rc $?)"
  sleep 2
  left=$(ps -eo user,pid,args | awk -v u="$USER" '$1==u && /PerformanceEvaluation/ && !/awk/ {print $2}')
  [ -n "$left" ] && { ts "killing leftover PE: $left"; kill $left; sleep 3; }
  sample "$RD" S13 "$(( $(date +%s) - T0 ))"
  grep -c 'pe-iteration-end' "$RD/pe-scan.log" | sed 's/^/  PE iterations ended: /'
  grep -hE 'Finished class|Exception' "$RD/pe-scan.log" | sort | uniq -c | sort -rn | head -5
  grep -c 'Rule.execute called' "$RD"/logs/*regionserver*.out 2>/dev/null | sed 's/^/  Rule.execute lines: /'
  stop_all
  gzip -f "$RD"/logs/*regionserver*.out 2>/dev/null
  ts "samples:"; column -t "$RD/samples.tsv"
  ;;
stopall)
  setenv "$C/out/stopall" off; stop_all ;;
esac
ts "done $MODE"
