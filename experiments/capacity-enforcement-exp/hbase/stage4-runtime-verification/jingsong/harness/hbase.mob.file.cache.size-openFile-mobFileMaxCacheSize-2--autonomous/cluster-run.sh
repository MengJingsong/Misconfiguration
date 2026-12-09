#!/usr/bin/env bash
# Cluster tier (B3, as amended) for order 59. Runs ON pc89. Pseudo-distributed HBase 2.6.7 on the local FS:
# HQuorumPeer, HMaster, HRegionServer in separate JVMs, started with hbase-daemon.sh (no ssh to localhost).
# Usage:
#   cluster-run.sh setup <label>                 conf + client compile for data dir $RUN/c-<label>
#   cluster-run.sh load  <label> <C> <F> <K>     start with cache size C, create + load, check files/regions
#   cluster-run.sh arm   <label> <armname> <C> <F>  restart with C, warm-up, sample base / p1 / p2
#   cluster-run.sh stop  <label>                 stop all daemons, wait for the JVMs to exit
# Readings go to $RUN/c-<label>/readings/<arm>/ ; one ARMLINE per sample is printed and appended to
# $RUN/c-<label>/readings/samples.txt
set -uo pipefail
RUN=/mydata/jingsong-s4-hbase/hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize-2-run1
HB=$RUN/hbase
LIB=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_OPTS
ulimit -n 65536
CMD=${1:?cmd}; LABEL=${2:?label}
D=$RUN/c-$LABEL
export HBASE_CONF_DIR=$D/conf HBASE_LOG_DIR=$D/logs HBASE_PID_DIR=$D/pids
CLASSES='org.apache.hadoop.hbase.mob.CachedMobFile,org.apache.hadoop.hbase.mob.MobFile,org.apache.hadoop.hbase.regionserver.HStoreFile,org.apache.hadoop.hbase.regionserver.StoreFileReader,org.apache.hadoop.hbase.io.hfile.HFilePreadReader,org.apache.hadoop.hbase.KeyValue$KeyOnlyKeyValue'
SRV='Hadoop:service=HBase,name=RegionServer,sub=Server'
log() { echo "== $(date '+%F %T %Z') [$(date +%s)] $*"; }

prop() { echo "  <property><name>$1</name><value>$2</value></property>"; }

write_site() {  # $1 = C
  {
    echo '<?xml version="1.0"?><configuration>'
    prop hbase.cluster.distributed true
    prop hbase.rootdir "file://$D/root"
    prop hbase.wal.dir "file://$D/wal"
    prop hbase.tmp.dir "$D/tmp"
    prop hbase.zookeeper.property.dataDir "$D/zk"
    prop hbase.unsafe.stream.capability.enforce false
    prop hfile.index.block.max.size 1048576
    prop hbase.hstore.blockingStoreFiles 1000
    prop hbase.mob.cache.evict.period 3600
    prop hbase.mob.cache.evict.remain.ratio 0.5
    prop hbase.master.mob.cleaner.period 604800
    prop hbase.regionserver.metrics.period 5000
    prop hbase.mob.file.cache.size "$1"
    echo '</configuration>'
  } > "$D/conf/hbase-site.xml"
}

rs_pid() { python3 "$LIB/jvm.py" pids 'org.apache.hadoop.hbase.regionserver.HRegionServer' | python3 -c 'import sys,json;d=json.load(sys.stdin);p=d.get("pids",d) if isinstance(d,dict) else d;print(p[0] if p else "")' 2>/dev/null; }

client() { java -cp "$D/client:$(ls $HB/lib/client-facing-thirdparty/log4j*.jar | tr '\n' ':')$($HB/bin/hbase classpath)" MobCapLoad "$@"; }

start_all() {  # $1 = C
  write_site "$1"
  log "start C=$1 (site: $(grep -o 'mob.file.cache.size</name><value>[0-9]*' $D/conf/hbase-site.xml))"
  ss -ltn | grep -E ':(16000|16010|16020|16030|2181) ' && { log "PORT BUSY"; exit 2; }
  # the daemon logs are appended across restarts: count the readiness lines before this start (A5)
  local m0 o0 m1 o1
  m0=$(cat "$D"/logs/hbase-*-master-*.log 2>/dev/null | grep -c 'Master has completed initialization')
  o0=$(cat "$D"/logs/hbase-*-regionserver-*.log 2>/dev/null | grep -c 'AssignRegionHandler: Opened mobcap,')
  for d in zookeeper master regionserver; do "$HB/bin/hbase-daemon.sh" start $d; done
  python3 "$LIB/jvm.py" ready hbase regionserver --timeout 180 || { log "RS not ready"; exit 3; }
  for i in $(seq 1 90); do
    m1=$(cat "$D"/logs/hbase-*-master-*.log 2>/dev/null | grep -c 'Master has completed initialization')
    o1=$(cat "$D"/logs/hbase-*-regionserver-*.log 2>/dev/null | grep -c 'AssignRegionHandler: Opened mobcap,')
    if [ "$m1" -gt "$m0" ] && { [ "${2:-}" != wait-region ] || [ "$o1" -gt "$o0" ]; }; then break; fi
    sleep 2
  done
  [ "$m1" -gt "$m0" ] || { log "master did not initialize"; exit 3; }
  [ "${2:-}" != wait-region ] || [ "$o1" -gt "$o0" ] || { log "mobcap region not opened"; exit 3; }
  sleep 5
  log "started; RS pid $(rs_pid); master init lines $m0->$m1; mobcap opened lines $o0->$o1"
}

stop_all() {
  local pids; pids=$(ps -u "$USER" -o pid=,cmd= | awk '/[j]ava/ && /-Dproc_(master|regionserver|zookeeper)/ && index($0,"'"$D"'") {print $1}')
  log "stop (pids: $pids)"
  "$HB/bin/hbase" master stop --shutDownCluster >/dev/null 2>&1 || true
  for p in $(ps -u "$USER" -o pid=,cmd= | awk '/[j]ava/ && /-Dproc_(master|regionserver)/ && index($0,"'"$D"'") {print $1}'); do
    python3 "$LIB/jvm.py" wait-exit "$p" --timeout 120 >/dev/null || kill "$p"
  done
  "$HB/bin/hbase-daemon.sh" stop zookeeper >/dev/null 2>&1 || true
  for p in $pids; do python3 "$LIB/jvm.py" wait-exit "$p" --timeout 60 >/dev/null || { kill "$p"; sleep 3; }; done
  log "stopped; java left: $(ps -u "$USER" -o pid=,comm= | awk '$2=="java"' | wc -l)"
}

sample() {  # $1 = arm, $2 = C, $3 = phase
  local RS out; RS=$(rs_pid); out=$D/readings/$1; mkdir -p "$out"
  local fdm fda
  fdm=$(ls -l /proc/$RS/fd 2>/dev/null | grep -c '/mobdir/')
  fda=$(ls /proc/$RS/fd 2>/dev/null | wc -l)
  python3 "$LIB/jvm.py" jmx "$RS" "$SRV" mobFileCacheCount mobFileCacheMissCount mobFileCacheEvictedCount mobFileCacheAccessCount ByteBuffAllocatorUsedBufferCount ByteBuffAllocatorTotalBufferCount ByteBuffAllocatorPoolAllocationBytes ByteBuffAllocatorHeapAllocationBytes > "$out/$3.jmx.json" 2>&1
  python3 "$LIB/jvm.py" live-heap "$RS" --classes "$CLASSES" > "$out/$3.heap.json" 2>&1
  ls -l /proc/$RS/fd > "$out/$3.fds.txt" 2>&1
  local line
  line=$(python3 - "$out/$3.jmx.json" "$out/$3.heap.json" <<'EOF'
import json,sys
def ld(p):
    try: return json.load(open(p))
    except Exception: return {}
j=ld(sys.argv[1]); h=ld(sys.argv[2])
vals=j.get('values',j.get('attributes',j))
def g(k):
    v=vals.get(k,'NA') if isinstance(vals,dict) else 'NA'
    return v
cl=h.get('classes',{})
def ci(k): return cl.get(k,{}).get('instances','NA')
print("bbaUsed=%s bbaTotal=%s bbaPoolBytes=%s bbaHeapBytes=%s " % (g('ByteBuffAllocatorUsedBufferCount'),g('ByteBuffAllocatorTotalBufferCount'),g('ByteBuffAllocatorPoolAllocationBytes'),g('ByteBuffAllocatorHeapAllocationBytes')), end='')
print("jmxCount=%s jmxMiss=%s jmxEvicted=%s jmxAccess=%s liveHeap=%s CachedMobFile=%s HFilePreadReader=%s StoreFileReader=%s HStoreFile=%s KeyOnlyKeyValue=%s" % (
 g('mobFileCacheCount'),g('mobFileCacheMissCount'),g('mobFileCacheEvictedCount'),g('mobFileCacheAccessCount'),
 h.get('live_bytes','NA'),ci('org.apache.hadoop.hbase.mob.CachedMobFile'),ci('org.apache.hadoop.hbase.io.hfile.HFilePreadReader'),
 ci('org.apache.hadoop.hbase.regionserver.StoreFileReader'),ci('org.apache.hadoop.hbase.regionserver.HStoreFile'),
 ci('org.apache.hadoop.hbase.KeyValue$KeyOnlyKeyValue')))
EOF
)
  local s="O59C ARM=$1 CAP=$2 PHASE=$3 epoch=$(date +%s) rspid=$RS mobFds=$fdm allFds=$fda $line"
  echo "$s" | tee -a "$D/readings/samples.txt"
}

case $CMD in
  setup)
    mkdir -p "$D"/{conf,logs,pids,client,readings}
    cp -r "$HB"/conf/* "$D/conf/"
    cat >> "$D/conf/hbase-env.sh" <<EOF
# order 59 (B3a as amended)
export JAVA_HOME=$JAVA_HOME
export HBASE_HEAPSIZE=2g
export HBASE_MANAGES_ZK=true
export HBASE_LOG_DIR=$D/logs
export HBASE_PID_DIR=$D/pids
EOF
    write_site 1000
    cp "$RUN/harness/MobCapLoad.java" "$D/client/"
    (cd "$D/client" && javac -cp "$($HB/bin/hbase classpath)" MobCapLoad.java) && log "client compiled"
    ;;
  load)
    C=$3; F=$4; K=$5
    start_all "$C"
    client create 2>&1 | grep -E '^MOBCAP|Exception'
    client load "$F" "$K" 2>&1 | grep -E '^MOBCAP|Exception' 
    n=$(ls "$D"/root/mobdir/data/default/mobcap/*/f | wc -l)
    log "MOB files: $n"
    echo "list_regions 'mobcap'" | "$HB/bin/hbase" shell -n 2>/dev/null | grep -E 'mobcap|rows' | head -5
    log "region dirs: $(ls -d "$D"/root/data/default/mobcap/*/ | wc -l); ref files: $(ls "$D"/root/data/default/mobcap/*/f | wc -l)"
    du -sb "$D/root/mobdir" "$D/root/data" "$D/wal" 2>/dev/null
    stop_all
    ;;
  arm)
    ARM=$3; C=$4; F=$5
    start_all "$C" wait-region
    RS=$(rs_pid)
    log "RS heap flags: $(/usr/lib/jvm/java-8-openjdk-amd64/bin/jcmd "$RS" VM.flags 2>/dev/null | tr ' ' '\n' | grep -E 'MaxHeapSize|UseConcMarkSweepGC|UseG1GC|UseParallelGC' | tr '\n' ' ')"
    mkdir -p "$D/readings/$ARM"
    client warm 2>&1 | grep '^MOBCAP' | sed "s/^/warm: /" | tee -a "$D/readings/$ARM/client.txt"
    python3 "$LIB/jvm.py" direct "$RS" > /dev/null 2>&1   # starts the local JMX agent before the baseline
    sleep 15
    sample "$ARM" "$C" base
    client read "$F" 1 2>&1 | grep -E '^MOBCAP|Exception' | head -20 | sed "s/^/pass1: /" | tee -a "$D/readings/$ARM/client.txt"
    sleep 25
    sample "$ARM" "$C" p1
    client read "$F" 1 2>&1 | grep -E '^MOBCAP|Exception' | head -20 | sed "s/^/pass2: /" | tee -a "$D/readings/$ARM/client.txt"
    sleep 25
    sample "$ARM" "$C" p2
    cp "$D"/logs/hbase-*-regionserver-*.log "$D/readings/$ARM/rs.log" 2>/dev/null
    stop_all
    ;;
  stop)
    stop_all
    ;;
  *) echo "unknown $CMD"; exit 1 ;;
esac
