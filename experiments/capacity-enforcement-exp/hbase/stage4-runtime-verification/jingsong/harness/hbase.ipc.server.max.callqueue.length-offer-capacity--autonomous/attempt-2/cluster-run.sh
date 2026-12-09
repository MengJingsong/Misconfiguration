#!/usr/bin/env bash
# Cluster tier, ATTEMPT 2 (attempt-2-design.md: B3 as amended A4-A6 in attempt 1, with the attempt-2 changes C1-C5),
# order 42, hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous. Runs ON the node (pc82).
# Attempt-2 changes to this script (all else identical to attempt 1's cluster-run.sh): run folder and lock tag (o42a2);
# PROFILE=main|ic (ic = the small pre-freeze instcheck arms IC*, same timeline, smaller N); ONLINE fill B takes a fresh
# baseline B0B after an explicit flush of 'cq' (design change C3); arms take N / burst / trial sizes as arguments.
# Pseudo-distributed HBase 2.6.7 on the local FS: HBase-managed ZooKeeper, HMaster and one
# HRegionServer in separate JVMs started with hbase-daemon.sh --config (ssh to localhost fails on these nodes). Two conf
# dirs: conf-master (ZK + master, heap 1g, master handlers 30) and conf-rs (RS, B3a: codel, target delay 3600000,
# 1 handler, L (absent for "unset"), max.callqueue.size 4 GiB, allocator unpooled, gate file; HBASE_HEAPSIZE=2G,
# HBASE_OFFHEAPSIZE=2G, NMT summary, -Xms2g, GC log). Every arm is a full restart on the same data dir.
# Usage: cluster-run.sh precheck | setup | icarms | arm <NAME> | arms
#   precheck:  distribution copy, gate jar, QFill classes + classpath, QFill --selftest; starts nothing.
#   setup:     one start: create table cq (family f, DisabledRegionSplitPolicy, gate coprocessor); stop.
#   icarms:    the pre-freeze instcheck (design 5.3): IC20 IC40 ICR20 ICR260 ICONLINE ICPC ICNH ICFIFO, under out-ic/.
#   arm NAME:  L10 (key unset) L50 L300 L600 (main series), R300 R50 (race, 5 trials each), ONLINE (600 -> 300 -> 900),
#              PC (byte cap 200 MiB, L=600), NH (no hold, L=600), FIFO (L=300, fifo).
#   arms:      all in that order.
set -uo pipefail
MODE=${1:?precheck|setup|icarms|arm NAME|arms}
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_HOME HBASE_OPTS HBASE_CLASSPATH HBASE_CONF_DIR
R=/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-offer-capacity-attempt2
HN=$R/harness
C=$R/cluster; H=$C/hbase; CM=$C/conf-master; CR=$C/conf-rs; D=$C/data; OUTB=$C/out
case ${2:-} in IC*) OUTB=$C/out-ic ;; esac
GATE=$C/hold
mkdir -p "$C" "$OUTB"
export HBASE_PID_DIR=$C/pids
LOG=$C/cluster-run-${MODE}${2:+-$2}.log
exec > >(tee -a "$LOG") 2>&1
JCMD=$JAVA_HOME/bin/jcmd
ts() { echo "$(date '+%F %T %Z') epoch $(date +%s.%3N)"; }
say() { echo "[$(date '+%T %Z') $(date +%s.%3N)] $*"; }
run() { say "+ $*"; "$@"; local rc=$?; say "rc=$rc"; return $rc; }
echo "=== cluster-run.sh $MODE ${2:-} start $(ts) host $(hostname -s)"
grep -q '^jingsong-hbase-s4 o42a2 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT o42a2: $(cat /mydata/s4/NODE-LOCK/owner)"; exit 3; }
echo "lock: $(cat /mydata/s4/NODE-LOCK/owner)"
command -v hadoop && { echo "hadoop on PATH"; exit 3; }

javas() { ps -eo user,pid,comm,args | awk '$3=="java"' | cut -c1-220; }
ports_busy() { ss -ltn | grep -E ':(2181|16000|16010|16020|16030)\b'; }
pidof_daemon() { cat "$HBASE_PID_DIR/hbase-$(id -un)-$1.pid" 2>/dev/null; }
rslog() { ls "$HBASE_LOG_DIR"/hbase-*-regionserver-*.log 2>/dev/null | head -1; }
mlog() { ls "$HBASE_LOG_DIR"/hbase-*-master-*.log 2>/dev/null | head -1; }
jmx() { python3 "$HN/jmxread.py" snap; }
shell() { echo "$1" | "$H/bin/hbase" --config "$CM" shell -n 2>&1; }

site_common() {
  cat <<XML
  <property><name>hbase.cluster.distributed</name><value>true</value></property>
  <property><name>hbase.rootdir</name><value>file://$D/root</value></property>
  <property><name>hbase.wal.dir</name><value>file://$D/wal</value></property>
  <property><name>hbase.tmp.dir</name><value>$D/tmp</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>$D/zk</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
  <property><name>hbase.zookeeper.quorum</name><value>localhost</value></property>
XML
}

write_conf() {   # $1 = L or "unset", $2 = hbase.ipc.server.max.callqueue.size, $3 = callqueue.type (codel|fifo)
  rm -rf "$CM" "$CR"; mkdir -p "$CM" "$CR"
  cp -r "$H"/conf/* "$CM/"; cp -r "$H"/conf/* "$CR/"
  { echo '<?xml version="1.0"?>'; echo '<configuration>'; site_common
    echo '  <property><name>hbase.master.handler.count</name><value>30</value></property>'
    echo '</configuration>'; } > "$CM/hbase-site.xml"
  { echo '<?xml version="1.0"?>'; echo '<configuration>'; site_common; cat <<XML
  <property><name>hbase.ipc.server.callqueue.type</name><value>$3</value></property>
  <property><name>hbase.ipc.server.callqueue.codel.target.delay</name><value>3600000</value></property>
  <property><name>hbase.regionserver.handler.count</name><value>1</value></property>
  <property><name>hbase.ipc.server.max.callqueue.size</name><value>$2</value></property>
  <property><name>hbase.netty.rpcserver.allocator</name><value>unpooled</value></property>
  <property><name>test.gate.file</name><value>$GATE</value></property>
XML
    [ "$1" = unset ] || echo "  <property><name>hbase.ipc.server.max.callqueue.length</name><value>$1</value></property>"
    echo '</configuration>'; } > "$CR/hbase-site.xml"
  cat > "$CM/hbase-env.sh" <<ENV
# stage-4 o42 conf-master (B3a as amended A4). HBASE_LOG_DIR / HBASE_PID_DIR are exported by cluster-run.sh.
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HBASE_MANAGES_ZK=true
export HBASE_HEAPSIZE=1g
ENV
  cat > "$CR/hbase-env.sh" <<ENV
# stage-4 o42 conf-rs (B3a as amended A4). HBASE_LOG_DIR / HBASE_PID_DIR are exported by cluster-run.sh.
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HBASE_MANAGES_ZK=true
export HBASE_HEAPSIZE=2G
export HBASE_OFFHEAPSIZE=2G
export HBASE_REGIONSERVER_OPTS="-Xms2g -XX:NativeMemoryTracking=summary -Xloggc:\${HBASE_LOG_DIR}/gc-rs.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"
ENV
  say "conf: L=$1 max.callqueue.size=$2 type=$3"
}

set_L() {   # online edit of conf-rs (no restart)
  sed -i "s#<name>hbase.ipc.server.max.callqueue.length</name><value>[0-9]*</value>#<name>hbase.ipc.server.max.callqueue.length</name><value>$1</value>#" "$CR/hbase-site.xml"
  grep -o '<name>hbase.ipc.server.max.callqueue.length</name><value>[0-9]*</value>' "$CR/hbase-site.xml"
}

start_all() {
  mkdir -p "$HBASE_LOG_DIR" "$HBASE_PID_DIR"; rm -f "$GATE"
  [ -z "$(javas)" ] || { say "java running before start"; javas; return 1; }
  [ -z "$(ports_busy)" ] || { say "ports busy"; ports_busy; return 1; }
  run "$H/bin/hbase-daemon.sh" --config "$CM" start zookeeper; sleep 3
  run "$H/bin/hbase-daemon.sh" --config "$CM" start master; sleep 3
  run "$H/bin/hbase-daemon.sh" --config "$CR" start regionserver
  local t0=$(date +%s)
  while :; do
    if grep -q 'Master has completed initialization' "$(mlog)" 2>/dev/null; then say "master initialized ($(( $(date +%s)-t0 )) s)"; break; fi
    [ $(( $(date +%s)-t0 )) -gt 300 ] && { say "NOT READY after 300 s"; return 1; }
    sleep 3
  done
  return 0
}

wait_regions() {   # $1 = minimum region count on the RS
  local t0=$(date +%s) n
  while :; do
    n=$(jmx | sed -n 's/.* regionCount=\([0-9]*\).*/\1/p')
    [ -n "$n" ] && [ "$n" -ge "$1" ] && { say "regions online: $n ($(( $(date +%s)-t0 )) s)"; break; }
    [ $(( $(date +%s)-t0 )) -gt 300 ] && { say "regions NOT online after 300 s: $n"; return 1; }
    sleep 3
  done
  sleep 5
}

waitpid_gone() { local p=$1 s=$2; for i in $(seq 1 "$s"); do kill -0 "$p" 2>/dev/null || return 0; sleep 1; done; return 1; }

stop_all() {
  local mp rp zp
  rm -f "$GATE"
  mp=$(pidof_daemon master); rp=$(pidof_daemon regionserver); zp=$(pidof_daemon zookeeper)
  say "stopping: master=$mp rs=$rp zk=$zp"
  run timeout 180 "$H/bin/hbase" --config "$CM" master stop --shutDownCluster
  for p in $rp $mp; do
    [ -n "$p" ] || continue
    waitpid_gone "$p" 180 || { say "pid $p still alive -> TERM"; kill "$p"; sleep 10; kill -9 "$p" 2>/dev/null; }
  done
  run "$H/bin/hbase-daemon.sh" --config "$CM" stop zookeeper
  [ -n "$zp" ] && { waitpid_gone "$zp" 60 || { say "zk $zp still alive -> KILL"; kill -9 "$zp"; }; }
  sleep 2
  say "java after stop:"; javas
  say "ports after stop:"; ports_busy
  return 0
}

mem() {   # $1 = label. GC.run x2, live histogram (full GC), NMT summary, VmRSS of the RS (A5).
  local rp L=$1 Q tot b nmt nmtt rss
  rp=$(pidof_daemon regionserver); Q=$O/mem-$L; mkdir -p "$Q"
  $JCMD "$rp" GC.run > /dev/null; sleep 1; $JCMD "$rp" GC.run > /dev/null; sleep 1
  $JCMD "$rp" GC.class_histogram > "$Q/histogram-full.txt" 2>&1
  $JCMD "$rp" VM.native_memory summary > "$Q/nmt.txt" 2>&1
  rss=$(awk '/VmRSS/{print $2}' /proc/$rp/status)
  awk 'NR<=3 || $4=="[B" || /io.netty|ServerCall|CallRunner|NettyServerCall|ByteBuf/ || /^Total/' "$Q/histogram-full.txt" > "$Q/histogram-excerpt.txt"
  gzip -f "$Q/histogram-full.txt"
  tot=$(awk '/^Total/{print $3}' "$Q/histogram-excerpt.txt")
  b=$(awk '$4=="[B"{print $3}' "$Q/histogram-excerpt.txt" | head -1)
  nmt=$(sed -n 's/.*- *Internal (reserved=[0-9]*KB, committed=\([0-9]*\)KB).*/\1/p' "$Q/nmt.txt" | head -1)
  nmtt=$(sed -n 's/^Total: reserved=[0-9]*KB, committed=\([0-9]*\)KB.*/\1/p' "$Q/nmt.txt" | head -1)
  echo "MEM $L epoch=$(date +%s.%3N) histTotal=$tot bytesB=$b nmtInternalKB=$nmt nmtTotalKB=$nmtt vmrssKB=$rss" | tee -a "$O/mem.txt"
  echo "$(jmx) label=$L" | tee -a "$O/jmx-points.txt"
}

start_sampler() { ( exec python3 "$HN/jmxread.py" --loop 1 ) > "$O/samples.txt" 2>&1 & SAMPLER=$!; say "sampler pid $SAMPLER"; }
stop_sampler() { kill "$SAMPLER" 2>/dev/null; wait "$SAMPLER" 2>/dev/null; say "sampler stopped"; }
mark() { echo "MARK $1 epoch=$(date +%s.%3N)" | tee -a "$O/marks.txt"; }

QCP() { cat "$C/qfill.cp"; }
qfill() {   # $1 = label, then N valueBytes prefix hold; foreground
  local L=$1; shift
  java -Xmx4g -XX:MaxDirectMemorySize=4g -cp "$(QCP)" qtest.QFill "$@" > "$O/qfill-$L.out" 2>&1
  local rc=$?; echo "QFILLRUN $L rc=$rc args=[$*]" | tee -a "$O/marks.txt"
  grep -E '^QFILL (SENT|FINAL|firstTooBig|firstOther|location)' "$O/qfill-$L.out" | cut -c1-300
  return $rc
}
qfill_bg() { local L=$1 X=$2; shift 2; ( exec java -Xmx$X -XX:MaxDirectMemorySize=$X -cp "$(QCP)" qtest.QFill "$@" ) > "$O/qfill-$L.out" 2>&1 & echo $!; }
qline() { grep -E '^QFILL (HOLD|SENT|FINAL) ' "$O/qfill-$1.out" | tail -1; }
sleep_until() { local w; w=$(python3 -c "import time;print(max(0.0,$1-time.time()))"); sleep "$w"; }
wait_pids() { local p i; for p in "$@"; do for i in $(seq 1 900); do kill -0 "$p" 2>/dev/null || break; sleep 1; done; kill -0 "$p" 2>/dev/null && { say "pid $p still alive -> kill"; kill "$p"; }; wait "$p" 2>/dev/null; done; }

validity() {   # $1 = expected L, $2 = type
  local rp cls name; rp=$(pidof_daemon regionserver)
  if [ "$2" = fifo ]; then cls=java.util.concurrent.LinkedBlockingQueue; name=default.FPBQ.Fifo; else cls=org.apache.hadoop.hbase.ipc.AdaptiveLifoCoDelCallQueue; name=default.FPBQ.Codel; fi
  tr '\0' '\n' < /proc/$rp/cmdline | grep -E '^-X|UseG1|UseConc|NativeMemory' | tr '\n' ' ' | tee "$O/rs-cmdline.txt"; echo
  grep -h "Instantiated $name" "$(rslog)" | tee "$O/rs-instantiated.txt"
  grep -hE 'Using .* for buffer allocation' "$(rslog)" | head -2 | tee "$O/rs-allocator.txt"
  curl -s http://localhost:16030/conf > "$O/rs-conf.xml"
  for k in hbase.ipc.server.max.callqueue.length hbase.ipc.server.callqueue.type hbase.ipc.server.callqueue.codel.target.delay \
           hbase.regionserver.handler.count hbase.ipc.server.callqueue.handler.factor hbase.ipc.server.max.callqueue.size \
           hbase.netty.rpcserver.allocator hbase.netty.worker.count test.gate.file; do
    v=$(grep -oE "<name>$k</name><value>[^<]*</value>" "$O/rs-conf.xml" | head -1); echo "${v:-<name>$k</name><value>(absent)</value>}"
  done | tee "$O/rs-conf-keys.txt"
  grep -q "queueClass=class $cls; numCallQueues=1, maxQueueLength=$1, handlerCount=1" "$O/rs-instantiated.txt" \
    && say "VALID config L=$1 $2" || say "INVALID config (expected L=$1 $2)"
}

boot_arm() {   # $1 = arm label, $2 = L or unset, $3 = max.callqueue.size, $4 = type
  export HBASE_LOG_DIR=$OUTB/$1; O=$HBASE_LOG_DIR
  rm -rf "$O"; mkdir -p "$O"
  write_conf "$2" "$3" "$4"
  cp "$CM/hbase-site.xml" "$O/conf-master-hbase-site.xml"; cp "$CR/hbase-site.xml" "$O/conf-rs-hbase-site.xml"; cp "$CR/hbase-env.sh" "$O/conf-rs-hbase-env.sh"
  start_all || return 1
  wait_regions 3 || return 1
  local eff=$2; [ "$eff" = unset ] && eff=10
  validity "$eff" "$4"
  # discarded sequential warm-up (gate absent; A5): 20 x 1 KiB and 2 x 1 MiB puts must all succeed
  qfill warm1 20 1024 "W$1a-" -1; qfill warm2 2 1048576 "W$1b-" -1
  grep -q 'FINAL.*done_ok=20 ' "$O/qfill-warm1.out" && grep -q 'FINAL.*done_ok=2 ' "$O/qfill-warm2.out" && say "warm-up OK" || say "WARM-UP FAILED"
  sleep 15
  return 0
}

finish_arm() {
  stop_sampler
  grep -h 'Requested soft limit' "$(rslog)" > "$O/warn-lines.txt"; say "softLimitWarnLines=$(wc -l < "$O/warn-lines.txt")"
  grep -h 'is hbase.ipc.server.max.callqueue.size too small' "$(rslog)" | head -3 > "$O/bytecap-lines.txt"
  cp "$(rslog)" "$O/rs.log.copy" 2>/dev/null
  stop_all
}

arm_std() {   # $1 label, $2 L|unset, $3 max.callqueue.size, $4 type, $5 N (main 800), $6 second burst (main 200). A5 timeline.
  local A=$1 L=$2 QS=$3 TY=$4 N=${5:-800} N2=${6:-200} t0 qp qp2
  say "##### ARM $A L=$L size=$QS type=$TY N=$N burst2=$N2"
  boot_arm "$A" "$L" "$QS" "$TY" || { stop_all; return 1; }
  start_sampler
  mem B0; mark B0
  touch "$GATE"; mark GATE_ON
  t0=$(date +%s.%3N); qp=$(qfill_bg main 4g "$N" 1048576 "$A-" 120); mark QFILL_START; say "qfill pid $qp"
  sleep_until "$t0 + 30"; say "t+30: $(qline main)"
  sleep_until "$t0 + 60"; mark P_BEGIN; mem P; say "t+60: $(qline main)"; mark P_END
  sleep_until "$t0 + 70"; mark BURST2_START; qp2=$(qfill_bg burst2 4g "$N2" 1048576 "${A}x-" 0); say "burst2 pid $qp2"
  sleep_until "$t0 + 100"; mem P2; say "t+100: $(qline main) | burst2: $(qline burst2)"
  sleep_until "$t0 + 120"; say "t+120: $(qline main)"; rm -f "$GATE"; mark GATE_OFF
  wait_pids "$qp" "$qp2"; mark QFILL_EXIT
  grep -E '^QFILL (FINAL|firstTooBig|firstOther)' "$O/qfill-main.out" "$O/qfill-burst2.out" | cut -c1-300
  sleep 15; mem DRAIN
  finish_arm
}

arm_nh() {   # B3e step 7 negative control: $1 label, L=600, no gate, $2 N (main 800).
  local A=$1 N=${2:-800} t0 qp
  say "##### ARM $A L=600 no hold N=$N"
  boot_arm "$A" 600 4294967296 codel || { stop_all; return 1; }
  start_sampler
  mem B0; mark B0
  t0=$(date +%s.%3N); qp=$(qfill_bg main 4g "$N" 1048576 "$A-" 0); mark QFILL_START
  wait_pids "$qp"; mark QFILL_EXIT
  grep -E '^QFILL (FINAL|firstTooBig|firstOther)' "$O/qfill-main.out" | cut -c1-300
  sleep 15; mark DRAIN; mem DRAIN
  finish_arm
}

arm_race() {   # B3e step 4: $1 label, $2 L, $3 trials (main 5), $4 puts per client (main 100); 8 concurrent clients (A5 timing)
  local A=$1 L=$2 NT=${3:-5} NP=${4:-100} k i t0 pids
  say "##### ARM $A race L=$L trials=$NT perClient=$NP"
  boot_arm "$A" "$L" 4294967296 codel || { stop_all; return 1; }
  start_sampler
  mem B0; mark B0
  for k in $(seq 1 "$NT"); do
    touch "$GATE"; mark GATE_ON_T$k
    t0=$(date +%s.%3N); mark TRIAL_T${k}_START; pids=""
    for i in 1 2 3 4 5 6 7 8; do pids="$pids $(qfill_bg "T$k-p$i" 1g "$NP" 1048576 "T$k-p$i-" 40)"; done
    sleep_until "$t0 + 42"; say "T$k t+42: $(for i in 1 2 3 4 5 6 7 8; do qline "T$k-p$i" | sed 's/.*rejected_tooBig=\([0-9]*\).*pending=\([0-9]*\).*/\1\/\2/'; done | tr '\n' ' ')"
    rm -f "$GATE"; mark GATE_OFF_T$k
    wait_pids $pids; mark TRIAL_T${k}_EXIT
    sleep 10
  done
  sleep 5; mem DRAIN
  finish_arm
}

arm_online() {   # B3e step 5: $1 label, RS starts at $2 (main 600); update_config to $3 (main 300; gate off), fill A;
                 # update_config to $4 (main 900, above the hard capacity), flush 'cq' + fresh baseline B0B (change C3), fill B.
                 # $5 N per fill (main 800).
  local A=$1 L0=${2:-600} L1=${3:-300} L2=${4:-900} N=${5:-800} ph t0 qp SN
  say "##### ARM $A online $L0 -> $L1 -> $L2 N=$N"
  boot_arm "$A" "$L0" 4294967296 codel || { stop_all; return 1; }
  start_sampler
  mem B0; mark B0
  SN=$(curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server' | python3 -c 'import json,sys;print(json.load(sys.stdin)["beans"][0]["tag.serverName"])')
  say "servername $SN"
  for ph in A B; do
    if [ "$ph" = A ]; then set_L "$L1"; mark UPDATE_A; shell "update_config '$SN'" > "$O/shell-update-A.out"; mark UPDATE_A_DONE; fi
    if [ "$ph" = B ]; then set_L "$L2"; mark UPDATE_B; shell "update_config '$SN'" > "$O/shell-update-B.out"; mark UPDATE_B_DONE; fi
    grep -E 'ERROR|Exception|Took' "$O"/shell-update-$ph.out | tail -2
    sleep 15
    grep -h 'Reloading the configuration from disk' "$(rslog)" | sed "s/^/phase $ph: /" | tail -2
    grep -h 'Requested soft limit' "$(rslog)" > "$O/warn-lines.txt"; say "phase $ph: WARN lines so far: $(wc -l < "$O/warn-lines.txt")"
    if [ "$ph" = B ]; then   # change C3: flush fill A's released puts out of the memstore, then a fresh baseline for fill B
      mark FLUSH_B; shell "flush 'cq'" > "$O/shell-flush-B.out"; mark FLUSH_B_DONE
      grep -E 'ERROR|Exception|Took' "$O/shell-flush-B.out" | tail -2
      sleep 10; mem B0B; mark B0B
    fi
    touch "$GATE"; mark GATE_ON_$ph
    t0=$(date +%s.%3N); qp=$(qfill_bg "$ph" 4g "$N" 1048576 "O$ph-" 60); mark QFILL_${ph}_START
    sleep_until "$t0 + 45"; mark P$ph; mem P$ph; say "$ph: $(qline "$ph")"
    sleep_until "$t0 + 60"; rm -f "$GATE"; mark GATE_OFF_$ph
    wait_pids "$qp"; mark QFILL_${ph}_EXIT
    grep -E '^QFILL (FINAL|firstTooBig|firstOther)' "$O/qfill-$ph.out" | cut -c1-300
    sleep 5
  done
  grep -h 'Reloading the configuration from disk' "$(rslog)" > "$O/reload-lines.txt"; say "reload lines: $(wc -l < "$O/reload-lines.txt")"
  sleep 10; mem DRAIN
  finish_arm
}

precheck() {
  if [ ! -d "$H" ]; then run cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 "$H"; fi
  "$H/bin/hbase" version 2>&1 | head -1
  mkdir -p "$C/cp/cls"
  write_conf unset 4294967296 codel
  local HCP; HCP=$("$H/bin/hbase" --config "$CM" --internal-classpath classpath)
  run javac -source 8 -target 8 -cp "$HCP" -d "$C/cp/cls" "$HN/qtest/GatePutObserver.java" "$HN/qtest/QFill.java"
  run jar cf "$H/lib/qtest-gate.jar" -C "$C/cp/cls" qtest/GatePutObserver.class
  jar tf "$H/lib/qtest-gate.jar"
  echo "$(ls "$H"/lib/client-facing-thirdparty/log4j*.jar | tr '\n' ':')$C/cp/cls:$HCP" > "$C/qfill.cp"
  java -cp "$(QCP)" qtest.QFill --selftest | tee "$C/qfill-selftest.txt"
  say "java:"; javas; say "ports:"; ports_busy
  free -g | head -2; df -h /mydata | tail -1
}

setup() {
  export HBASE_LOG_DIR=$C/out-setup; O=$HBASE_LOG_DIR
  rm -rf "$D" "$O"; mkdir -p "$D" "$O"
  write_conf unset 4294967296 codel
  start_all || { stop_all; return 1; }
  wait_regions 2 || { stop_all; return 1; }
  shell "create 'cq', {NAME => 'f'}, {METADATA => {'SPLIT_POLICY' => 'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}}
alter 'cq', METHOD => 'table_att', 'coprocessor' => '|qtest.GatePutObserver|1073741823|'
describe 'cq'
list" | tee "$O/shell-create.out"
  sleep 5; jmx
  stop_all
}

MAIN_ARMS="L10 L50 L300 L600 R300 R50 ONLINE PC NH FIFO"
IC_ARMS="IC20 IC40 ICR20 ICR260 ICONLINE ICPC ICNH ICFIFO"
case $MODE in
  precheck) precheck ;;
  setup) setup ;;
  arm)
    case ${2:?arm name} in
      # main series (attempt-1 parameters, unchanged)
      L10) arm_std L10 unset 4294967296 codel ;;
      L50) arm_std L50 50 4294967296 codel ;;
      L300) arm_std L300 300 4294967296 codel ;;
      L600) arm_std L600 600 4294967296 codel ;;
      R300) arm_race R300 300 ;;
      R50) arm_race R50 50 ;;
      ONLINE) arm_online ONLINE 600 300 900 800 ;;
      PC) arm_std PC 600 209715200 codel ;;
      NH) arm_nh NH 800 ;;
      FIFO) arm_std FIFO 300 4294967296 fifo ;;
      # pre-freeze instcheck (PROFILE ic; small N, same timeline; output under out-ic/)
      IC20) arm_std IC20 20 4294967296 codel 80 20 ;;
      IC40) arm_std IC40 40 4294967296 codel 80 20 ;;
      ICR20) arm_race ICR20 20 1 10 ;;
      ICR260) arm_race ICR260 260 1 40 ;;
      ICONLINE) arm_online ICONLINE 40 20 300 80 ;;
      ICPC) arm_std ICPC 600 10485760 codel 80 20 ;;
      ICNH) arm_nh ICNH 80 ;;
      ICFIFO) arm_std ICFIFO 20 4294967296 fifo 80 20 ;;
      *) echo "unknown arm $2"; exit 2 ;;
    esac ;;
  arms)
    for a in $MAIN_ARMS; do "$0" arm "$a"; done ;;
  icarms)
    for a in $IC_ARMS; do "$0" arm "$a"; done ;;
esac
say "final java:"; javas
echo "=== cluster-run.sh $MODE ${2:-} end $(ts)"
