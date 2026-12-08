#!/usr/bin/env bash
# Cluster tier (B3, as amended A4-A6) for hbase.lru.max.block.size-cacheBlock-maxBlockSize-3--autonomous, order 29.
# Runs ON the node (pc75). Usage: cluster-run.sh precheck | instcheck | load | run <R1|R2|R3|PC> | stopall
#   precheck:  distribution copy, conf (no daemon started, no reading).
#   instcheck: instrument check before the freeze on a throw-away table 'ic' (knob 2097152, not a run value).
#   load:      start, create t_mbs (DisabledRegionSplitPolicy, A5), 2000 x 100 KiB puts, flush, major compact,
#              wait for one HFile and NONE, record the data-block layout (hbase hfile -m -h), stop.
#   run X:     set the knob(s) for run X, start, wait for the regions (JMX regionCount, no get: A5), 35 s,
#              policy check, S0 / scan 1 / 35 s / S1 / scan 2 / 35 s / S2 (JMX + full live histogram + jstat),
#              WARN grep, stop.
# Pseudo-distributed (HQuorumPeer, HMaster, HRegionServer JVMs) started with hbase-daemon.sh (no ssh to localhost).
set -uo pipefail
MODE=${1:?precheck|instcheck|load|run X|stopall}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
unset HADOOP_HOME
JCMD=$JAVA_HOME/bin/jcmd; JSTAT=$JAVA_HOME/bin/jstat
B=/mydata/jingsong-s4-hbase/hbase.lru.max.block.size-cacheBlock-maxBlockSize-3-run1
C=$B/cluster; H=$C/hbase; CONF=$C/conf; D=$C/data
mkdir -p "$C/out"
export HBASE_CONF_DIR=$CONF HBASE_PID_DIR=$C/pids
TAG=$MODE; [ "$MODE" = run ] && TAG=run-${2:?run R1|R2|R3|PC}
LOG=$C/cluster-run-$TAG.log
exec > >(tee -a "$LOG") 2>&1
ts() { echo "$(date '+%F %T %Z') epoch $(date +%s) ($(date -u '+%T UTC'))"; }
echo "=== cluster-run.sh $MODE ${2:-} start $(ts) host $(hostname -s)"
grep -q ' o29 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o29: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
run() { echo "+ $*"; "$@"; local rc=$?; echo "rc=$rc"; return $rc; }
PORTS='22181|26000|26010|26020|26030'
JMX='http://localhost:26030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server'

write_site() { # $1 = knob value or empty; $2 = hfile.block.cache.size (default 0.4)
  local bc=${2:-0.4}
  cat > "$CONF/hbase-site.xml" <<EOF
<?xml version="1.0"?>
<?xml-stylesheet type="text/xsl" href="configuration.xsl"?>
<configuration>
  <property><name>hbase.cluster.distributed</name><value>true</value></property>
  <property><name>hbase.rootdir</name><value>file://$D/hbase</value></property>
  <property><name>hbase.tmp.dir</name><value>$D/tmp</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>$D/zk</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
  <property><name>hbase.wal.provider</name><value>filesystem</value></property>
  <property><name>hfile.block.cache.size</name><value>$bc</value></property>
  <property><name>hfile.block.cache.policy</name><value>LRU</value></property>
  <property><name>hbase.hregion.majorcompaction</name><value>0</value></property>
  <property><name>hbase.zookeeper.property.clientPort</name><value>22181</value></property>
  <property><name>hbase.master.port</name><value>26000</value></property>
  <property><name>hbase.master.info.port</name><value>26010</value></property>
  <property><name>hbase.regionserver.port</name><value>26020</value></property>
  <property><name>hbase.regionserver.info.port</name><value>26030</value></property>
EOF
  if [ -n "$1" ]; then
    echo "  <property><name>hbase.lru.max.block.size</name><value>$1</value></property>" >> "$CONF/hbase-site.xml"
  fi
  echo "</configuration>" >> "$CONF/hbase-site.xml"
  echo "--- hbase-site.xml:"; cat "$CONF/hbase-site.xml"
}

pidof_d() { cat "$C/pids/hbase-$USER-$1.pid" 2>/dev/null; }

start_all() { # $1 = log dir
  export HBASE_LOG_DIR=$1; mkdir -p "$1"
  export HBASE_REGIONSERVER_OPTS="-Xms1g -Xmx1g -XX:+UseG1GC -Xloggc:$1/rs-gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"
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
      'blockCacheFreeSize','blockCacheMissCount','blockCacheHitCount','blockCacheEvictionCount','memStoreSize']
print(json.dumps({k:b.get(k) for k in keys}))
PY
  echo "JMX $(basename $1): $(cat $1)"
}

heapsnap() { # $1 = prefix: full live histogram (forces a full GC), then GC.run + jstat (secondary)
  local rs=$(pidof_d regionserver)
  $JCMD "$rs" GC.class_histogram > "$1-hist.txt" 2>&1
  $JCMD "$rs" GC.run > /dev/null 2>&1; sleep 2
  $JSTAT -gc "$rs" > "$1-jstat.txt" 2>&1
  echo "HIST $(basename $1): $(grep -E '^Total' "$1-hist.txt") | $(grep -E ' \[B *$' "$1-hist.txt")"
  echo "JSTAT $(basename $1): $(tail -1 "$1-jstat.txt")"
}

scan_t() { # outfile
  echo "--- scan t_mbs start $(ts)"
  echo "scan 't_mbs', {CACHE_BLOCKS => true, FILTER => \"KeyOnlyFilter()\"}" | "$H/bin/hbase" shell -n > "$1" 2>&1
  echo "rc=$? scan end $(ts): $(grep -E 'row\(s\)' "$1" | tail -1)"
}

policy_check() { # $1 = out dir
  local RS=$(pidof_d regionserver)
  $JCMD "$RS" Thread.print > "$1/threads.txt" 2>&1
  echo "LruBlockCache.EvictionThread threads: $(grep -c '^".*LruBlockCache\.EvictionThread"' "$1/threads.txt")"
  echo "LruBlockCacheStatsExecutor threads: $(grep -c '^"LruBlockCacheStatsExecutor' "$1/threads.txt")"
  echo "Adaptive / BucketCache threads: $(grep -cE '^".*(LruAdaptiveBlockCache|BucketCache)' "$1/threads.txt")"
  curl -s 'http://localhost:26030/conf' > "$1/conf-servlet.xml"
  python3 - "$1/conf-servlet.xml" <<'PY' | tee "$1/conf-effective.txt"
import sys,re
t=open(sys.argv[1]).read()
for k in ['hfile.block.cache.policy','hfile.block.cache.size','hbase.lru.max.block.size','hbase.bucketcache.ioengine','hbase.wal.provider']:
    m=re.search(r'<property><name>'+re.escape(k)+r'</name><value>([^<]*)</value>.*?<source>([^<]*)</source>',t)
    print('CONF',k,'=',m.group(1) if m else '(absent)', '| source', m.group(2) if m else '-')
PY
  $JCMD "$RS" VM.flags > "$1/vmflags.txt" 2>&1
  echo "VMFLAGS $(grep -oE 'MaxHeapSize=[0-9]+|InitialHeapSize=[0-9]+|UseG1GC|UseConcMarkSweepGC' "$1/vmflags.txt" | tr '\n' ' ')"
  grep -h 'Allocating BlockCache\|Allocating LruBlockCache\|BucketCache' "$1"/logs/hbase-*-regionserver-*.log 2>/dev/null | cut -c1-300 | head -5 | tee "$1/blockcache-log.txt"
}

case $MODE in
  precheck)
    [ -e "$H" ] && { echo "distribution copy exists"; } || run cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H"
    mkdir -p "$CONF" "$D"; cp "$H"/conf/* "$CONF"/
    cat >> "$CONF/hbase-env.sh" <<'EOF'
# --- stage-4 o29 (B3a as amended A4): explicit heap; HBASE_OPTS set so bin/hbase does not add CMS on JDK 8
export HBASE_HEAPSIZE=1g
export HBASE_OPTS="-XX:+UseG1GC"
export HBASE_MANAGES_ZK=true
EOF
    write_site ""
    "$H/bin/hbase" version 2>&1 | head -1
    ls "$H/lib" | wc -l
    tail -4 "$CONF/hbase-env.sh"
    ss -ltn | grep -E ":($PORTS) " || echo "ports free"
    df -h /mydata | tail -1
    ;;
  instcheck) # before the freeze: throw-away table 'ic', knob 2097152 (not a run value)
    O=$C/out/instcheck; mkdir -p "$O"
    write_site 2097152
    start_all "$O/logs" || { stop_all; exit 6; }
    sleep 15
    policy_check "$O"
    jmxsnap "$O/M0.json"; heapsnap "$O/M0"
    printf "create 'ic',{NAME=>'f', BLOCKSIZE=>'65536'}\nput 'ic','r1','f:q','v1'\nflush 'ic'\nget 'ic','r1'\nscan 'ic', {CACHE_BLOCKS => true, FILTER => \"KeyOnlyFilter()\"}\n" | "$H/bin/hbase" shell -n > "$O/ic-shell.txt" 2>&1
    grep -E 'value=|row\(s\)|ERROR' "$O/ic-shell.txt"; sleep 35
    jmxsnap "$O/M1.json"; heapsnap "$O/M1"
    f=$(ls "$D/hbase/data/default/ic"/*/f/* | head -1); echo "ic hfile: $f"
    "$H/bin/hbase" hfile -m -h -f "file://$f" > "$O/hfile-mh.txt" 2>&1
    grep -oE '(entryCount|dataIndexCount)=[0-9]+' "$O/hfile-mh.txt" | tr '\n' ' '; echo
    grep -m2 'blockType=DATA' "$O/hfile-mh.txt" | cut -c1-400
    printf "disable 'ic'\ndrop 'ic'\n" | "$H/bin/hbase" shell -n > "$O/ic-drop.txt" 2>&1
    write_site ""
    stop_all
    ;;
  load)
    O=$C/out/load; mkdir -p "$O"
    write_site ""
    start_all "$O/logs" || { stop_all; exit 6; }
    cat > "$C/load.rb" <<'EOF'
create 't_mbs', {NAME => 'f', BLOCKSIZE => '4194304', COMPRESSION => 'NONE', DATA_BLOCK_ENCODING => 'NONE', BLOOMFILTER => 'NONE', BLOCKCACHE => 'true'}, {SPLIT_POLICY => 'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}
v = 'x' * 102400; (0...2000).each { |i| put 't_mbs', format('r%05d', i), 'f:q', v }
flush 't_mbs'
major_compact 't_mbs'
describe 't_mbs'
exit
EOF
    echo "--- load start $(ts)"
    "$H/bin/hbase" shell -n "$C/load.rb" > "$O/load-shell.out" 2>&1; echo "rc=$? load end $(ts)"
    grep -E 'ERROR|SPLIT_POLICY|BLOCKSIZE' "$O/load-shell.out" | head -10
    t0=$(date +%s)
    while :; do
      nb=$(ls "$D/hbase/data/default/t_mbs"/*/f/ 2>/dev/null | wc -l)
      st=$(printf "compaction_state 't_mbs'\n" | "$H/bin/hbase" shell -n 2>/dev/null | grep -E '^(NONE|MINOR|MAJOR|MAJOR_AND_MINOR)$' | tr '\n' ' ')
      echo "files t_mbs=$nb state=[$st] $(( $(date +%s) - t0 )) s"
      [ "$nb" = 1 ] && [ "$st" = "NONE " ] && break
      [ $(( $(date +%s) - t0 )) -gt 900 ] && { echo "COMPACTION TIMEOUT"; break; }
      sleep 10
    done
    du -sb "$D/hbase/data/default/t_mbs" | tee "$O/du.txt"
    ls -la "$D/hbase/data/default"/t_mbs/*/f/ | tee "$O/files.txt"
    f=$(ls "$D/hbase/data/default/t_mbs"/*/f/*); echo "== t_mbs $f"
    "$H/bin/hbase" hfile -m -h -f "file://$f" > "$O/hfile-mh.txt" 2>&1
    grep -oE '(entryCount|dataIndexCount|numDataIndexLevels|totalUncompressedBytes)=[0-9]+' "$O/hfile-mh.txt" | tr '\n' ' ' | tee "$O/hfile-meta.txt"; echo
    grep 'blockType=DATA' "$O/hfile-mh.txt" | grep -oE 'fileOffset=[0-9]+|onDiskSizeWithoutHeader=[0-9]+|uncompressedSizeWithoutHeader=[0-9]+' \
      | paste -d' ' - - - > "$O/blocks.txt"
    echo "data block headers: $(wc -l < "$O/blocks.txt")"; head -2 "$O/blocks.txt"; tail -2 "$O/blocks.txt"
    jmxsnap "$O/load-jmx.json"
    python3 -c "import json;print(json.load(open('$O/load-jmx.json'))['regionCount'])" > "$O/expected-regions.txt"
    echo "expected regions: $(cat $O/expected-regions.txt)"
    stop_all
    ;;
  run)
    X=$2; BC=0.4
    case $X in R1) K=4194304;; R2) K=4718592;; R3) K="";; PC) K=""; BC=0.1;; *) echo bad run; exit 2;; esac
    O=$C/out/$X; mkdir -p "$O"
    write_site "$K" "$BC"
    cp "$CONF/hbase-site.xml" "$CONF/hbase-env.sh" "$O/"
    start_all "$O/logs" || { stop_all; exit 6; }
    EXP=$(cat "$C/out/load/expected-regions.txt"); t0=$(date +%s)
    while :; do
      rc=$(curl -s "$JMX" | python3 -c "import json,sys;print(json.load(sys.stdin)['beans'][0].get('regionCount'))")
      [ "$rc" = "$EXP" ] && break
      [ $(( $(date +%s) - t0 )) -gt 300 ] && { echo "REGIONS TIMEOUT ($rc/$EXP)"; stop_all; exit 7; }
      sleep 3
    done
    echo "regions open: $rc/$EXP after $(( $(date +%s) - t0 )) s; settle 35 s"; sleep 35
    echo "--- policy check $(ts)"; policy_check "$O"
    echo "--- discarded pre-baseline histogram W0 (A6) $(ts)"; heapsnap "$O/W0"; sleep 20
    echo "--- S0 $(ts)"; jmxsnap "$O/S0.json"; heapsnap "$O/S0"
    scan_t "$O/scan1.txt"; sleep 35
    echo "--- S1 $(ts)"; jmxsnap "$O/S1.json"; heapsnap "$O/S1"
    scan_t "$O/scan2.txt"; sleep 35
    echo "--- S2 $(ts)"; jmxsnap "$O/S2.json"; heapsnap "$O/S2"
    W=$(grep -h 'Trying to cache too large a block' "$O"/logs/hbase-*-regionserver-*.log | tee "$O/warn-lines.txt" | wc -l)
    echo "WARN 'Trying to cache too large a block' lines: $W"
    stop_all
    ;;
  stopall)
    stop_all
    ;;
esac
echo "=== cluster-run.sh $MODE ${2:-} end $(ts)"
