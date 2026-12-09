#!/usr/bin/env bash
# U5 stage 2: one run from a clean start, ON the node (pc89). Usage: run.sh <run-name> <arm>
# Arms (§2.8): R0 D-oom T-2G T-def T-4G T-8G T-16G CB CA I1 I1-CB I2 T-L CB-L I1-L
# Sequence (§2.5): clean start (ZK 1g -> HMaster 1g -> RS at the arm heap) -> Setup -> sampler -> ControlProbe -> 60 s
# baseline (a forced baseline histogram at its start) -> StallClient -> endpoint or budget -> hold -> close -> 120 s
# window -> post-run histogram if the RS is up -> stop everything -> dump analysis (then the dump is deleted).
set -uo pipefail
NAME=${1:?run name}; ARM=${2:?arm}
U=/mydata/jingsong-oom-hbase/U5; H=$U/hbase-2.6.7; HS=$U/harness; R=$U/runs/$NAME
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH=$JAVA_HOME/bin:/usr/local/bin:/usr/bin:/bin
unset HADOOP_HOME HBASE_OPTS HBASE_HEAPSIZE HBASE_OFFHEAPSIZE SERVER_GC_OPTS HBASE_REGIONSERVER_OPTS
export HBASE_CONF_DIR=$R/conf HBASE_LOG_DIR=$R/logs HBASE_PID_DIR=$R/pids
J=$JAVA_HOME/bin
grep -q 'jingsong-hbase-oom U5 ' /mydata/s4/NODE-LOCK/owner || { echo "NODE LOCK NOT OURS"; exit 3; }
command -v hadoop >/dev/null && { echo "hadoop on PATH"; exit 3; }
[ -e "$R" ] && { echo "run folder exists: $R"; exit 4; }
mkdir -p "$R"/{logs,pids,samples}
exec > >(tee -a "$R/run.log") 2>&1
ts() { date +%s.%N | cut -c1-14; }
say() { echo "[$(date '+%F %T')] $*"; }
say "=== run $NAME arm $ARM start epoch $(ts) host $(hostname -s)"

# ---------- arm parameters ----------
HEAP=2g; WM=""; DUMP=0; HINT=15; ROW=row-000000; RATE=2000; N=150000; MODE=noread; PAUSE=""; PAUSE_S=0
WAIT_S=600; HOLD=300; HIST_AT=""   # WAIT_S: endpoint wait after the last frame; 0 = go straight to the hold
case $ARM in
  R0) ;;                                                   # phases below
  HC) HOLD=20; WAIT_S=0 ;;                                 # harness check (not an arm; readings discarded)
  D-oom) DUMP=1; PAUSE="10000,20000"; PAUSE_S=40 ;;
  T-2G) DUMP=1 ;;
  T-4G) HEAP=4g; N=250000 ;;
  T-8G) HEAP=8g; N=450000; HINT=60 ;;
  T-16G) HEAP=16g; N=800000; HINT=60 ;;
  T-def) HEAP=""; N=1200000; HINT=60; WAIT_S=1800 ;;
  CB) MODE=read ;;
  CA) N=${CA_N:?CA_N}; WAIT_S=0; HIST_AT="60,holdend" ;;
  I1) WM="524288 1048576"; WAIT_S=0 ;;
  I1-CB) WM="524288 1048576"; MODE=read ;;
  I2) WM="33554432 67108864" ;;
  T-L) ROW=big-000000; RATE=100; N=6000 ;;
  CB-L) ROW=big-000000; RATE=100; N=6000; MODE=read ;;
  I1-L) ROW=big-000000; RATE=100; N=6000; WM="524288 1048576"; WAIT_S=0 ;;
  *) echo "unknown arm"; exit 2 ;;
esac
{ echo "name=$NAME"; echo "arm=$ARM"; echo "heap=${HEAP:-default}"; echo "wm=${WM:-0 0}"; echo "dump=$DUMP"; echo "row=$ROW";
  echo "rate=$RATE"; echo "n=$N"; echo "mode=$MODE"; echo "pause=$PAUSE/$PAUSE_S"; echo "wait_s=$WAIT_S"; echo "hold=$HOLD"; } > "$R/meta.txt"
meta() { echo "$1=$2" >> "$R/meta.txt"; }

# ---------- configuration (shipped defaults + bring-up settings; watermarks only in I arms) ----------
cp -r "$H/conf" "$R/conf"
{
cat <<XML
<?xml version="1.0"?>
<?xml-stylesheet type="text/xsl" href="configuration.xsl"?>
<configuration>
  <property><name>hbase.cluster.distributed</name><value>true</value></property>
  <property><name>hbase.rootdir</name><value>file://$R/root</value></property>
  <property><name>hbase.tmp.dir</name><value>$R/tmp</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>$R/zk</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
XML
if [ -n "$WM" ]; then set -- $WM
cat <<XML
  <property><name>hbase.server.netty.writable.watermark.low</name><value>$1</value></property>
  <property><name>hbase.server.netty.writable.watermark.high</name><value>$2</value></property>
XML
fi
echo "</configuration>"
} > "$R/conf/hbase-site.xml"
diff "$H/conf/hbase-env.sh" "$R/conf/hbase-env.sh" >/dev/null && meta hbase_env_as_shipped 1

# ---------- environment record ----------
{ uname -r; swapon --show; free -b | head -2; cat /proc/self/cgroup; cat /sys/fs/cgroup$(cut -d: -f3 /proc/self/cgroup)/memory.max 2>&1;
  sysctl net.ipv4.tcp_rmem net.ipv4.tcp_wmem net.core.rmem_max net.core.wmem_max; $J/java -version 2>&1; } > "$R/env.txt" 2>&1

rspid() { cat "$HBASE_PID_DIR"/hbase-*-regionserver.pid 2>/dev/null; }
rsalive() { local P; P=$(rspid); [ -n "$P" ] && kill -0 "$P" 2>/dev/null; }
rslog() { ls "$HBASE_LOG_DIR"/hbase-*-regionserver-*.log 2>/dev/null | head -1; }
rsout() { ls "$HBASE_LOG_DIR"/hbase-*-regionserver-*.out 2>/dev/null | head -1; }
hist() {   # forced full GC + live class histogram; keeps the holder rows, top 25 and Total
  local P; P=$(rspid); local f=$1
  echo "epoch $(ts)" > "$f"
  timeout 300 $J/jcmd "$P" GC.class_histogram > "$f.full" 2>&1
  { head -28 "$f.full"; tail -n +29 "$f.full" | grep -E ' \[B$|NettyServerCall$|ChannelOutboundBuffer\$Entry$|PooledUnsafeDirectByteBuf$|java\.nio\.HeapByteBuffer$|java\.nio\.DirectByteBuffer$|BufferChain$|ByteBufferListOutputStream$|^Total ' "$f.full"; } >> "$f"
  echo "end $(ts)" >> "$f"; gzip -f "$f.full"; grep -E ' \[B$|NettyServerCall$|^Total' "$f" | head -4
}

# ---------- clean start ----------
ss -ltn | grep -E ':(2181|16000|16010|16020|16030) ' && { echo "port busy"; exit 5; }
start_d() {  # $1 daemon, then env assignments
  local d=$1; shift
  env "$@" "$H/bin/hbase-daemon.sh" --config "$R/conf" start "$d"
}
start_d zookeeper HBASE_HEAPSIZE=1g; sleep 3
start_d master HBASE_HEAPSIZE=1g; sleep 3
RSOPTS="-XX:NativeMemoryTracking=summary"
[ "$DUMP" = 1 ] && RSOPTS="$RSOPTS -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$R/"
GCO="-Xloggc:$R/rs-gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime"
if [ -n "$HEAP" ]; then start_d regionserver HBASE_HEAPSIZE=$HEAP "SERVER_GC_OPTS=$GCO" "HBASE_REGIONSERVER_OPTS=$RSOPTS"
else start_d regionserver "SERVER_GC_OPTS=$GCO" "HBASE_REGIONSERVER_OPTS=$RSOPTS"; fi
for i in $(seq 1 180); do grep -q 'Master has completed initialization' "$HBASE_LOG_DIR"/hbase-*-master-*.log 2>/dev/null && break; sleep 1; done
say "master initialized after ~${i}s"
RSP=$(rspid); meta rs_pid "$RSP"
# A4: capture the RS .out as it is written (hbase-daemon.sh overwrites the JVM's OOM lines with its "Killed" message)
nohup tail -n +1 -F "$(rsout)" > "$R/rs-out-capture.txt" 2>/dev/null < /dev/null & TAILP=$!
for p in "$HBASE_PID_DIR"/*.pid; do P=$(cat "$p"); echo "$(basename $p) $P $($J/jcmd "$P" VM.flags 2>/dev/null | tr ' ' '\n' | grep -E 'MaxHeapSize|MaxNewSize|MaxDirectMemorySize|UseConcMarkSweepGC|UseParNewGC|NativeMemoryTracking|HeapDump|OnOutOfMemory' | tr '\n' ' ')"; done | tee "$R/vmflags-short.txt"
$J/jcmd "$RSP" VM.flags > "$R/rs-vmflags.txt" 2>&1; $J/jcmd "$RSP" VM.command_line > "$R/rs-cmdline.txt" 2>&1
cat /proc/$RSP/cgroup > "$R/rs-cgroup.txt"

# ---------- data ----------
CP="$HS/classes:$("$H/bin/hbase" classpath 2>/dev/null)"
$J/java -Xmx512m -cp "$CP" Setup "$R" > "$R/setup.out" 2> "$R/setup.err"; grep -E 'READBACK|REGION|RS ' "$R/setup.out"
read RSHOST RSPORT < "$R/rs.txt"; meta rs_host "$RSHOST"
curl -s "http://localhost:16030/conf" > "$R/rs-conf.xml"
python3 - "$R/rs-conf.xml" > "$R/rs-conf-keys.txt" <<'PY'
import re, sys
s = open(sys.argv[1]).read()
keys = ['hbase.server.netty.writable.watermark.low', 'hbase.server.netty.writable.watermark.high', 'hbase.server.netty.writable.watermark.fatal',
        'hbase.netty.rpcserver.allocator', 'hbase.server.allocator.pool.enabled', 'hbase.server.allocator.buffer.size',
        'hbase.server.allocator.max.buffer.count', 'hbase.server.allocator.minimal.allocate.size', 'hbase.regionserver.handler.count',
        'hbase.ipc.server.max.callqueue.size', 'hbase.ipc.server.max.callqueue.length', 'hbase.ipc.server.callqueue.handler.factor',
        'hbase.ipc.server.callqueue.read.ratio', 'hbase.ipc.server.callqueue.type', 'hbase.ipc.max.request.size', 'hbase.netty.worker.count',
        'hbase.netty.nativetransport', 'hbase.server.netty.tls.enabled', 'hbase.table.max.rowsize', 'hbase.security.authentication',
        'hbase.security.authorization', 'hbase.ipc.server.reservoir.enabled', 'hbase.rpc.server.impl', 'hbase.client.ipc.pool.size']
for k in keys:
    m = re.search(r'<name>' + re.escape(k) + r'</name><value>([^<]*)</value>', s)
    print(k, '=', m.group(1) if m else '(unset)')
PY
cat "$R/rs-conf-keys.txt" | tr '\n' ';' | cut -c1-600; echo

# ---------- instruments ----------
STOPF=$R/STOP-INSTR; CLOSEF=$R/CLOSE
nohup python3 "$HS/sampler.py" "$RSP" "$R/samples" "$HINT" "$STOPF" > "$R/sampler.out" 2>&1 < /dev/null & SAMP=$!
HADOOP_USER_NAME=victim nohup $J/java -Xmx512m -cp "$CP" ControlProbe "$STOPF" > "$R/probe.log" 2> "$R/probe.err" < /dev/null & PROBE=$!
meta sampler_pid $SAMP; meta probe_pid $PROBE; meta probe_start "$(ts)"
hist "$R/hist-baseline.txt"
sleep 60

ATT=""
attacker() {   # $1 label, rest = StallClient args
  local L=$1; shift
  nohup $J/java -Xmx512m -cp "$CP" org.apache.hadoop.hbase.ipc.StallClient --host "$RSHOST" --port "$RSPORT" \
    --region-file "$R/region.txt" "$@" > "$R/client-$L.log" 2> "$R/client-$L.err" < /dev/null & ATT=$!
  meta "client_${L}_pid" $ATT; meta "client_${L}_start" "$(ts)"
}
sent_of() { tail -n 60 "$R/client-$1.log" | grep -oE '(SENT |sent=)[0-9]+' | tail -1 | grep -oE '[0-9]+'; }
EP=none
endpoint_seen() {   # RS exit, or an OOM line in .out/.log
  if ! rsalive; then EP=exit; return 0; fi
  if grep -qE 'java\.lang\.OutOfMemoryError|OutOfDirectMemoryError' "$(rsout)" "$(rslog)" 2>/dev/null; then EP=oom-rs-up; return 0; fi
  return 1
}
# watch one attacker; implements the stopping budget of §2.7 (see amendments A2)
watch_attack() {   # $1 label  $2 hold_s  $3 wait_s  $4 hist_at
  local L=$1 HOLDS=$2 WS=$3 HAT=$4 last=-1 lastchg; lastchg=$(date +%s); local tlast="" tep="" tfinal="" phase=send hstart=0
  local pauses_done=""
  while true; do
    sleep 1; local now; now=$(date +%s)
    # D-oom pause histograms
    for pn in $(grep -oE 'PAUSE-START at [0-9]+' "$R/client-$L.log" 2>/dev/null | awk '{print $3}'); do
      case " $pauses_done " in *" $pn "*) ;; *) pauses_done="$pauses_done $pn"; sleep 5; say "pause $pn: histogram"; hist "$R/hist-pause-$pn.txt";; esac
    done
    if ! kill -0 "$ATT" 2>/dev/null; then say "attacker $L exited"; break; fi
    if [ -z "$tep" ] && endpoint_seen; then tep=$now; meta "endpoint_${L}" "$EP"; meta "endpoint_${L}_at" "$(ts)"; say "ENDPOINT $EP"
      if [ "$EP" = exit ]; then touch "$CLOSEF"; continue; fi
      [ "$phase" != hold ] && { phase=hold; hstart=$now; say "hold ${HOLDS}s (RS up after OOM)"; }
    fi
    if [ -n "$tep" ] && [ "$EP" != exit ] && ! rsalive; then EP=exit; meta "exit_${L}_at" "$(ts)"; say "RS EXIT after OOM"; touch "$CLOSEF"; phase=closing; continue; fi
    local s; s=$(sent_of "$L"); s=${s:-0}
    if [ "$s" != "$last" ]; then last=$s; lastchg=$now; fi
    if [ -z "$tfinal" ] && grep -qE 'SEND-DONE|WRITE-ERROR' "$R/client-$L.log"; then tfinal=$now; fi
    if [ "$phase" = send ]; then
      local tl paused=0; tl=${tfinal:-$lastchg}
      tail -1 "$R/client-$L.log" | grep -q 'PAUSE-START' && paused=1
      if [ -n "$tfinal" ] || { [ $((now - lastchg)) -ge 30 ] && [ $paused = 0 ]; }; then
        tlast=$tl
        case ",$HAT," in *",60,"*) if [ $((now - tlast)) -ge 60 ] && [ ! -e "$R/hist-after-last-60.txt" ]; then say "histogram 60 s after last frame"; hist "$R/hist-after-last-60.txt"; fi;; esac
        if [ $((now - tlast)) -ge "$WS" ]; then
          phase=hold; hstart=$now; meta "last_frame_${L}" "$tlast"; meta "sent_at_hold_${L}" "$s"
          [ -z "$tfinal" ] && meta "send_stalled_${L}" "$s"
          say "last frame at $tlast (sent $s, done=${tfinal:+yes}); no endpoint ${WS}s after it; hold ${HOLDS}s"
        fi
      fi
    fi
    if [ "$phase" = hold ]; then
      case ",$HAT," in *",60,"*) if [ $((now - ${tlast:-$now})) -ge 60 ] && [ ! -e "$R/hist-after-last-60.txt" ]; then say "histogram 60 s after last frame"; hist "$R/hist-after-last-60.txt"; fi;; esac
      if [ $((now - hstart)) -ge "$HOLDS" ]; then
        case ",$HAT," in *",holdend,"*) rsalive && { say "hold-end histogram"; hist "$R/hist-holdend.txt"; };; esac
        say "hold over; closing attacker"; meta "close_${L}" "$(ts)"; touch "$CLOSEF"; phase=closing
      fi
    fi
  done
  wait "$ATT" 2>/dev/null; rm -f "$CLOSEF"; tail -3 "$R/client-$L.log"
}

# ---------- attack ----------
case $ARM in
  HC)
    attacker a --row row-000000 --rate 2000 --n 100 --mode read --hold 60 --close-file "$CLOSEF"
    for i in $(seq 1 60); do kill -0 $ATT 2>/dev/null || break; sleep 1; done; wait $ATT; cat "$R/client-a.log"
    attacker l --row big-000000 --rate 100 --n 3 --mode read --hold 60 --close-file "$CLOSEF"
    for i in $(seq 1 60); do kill -0 $ATT 2>/dev/null || break; sleep 1; done; wait $ATT; cat "$R/client-l.log"
    attacker m --row row-000000 --rate 2000 --n 500 --mode noread --hold 100000 --close-file "$CLOSEF"
    watch_attack m 20 0 ""
    ;;
  R0)
    say "R0(a): read 2,000 at 2,000/s"
    attacker a --row $ROW --rate 2000 --n 2000 --mode read --hold 120 --close-file "$CLOSEF"
    for i in $(seq 1 180); do kill -0 $ATT 2>/dev/null || break; sleep 1; done; wait $ATT; grep -E 'FIRST|READ-DONE|EXCEPTION|CLOSED|FRAME' "$R/client-a.log"
    sleep 10
    say "R0(b0) (A1): noread 3,000 at 2,000/s, k0 reading after 20 s"
    attacker b0 --row $ROW --rate 2000 --n 3000 --mode noread --hold 100000 --close-file "$CLOSEF"
    sleep 22; ss -tmni '( sport = :16020 or dport = :16020 )' > "$R/ss-b0.txt"
    curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC' > "$R/jmx-b0.json"
    touch "$CLOSEF"; wait $ATT; rm -f "$CLOSEF"
    K0=$(python3 "$HS/k0.py" "$R/ss-b0.txt" "$R/client-b0.log" 157); say "k0 estimate from b0: $K0"; meta k0_b0 "$K0"
    NB=$(python3 -c "k=int('$K0'); n=((k+20000+999)//1000)*1000; print(min(40000,n))"); meta n_b "$NB"; say "R0(b): n=$NB"
    sleep 30; hist "$R/hist-after-b0-close.txt"
    attacker b --row $ROW --rate 2000 --n "$NB" --mode noread --hold 100000 --close-file "$CLOSEF"
    watch_attack b 120 0 "60"
    sleep 30; say "R0(c): histogram after close"; rsalive && hist "$R/hist-after-close.txt"
    ;;
  CB|I1-CB|CB-L)
    attacker m --row $ROW --rate $RATE --n $N --mode read --hold 900 --close-file "$CLOSEF"
    watch_attack m 0 900 ""
    ;;
  *)
    A=(--row $ROW --rate $RATE --n $N --mode $MODE --hold 100000 --close-file "$CLOSEF")
    [ -n "$PAUSE" ] && A+=(--pause-at "$PAUSE" --pause-s "$PAUSE_S")
    attacker m "${A[@]}"
    watch_attack m "$HOLD" "$WAIT_S" "$HIST_AT"
    ;;
esac

# ---------- after: 120 s window, release reading ----------
say "120 s window (RS alive: $(rsalive && echo yes || echo no))"; meta window_start "$(ts)"
sleep 30
if rsalive; then say "histogram 30 s after close"; hist "$R/hist-after-close-30.txt"; fi
sleep 90
meta rs_alive_end "$(rsalive && echo 1 || echo 0)"
touch "$STOPF"; sleep 3; kill $PROBE 2>/dev/null; wait $PROBE 2>/dev/null; wait $SAMP 2>/dev/null
# ---------- stop ----------
if rsalive; then timeout 120 "$H/bin/hbase" master stop --shutDownCluster > "$R/stop.out" 2>&1; fi
for p in "$HBASE_PID_DIR"/hbase-*-regionserver.pid "$HBASE_PID_DIR"/hbase-*-master.pid; do
  P=$(cat "$p" 2>/dev/null) || continue; for i in $(seq 1 60); do kill -0 "$P" 2>/dev/null || break; sleep 1; done
  kill -0 "$P" 2>/dev/null && { say "kill -9 $(basename $p) $P"; kill -9 "$P"; }; done
timeout 60 "$H/bin/hbase-daemon.sh" --config "$R/conf" stop zookeeper >> "$R/stop.out" 2>&1
sleep 2
for P in $(pgrep -u "$(id -un)" -f "java.*$U/"); do say "left process $P: $(ps -o args= -p $P | cut -c1-120); kill -9"; kill -9 $P; done
sleep 1
say "listeners: $(ss -ltn | grep -cE ':(2181|16000|16010|16020|16030) ') java(ours): $(pgrep -u "$(id -un)" -c java)"
# ---------- endpoint extraction, dump analysis ----------
kill $TAILP 2>/dev/null
grep -nE 'java\.lang\.OutOfMemoryError|OutOfDirectMemoryError|Executing /bin/sh|kill -9 [0-9]|Dumping heap|Heap dump file created|Killed' "$R/rs-out-capture.txt" "$R"/logs/*regionserver*.out | head -20 > "$R/endpoint-out.txt"
grep -nE 'java\.lang\.OutOfMemoryError|OutOfDirectMemoryError|IO operation failed|abort itself|ABORTING|Closing connection because' "$R"/logs/*regionserver*.log | head -40 | cut -c1-600 > "$R/endpoint-log.txt"
grep -nE 'expired|Processing expiration|ServerCrashProcedure' "$R"/logs/*master*.log | head -10 | cut -c1-300 > "$R/master-expired.txt"
cat "$R/endpoint-out.txt" | cut -c1-300
for d in "$R"/*.hprof; do [ -e "$d" ] || continue
  say "analysing $d ($(stat -c %s "$d") B)"
  python3 "$HS/hprof.py" "$d" 40 > "$R/dump-analysis.txt" 2>&1; head -60 "$R/dump-analysis.txt"
  if grep -q -- '--- threads' "$R/dump-analysis.txt"; then
    echo "$NAME/$(basename $d) size=$(stat -c %s "$d") sha256=$(sha256sum "$d" | cut -c1-16)" >> "$U/deleted-dumps.txt"; rm -f "$d"
  else say "dump analysis failed: dump kept"; fi
done
python3 "$HS/analyze.py" "$R" > "$R/summary.txt" 2>&1; cat "$R/summary.txt"
rm -rf "$R/root" "$R/zk" "$R/tmp"
say "=== run $NAME end epoch $(ts)"
