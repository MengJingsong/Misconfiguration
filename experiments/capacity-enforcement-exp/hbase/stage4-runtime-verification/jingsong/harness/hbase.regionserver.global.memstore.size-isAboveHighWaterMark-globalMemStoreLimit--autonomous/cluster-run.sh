#!/usr/bin/env bash
# Cluster tier (B3 as amended A5-A8, 2026-12-10), order 85,
# hbase.regionserver.global.memstore.size-isAboveHighWaterMark-globalMemStoreLimit--autonomous.
# Runs ON the node (pc99). Usage: cluster-run.sh cpbuild | <phase> <arm-spec> [<arm-spec> ...]
#   cpbuild  = compile the B3a flush-stall coprocessor jar into $R/cp (against `hbase --internal-classpath classpath`).
#   phase    = instcheck | main  (output under $R/cluster/<phase>/<arm>/)
#   arm-spec = <label>:<fraction | default>:<preFlush delay ms, 0 = no coprocessor>:<rows per client>:<clients>
# Per arm (B3e as amended): fresh data dirs; pseudo-distributed on local FS (ZK, master, RS via hbase-daemon.sh);
# RS -Xms3g -Xmx3g, G1 for all JVMs (HBASE_OPTS), master/ZK/clients HBASE_HEAPSIZE=1g; ports 22181/26000/26010/26020/26030;
# knobs of B3a (block cache 0.1, flush.size 4 GiB, maxlogs 1000, rpc timeout 180 s, metrics period 1 s);
# TestTable (info0, DisabledRegionSplitPolicy) created by shell, coprocessor added by alter when delay > 0;
# warm-up PE 5,000 rows x 1 client (discarded); (a) live heap; samplers M1 (1 s poll) + jstat; PE main load in background;
# (b) live heap at the first 'Blocking updates' (watcher, 0.5 s); after PE: flush 'TestTable', 10 s, (c) live heap.
set -uo pipefail
PHASE=${1:?phase}; shift
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME
R=/mydata/jingsong-s4-hbase/hbase.regionserver.global.memstore.size-isAboveHighWaterMark-globalMemStoreLimit-run1
H=$R/harness; HB=$R/hbase; LIB=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib
grep -q ' o85 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o85"; exit 3; }
command -v hadoop && { echo "hadoop on PATH"; exit 3; }
[ -x "$HB/bin/hbase" ] || { echo "no distribution copy"; exit 3; }
if [ "$PHASE" = cpbuild ]; then
  mkdir -p "$R/cp/src/capexp" "$R/cp/classes"; cp "$H/SlowFlushObserver.java" "$R/cp/src/capexp/"
  javac -cp "$("$HB/bin/hbase" --internal-classpath classpath)" -d "$R/cp/classes" "$R/cp/src/capexp/SlowFlushObserver.java" && \
    jar cf "$R/cp/slowflush.jar" -C "$R/cp/classes" . && unzip -l "$R/cp/slowflush.jar"; exit $?
fi
[ -f "$R/cp/slowflush.jar" ] || { echo "no coprocessor jar"; exit 3; }
P=$R/cluster/$PHASE; mkdir -p "$P"
exec > >(tee -a "$P/cluster-run.log") 2>&1
echo "=== cluster-run.sh $PHASE $* start $(date '+%F %T %Z') epoch $(date +%s) UTC $(date -u '+%T') host $(hostname -s)"
PORTS='22181|26000|26010|26020|26030'
LH="org.apache.hadoop.hbase.regionserver.OnheapChunk,[B"
for spec in "$@"; do
  IFS=: read -r ARM FRAC DELAY ROWS CLIENTS <<< "$spec"
  A=$P/$ARM; [ -e "$A" ] && { echo "$A exists"; exit 2; }
  mkdir -p "$A"/{conf,logs,pids,data}; echo "$ARM $FRAC $DELAY $ROWS $CLIENTS" > "$A/spec.txt"
  echo "=== arm $ARM frac=$FRAC delay=$DELAY rows=$ROWS clients=$CLIENTS epoch $(date +%s.%N) $(date '+%T %Z') UTC $(date -u '+%T')"
  J=$(ps -eo user,comm | awk -v u="$USER" '$1==u && $2=="java"'); [ -n "$J" ] && { echo "java of $USER running before arm"; ps -u "$USER" -o pid,cmd; exit 3; }
  ss -ltn | grep -E ":($PORTS)\b" && { echo "port busy"; exit 3; }
  cp "$HB"/conf/* "$A/conf/"
  D=$A/data
  if [ "$FRAC" = default ]; then KL="<!-- hbase.regionserver.global.memstore.size: not set (shipped default 0.4) -->"
  else KL="<property><name>hbase.regionserver.global.memstore.size</name><value>$FRAC</value></property>"; fi
  cat > "$A/conf/hbase-site.xml" <<XML
<?xml version="1.0"?>
<?xml-stylesheet type="text/xsl" href="configuration.xsl"?>
<configuration>
  <property><name>hbase.cluster.distributed</name><value>true</value></property>
  <property><name>hbase.rootdir</name><value>file://$D/hbase</value></property>
  <property><name>hbase.wal.dir</name><value>file://$D/wal</value></property>
  <property><name>hbase.tmp.dir</name><value>$D/tmp</value></property>
  <property><name>hbase.zookeeper.quorum</name><value>localhost</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>$D/zk</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
  <property><name>hbase.zookeeper.property.clientPort</name><value>22181</value></property>
  <property><name>hbase.master.port</name><value>26000</value></property>
  <property><name>hbase.master.info.port</name><value>26010</value></property>
  <property><name>hbase.regionserver.port</name><value>26020</value></property>
  <property><name>hbase.regionserver.info.port</name><value>26030</value></property>
  <property><name>hfile.block.cache.size</name><value>0.1</value></property>
  <property><name>hbase.hregion.memstore.flush.size</name><value>4294967296</value></property>
  <property><name>hbase.regionserver.maxlogs</name><value>1000</value></property>
  <property><name>hbase.rpc.timeout</name><value>180000</value></property>
  <property><name>hbase.regionserver.metrics.period</name><value>1000</value></property>
  $KL
</configuration>
XML
  export HBASE_CONF_DIR=$A/conf HBASE_LOG_DIR=$A/logs HBASE_PID_DIR=$A/pids HBASE_HEAPSIZE=1g
  export HBASE_REGIONSERVER_OPTS="-Xms3g -Xmx3g" HBASE_OPTS="-XX:+UseG1GC" HBASE_MANAGES_ZK=true
  grep -E 'global.memstore|block.cache|flush.size|maxlogs|rpc.timeout|metrics.period' "$A/conf/hbase-site.xml"
  for d in zookeeper master regionserver; do "$HB/bin/hbase-daemon.sh" start $d; done
  for i in $(seq 1 60); do ls "$A"/logs/hbase-*-regionserver-*.log >/dev/null 2>&1 && ls "$A"/logs/hbase-*-master-*.log >/dev/null 2>&1 && break; sleep 1; done
  ML=$(ls "$A"/logs/hbase-*-master-*.log); RL=$(ls "$A"/logs/hbase-*-regionserver-*.log)
  python3 "$LIB/jvm.py" wait-log "$ML" 'Master has completed initialization' --timeout 240 || echo "master not ready"
  MPID=$(cat "$A"/pids/hbase-*-master.pid); RPID=$(cat "$A"/pids/hbase-*-regionserver.pid); ZPID=$(cat "$A"/pids/hbase-*-zookeeper.pid)
  echo "pids master $MPID rs $RPID zk $ZPID"
  ps -o args= -p "$RPID" | tr ' ' '\n' | grep -E '^-Xm|UseG1|UseConcMark|UseParallel' | sort | uniq -c
  python3 "$LIB/jvm.py" jmx "$RPID" java.lang:type=Memory HeapMemoryUsage > "$A/rs-heap-mxbean.json" 2>&1; tr -d '\n ' < "$A/rs-heap-mxbean.json"; echo
  grep -E 'globalMemStoreLimit=|tuneOn=|MemStoreChunkPool with' "$RL" | tee "$A/limit-lines.txt"
  mark() { echo "MARK $1 $(date +%s.%N) $(wc -l < "$RL")" | tee -a "$A/marks.txt"; }
  {
    echo "create 'TestTable', {NAME => 'info0'}, {SPLIT_POLICY => 'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}"
    [ "$DELAY" -gt 0 ] && echo "alter 'TestTable', METHOD => 'table_att', 'coprocessor' => 'file://$R/cp/slowflush.jar|capexp.SlowFlushObserver|1073741823|capexp.delay.ms=$DELAY'"
    echo "describe 'TestTable'"; echo "exit"
  } > "$A/create.rb"
  "$HB/bin/hbase" shell -n "$A/create.rb" > "$A/create.out" 2>&1; echo "shell create/alter rc=$?"
  grep -E "^TestTable|COPROCESSOR|coprocessor|SPLIT_POLICY|ERROR" "$A/create.out" | head -5
  sleep 3
  grep -E 'Loaded coprocessor capexp' "$RL" | tail -2 | tee "$A/cp-loaded.txt"
  PEOPTS="--nomapred --valueSize=1000 --splitPolicy=org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy"
  mark "$ARM-warmup-start"
  "$HB/bin/hbase" pe $PEOPTS --rows=5000 sequentialWrite 1 > "$A/pe-warmup.out" 2>&1; echo "warm-up PE rc=$?"
  grep -E 'recreated|Finished TestClient' "$A/pe-warmup.out" | head -3
  python3 "$LIB/jvm.py" jmx "$RPID" 'Hadoop:service=HBase,name=RegionServer,sub=Server' memStoreHeapSize > "$A/jmx-a.json" 2>&1; echo "jmx (agent start) rc=$?"
  sleep 3
  mark "$ARM-heap-a"
  python3 "$LIB/jvm.py" live-heap "$RPID" --classes "$LH" > "$A/heap-a.json" 2>&1; echo "heap-a rc=$?"
  python3 "$LIB/jvm.py" jmx "$RPID" 'Hadoop:service=HBase,name=RegionServer,sub=Server' memStoreHeapSize > "$A/jmx-a2.json" 2>&1
  mark "$ARM-samplers-start"
  S='Hadoop:service=HBase,name=RegionServer,sub=Server'
  python3 "$LIB/jvm.py" poll "$RPID" 1000 3000 "$S#memStoreHeapSize" "$S#memStoreSize" "$S#updatesBlockedTime" \
    "$S#flushQueueLength" "$S#blockedRequestCount" > "$A/m1-poll.tsv" 2> "$A/m1-poll.err" &
  M1=$!
  jstat -gc "$RPID" 1000 > "$A/m4-jstat.txt" 2>&1 &
  M4=$!
  sleep 3
  B0=$(grep -c 'Blocking updates: global memstore heapsize' "$RL")
  mark "$ARM-pe-start"; t0=$(date +%s.%N)
  "$HB/bin/hbase" pe $PEOPTS --rows="$ROWS" sequentialWrite "$CLIENTS" > "$A/pe.out" 2>&1 &
  PE=$!
  # (b) watcher: first 'Blocking updates' after PE start -> live heap, then record the Unblocking count.
  BTAKEN=0
  while kill -0 "$PE" 2>/dev/null; do
    if [ "$BTAKEN" = 0 ]; then
      NB=$(grep -c 'Blocking updates: global memstore heapsize' "$RL")
      if [ "$NB" -gt "$B0" ]; then
        UB1=$(grep -c 'Unblocking updates for server' "$RL")
        mark "$ARM-heap-b-start"
        python3 "$LIB/jvm.py" live-heap "$RPID" --classes "$LH" > "$A/heap-b.json" 2>&1; echo "heap-b rc=$?"
        mark "$ARM-heap-b-end"
        UB2=$(grep -c 'Unblocking updates for server' "$RL"); NB2=$(grep -c 'Blocking updates: global memstore heapsize' "$RL")
        echo "blocking_before=$NB unblocking_before=$UB1 unblocking_after=$UB2 blocking_after=$NB2 baseline_blocking=$B0" | tee "$A/b-meta.txt"
        BTAKEN=1
      fi
    fi
    sleep 0.5
  done
  wait "$PE"; rc=$?
  t1=$(date +%s.%N); mark "$ARM-pe-end"
  echo "PE rc=$rc elapsed $(python3 -c "print(round($t1-$t0,2))") s" | tee "$A/pe-elapsed.txt"
  grep -E 'Finished TestClient|recreated|ERROR|Exception' "$A/pe.out" | grep -v DEBUG | head -12
  printf "flush 'TestTable'\nexit\n" > "$A/flush.rb"
  "$HB/bin/hbase" shell -n "$A/flush.rb" > "$A/flush.out" 2>&1; echo "shell flush rc=$?"
  sleep 10
  mark "$ARM-heap-c"
  python3 "$LIB/jvm.py" live-heap "$RPID" --classes "$LH" > "$A/heap-c.json" 2>&1; echo "heap-c rc=$?"
  sleep 3
  kill "$M1" "$M4" 2>/dev/null; wait "$M1" "$M4" 2>/dev/null
  mark "$ARM-samplers-stopped"
  Sl=$(awk -v a="MARK $ARM-warmup-start" 'index($0,a)==1{print $4+1}' "$A/marks.txt")
  sed -n "${Sl},\$p" "$RL" > "$A/rslog-window.log"
  { echo "blocking=$(grep -c 'Blocking updates: global memstore heapsize' "$A/rslog-window.log")"
    echo "unblocking=$(grep -c 'Unblocking updates for server' "$A/rslog-window.log")"
    echo "above_hw_lines=$(grep -c 'Memstore is above high water mark' "$A/rslog-window.log")"
    echo "toobusy=$(grep -ciE 'RegionTooBusyException|Over memstore limit|too busy' "$A/rslog-window.log")"
    echo "toomanywals=$(grep -c 'Too many WALs' "$RL")"
    echo "toomanystorefiles=$(grep -c 'too many store files' "$RL")"
    echo "oom=$(grep -c 'java.lang.OutOfMemoryError' "$RL")"
    echo "pe_finished_clients=$(grep -c 'Finished TestClient' "$A/pe.out")"
    echo "pe_recreated=$(grep -c 'Table will be recreated' "$A/pe.out" "$A/pe-warmup.out" | awk -F: '{s+=$2} END{print s}')"
    echo "tuneon=$(grep -o 'tuneOn=[a-z]*' "$RL" | head -1)"
    echo "cp_loaded=$(grep -c 'Loaded coprocessor capexp' "$RL")"
  } | tee "$A/counts.txt"
  grep -E 'Blocking updates|Unblocking updates|Finished flush of|Too many WALs|too many store files|globalMemStoreLimit=|Loaded coprocessor' "$A/rslog-window.log" > "$A/m2-lines.txt"
  du -sb "$D/hbase" "$D/wal" > "$A/m5-du.txt" 2>&1
  mark "$ARM-stop"
  "$HB/bin/hbase" master stop --shutDownCluster > "$A/stop.out" 2>&1; echo "master stop rc=$?"
  python3 "$LIB/jvm.py" wait-exit "$RPID" --timeout 240; python3 "$LIB/jvm.py" wait-exit "$MPID" --timeout 240
  "$HB/bin/hbase-daemon.sh" stop zookeeper; python3 "$LIB/jvm.py" wait-exit "$ZPID" --timeout 120
  for p in $RPID $MPID $ZPID; do kill -0 "$p" 2>/dev/null && { echo "kill -9 leftover $p"; kill -9 "$p"; }; done
  cp "$RL" "$A/rs.log.copy"
  python3 "$LIB/jvm.py" leftovers --ports 22181,26000,26010,26020,26030 --ignore "cluster-run.sh|chain.sh|tee -a" > "$A/leftovers.json" 2>&1; echo "leftovers rc=$? (0 = clean apart from this script)"
  rm -rf "${D:?}/hbase" "${D:?}/wal" "${D:?}/tmp"; echo "data dirs removed"
  echo "=== arm $ARM end epoch $(date +%s)"
done
echo "=== cluster-run.sh $PHASE end $(date '+%F %T %Z') epoch $(date +%s)"
