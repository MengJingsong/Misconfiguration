#!/usr/bin/env bash
# Cluster tier (B3, as amended A4-A7) for hbase.lru.max.block.size-cacheBlock-maxBlockSize-2--autonomous, order 26.
# Runs ON the node (pc75). Usage: cluster-run.sh precheck | instcheck | load | run <R16|R4p|R4|R1> | stopall
#   precheck:  distribution copy, conf (no daemon, no reading).
#   instcheck: instrument check before the freeze on a throw-away table IC (not T4M/T64K), knob 2097152.
#   load:      start (knob absent), PE sequentialWrite T4M (BLOCKSIZE 4 MiB) and T64K (64 KiB), flush, major
#              compact, wait for one HFile per table and state NONE, record du, hfile -m and the block headers, stop.
#   run X:     knob for X (R16: absent, R4p: 4259840, R4: 4194304, R1: 1048576), start, wait for the regions,
#              settle, policy checks, M0 / scan T4M / M1 / scan T4M / M2 / [scan T64K / M3] / +60 s Mlast,
#              JMX and heap per sample, WARN grep, stop.
# Pseudo-distributed (HQuorumPeer, HMaster, HRegionServer) started with hbase-daemon.sh (no ssh to localhost).
set -uo pipefail
MODE=${1:?precheck|instcheck|load|run X|stopall}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:$PATH
unset HADOOP_HOME
JCMD=$JAVA_HOME/bin/jcmd
B=/mydata/jingsong-s4-hbase/hbase.lru.max.block.size-cacheBlock-maxBlockSize-2-run1
RUN=$B/cluster; H=$RUN/hbase-2.6.7; CONF=$H/conf
export HBASE_HOME=$H
mkdir -p "$RUN/results" "$RUN/out"
TAG=$MODE; [ "$MODE" = run ] && TAG=run-${2:?run R16|R4p|R4|R1}
LOG=$RUN/cluster-run-$TAG.log
exec > >(tee -a "$LOG") 2>&1
ts() { echo "$(date '+%F %T %Z') epoch $(date +%s) ($(date -u '+%T UTC'))"; }
echo "=== cluster-run.sh $MODE ${2:-} start $(ts) host $(hostname -s)"
grep -q ' o26 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o26: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
run() { echo "+ $*"; "$@"; local rc=$?; echo "rc=$rc"; return $rc; }
PORTS='2181|16000|16010|16020|16030'
JMX='http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server'
PEOPTS="--nomapred --rows=300000 --valueSize=1000 --bloomFilter=NONE --compress=NONE --blockEncoding=NONE --splitPolicy=org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy"

write_site() { # $1 = knob value or empty (key absent)
  cat > "$CONF/hbase-site.xml" <<EOF
<?xml version="1.0"?>
<?xml-stylesheet type="text/xsl" href="configuration.xsl"?>
<configuration>
  <property><name>hbase.cluster.distributed</name><value>true</value></property>
  <property><name>hbase.rootdir</name><value>file://$RUN/root</value></property>
  <property><name>hbase.wal.dir</name><value>file://$RUN/wal</value></property>
  <property><name>hbase.tmp.dir</name><value>$RUN/tmp</value></property>
  <property><name>hbase.zookeeper.quorum</name><value>localhost</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>$RUN/zk</value></property>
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

pidof_d() { cat "$RUN/pids/hbase-$USER-$1.pid" 2>/dev/null; }

start_all() { # $1 = log dir
  export HBASE_LOG_DIR=$1; mkdir -p "$1"
  ss -ltn | grep -E ":($PORTS) " && { echo "PORTS BUSY"; exit 5; }
  for d in zookeeper master regionserver; do run "$H/bin/hbase-daemon.sh" start $d; sleep 2; done
  local t0=$(date +%s)
  until grep -q 'Master has completed initialization' "$1"/hbase-*-master-*.log 2>/dev/null; do
    sleep 2; [ $(( $(date +%s) - t0 )) -gt 240 ] && { echo "MASTER INIT TIMEOUT"; return 1; }
  done
  echo "master initialised after $(( $(date +%s) - t0 )) s"
  until curl -sf "$JMX" > /dev/null; do sleep 2; [ $(( $(date +%s) - t0 )) -gt 300 ] && { echo "RS JMX TIMEOUT"; return 1; }; done
  echo "rs jmx up after $(( $(date +%s) - t0 )) s; pids: zk $(pidof_d zookeeper) master $(pidof_d master) rs $(pidof_d regionserver)"
  jps -l | grep -E 'HQuorumPeer|HMaster|HRegionServer'
}

wait_pid() { # pid timeout
  local p=$1 t0=$(date +%s)
  while kill -0 "$p" 2>/dev/null; do sleep 1; [ $(( $(date +%s) - t0 )) -gt $2 ] && return 1; done; return 0
}

stop_all() {
  local zk=$(pidof_d zookeeper) ms=$(pidof_d master) rs=$(pidof_d regionserver)
  echo "--- stop: zk=$zk master=$ms rs=$rs $(ts)"
  run timeout 180 "$H/bin/hbase" master stop --shutDownCluster > "$RUN/master-stop-$TAG.out" 2>&1
  for p in $rs $ms; do
    wait_pid "$p" 180 || { echo "pid $p still alive: TERM"; kill "$p"; wait_pid "$p" 60 || { echo "KILL $p"; kill -9 "$p"; }; }
  done
  run "$H/bin/hbase-daemon.sh" stop zookeeper
  [ -n "$zk" ] && { wait_pid "$zk" 60 || { kill "$zk"; wait_pid "$zk" 30 || kill -9 "$zk"; }; }
  echo "--- after stop: jps: [$(jps | grep -vE 'Jps' | tr '\n' ' ')] java procs: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l); ports: $(ss -ltn | grep -cE ":($PORTS) ") $(ts)"
}

jmxsnap() { # $1 = out file (json summary)
  curl -s "$JMX" > "$1.raw"
  python3 - "$1.raw" > "$1" <<'PY'
import json,sys
b=json.load(open(sys.argv[1]))['beans'][0]
keys=['regionCount','blockCacheSize','blockCacheCount','blockCacheDataBlockCount','blockCacheFailedInsertionCount',
      'blockCacheHitCount','blockCacheMissCount','blockCacheEvictionCount','blockCacheFreeSize','memStoreSize']
print(json.dumps({k:b.get(k) for k in keys}))
PY
  echo "JMX $(basename $1): $(cat $1)"
}

heapsnap() { # $1 = prefix ; finalization + full-GC histogram (whole histogram kept), heap_info
  local rs=$(pidof_d regionserver)
  $JCMD "$rs" GC.run_finalization > /dev/null 2>&1
  $JCMD "$rs" GC.class_histogram > "$1-hist.txt" 2>&1
  $JCMD "$rs" GC.heap_info > "$1-heapinfo.txt" 2>&1
  echo "HIST $(basename $1): $(grep -E '^Total' "$1-hist.txt") | $(grep -E ' \[B$' "$1-hist.txt")"
}

sample() { # $1 = name ; $2 = run out dir
  echo "--- sample $1 $(ts)"
  jmxsnap "$2/$1.json"; heapsnap "$2/$1"
}

pe_scan() { # table outfile
  echo "--- PE scan $1 start $(ts)"
  "$H/bin/hbase" pe $PEOPTS --table=$1 --caching=100 scan 1 > "$2" 2>&1
  echo "rc=$? PE scan $1 end $(ts)"
  grep -E 'Finished|rows|Exception|ERROR' "$2" | grep -v DEBUG | tail -4
}

policy_check() { # $1 = out dir
  local rs=$(pidof_d regionserver)
  $JAVA_HOME/bin/jstack "$rs" > "$1/jstack.txt" 2>&1
  echo "POLICY StatsExecutor (grep -c LruAdaptiveBlockCacheStatsExecutor): $(grep -c LruAdaptiveBlockCacheStatsExecutor "$1/jstack.txt")"
  echo "POLICY thread headers: adaptive-eviction $(grep -c '^".*LruAdaptiveBlockCache.EvictionThread"' "$1/jstack.txt") lru-eviction $(grep -c '^".*\.LruBlockCache\.EvictionThread"' "$1/jstack.txt")"
  echo "POLICY log: $(grep -h 'Allocating BlockCache size=' "$1"/logs/*regionserver*.log | cut -c1-250)"
  curl -s 'http://localhost:16030/conf' > "$1/conf-servlet.xml"
  python3 - "$1/conf-servlet.xml" <<'PY' | tee "$1/conf-effective.txt"
import sys,re
t=open(sys.argv[1]).read()
for k in ['hfile.block.cache.policy','hfile.block.cache.size','hbase.lru.max.block.size','hbase.bucketcache.ioengine','hbase.lru.cache.heavy.eviction.count.limit']:
    m=re.search(r'<property><name>'+re.escape(k)+r'</name><value>([^<]*)</value>.*?<source>([^<]*)</source>',t)
    print('CONF',k,'=',m.group(1) if m else '(absent)', '| source', m.group(2) if m else '-')
PY
  $JCMD "$rs" VM.flags > "$1/vmflags.txt" 2>&1
  echo "VMFLAGS $(grep -oE 'MaxHeapSize=[0-9]+|InitialHeapSize=[0-9]+|UseG1GC|UseConcMarkSweepGC|UseParallelGC' "$1/vmflags.txt" | tr '\n' ' ')"
}

case $MODE in
  precheck)
    [ -e "$H" ] && echo "distribution copy exists" || run cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H"
    mkdir -p "$RUN/logs" "$RUN/pids" "$RUN/tmp" "$RUN/zk"
    cat >> "$CONF/hbase-env.sh" <<EOF
# --- stage-4 o26 (B3a as amended A4)
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HBASE_MANAGES_ZK=true
export HBASE_HEAPSIZE=1g
export HBASE_LOG_DIR=\${HBASE_LOG_DIR:-$RUN/logs}
export HBASE_PID_DIR=$RUN/pids
# A4: bin/hbase adds -XX:+UseConcMarkSweepGC when HBASE_OPTS is empty (bin/hbase:158-170), which conflicts
# with the file's -XX:+UseG1GC for the RegionServer (JDK 8 refuses to start); set the collector here.
export HBASE_OPTS="-XX:+UseG1GC"
export HBASE_REGIONSERVER_OPTS="\$HBASE_REGIONSERVER_OPTS -Xms2g -Xmx2g -XX:+UseG1GC"
EOF
    write_site ""
    "$H/bin/hbase" version 2>&1 | head -1
    ls "$H/lib" | wc -l; ls "$H/lib" | grep -E 'hbase-(mapreduce|server)-2.6.7-tests.jar'
    tail -12 "$CONF/hbase-env.sh"
    ss -ltn | grep -E ":($PORTS) " || echo "ports free"
    df -hT /mydata | tail -1
    ;;
  instcheck)
    O=$RUN/out/instcheck; mkdir -p "$O"
    write_site 2097152
    start_all "$O/logs" || { stop_all; exit 6; }
    sleep 15; policy_check "$O"
    sample I0 "$O"
    echo "--- PE write IC (instrument check table, 3000 rows, BLOCKSIZE 65536) $(ts)"
    "$H/bin/hbase" pe --nomapred --rows=3000 --valueSize=1000 --bloomFilter=NONE --compress=NONE --blockEncoding=NONE \
      --splitPolicy=org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy --blockSize=65536 --table=IC sequentialWrite 1 > "$O/pe-write.txt" 2>&1
    echo "rc=$? $(ts)"; grep -E 'Finished|Exception' "$O/pe-write.txt" | tail -3
    echo "flush 'IC'" | "$H/bin/hbase" shell -n > "$O/flush.txt" 2>&1; echo "flush rc=$?"
    sleep 5
    f=$(ls "$RUN/root/data/default/IC"/*/info0/* | head -1); echo "IC hfile: $f"
    "$H/bin/hbase" hfile -m -h -f "file://$f" > "$O/hfile-mh.txt" 2>&1
    grep -oE '(entryCount|dataIndexCount)=[0-9]+' "$O/hfile-mh.txt" | tr '\n' ' '; echo
    grep -c 'blockType=DATA' "$O/hfile-mh.txt"
    grep -m2 'blockType=DATA' "$O/hfile-mh.txt" | cut -c1-300
    pe_scan IC "$O/pe-scan.txt"
    sleep 35; sample I1 "$O"
    grep -h 'Trying to cache too large a block' "$O"/logs/*regionserver*.log | wc -l
    printf "disable 'IC'\ndrop 'IC'\n" | "$H/bin/hbase" shell -n > "$O/drop.txt" 2>&1; echo "drop rc=$?"
    stop_all
    write_site ""
    ;;
  load)
    O=$RUN/out/load; mkdir -p "$O"
    write_site ""
    start_all "$RUN/logs" || { stop_all; exit 6; }
    for t in T4M T64K; do
      bs=4194304; [ $t = T64K ] && bs=65536
      echo "--- PE sequentialWrite $t blockSize=$bs start $(ts)"
      "$H/bin/hbase" pe $PEOPTS --table=$t --blockSize=$bs sequentialWrite 1 > "$O/pe-write-$t.txt" 2>&1
      echo "rc=$? end $(ts)"; grep -E 'Finished|Exception' "$O/pe-write-$t.txt" | tail -3
    done
    echo "flush 'T4M'; flush 'T64K'; major_compact 'T4M'; major_compact 'T64K'" | "$H/bin/hbase" shell -n > "$O/compact.txt" 2>&1
    echo "flush/compact rc=$? $(ts)"
    t0=$(date +%s)
    while :; do
      nb=$(ls "$RUN/root/data/default/T4M"/*/info0/ 2>/dev/null | wc -l); ns=$(ls "$RUN/root/data/default/T64K"/*/info0/ 2>/dev/null | wc -l)
      st=$(echo "compaction_state 'T4M'; compaction_state 'T64K'" | "$H/bin/hbase" shell -n 2>/dev/null | grep -E '^(NONE|MINOR|MAJOR|MAJOR_AND_MINOR)$' | tr '\n' ' ')
      echo "files T4M=$nb T64K=$ns state=[$st] $(( $(date +%s) - t0 )) s"
      [ "$nb" = 1 ] && [ "$ns" = 1 ] && [ "$st" = "NONE NONE " ] && break
      [ $(( $(date +%s) - t0 )) -gt 900 ] && { echo "COMPACTION TIMEOUT"; break; }
      sleep 10
    done
    echo "describe 'T4M'; describe 'T64K'" | "$H/bin/hbase" shell -n > "$O/describe.txt" 2>&1
    grep -E "BLOCKSIZE|SPLIT_POLICY|BLOCKCACHE" "$O/describe.txt" | cut -c1-400
    du -sb "$RUN/root/data/default/T4M" "$RUN/root/data/default/T64K" | tee "$O/du.txt"
    ls -la "$RUN/root/data/default"/T*/*/info0/ | tee "$O/files.txt"
    for t in T4M T64K; do
      f=$(ls "$RUN/root/data/default/$t"/*/info0/*)
      "$H/bin/hbase" hfile -m -h -f "file://$f" > "$O/hfile-mh-$t.txt" 2>&1
      echo "$t $(du -b "$f" | cut -f1) $(grep -oE '(entryCount|dataIndexCount|numDataIndexLevels|totalUncompressedBytes)=[0-9]+' "$O/hfile-mh-$t.txt" | tr '\n' ' ')"
      grep 'blockType=DATA' "$O/hfile-mh-$t.txt" | grep -oE 'fileOffset=[0-9]+|onDiskSizeWithoutHeader=[0-9]+|uncompressedSizeWithoutHeader=[0-9]+' \
        | paste -d' ' - - - > "$O/blocks-$t.txt"
      echo "$t data block headers: $(wc -l < "$O/blocks-$t.txt")"
    done | tee "$O/hfile-meta.txt"
    jmxsnap "$O/load-jmx.json"
    python3 -c "import json;print(json.load(open('$O/load-jmx.json'))['regionCount'])" > "$O/expected-regions.txt"
    echo "expected regions: $(cat $O/expected-regions.txt)"
    stop_all
    ;;
  run)
    X=$2; case $X in R16) K="";; R4p) K=4259840;; R4) K=4194304;; R1) K=1048576;; *) echo bad run; exit 2;; esac
    O=$RUN/out/$X; mkdir -p "$O"
    write_site "$K"; cp "$CONF/hbase-site.xml" "$O/"
    start_all "$O/logs" || { stop_all; exit 6; }
    EXP=$(cat "$RUN/out/load/expected-regions.txt"); t0=$(date +%s)
    while :; do
      rc=$(curl -s "$JMX" | python3 -c "import json,sys;print(json.load(sys.stdin)['beans'][0].get('regionCount'))")
      [ "$rc" = "$EXP" ] && break
      [ $(( $(date +%s) - t0 )) -gt 300 ] && { echo "REGIONS TIMEOUT ($rc/$EXP)"; stop_all; exit 7; }
      sleep 3
    done
    echo "regions open: $rc/$EXP after $(( $(date +%s) - t0 )) s; idle 20 s"; sleep 20
    policy_check "$O"
    sample M0 "$O"
    pe_scan T4M "$O/pe-scan-T4M-1.txt"; sleep 35; sample M1 "$O"
    pe_scan T4M "$O/pe-scan-T4M-2.txt"; sleep 35; sample M2 "$O"
    if [ $X = R16 ] || [ $X = R1 ]; then
      pe_scan T64K "$O/pe-scan-T64K.txt"; sleep 35; sample M3 "$O"
    fi
    sleep 60; sample Mlast "$O"
    W=$(grep -h 'Trying to cache too large a block' "$O"/logs/*regionserver*.log | tee "$O/warn-lines.txt" | wc -l)
    echo "WARN 'Trying to cache too large a block' lines: $W"
    grep -h 'Allocating BlockCache\|LruAdaptiveBlockCache' "$O"/logs/*regionserver*.log | cut -c1-300 | head -8 > "$O/blockcache-log.txt"
    cat "$O/blockcache-log.txt"
    for f in "$O"/pe-scan-*.txt; do echo "$(basename $f): $(grep -oE 'Finished .* in [0-9]+ms at offset [0-9]+ for [0-9]+ rows' "$f" | tail -1)"; done
    stop_all
    ;;
  stopall)
    stop_all
    ;;
esac
echo "=== cluster-run.sh $MODE ${2:-} end $(ts)"
