#!/usr/bin/env bash
# Cluster tier (B3, as amended A5-A8) for hbase.lru.max.block.size-cacheBlock-maxBlockSize--autonomous, order 24.
# Runs ON the node (pc75). Usage: cluster-run.sh precheck | load | run <A|B|C> | stopall
#   precheck: distribution copy, conf (no daemon started, no reading).
#   load:     start, create t_big / t_small (DisabledRegionSplitPolicy), load, flush, major compact, wait for one
#             HFile per table, record the data layout, stop.
#   run X:    set the knob for run X (A: absent, B: 8388608, C: 1048576), start, wait for regions, policy check,
#             M0 / count t_small / M1 / count t_big / M2 / count t_big / M3 with JMX, per-file view, heap histogram,
#             jstat; WARN grep; stop.
# Pseudo-distributed (ZooKeeper, HMaster, HRegionServer JVMs) started with hbase-daemon.sh (no ssh to localhost).
set -uo pipefail
MODE=${1:?precheck|load|run X|stopall}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
unset HADOOP_HOME
JCMD=$JAVA_HOME/bin/jcmd; JSTAT=$JAVA_HOME/bin/jstat
B=/mydata/jingsong-s4-hbase/hbase.lru.max.block.size-cacheBlock-maxBlockSize-run1
HV=$B/harness; C=$B/cluster; H=$C/hbase; CONF=$C/conf; D=$C/data
mkdir -p "$C/out"
export HBASE_CONF_DIR=$CONF HBASE_PID_DIR=$C/pids
TAG=$MODE; [ "$MODE" = run ] && TAG=run-${2:?run A|B|C}
LOG=$C/cluster-run-$TAG.log
exec > >(tee -a "$LOG") 2>&1
ts() { echo "$(date '+%F %T %Z') epoch $(date +%s) ($(date -u '+%T UTC'))"; }
echo "=== cluster-run.sh $MODE ${2:-} start $(ts) host $(hostname -s)"
grep -q ' o24 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o24: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
run() { echo "+ $*"; "$@"; local rc=$?; echo "rc=$rc"; return $rc; }
PORTS='22181|26000|26010|26020|26030'
JMX='http://localhost:26030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server'

write_site() { # $1 = knob value or empty
  cat > "$CONF/hbase-site.xml" <<EOF
<?xml version="1.0"?>
<?xml-stylesheet type="text/xsl" href="configuration.xsl"?>
<configuration>
  <property><name>hbase.cluster.distributed</name><value>true</value></property>
  <property><name>hbase.tmp.dir</name><value>$C/tmp</value></property>
  <property><name>hbase.rootdir</name><value>file://$D/hbase</value></property>
  <property><name>hbase.wal.dir</name><value>file://$D/wal</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>$C/zk</value></property>
  <property><name>hbase.zookeeper.property.clientPort</name><value>22181</value></property>
  <property><name>hbase.master.port</name><value>26000</value></property>
  <property><name>hbase.master.info.port</name><value>26010</value></property>
  <property><name>hbase.regionserver.port</name><value>26020</value></property>
  <property><name>hbase.regionserver.info.port</name><value>26030</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
  <property><name>hfile.block.cache.policy</name><value>AdaptiveLRU</value></property>
  <property><name>hfile.block.cache.size</name><value>0.4</value></property>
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
  export HBASE_REGIONSERVER_OPTS="-Xloggc:$1/rs-gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"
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

heapsnap() { # $1 = prefix
  local rs=$(pidof_d regionserver)
  $JCMD "$rs" GC.class_histogram > "$1-hist.txt" 2>&1
  $JSTAT -gc "$rs" > "$1-jstat.txt" 2>&1
  echo "HIST $(basename $1): $(grep -E '^Total' "$1-hist.txt") | $(grep -E ' \[B$' "$1-hist.txt")"
  echo "JSTAT $(basename $1): $(tail -1 "$1-jstat.txt")"
}

count_t() { # table outfile
  echo "--- count $1 start $(ts)"
  echo "count '$1', INTERVAL=>1000, CACHE=>100, CACHE_BLOCKS=>true" | "$H/bin/hbase" shell -n > "$2" 2>&1
  echo "rc=$? count $1 end $(ts): $(grep -E 'row\(s\)' "$2" | tail -1)"
}

case $MODE in
  precheck)
    [ -e "$H" ] && { echo "distribution copy exists"; } || run cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H"
    mkdir -p "$CONF"; cp "$H"/conf/* "$CONF"/
    cat >> "$CONF/hbase-env.sh" <<'EOF'
# --- stage-4 o24 (A5): explicit 2 GiB heap for every HBase JVM (shipped default here is 30 GiB)
export HBASE_HEAPSIZE=2g
export HBASE_MANAGES_ZK=true
EOF
    write_site ""
    "$H/bin/hbase" version 2>&1 | head -1
    ls "$H/lib" | wc -l
    tail -4 "$CONF/hbase-env.sh"
    ss -ltn | grep -E ":($PORTS) " || echo "ports free"
    df -h /mydata | tail -1
    ;;
  load)
    write_site ""
    start_all "$C/logs-load" || { stop_all; exit 6; }
    cat > "$C/load.rb" <<'EOF'
create 't_big',   {NAME=>'f', BLOCKSIZE=>'4194304', BLOCKCACHE=>'true', COMPRESSION=>'NONE', DATA_BLOCK_ENCODING=>'NONE', BLOOMFILTER=>'NONE'}, {SPLIT_POLICY=>'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}
create 't_small', {NAME=>'f', BLOCKSIZE=>'65536',   BLOCKCACHE=>'true', COMPRESSION=>'NONE', DATA_BLOCK_ENCODING=>'NONE', BLOOMFILTER=>'NONE'}, {SPLIT_POLICY=>'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}
v = 'x' * 102400
(0...4000).each { |i| put 't_big', format('r%06d', i), 'f:q', v }
w = 'y' * 10240
(0...10000).each { |i| put 't_small', format('r%06d', i), 'f:q', w }
flush 't_big'
flush 't_small'
major_compact 't_big'
major_compact 't_small'
describe 't_big'
describe 't_small'
exit
EOF
    echo "--- load start $(ts)"
    "$H/bin/hbase" shell -n "$C/load.rb" > "$C/load-shell.out" 2>&1; echo "rc=$? load end $(ts)"
    grep -E 'ERROR|Took|SPLIT_POLICY|BLOCKSIZE' "$C/load-shell.out" | grep -v '^Took' | head -20
    grep -c '^Took' "$C/load-shell.out"
    t0=$(date +%s)
    while :; do
      nb=$(ls "$D/hbase/data/default/t_big"/*/f/ 2>/dev/null | wc -l); ns=$(ls "$D/hbase/data/default/t_small"/*/f/ 2>/dev/null | wc -l)
      st=$(printf "compaction_state 't_big'\ncompaction_state 't_small'\n" | "$H/bin/hbase" shell -n 2>/dev/null | grep -E '^(NONE|MINOR|MAJOR|MAJOR_AND_MINOR)$' | tr '\n' ' ')
      echo "files t_big=$nb t_small=$ns state=[$st] $(( $(date +%s) - t0 )) s"
      [ "$nb" = 1 ] && [ "$ns" = 1 ] && [ "$st" = "NONE NONE " ] && break
      [ $(( $(date +%s) - t0 )) -gt 900 ] && { echo "COMPACTION TIMEOUT"; break; }
      sleep 10
    done
    du -sb "$D/hbase/data/default/t_big" "$D/hbase/data/default/t_small" | tee "$C/out/load-du.txt"
    ls -la "$D/hbase/data/default"/t_*/*/f/ | tee "$C/out/load-files.txt"
    for t in t_big t_small; do
      f=$(ls "$D/hbase/data/default/$t"/*/f/*); echo "== $t $f"
      "$H/bin/hbase" hfile -m -f "file://$f" > "$C/out/load-hfile-$t.txt" 2>&1
      grep -oE '(entryCount|dataIndexCount|numDataIndexLevels|totalUncompressedBytes|lastDataBlockOffset)=[0-9]+' "$C/out/load-hfile-$t.txt" | tr '\n' ' '; echo
    done | tee "$C/out/load-hfile-meta.txt"
    jmxsnap "$C/out/load-jmx.json"
    python3 -c "import json;print(json.load(open('$C/out/load-jmx.json'))['regionCount'])" > "$C/out/expected-regions.txt"
    echo "expected regions: $(cat $C/out/expected-regions.txt)"
    stop_all
    ;;
  run)
    X=$2; case $X in A) K="";; B) K=8388608;; C) K=1048576;; *) echo bad run; exit 2;; esac
    O=$C/out/run$X; mkdir -p "$O"
    write_site "$K"
    cp "$CONF/hbase-site.xml" "$O/"
    start_all "$O/logs" || { stop_all; exit 6; }
    EXP=$(cat "$C/out/expected-regions.txt"); t0=$(date +%s)
    while :; do
      rc=$(curl -s "$JMX" | python3 -c "import json,sys;print(json.load(sys.stdin)['beans'][0].get('regionCount'))")
      [ "$rc" = "$EXP" ] && break
      [ $(( $(date +%s) - t0 )) -gt 300 ] && { echo "REGIONS TIMEOUT ($rc/$EXP)"; stop_all; exit 7; }
      sleep 3
    done
    echo "regions open: $rc/$EXP after $(( $(date +%s) - t0 )) s; settle 20 s"; sleep 20
    RS=$(pidof_d regionserver)
    echo "--- policy check (RS pid $RS) $(ts)"
    $JCMD "$RS" Thread.print > "$O/threads.txt" 2>&1
    echo "EvictionThread threads: $(grep -c '^".*\.LruAdaptiveBlockCache\.EvictionThread"' "$O/threads.txt")"
    echo "StatsExecutor threads: $(grep -c '^"LruAdaptiveBlockCacheStatsExecutor' "$O/threads.txt")"
    echo "LruBlockCache.EvictionThread (default policy) threads: $(grep -c '^".*\.LruBlockCache\.EvictionThread"' "$O/threads.txt")"
    curl -s 'http://localhost:26030/conf' > "$O/conf-servlet.xml"
    python3 - "$O/conf-servlet.xml" <<'PY' | tee "$O/conf-effective.txt"
import sys,re
t=open(sys.argv[1]).read()
for k in ['hfile.block.cache.policy','hfile.block.cache.size','hbase.lru.max.block.size']:
    m=re.search(r'<property><name>'+re.escape(k)+r'</name><value>([^<]*)</value>.*?<source>([^<]*)</source>',t)
    print('CONF',k,'=',m.group(1) if m else '(absent)', '| source', m.group(2) if m else '-')
PY
    $JCMD "$RS" VM.flags > "$O/vmflags.txt" 2>&1; grep -oE 'MaxHeapSize=[0-9]+|UseConcMarkSweepGC' "$O/vmflags.txt" | tr '\n' ' '; echo
    echo "--- M0 $(ts)"; jmxsnap "$O/M0.json"; heapsnap "$O/M0"
    count_t t_small "$O/count-small.txt"; sleep 35
    echo "--- M1 $(ts)"; jmxsnap "$O/M1.json"; curl -s 'http://localhost:26030/regionserver.jsp?format=json&bcn=L1&bcv=file' > "$O/M1-perfile.json"; heapsnap "$O/M1"
    count_t t_big "$O/count-big1.txt"; sleep 35
    echo "--- M2 $(ts)"; jmxsnap "$O/M2.json"; curl -s 'http://localhost:26030/regionserver.jsp?format=json&bcn=L1&bcv=file' > "$O/M2-perfile.json"; heapsnap "$O/M2"
    count_t t_big "$O/count-big2.txt"; sleep 35
    echo "--- M3 $(ts)"; jmxsnap "$O/M3.json"; heapsnap "$O/M3"
    W=$(grep -h 'Trying to cache too large a block' "$O"/logs/hbase-*-regionserver-*.log | tee "$O/warn-lines.txt" | wc -l)
    echo "WARN 'Trying to cache too large a block' lines: $W"
    grep -h 'BlockCache\|blockcache\|Allocating' "$O"/logs/hbase-*-regionserver-*.log | grep -iv 'debug' | cut -c1-300 | head -10 > "$O/blockcache-log.txt"
    cat "$O/blockcache-log.txt"
    stop_all
    ;;
  instcheck) # instrument check before the freeze: empty cluster (no tables), knob 2097152 (known answer)
    O=$C/out/instcheck; mkdir -p "$O"
    write_site 2097152
    start_all "$O/logs" || { stop_all; exit 6; }
    sleep 15; RS=$(pidof_d regionserver)
    $JCMD "$RS" Thread.print > "$O/threads.txt" 2>&1
    echo "EvictionThread threads: $(grep -c '^".*\.LruAdaptiveBlockCache\.EvictionThread"' "$O/threads.txt")"
    curl -s 'http://localhost:26030/conf' > "$O/conf-servlet.xml"
    python3 - "$O/conf-servlet.xml" <<'PY' | tee "$O/conf-effective.txt"
import sys,re
t=open(sys.argv[1]).read()
for k in ['hfile.block.cache.policy','hfile.block.cache.size','hbase.lru.max.block.size']:
    m=re.search(r'<property><name>'+re.escape(k)+r'</name><value>([^<]*)</value>.*?<source>([^<]*)</source>',t)
    print('CONF',k,'=',m.group(1) if m else '(absent)', '| source', m.group(2) if m else '-')
PY
    jmxsnap "$O/M0.json"; heapsnap "$O/M0"
    curl -s 'http://localhost:26030/regionserver.jsp?format=json&bcn=L1&bcv=file' > "$O/perfile.json"; head -c 300 "$O/perfile.json"; echo
    printf "create 'ic','f'\nput 'ic','r1','f:q','v1'\nflush 'ic'\nget 'ic','r1'\n" | "$H/bin/hbase" shell -n > "$O/ic-shell.txt" 2>&1
    grep -E 'value=|ERROR' "$O/ic-shell.txt"; sleep 30
    jmxsnap "$O/M1.json"; heapsnap "$O/M1"
    curl -s 'http://localhost:26030/regionserver.jsp?format=json&bcn=L1&bcv=file' > "$O/perfile1.json"; head -c 600 "$O/perfile1.json"; echo
    printf "disable 'ic'\ndrop 'ic'\n" | "$H/bin/hbase" shell -n > /dev/null 2>&1
    write_site ""
    stop_all
    ;;
  stopall)
    stop_all
    ;;
esac
echo "=== cluster-run.sh $MODE ${2:-} end $(ts)"
