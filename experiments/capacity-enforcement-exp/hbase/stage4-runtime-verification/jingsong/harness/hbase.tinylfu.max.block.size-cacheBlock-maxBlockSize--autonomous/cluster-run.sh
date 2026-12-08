#!/usr/bin/env bash
# Cluster tier (B3, as amended A5-A8) for hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize--autonomous, order 33.
# Runs ON the node (pc99). Usage: cluster-run.sh precheck | instcheck | load | run <C1|C2|C3|C4|C1b> | stopall
#   precheck:  distribution copy, conf (no daemon started, no reading).
#   instcheck: instrument check before the freeze on a cluster WITHOUT the case's tables: knob 2097152, table 'ic'
#              (3 rows x 1000 B through wl.rb), conf servlet, thread grep, JMX and histogram parsing; drops 'ic'.
#   load:      start, create capt / capt_small (DisabledRegionSplitPolicy, A6), load with wl.rb, flush,
#              major compact, wait for one HFile per table and compaction_state NONE, record layout, stop.
#   run X:     set the knob for run X (C1/C1b: absent, C2: 1048576, C3: 1114112, C4: 524288), start all three
#              daemons, wait for regions + 30 s, policy/knob check, S0 / R1 / S1 / R2 / S2 / R3 / S3 (JMX after a
#              35 s wait, then a GC.class_histogram live-heap reading), WARN grep, stop.
# Pseudo-distributed (ZooKeeper, HMaster, HRegionServer JVMs) started with hbase-daemon.sh (no ssh to localhost).
set -uo pipefail
MODE=${1:?precheck|instcheck|load|run X|stopall}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/local/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_HOME HBASE_OPTS
JCMD=$JAVA_HOME/bin/jcmd; JSTAT=$JAVA_HOME/bin/jstat
B=/mydata/jingsong-s4-hbase/hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize-run1
HV=$B/harness; C=$B/cluster; H=$C/hbase; CONF=$C/conf; D=$C/data
mkdir -p "$C/out"
export HBASE_CONF_DIR=$CONF HBASE_PID_DIR=$C/pids
TAG=$MODE; [ "$MODE" = run ] && TAG=run-${2:?run C1|C2|C3|C4|C1b}
LOG=$C/cluster-run-$TAG.log
exec > >(tee -a "$LOG") 2>&1
ts() { echo "$(date '+%F %T %Z') epoch $(date +%s) ($(date -u '+%T UTC'))"; }
echo "=== cluster-run.sh $MODE ${2:-} start $(ts) host $(hostname -s)"
grep -q ' o33 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o33: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
run() { echo "+ $*"; "$@"; local rc=$?; echo "rc=$rc"; return $rc; }
PORTS='22181|26000|26010|26020|26030'
JMX='http://localhost:26030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server'
KEY=hbase.tinylfu.max.block.size

write_site() { # $1 = knob value or empty
  cat > "$CONF/hbase-site.xml" <<EOF
<?xml version="1.0"?>
<?xml-stylesheet type="text/xsl" href="configuration.xsl"?>
<configuration>
  <property><name>hbase.cluster.distributed</name><value>true</value></property>
  <property><name>hbase.tmp.dir</name><value>$C/tmp</value></property>
  <property><name>hbase.rootdir</name><value>file://$D/root</value></property>
  <property><name>hbase.wal.dir</name><value>file://$D/wal</value></property>
  <property><name>hbase.zookeeper.quorum</name><value>localhost</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>$C/zk</value></property>
  <property><name>hbase.zookeeper.property.clientPort</name><value>22181</value></property>
  <property><name>hbase.master.port</name><value>26000</value></property>
  <property><name>hbase.master.info.port</name><value>26010</value></property>
  <property><name>hbase.regionserver.port</name><value>26020</value></property>
  <property><name>hbase.regionserver.info.port</name><value>26030</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
  <property><name>hfile.block.cache.policy</name><value>TinyLFU</value></property>
  <property><name>hfile.block.cache.size</name><value>0.4</value></property>
  <property><name>hbase.rs.prefetchblocksonopen</name><value>false</value></property>
  <property><name>hbase.rs.cacheblocksonwrite</name><value>false</value></property>
EOF
  if [ -n "$1" ]; then
    echo "  <property><name>$KEY</name><value>$1</value></property>" >> "$CONF/hbase-site.xml"
  fi
  echo "</configuration>" >> "$CONF/hbase-site.xml"
  echo "--- hbase-site.xml:"; cat "$CONF/hbase-site.xml"
}

pidof_d() { cat "$C/pids/hbase-$USER-$1.pid" 2>/dev/null; }

start_all() { # $1 = log dir
  export HBASE_LOG_DIR=$1; mkdir -p "$1"
  export HBASE_REGIONSERVER_OPTS="-Xms2g -Xmx2g -Xloggc:$1/rs-gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"
  ss -ltn | grep -E ":($PORTS) " && { echo "PORTS BUSY"; exit 5; }
  for d in zookeeper master regionserver; do run "$H/bin/hbase-daemon.sh" start $d; sleep 2; done
  local t0=$(date +%s)
  until grep -q 'Master has completed initialization' "$1"/hbase-*-master-*.log 2>/dev/null; do
    sleep 2; [ $(( $(date +%s) - t0 )) -gt 240 ] && { echo "MASTER INIT TIMEOUT"; return 1; }
  done
  echo "master initialised after $(( $(date +%s) - t0 )) s"
  until curl -sf "$JMX" > /dev/null; do sleep 2; [ $(( $(date +%s) - t0 )) -gt 300 ] && { echo "RS JMX TIMEOUT"; return 1; }; done
  echo "rs jmx up after $(( $(date +%s) - t0 )) s; pids: zk $(pidof_d zookeeper) master $(pidof_d master) rs $(pidof_d regionserver)"
}

wait_pid() { # pid timeout
  local p=$1 t0=$(date +%s)
  while kill -0 "$p" 2>/dev/null; do sleep 1; [ $(( $(date +%s) - t0 )) -gt $2 ] && return 1; done; return 0
}

stop_all() {
  local zk=$(pidof_d zookeeper) ms=$(pidof_d master) rs=$(pidof_d regionserver)
  echo "--- stop: zk=$zk master=$ms rs=$rs $(ts)"
  run timeout 180 "$H/bin/hbase" master stop --shutDownCluster
  for p in $rs $ms; do
    wait_pid "$p" 180 || { echo "pid $p still alive: TERM"; kill "$p"; wait_pid "$p" 60 || { echo "KILL $p"; kill -9 "$p"; }; }
  done
  run "$H/bin/hbase-daemon.sh" stop zookeeper
  [ -n "$zk" ] && { wait_pid "$zk" 60 || { kill "$zk"; wait_pid "$zk" 30 || kill -9 "$zk"; }; }
  echo "--- after stop: java procs: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l); ports: $(ss -ltn | grep -cE ":($PORTS) ") $(ts)"
}

jmxsnap() { # $1 = out file
  curl -s "$JMX" > "$1.raw"
  python3 - "$1.raw" > "$1" <<'PY'
import json,sys
b=json.load(open(sys.argv[1]))['beans'][0]
keys=['regionCount','blockCacheSize','blockCacheCount','blockCacheDataBlockCount','blockCacheFailedInsertionCount',
      'blockCacheFreeSize','blockCacheMissCount','blockCacheDataMissCount','blockCacheBloomChunkMissCount',
      'blockCacheHitCount','blockCacheEvictionCount','memStoreSize','storeFileCount']
print(json.dumps({k:b.get(k) for k in keys}))
PY
  echo "JMX $(basename $1): $(cat $1)"
  gzip -f "$1.raw"
}

heapsnap() { # $1 = prefix. GC.class_histogram forces a full GC; Total = live heap (TLAB-free, A7)
  local rs=$(pidof_d regionserver)
  $JCMD "$rs" GC.class_histogram > "$1-hist.txt" 2>&1
  $JSTAT -gc "$rs" > "$1-jstat.txt" 2>&1
  grep -E '^Total| \[B$|TinyLfuBlockCache$|io\.hfile\.HFileBlock$|ExclusiveMemHFileBlock$|SharedMemHFileBlock$|BlockCacheKey$' "$1-hist.txt" > "$1-hist-excerpt.txt"
  echo "HIST $(basename $1): $(grep -E '^Total' "$1-hist.txt") | $(grep -E ' \[B$' "$1-hist.txt")"
  echo "JSTAT $(basename $1): $(tail -1 "$1-jstat.txt")"
  gzip -f "$1-hist.txt"
}

wl() { # MODE T N VS outfile
  echo "--- wl MODE=$1 T=$2 N=$3 VS=$4 start $(ts)"
  MODE=$1 T=$2 N=$3 VS=$4 "$H/bin/hbase" shell -n "$HV/wl.rb" > "$5" 2>&1
  echo "rc=$? wl $1 $2 end $(ts): $(grep -E 'read_bytes=|wrote_rows=' "$5" | tail -1)"
}

policy_check() { # $1 = out dir
  local O=$1 RS=$(pidof_d regionserver)
  echo "--- policy check (RS pid $RS) $(ts)"
  $JCMD "$RS" Thread.print > "$O/threads.txt" 2>&1
  {
    echo "TinyLfuBlockCacheStatsExecutor threads: $(grep -c '^"TinyLfuBlockCacheStatsExecutor' "$O/threads.txt")"
    echo "LruBlockCache.EvictionThread threads: $(grep -c '^".*\.LruBlockCache\.EvictionThread"' "$O/threads.txt")"
    echo "LruAdaptiveBlockCache.EvictionThread threads: $(grep -c '^".*\.LruAdaptiveBlockCache\.EvictionThread"' "$O/threads.txt")"
    echo "BucketCache writer threads: $(grep -c '^"BucketCacheWriter' "$O/threads.txt")"
    $JCMD "$RS" VM.flags 2>&1 | grep -oE 'MaxHeapSize=[0-9]+|InitialHeapSize=[0-9]+|UseConcMarkSweepGC|UseG1GC|UseParallelGC' | tr '\n' ' '; echo
  } | tee "$O/threads-vmflags.txt"
  curl -s 'http://localhost:26030/conf' > "$O/conf-servlet.xml"
  python3 - "$O/conf-servlet.xml" <<'PY' | tee "$O/conf-effective.txt"
import sys,re
t=open(sys.argv[1]).read()
for k in ['hfile.block.cache.policy','hfile.block.cache.size','hbase.tinylfu.max.block.size','hbase.bucketcache.ioengine']:
    m=re.search(r'<property><name>'+re.escape(k)+r'</name><value>([^<]*)</value>.*?<source>([^<]*)</source>',t)
    print('CONF',k,'=',m.group(1) if m else '(absent)', '| source', m.group(2) if m else '-')
PY
  gzip -f "$O/conf-servlet.xml"
  grep -h 'Allocating BlockCache' "$O"/logs/hbase-*-regionserver-*.log | cut -c1-300 | tee "$O/blockcache-log.txt"
}

wait_regions() { # $1 = expected count
  local t0=$(date +%s) rc=""
  while :; do
    rc=$(curl -s "$JMX" | python3 -c "import json,sys;print(json.load(sys.stdin)['beans'][0].get('regionCount'))" 2>/dev/null)
    [ "$rc" = "$1" ] && break
    [ $(( $(date +%s) - t0 )) -gt 300 ] && { echo "REGIONS TIMEOUT ($rc/$1)"; return 1; }
    sleep 3
  done
  echo "regions open: $rc/$1 after $(( $(date +%s) - t0 )) s"
}

case $MODE in
  precheck)
    [ -e "$H" ] && { echo "distribution copy exists"; } || run cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H"
    mkdir -p "$CONF"; cp "$H"/conf/* "$CONF"/
    cat >> "$CONF/hbase-env.sh" <<'EOF'
# --- stage-4 o33 (B3a as amended A5): explicit heaps (shipped default here is 30 GiB per JVM).
# HBASE_REGIONSERVER_OPTS (-Xms2g -Xmx2g + GC log) is exported by cluster-run.sh; it follows the heap settings.
export HBASE_HEAPSIZE=1g
export HBASE_MANAGES_ZK=true
EOF
    write_site ""
    "$H/bin/hbase" version 2>&1 | head -1
    ls "$H/lib" | wc -l
    tail -4 "$CONF/hbase-env.sh"
    ss -ltn | grep -E ":($PORTS) " || echo "ports free"
    df -h /mydata | tail -1
    ;;
  instcheck)
    O=$C/out/instcheck; mkdir -p "$O"
    write_site 2097152
    start_all "$O/logs" || { stop_all; exit 6; }
    sleep 15
    policy_check "$O"
    jmxsnap "$O/M0.json"; heapsnap "$O/M0"
    printf "create 'ic', {NAME=>'f', BLOCKSIZE=>65536, COMPRESSION=>'NONE', DATA_BLOCK_ENCODING=>'NONE', BLOCKCACHE=>true}\n" | "$H/bin/hbase" shell -n > "$O/ic-create.txt" 2>&1
    wl write ic 3 1000 "$O/ic-write.txt"
    printf "flush 'ic'\n" | "$H/bin/hbase" shell -n > "$O/ic-flush.txt" 2>&1
    wl read ic 3 0 "$O/ic-read.txt"
    sleep 35
    jmxsnap "$O/M1.json"; heapsnap "$O/M1"
    printf "disable 'ic'\ndrop 'ic'\n" | "$H/bin/hbase" shell -n > "$O/ic-drop.txt" 2>&1
    write_site ""
    stop_all
    rm -rf "$D" "$C/zk" "$C/tmp"
    ;;
  load)
    write_site ""
    start_all "$C/logs-load" || { stop_all; exit 6; }
    O=$C/out/load; mkdir -p "$O"
    cat > "$O/create.rb" <<'EOF'
create 'capt',       {NAME=>'f', BLOCKSIZE=>'65536', COMPRESSION=>'NONE', DATA_BLOCK_ENCODING=>'NONE', BLOCKCACHE=>'true'}, {SPLIT_POLICY=>'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}
create 'capt_small', {NAME=>'f', BLOCKSIZE=>'65536', COMPRESSION=>'NONE', DATA_BLOCK_ENCODING=>'NONE', BLOCKCACHE=>'true'}, {SPLIT_POLICY=>'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}
describe 'capt'
describe 'capt_small'
exit
EOF
    "$H/bin/hbase" shell -n "$O/create.rb" > "$O/create.out" 2>&1; echo "create rc=$?"
    grep -E 'ERROR|SPLIT_POLICY|BLOCKSIZE' "$O/create.out" | head -8
    wl write capt 300 1048576 "$O/wl-write-capt.txt"
    wl write capt_small 3000 16384 "$O/wl-write-small.txt"
    printf "flush 'capt'\nflush 'capt_small'\nmajor_compact 'capt'\nmajor_compact 'capt_small'\n" | "$H/bin/hbase" shell -n > "$O/flush-compact.out" 2>&1
    t0=$(date +%s)
    while :; do
      nb=$(ls "$D/root/data/default/capt"/*/f/ 2>/dev/null | wc -l); ns=$(ls "$D/root/data/default/capt_small"/*/f/ 2>/dev/null | wc -l)
      st=$(printf "compaction_state 'capt'\ncompaction_state 'capt_small'\n" | "$H/bin/hbase" shell -n 2>/dev/null | grep -E '^(NONE|MINOR|MAJOR|MAJOR_AND_MINOR)$' | tr '\n' ' ')
      echo "files capt=$nb capt_small=$ns state=[$st] $(( $(date +%s) - t0 )) s"
      [ "$nb" = 1 ] && [ "$ns" = 1 ] && [ "$st" = "NONE NONE " ] && break
      [ $(( $(date +%s) - t0 )) -gt 900 ] && { echo "COMPACTION TIMEOUT"; break; }
      sleep 10
    done
    du -sb "$D/root/data/default/capt" "$D/root/data/default/capt_small" | tee "$O/load-du.txt"
    ls -la "$D/root/data/default"/capt*/*/f/ | tee "$O/load-files.txt"
    for t in capt capt_small; do
      f=$(ls "$D/root/data/default/$t"/*/f/*); echo "== $t $f"
      "$H/bin/hbase" hfile -m -f "file://$f" > "$O/load-hfile-$t.txt" 2>&1
      grep -oE '(entryCount|dataIndexCount|numDataIndexLevels|totalUncompressedBytes|lastDataBlockOffset)=[0-9]+|BLOOM_FILTER_TYPE = [A-Z]+|Bloom filter type: *[A-Z]+' "$O/load-hfile-$t.txt" | tr '\n' ' '; echo
    done | tee "$O/load-hfile-meta.txt"
    jmxsnap "$O/load-jmx.json"
    python3 -c "import json;print(json.load(open('$O/load-jmx.json'))['regionCount'])" > "$C/out/expected-regions.txt"
    echo "expected regions: $(cat $C/out/expected-regions.txt)"
    stop_all
    ;;
  run)
    X=$2; case $X in C1|C1b) K="";; C2) K=1048576;; C3) K=1114112;; C4) K=524288;; *) echo bad run; exit 2;; esac
    O=$C/out/run$X; rm -rf "$O"; mkdir -p "$O"
    write_site "$K"
    cp "$CONF/hbase-site.xml" "$O/"
    start_all "$O/logs" || { stop_all; exit 6; }
    wait_regions "$(cat "$C/out/expected-regions.txt")" || { stop_all; exit 7; }
    echo "settle 30 s"; sleep 30
    policy_check "$O"
    echo "--- S0 $(ts)"; jmxsnap "$O/S0.json"; heapsnap "$O/S0"
    wl read capt 300 0 "$O/R1.txt"; sleep 35
    echo "--- S1 $(ts)"; jmxsnap "$O/S1.json"; heapsnap "$O/S1"
    wl read capt 300 0 "$O/R2.txt"; sleep 35
    echo "--- S2 $(ts)"; jmxsnap "$O/S2.json"; heapsnap "$O/S2"
    wl read capt_small 3000 0 "$O/R3.txt"; sleep 35
    echo "--- S3 $(ts)"; jmxsnap "$O/S3.json"; heapsnap "$O/S3"
    W=$(grep -h 'Trying to cache too large a block' "$O"/logs/hbase-*-regionserver-*.log | cut -c1-400 | tee "$O/warn-lines.txt" | wc -l)
    echo "WARN 'Trying to cache too large a block' lines: $W"
    stop_all
    ;;
  stopall)
    stop_all
    ;;
esac
echo "=== cluster-run.sh $MODE ${2:-} end $(ts)"
