#!/usr/bin/env bash
# A17 B13 single-node controller (pc91, x86_64, loopback 127.0.0.131, JMX 7313). From stage-2 B13 ctl.sh.
# Differences from stage 2 (environment only): run root /mydata/jingsong-oom/a17-B13; build = a copy of
# /mydata/s4/cassandra-base in $ROOT/cassandra (base never touched); XMX=auto -> MAX_HEAP_SIZE, HEAP_NEWSIZE and
# MAX_DIRECT_MEMORY_SIZE all unset so conf/cassandra-env.sh resolves them (THE one change of A17); safety scope is a
# system scope via sudo (no user linger on pc91) with MemoryMax=80G (non-binding: 31 GiB heap + 15.5 GiB direct + Netty
# + metaspace < 50 GiB), MemorySwapMax=0. No capacity setting is changed: only environment keys.
#   ctl.sh gen | start | stop | pid | cg
# env: DIRECT=<MiB>|auto, XMX (<size>|auto), DUMP (1 keep HeapDumpOnOOM, 0 disable)
set -uo pipefail
ROOT=/mydata/jingsong-oom/a17-B13
BD=$ROOT/cassandra
D=$ROOT/node
IP=127.0.0.131; JMXP=7313; CPUS=0-5
log(){ echo "[$(TZ=America/New_York date '+%T')] $*"; }
gen(){
  rm -rf "$D"; mkdir -p "$D"/{logs,dumps,data,commitlog,hints,saved_caches,cdc_raw}
  cp -r "$BD/conf" "$D/conf"
  local y=$D/conf/cassandra.yaml
  sed -i \
    -e "s/^cluster_name: 'Test Cluster'/cluster_name: 'b13'/" \
    -e "s/^listen_address: localhost/listen_address: $IP/" \
    -e "s/^rpc_address: localhost/rpc_address: $IP/" \
    -e "s|seeds: \"127.0.0.1:7000\"|seeds: \"$IP:7000\"|" \
    -e "s|^# data_file_directories:|data_file_directories:|" \
    -e "s|^#     - /var/lib/cassandra/data|    - $D/data|" \
    -e "s|^# commitlog_directory: /var/lib/cassandra/commitlog|commitlog_directory: $D/commitlog|" \
    -e "s|^# hints_directory: /var/lib/cassandra/hints|hints_directory: $D/hints|" \
    -e "s|^# saved_caches_directory: /var/lib/cassandra/saved_caches|saved_caches_directory: $D/saved_caches|" \
    -e "s|^# cdc_raw_directory: /var/lib/cassandra/cdc_raw|cdc_raw_directory: $D/cdc_raw|" \
    "$y"
  sed -i "s/^JMX_PORT=\"7199\"/JMX_PORT=\"$JMXP\"/" "$D/conf/cassandra-env.sh"
  grep -q "^listen_address: $IP" "$y" && grep -q "^commitlog_directory: $D/commitlog" "$y" && grep -q "^JMX_PORT=\"$JMXP\"" "$D/conf/cassandra-env.sh" \
    || { log "GEN FAIL"; return 1; }
  diff <(grep -vE '^\s*#|^\s*$' "$BD/conf/cassandra.yaml") <(grep -vE '^\s*#|^\s*$' "$y") > "$D/yaml.diff"
  diff "$BD/conf/cassandra-env.sh" "$D/conf/cassandra-env.sh" > "$D/env.diff"
  diff "$BD/conf/jvm11-server.options" "$D/conf/jvm11-server.options" > "$D/jvm11.diff" && echo "jvm11-server.options identical" >> "$D/env.diff"
  diff "$BD/conf/jvm-server.options" "$D/conf/jvm-server.options" > /dev/null && echo "jvm-server.options identical" >> "$D/env.diff"
  echo "copy-of-base $BD" > "$D/build"; return 0
}
start(){
  local xmx=${XMX:?XMX required (size or auto)} direct=${DIRECT:?DIRECT required (MiB or auto)} mdm="" mhs=""
  [ "$direct" != auto ] && mdm="${direct}M"
  [ "$xmx" != auto ] && mhs="$xmx"
  local extra="-XX:NativeMemoryTracking=summary -Dcassandra.printHeapHistogramOnOutOfMemoryError=true -XX:ErrorFile=$D/logs/hs_err_pid%p.log"
  [ "${DUMP:-0}" = 1 ] || extra="$extra -XX:-HeapDumpOnOutOfMemoryError"
  cat > "$D/launch.sh" <<EOS
#!/usr/bin/env bash
ulimit -n 100000
cd "$D"
export CASSANDRA_CONF="$D/conf" CASSANDRA_LOG_DIR="$D/logs" CASSANDRA_HEAPDUMP_DIR="$D/dumps"
export JVM_EXTRA_OPTS="$extra" CASSANDRA_HOME="$BD"
unset MAX_HEAP_SIZE HEAP_NEWSIZE MAX_DIRECT_MEMORY_SIZE
[ -n "$mhs" ] && export MAX_HEAP_SIZE="$mhs"
[ -n "$mdm" ] && export MAX_DIRECT_MEMORY_SIZE="$mdm"
env | grep -E '^(MAX_HEAP_SIZE|HEAP_NEWSIZE|MAX_DIRECT_MEMORY_SIZE|JVM_EXTRA_OPTS|CASSANDRA_HOME)=' > "$D/logs/launch-env.txt"
exec taskset -c $CPUS "$BD/bin/cassandra" -f -p "$D/cass.pid"
EOS
  chmod +x "$D/launch.sh"
  local unit="a17b13-$(date +%s)"; echo "$unit" > "$D/unit"
  # safety scope only (non-binding): MemoryMax 80G, no swap for the measured process
  ( setsid nohup sudo -n systemd-run --scope --quiet --unit="$unit" --uid="$(id -u)" --gid="$(id -g)" \
      -p MemoryMax=80G -p MemorySwapMax=0 "$D/launch.sh" < /dev/null > "$D/logs/launch.log" 2>&1 & )
  local p=""; for _ in $(seq 30); do sleep 1; p=$(pidof_v); [ -n "$p" ] && break; done
  local cg=/sys/fs/cgroup$(cut -d: -f3 /proc/$p/cgroup 2>/dev/null)
  log "launched V pid=$p xmx=$xmx direct=$direct mhs=[$mhs] mdm=[$mdm] dump=${DUMP:-0} unit=$unit memory.max=$(cat $cg/memory.max 2>/dev/null) swap.max=$(cat $cg/memory.swap.max 2>/dev/null)"
}
pidof_v(){ local p; p=$(cat "$D/cass.pid" 2>/dev/null); { [ -n "$p" ] && kill -0 "$p" 2>/dev/null; } || p=$(pgrep -u "$(id -u)" -f "cassandra.logdir=$D/logs" | head -1); echo "$p"; }
stop(){
  local p u; p=$(pidof_v); u=$(cat "$D/unit" 2>/dev/null)
  if [ -n "$p" ]; then kill "$p" 2>/dev/null; for _ in $(seq 60); do kill -0 "$p" 2>/dev/null || break; sleep 1; done; kill -9 "$p" 2>/dev/null; fi
  pkill -9 -u "$(id -u)" -f "cassandra.logdir=$D/logs" 2>/dev/null
  [ -n "$u" ] && sudo -n systemctl stop "$u.scope" 2>/dev/null
  log "stopped V (${p:-none})"
}
case "${1:-}" in
  gen) gen ;;
  start) start ;;
  stop) stop; true ;;
  pid) pidof_v ;;
  cg) p=$(pidof_v); [ -n "$p" ] && echo "/sys/fs/cgroup$(cut -d: -f3 /proc/$p/cgroup 2>/dev/null)" ;;
  *) echo "usage: $0 gen|start|stop|pid|cg" >&2; exit 2 ;;
esac
