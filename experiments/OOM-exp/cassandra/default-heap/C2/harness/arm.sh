#!/usr/bin/env bash
# C2 at the shipped default budget (A11 batch A1, W1) -- one clean Cassandra lifetime of condition S-A (arm A:
# every capacity setting and the read thresholds at their shipped defaults) on pc89, client on the same node over
# loopback (as the 3-b confirm). Adapted from stage 2's victim-ctl.sh + run-arm.sh and 3-b's run-3b.sh.
# THE ONE CHANGE: MAX_HEAP_SIZE / HEAP_NEWSIZE / MAX_DIRECT_MEMORY_SIZE unset, no -Xmx / -XX:MaxDirectMemorySize:
# conf/cassandra-env.sh resolves them (G1 -> heap 31,744 MiB, direct 15,872 MiB on this 125 GiB node); the load is
# scaled by the frozen rule in DESIGN.md section 4 (passed in as the steps argument).
#   arm.sh <label> <steps "perconn:secs,..."> <capsecs> [drainKBps_per_conn=2048]
set -uo pipefail
L=$1 STEPS=$2 CAP=$3 DRAIN=${4:-2048}
ROOT=/mydata/jingsong-oom/a11-C2; H=$ROOT/h; BUILD=$ROOT/cassandra; R=$ROOT/runs/$L; NODE=$ROOT/node
IP=127.0.0.1
J=$BUILD/build/lib/jars
CP="$ROOT/loadcls:$J/cassandra-driver-core-3.12.1-shaded.jar:$J/guava-32.0.1-jre.jar:$J/metrics-core-4.2.28.jar:$BUILD/lib/*"
JCMD=/usr/lib/jvm/java-8-openjdk-amd64/bin/jcmd      # pc89: JDK 11 is a JRE; JDK 8 jcmd attaches to it
EXP_HEAP=33285996544 EXP_DIRECT=16642998272          # 31,744 MiB / 15,872 MiB
log(){ echo "[$(date '+%FT%T%z')] $*"; }
alive(){ kill -0 "$(cat "$R/cass.pid")" 2>/dev/null && echo ALIVE || echo DEAD; }
reading(){
  local p nm oth tot ra last; p=$(cat "$R/cass.pid")
  nm=$(timeout 20 $JCMD "$p" VM.native_memory summary 2>/dev/null)
  oth=$(echo "$nm" | awk '/^-  *Other \(reserved=/{gsub(/[^0-9 ]/," ",$0); split($0,a," "); print a[2]; exit}')
  tot=$(echo "$nm" | awk '/^Total: reserved=/{gsub(/[^0-9 ]/," ",$0); split($0,a," "); print a[2]; exit}')
  ra=$(awk '/RssAnon/{print $2}' /proc/"$p"/status 2>/dev/null); last=$(grep -v ERR "$R/samples.csv" 2>/dev/null | tail -1)
  echo "$(date +%s),$1,nmtOtherKB=${oth:-NA},nmtTotalKB=${tot:-NA},rssAnonKB=${ra:-NA},$last" | tee -a "$R/readings.csv"
}
arg(){ echo "$1=$2" >> "$R/args.txt"; }

mkdir -p "$R/logs"; : > "$R/args.txt"
log "ARM $L steps=$STEPS cap=$CAP drain=${DRAIN}KiB/s/conn budget=auto (cassandra-env.sh)"
arg label "$L"; arg steps "$STEPS"; arg cap "$CAP"; arg drain_kBps "$DRAIN"; arg conns 64
# ---- preflight ----
grep -q "^jingsong-a11 C2" /mydata/s4/NODE-LOCK/owner || { log "REFUSE: NODE-LOCK does not name jingsong-a11 C2"; exit 1; }
pgrep -f CassandraDaemon >/dev/null && { log "REFUSE: a CassandraDaemon is running"; exit 1; }
ss -ltn | grep -qE ':(9042|7000|7199) ' && { log "REFUSE: port 9042/7000/7199 in use"; exit 1; }
ma=$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo); arg memavail_gib_pre "$ma"
[ "$ma" -ge 60 ] || { log "REFUSE: MemAvailable ${ma} GiB < 60"; exit 1; }
sudo -n dmesg 2>/dev/null | grep -ci "killed process" > "$R/dmesg-kills-pre.txt"
# ---- fresh node directory, pristine conf, directories only ----
rm -rf "$NODE"; mkdir -p "$NODE"/{data,commitlog,hints,saved_caches,cdc_raw}
rm -rf "$R/conf"; cp -r "$BUILD/conf" "$R/conf"; y=$R/conf/cassandra.yaml
sed -i \
  -e "s|^# data_file_directories:|data_file_directories:|" \
  -e "s|^#     - /var/lib/cassandra/data|    - $NODE/data|" \
  -e "s|^# commitlog_directory: /var/lib/cassandra/commitlog|commitlog_directory: $NODE/commitlog|" \
  -e "s|^# hints_directory: /var/lib/cassandra/hints|hints_directory: $NODE/hints|" \
  -e "s|^# saved_caches_directory: /var/lib/cassandra/saved_caches|saved_caches_directory: $NODE/saved_caches|" \
  -e "s|^# cdc_raw_directory: /var/lib/cassandra/cdc_raw|cdc_raw_directory: $NODE/cdc_raw|" \
  "$y"
diff "$BUILD/conf/cassandra.yaml" "$y" > "$R/V-yaml.diff"
for f in cassandra-env.sh jvm-server.options jvm11-server.options; do diff "$BUILD/conf/$f" "$R/conf/$f" >> "$R/V-env.diff"; done
echo "label=$L build=$BUILD start=$(date +%FT%T%z) host=$(hostname -s)" > "$R/run.meta"
sha256sum "$BUILD"/build/apache-cassandra-*.jar >> "$R/run.meta"
# ---- start: the budget is left to cassandra-env.sh ----
( unset MAX_HEAP_SIZE HEAP_NEWSIZE MAX_DIRECT_MEMORY_SIZE
  export CASSANDRA_CONF=$R/conf CASSANDRA_LOG_DIR=$R/logs CASSANDRA_HEAPDUMP_DIR=$R
  export JVM_EXTRA_OPTS="-XX:NativeMemoryTracking=summary -Xlog:gc=info,safepoint=info:file=$R/gc.log:time,uptime,level,tags:filecount=20,filesize=20m -XX:-HeapDumpOnOutOfMemoryError -Dcassandra.printHeapHistogramOnOutOfMemoryError=true -XX:ErrorFile=$R/hs_err_pid%p.log"
  env | grep -E '^(MAX_HEAP_SIZE|HEAP_NEWSIZE|MAX_DIRECT_MEMORY_SIZE|JVM_EXTRA_OPTS|CASSANDRA_CONF)=' > "$R/V-launch-env.txt"
  setsid nohup "$BUILD/bin/cassandra" -f > "$R/stdout.log" 2>&1 < /dev/null & echo $! > "$R/cass.pid" )
sleep 3; arg cass_pid "$(cat "$R/cass.pid")"; arg start_epoch "$(date +%s)"
log "started pid $(cat "$R/cass.pid") $(ps -o comm= -p "$(cat "$R/cass.pid")")"
ok=0; for i in $(seq 1 300); do grep -q "Starting listening for CQL clients" "$R/logs/system.log" 2>/dev/null && { ok=1; break; }; [ "$(alive)" = DEAD ] && break; sleep 1; done
arg listening_epoch "$(date +%s)"
[ $ok = 1 ] || { log "NOT READY (alive=$(alive))"; arg done not_ready; kill -9 "$(cat "$R/cass.pid")" 2>/dev/null; exit 1; }
P=$(cat "$R/cass.pid")
ps -o args= -p "$P" | tr ' ' '\n' | grep -E '^-Xm[sx]|^-Xmn|MaxDirect|NativeMemory|HeapDump|OnOutOfMemory|UseG1|printHeapHistogram' | tr '\n' ' ' | tee -a "$R/run.meta"; echo
timeout 30 $JCMD "$P" VM.flags -all > "$R/V-flags-all.txt" 2>&1
grep -E '\b(MaxHeapSize|InitialHeapSize|MaxDirectMemorySize|UseG1GC|AlwaysPreTouch|HeapDumpOnOutOfMemoryError|G1HeapRegionSize|ParallelGCThreads) ' "$R/V-flags-all.txt" | grep -v '^\s*$' > "$R/V-flags.txt"
cat "$R/V-flags.txt"
mh=$(awk '/ MaxHeapSize /{print $4}' "$R/V-flags.txt"); md=$(awk '/ MaxDirectMemorySize /{print $4}' "$R/V-flags.txt")
arg flag_heap "$mh"; arg flag_direct "$md"
if [ "$mh" != "$EXP_HEAP" ] || [ "$md" != "$EXP_DIRECT" ]; then log "BUDGET MISMATCH heap=$mh direct=$md"; arg done budget; kill "$P"; sleep 20; kill -9 "$P" 2>/dev/null; exit 1; fi
grep -m1 "Node configuration" "$R/logs/system.log" | tr ';' '\n' | grep -E '^ ?(native_transport_max_threads|concurrent_reads|read_thresholds_enabled|coordinator_read_size_fail_threshold|local_read_size_fail_threshold|native_transport_max_request_data_in_flight|native_transport_max_request_data_in_flight_per_ip|native_transport_timeout|native_transport_rate_limiting_enabled|native_transport_max_concurrent_connections|native_transport_queue_max_item_age_threshold|native_transport_idle_timeout|file_cache_enabled|networking_cache_size|native_transport_receive_queue_capacity)=' > "$R/V-nodeconf.txt"
# ---- instruments: JMX sampler 1 s (stage 2), NMT 2 s, OOM watcher 0.3 s ----
setsid nohup java -Xmx64m -cp "$H/cls" C2Sampler "$R/samples.csv" "$R/sampler.stop" 1000 > "$R/sampler.out" 2>&1 < /dev/null & echo $! > "$R/sampler.pid"
setsid nohup bash "$H/nmt.sh" "$P" "$R/nmt.csv" "$R/sampler.stop" > /dev/null 2>&1 < /dev/null & echo $! > "$R/nmt.pid"
setsid nohup bash "$H/watch.sh" "$P" "$R" > "$R/watch.out" 2>&1 < /dev/null & echo $! > "$R/watch.pid"
# ---- data (stage 2, every lifetime): schema, 64 x 56 x 64 KiB + pk 1000 x 72, flush, the two control reads ----
java -Xmx8g -XX:MaxDirectMemorySize=4g -cp "$CP" -Dlogback.configurationFile=$H/logback-load.xml C2Load schema $IP 2>&1 | grep -v RoundRobinPolicy
java -Xmx8g -XX:MaxDirectMemorySize=4g -cp "$CP" -Dlogback.configurationFile=$H/logback-load.xml C2Load load $IP 64 56 65536 0 2>&1 | grep -v RoundRobinPolicy
java -Xmx8g -XX:MaxDirectMemorySize=4g -cp "$CP" -Dlogback.configurationFile=$H/logback-load.xml C2Load load $IP 1 72 65536 1000 2>&1 | grep -v RoundRobinPolicy
"$BUILD/bin/nodetool" -h 127.0.0.1 flush c2 && log "flushed"
"$BUILD/bin/nodetool" -h 127.0.0.1 tablestats c2.t 2>/dev/null | grep -E "SSTable count|Space used \(live\)|Compacted partition maximum" | tee "$R/tablestats.txt"
java -Xmx1g -cp "$CP" -Dlogback.configurationFile=$H/logback-load.xml C2Load one $IP 1000 2>&1 | grep -v RoundRobinPolicy | tee "$R/control-reads.txt"
java -Xmx1g -cp "$CP" -Dlogback.configurationFile=$H/logback-load.xml C2Load one $IP 0 2>&1 | grep -v RoundRobinPolicy | tee -a "$R/control-reads.txt"
sleep 5; timeout 120 $JCMD "$P" GC.run > /dev/null 2>&1; log "GC.run"; sleep 3; reading base | cut -c1-220
[ "$(alive)" = ALIVE ] || { log "DIED BEFORE LOAD"; arg done died_before_load; exit 1; }
# ---- load: stage-2 slowread.py, 64 connections, steps/cap from the frozen scaling rule ----
ta=$(date +%s.%N); arg load_start "$ta"; log "LOAD START 64 conns steps=$STEPS cap=$CAP"
( cd "$R"; setsid nohup python3 "$H/slowread.py" $IP 64 "$STEPS" $CAP $DRAIN 65536 > client.csv 2> client.err < /dev/null & echo $! > client.pid )
dead=0; n=0; oomseen=0
while true; do
  sleep 2; n=$((n+1))
  if [ "$(alive)" != ALIVE ]; then log "VICTIM DEAD at +$(python3 -c "import time;print('%.1f'%(time.time()-$ta))")s"; arg dead_detected "$(date +%s.%N)"; dead=1; break; fi
  if [ $oomseen = 0 ] && [ -s "$R/oom-detect.txt" ]; then oomseen=1; to=$(date +%s); log "OOM line seen (watcher): $(head -c 200 "$R/oom-detect.txt")"; fi
  if [ $oomseen = 1 ] && [ $(( $(date +%s) - to )) -ge 120 ]; then log "OOM seen 120 s ago, JVM still alive: window ends"; arg window_end oom_plus_120_alive; break; fi
  [ $((n % 5)) = 0 ] && { reading "t+$(python3 -c "import time;print('%.0f'%(time.time()-$ta))")" | cut -c1-200; tail -1 "$R/client.csv"; }
  kill -0 "$(cat "$R/client.pid")" 2>/dev/null || { arg client_end "$(date +%s.%N)"; break; }
done
cp_=$(cat "$R/client.pid"); for i in $(seq 1 40); do kill -0 $cp_ 2>/dev/null || break; sleep 1; done; kill $cp_ 2>/dev/null
grep SUMMARY "$R/client.csv"; tail -3 "$R/client.err"
if [ $dead = 0 ] && [ "$(alive)" = ALIVE ]; then
  sleep 10; reading end-pre | cut -c1-220; timeout 120 $JCMD "$P" GC.run > /dev/null 2>&1; sleep 3; reading end-post | cut -c1-220
  timeout 120 $JCMD "$P" GC.class_histogram > "$R/hist-end.txt" 2>&1
fi
# ---- endpoint check and collection ----
log "OOM/GC check"
grep -h -m3 -B1 -A16 "java.lang.OutOfMemoryError\|OutOfDirectMemoryError" "$R/logs/system.log" "$R/stdout.log" 2>/dev/null | grep -v "JVM Arguments\|CompileCommand" | head -60 > "$R/oom-excerpt.txt"; head -24 "$R/oom-excerpt.txt"
python3 "$H/gcwin.py" "$R" | tee "$R/gcwin.txt"
sudo -n dmesg -T 2>/dev/null | grep -i "killed process" | grep -w "$P" > "$R/oomkill.txt"; arg kernel_oomkill_lines "$(wc -l < "$R/oomkill.txt")"
touch "$R/sampler.stop"; sleep 3
for f in sampler nmt watch; do kill "$(cat "$R/$f.pid")" 2>/dev/null; done
if kill -0 "$P" 2>/dev/null; then kill "$P"; for i in $(seq 1 60); do kill -0 "$P" 2>/dev/null || break; sleep 1; done; kill -0 "$P" 2>/dev/null && kill -9 "$P"; fi
pkill -u "$USER" -f "$H/slowread.py"; sleep 1
arg memavail_gib_post "$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo)"
rm -rf "$NODE"
arg done ok
log "stopped; java left: $(pgrep -u "$USER" -af java | cut -c1-100 || echo none)"
log "END $L"
