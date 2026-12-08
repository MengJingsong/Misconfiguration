#!/usr/bin/env bash
# Cluster tier (B3, as amended A1, A5-A8) for hbase.server.allocator.max.buffer.count-getBuffer-this.maxBufCount--autonomous,
# order 20. Runs ON the node (pc99). Pseudo-distributed HBase 2.6.7 on the local FS (HBase-managed ZooKeeper, HMaster and
# HRegionServer in separate JVMs, started with hbase-daemon.sh because ssh to localhost fails on these nodes).
# Usage: cluster-run.sh precheck | load | run <tag> | all
#   precheck: distribution copy, conf, port/JVM checks, hbase version; starts nothing.
#   load:     C0 config; start; PE sequentialWrite (1,000,000 rows x 1000 B, 8 regions); flush; major compact; stop.
#   run TAG:  one run (C0, C1, C2, C3, C4; C2x/C4x = escalation with 4 concurrent scans): conf, start, idle 60 s,
#             idle readings, 5 s sampler, 2 (or 4) concurrent PE scans, wait 30 s, final readings, stop.
#   all:      load, then C0 C1 C2 C3 C4, then the pre-declared escalation (A7) if C4 used <= 512 or C2 used < 512.
set -uo pipefail
MODE=${1:?precheck|load|run <tag>|all}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_HOME HBASE_OPTS
R=/mydata/jingsong-s4-hbase/hbase.server.allocator.max.buffer.count-getBuffer-this.maxBufCount-run1
C=$R/cluster; H=$C/hbase; CONF=$C/conf; D=$C/data; OUT=$C/out
mkdir -p "$C" "$OUT"
export HBASE_CONF_DIR=$CONF HBASE_PID_DIR=$C/pids
LOG=$C/cluster-run-$MODE${2:+-$2}.log
exec > >(tee -a "$LOG") 2>&1
JCMD=$JAVA_HOME/bin/jcmd; JSTAT=$JAVA_HOME/bin/jstat
RSJMX='http://localhost:16030/jmx'
BS=66560
ts() { echo "$(date '+%F %T %Z') epoch $(date +%s)"; }
say() { echo "[$(date '+%T %Z') $(date +%s)] $*"; }
run() { say "+ $*"; "$@"; local rc=$?; say "rc=$rc"; return $rc; }
echo "=== cluster-run.sh $MODE ${2:-} start $(ts) host $(hostname -s)"
grep -q 'o20' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o20: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }

javas() { ps -eo user,pid,comm,args | awk '$3=="java"' | cut -c1-220; }
ports_busy() { ss -ltn | grep -E ':(2181|16000|16010|16020|16030)\b'; }

# ---- configuration (A5): base site of B3a plus the per-run key; hbase-env per B3a with A5 changes
write_conf() {   # $1 = pool enabled (true/false), $2 = max.buffer.count or "unset"
  mkdir -p "$CONF"
  cp -r "$H"/conf/* "$CONF/"
  local extra=""
  [ "$2" != unset ] && extra="  <property><name>hbase.server.allocator.max.buffer.count</name><value>$2</value></property>"
  cat > "$CONF/hbase-site.xml" <<XML
<?xml version="1.0"?>
<configuration>
  <property><name>hbase.cluster.distributed</name><value>true</value></property>
  <property><name>hbase.rootdir</name><value>file://$D/hbase</value></property>
  <property><name>hbase.wal.dir</name><value>file://$D/wal</value></property>
  <property><name>hbase.tmp.dir</name><value>$D/tmp</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>$D/zk</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
  <property><name>hbase.wal.provider</name><value>filesystem</value></property>
  <property><name>hbase.netty.rpcserver.allocator</name><value>heap</value></property>
  <property><name>hbase.server.allocator.pool.enabled</name><value>$1</value></property>
  <property><name>hbase.regionserver.handler.count</name><value>30</value></property>
$extra
</configuration>
XML
  cat > "$CONF/hbase-env.sh" <<'ENV'
# stage-4 o20 (B3a as amended A5). HBASE_LOG_DIR, HBASE_PID_DIR and RUNTAG are exported by cluster-run.sh.
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HBASE_MANAGES_ZK=true
export HBASE_HEAPSIZE=2g
export HBASE_OFFHEAPSIZE=1g
export HBASE_REGIONSERVER_OPTS="$HBASE_REGIONSERVER_OPTS -Djdk.nio.maxCachedBufferSize=0 -Dcom.sun.management.jmxremote=false -XX:NativeMemoryTracking=summary -Xloggc:${HBASE_LOG_DIR}/gc-rs.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"
ENV
  say "conf: pool.enabled=$1 max.buffer.count=$2"
  grep -E 'allocator|handler' "$CONF/hbase-site.xml"
}

jmx() {   # $1 = qry, prints json
  curl -s --max-time 5 "$RSJMX?qry=$1"
}
reading() {   # one line: epoch used total pool heap memUsed count regionCount
  python3 - "$(jmx 'Hadoop:service=HBase,name=RegionServer,sub=Server')" "$(jmx 'java.nio:type=BufferPool,name=direct')" <<'PY'
import json, sys, time
def g(s):
    try: return json.loads(s)['beans'][0]
    except Exception: return {}
a, b = g(sys.argv[1]), g(sys.argv[2])
f = lambda d, k: d.get(k, 'NA')
print(int(time.time()), 'used=%s total=%s pool=%s heap=%s memUsed=%s count=%s regions=%s' % (
    f(a,'ByteBuffAllocatorUsedBufferCount'), f(a,'ByteBuffAllocatorTotalBufferCount'),
    f(a,'ByteBuffAllocatorPoolAllocationBytes'), f(a,'ByteBuffAllocatorHeapAllocationBytes'),
    f(b,'MemoryUsed'), f(b,'Count'), f(a,'regionCount')))
PY
}
pidof_daemon() { cat "$HBASE_PID_DIR/hbase-$(id -un)-$1.pid" 2>/dev/null; }

start_all() {
  mkdir -p "$HBASE_LOG_DIR" "$HBASE_PID_DIR"
  for d in zookeeper master regionserver; do run "$H/bin/hbase-daemon.sh" start $d; sleep 2; done
  local t0=$(date +%s) want=${1:-0}
  while :; do
    local r; r=$(reading 2>/dev/null)
    local rc; rc=$(echo "$r" | sed -n 's/.*regions=\([0-9]*\).*/\1/p')
    if [ -n "$rc" ] && [ "$want" -gt 0 ] && [ "$rc" -ge "$want" ]; then say "ready: $r ($(( $(date +%s)-t0 )) s)"; break; fi
    if [ -n "$rc" ] && [ "$want" -eq 0 ] && grep -q 'Master has completed initialization' "$HBASE_LOG_DIR"/hbase-*-master-*.log 2>/dev/null \
       && [ "$rc" -ge 1 ]; then say "ready (master initialised): $r ($(( $(date +%s)-t0 )) s)"; break; fi
    [ $(( $(date +%s)-t0 )) -gt 300 ] && { say "NOT READY after 300 s: $r"; return 1; }
    sleep 5
  done
  return 0
}

stop_all() {
  local mp rp zp
  mp=$(pidof_daemon master); rp=$(pidof_daemon regionserver); zp=$(pidof_daemon zookeeper)
  say "stopping: master=$mp rs=$rp zk=$zp"
  run timeout 180 "$H/bin/hbase" master stop --shutDownCluster
  for p in $rp $mp; do
    for i in $(seq 1 90); do kill -0 "$p" 2>/dev/null || break; sleep 2; done
    kill -0 "$p" 2>/dev/null && { say "pid $p still alive -> TERM"; kill "$p"; sleep 10; kill -9 "$p" 2>/dev/null; }
  done
  run "$H/bin/hbase-daemon.sh" stop zookeeper
  for i in $(seq 1 60); do kill -0 "$zp" 2>/dev/null || break; sleep 1; done
  kill -0 "$zp" 2>/dev/null && { say "zk $zp still alive -> KILL"; kill -9 "$zp"; }
  sleep 2
  say "java after stop:"; javas
  say "ports after stop:"; ports_busy
  return 0
}

precheck() {
  if [ ! -d "$H" ]; then run cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H"; fi
  "$H/bin/hbase" version 2>&1 | head -3
  ls "$H/lib" | grep -c . ; ls "$H/lib" | grep 'hbase-mapreduce-2.6.7-tests.jar'
  write_conf false unset
  say "java:"; javas; say "ports:"; ports_busy
  free -g; df -h /mydata | tail -1
}

load() {
  export RUNTAG=load HBASE_LOG_DIR=$OUT/load
  mkdir -p "$D" "$HBASE_LOG_DIR"
  write_conf false unset
  start_all 0 || return 1
  local t0=$(date +%s)
  run "$H/bin/hbase" pe --nomapred --presplit=8 --valueSize=1000 --rows=31250 --autoFlush=false sequentialWrite 32 \
      > "$HBASE_LOG_DIR/pe-load.out" 2>&1
  say "pe load took $(( $(date +%s)-t0 )) s"; grep -E 'Finished|Summary|Exception' "$HBASE_LOG_DIR/pe-load.out" | tail -5
  echo "flush 'TestTable'" | run "$H/bin/hbase" shell -n > "$HBASE_LOG_DIR/flush.out" 2>&1
  echo "major_compact 'TestTable'" | run "$H/bin/hbase" shell -n > "$HBASE_LOG_DIR/compact.out" 2>&1
  local none=0 t1=$(date +%s)
  sleep 20
  while :; do
    local st; st=$(echo "compaction_state 'TestTable'" | "$H/bin/hbase" shell -n 2>/dev/null | grep -E '^(NONE|MINOR|MAJOR|MAJOR_AND_MINOR)' | head -1)
    say "compaction_state=$st du=$(du -sm "$D/hbase/data/default/TestTable" | cut -f1)MB"
    if [ "$st" = NONE ]; then none=$((none+1)); else none=0; fi
    [ $none -ge 3 ] && break
    [ $(( $(date +%s)-t1 )) -gt 1500 ] && { say "compaction not finished after 25 min"; break; }
    sleep 10
  done
  say "store files:"; find "$D/hbase/data/default/TestTable" -path '*/info/*' -type f | xargs -r ls -la | awk '{print $5, $9}'
  reading | tee "$HBASE_LOG_DIR/after-load-reading.txt"
  stop_all
}

run_one() {   # $1 = tag
  local tag=$1 nscan=2 pool=true cap=unset
  case $tag in
    C0) pool=false ;;
    C1) cap=64 ;;
    C2|C2x) cap=512 ;;
    C3) cap=unset ;;
    C4|C4x) cap=8192 ;;
    *) echo "unknown tag $tag"; return 2 ;;
  esac
  case $tag in *x) nscan=4 ;; esac
  export RUNTAG=$tag HBASE_LOG_DIR=$OUT/$tag
  mkdir -p "$HBASE_LOG_DIR"; local O=$HBASE_LOG_DIR
  say "==== RUN $tag pool=$pool cap=$cap scans=$nscan"
  [ -z "$(javas)" ] || { say "java running before start"; javas; return 1; }
  [ -z "$(ports_busy)" ] || { say "ports busy"; return 1; }
  write_conf "$pool" "$cap"; cp "$CONF/hbase-site.xml" "$O/hbase-site.xml"; cp "$CONF/hbase-env.sh" "$O/hbase-env.sh"
  local want; want=$(cat "$OUT/load/expected-regions" 2>/dev/null || echo 10)
  start_all "$want" || { stop_all; return 1; }
  local rp; rp=$(pidof_daemon regionserver)
  say "rs pid $rp cmdline:"; tr '\0' ' ' < /proc/$rp/cmdline | tr ' ' '\n' | grep -E '^-X|^-D(jdk|com.sun)|MaxDirect|NativeMemory' | tr '\n' ' '; echo
  grep -hE 'Using .* for buffer allocation|Epoll|epoll' "$O"/hbase-*-regionserver-*.log | head -3
  say "idle 60 s"; sleep 60
  reading | tee "$O/idle-reading.txt"
  $JSTAT -gc "$rp" > "$O/jstat-idle.txt" 2>&1
  grep VmRSS /proc/$rp/status > "$O/rss-idle.txt"
  # sampler (5 s)
  ( while :; do reading; sleep 5; done ) > "$O/samples.txt" 2>&1 &
  local sp=$!
  say "sampler pid $sp; launching $nscan concurrent PE scans"
  local t0=$(date +%s) pids=""
  for i in $(seq 1 $nscan); do
    "$H/bin/hbase" pe --nomapred --valueSize=1000 --rows=31250 --caching=2000 --cacheBlocks=false scan 32 \
      > "$O/pe-scan-$i.out" 2>&1 &
    pids="$pids $!"
  done
  for p in $pids; do wait "$p"; say "pe $p exit $?"; done
  local t1=$(date +%s)
  say "scans took $(( t1-t0 )) s (window $t0..$t1)"; echo "$t0 $t1" > "$O/scan-window.txt"
  for i in $(seq 1 $nscan); do grep -hE 'Finished class|Summary of timings|totalRows|Exception' "$O/pe-scan-$i.out" | head -4; done
  say "wait 30 s"; sleep 30
  reading | tee "$O/final-reading.txt"
  pkill -P "$sp" 2>/dev/null; kill "$sp"; wait "$sp" 2>/dev/null; pkill -P "$sp" 2>/dev/null; say "sampler stopped"
  $JSTAT -gc "$rp" > "$O/jstat-final.txt" 2>&1
  grep VmRSS /proc/$rp/status > "$O/rss-final.txt"
  $JCMD "$rp" VM.native_memory summary > "$O/nmt-final.txt" 2>&1
  grep -h 'Pool already reached its max capacity' "$O"/hbase-*-regionserver-*.log > "$O/poolfull-log-lines.txt"
  say "pool-full log lines: $(wc -l < "$O/poolfull-log-lines.txt")"; cat "$O/poolfull-log-lines.txt" | cut -c1-260
  say "samples: $(wc -l < "$O/samples.txt")"
  stop_all
  say "==== END $tag"
}

case $MODE in
  precheck) precheck ;;
  load) load ;;
  run) run_one "${2:?tag}" ;;
  all)
    load || exit 1
    # expected region count for the run waits: the RS regionCount after load (TestTable 8 + system tables)
    sed -n 's/.*regions=\([0-9]*\).*/\1/p' "$OUT/load/after-load-reading.txt" > "$OUT/load/expected-regions"
    say "expected regions: $(cat "$OUT/load/expected-regions")"
    for t in C0 C1 C2 C3 C4; do run_one $t || { say "run $t failed"; exit 1; }; done
    u4=$(sed -n 's/.*used=\([0-9]*\).*/\1/p' "$OUT/C4/final-reading.txt")
    u2=$(sed -n 's/.*used=\([0-9]*\).*/\1/p' "$OUT/C2/final-reading.txt")
    say "C4 final used=$u4, C2 final used=$u2"
    if [ "${u4:-0}" -le 512 ] || [ "${u2:-0}" -lt 512 ]; then
      say "ESCALATION (A7): C2x and C4x with 4 concurrent scans"
      run_one C2x; run_one C4x
    else
      say "no escalation needed"
    fi
    ;;
esac
say "final java check:"; javas; say "ports:"; ports_busy
echo "=== cluster-run.sh $MODE ${2:-} end $(ts)"
