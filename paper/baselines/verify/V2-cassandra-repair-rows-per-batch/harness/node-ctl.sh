#!/usr/bin/env bash
# V2 node controller (runs on the node itself). One Cassandra 5.0.9 per node, unmodified build.
#   node-ctl.sh start <label> <V|P> <heap e.g. 2G|16G> <A|I|B> [fresh|template|keep]
#       fresh: empty $ROOT/node; template: rm -rf $ROOT/node, cp -a $ROOT/v-template; keep: use $ROOT/node as is.
#       arm A: shipped defaults; I: A + -Dcassandra.repair.mutation_repair_rows_per_batch=2; B: A + cdc_enabled: true.
#   node-ctl.sh ready <label> | stop <label> | alive <label> | pid <label> | events <label>
# Run directory: $ROOT/<label>-<role>/ (conf, logs, gc.log, samples.csv, run.meta, yaml.diff, memory.events).
set -uo pipefail
ROOT=/mydata/bl1-verify/V2
BUILD=$ROOT/tree
NT="$BUILD/bin/nodetool -h 127.0.0.1"
V_IP=10.10.1.3; P_IP=10.10.1.4
log(){ echo "[$(TZ=America/New_York date '+%F %T %Z')] $*"; }
rd(){ ls -d "$ROOT/$1"-[VP] 2>/dev/null | head -1; }
pid(){ local R; R=$(rd "$1"); [ -n "$R" ] && pgrep -f "Dcassandra.logdir=$R/logs " | head -1; }
mib(){ local v=$1; case $v in *G) echo $(( ${v%G} * 1024 ));; *M) echo "${v%M}";; esac; }

start(){
  local L=$1 ROLE=$2 HEAP=$3 ARM=$4 DATA=${5:-keep} R IP
  case $ROLE in V) IP=$V_IP;; P) IP=$P_IP;; *) log "bad role"; return 1;; esac
  R=$ROOT/$L-$ROLE
  if pgrep -f 'java.*CassandraDaemon' >/dev/null; then log "REFUSE: a CassandraDaemon is already running"; pgrep -af 'java.*CassandraDaemon' | cut -c1-150; return 1; fi
  rm -rf "$R"; mkdir -p "$R/logs"
  case $DATA in
    fresh) rm -rf "$ROOT/node"; mkdir -p "$ROOT/node"/{data,commitlog,hints,saved_caches,cdc_raw};;
    template) rm -rf "$ROOT/node"; cp -a "$ROOT/v-template" "$ROOT/node" || { log "template restore failed"; return 1; };;
    keep) [ -d "$ROOT/node" ] || { log "no $ROOT/node"; return 1; };;
  esac
  cp -r "$ROOT/conf-pristine" "$R/conf"
  local y=$R/conf/cassandra.yaml
  sed -i \
    -e "s|^cluster_name: 'Test Cluster'|cluster_name: 'v2'|" \
    -e "s|^listen_address: localhost|listen_address: $IP|" \
    -e "s|^rpc_address: localhost|rpc_address: $IP|" \
    -e "s|- seeds: \"127.0.0.1:7000\"|- seeds: \"$P_IP:7000\"|" \
    -e "s|^# data_file_directories:|data_file_directories:|" \
    -e "s|^#     - /var/lib/cassandra/data|    - $ROOT/node/data|" \
    -e "s|^# commitlog_directory: /var/lib/cassandra/commitlog|commitlog_directory: $ROOT/node/commitlog|" \
    -e "s|^# hints_directory: /var/lib/cassandra/hints|hints_directory: $ROOT/node/hints|" \
    -e "s|^# saved_caches_directory: /var/lib/cassandra/saved_caches|saved_caches_directory: $ROOT/node/saved_caches|" \
    -e "s|^# cdc_raw_directory: /var/lib/cassandra/cdc_raw|cdc_raw_directory: $ROOT/node/cdc_raw|" \
    "$y"
  local EXTRA=""
  case $ARM in
    A) ;;
    I) EXTRA="-Dcassandra.repair.mutation_repair_rows_per_batch=2";;
    B) sed -i -e "s|^cdc_enabled: false|cdc_enabled: true|" "$y";;
    *) log "bad arm $ARM"; return 1;;
  esac
  diff "$ROOT/conf-pristine/cassandra.yaml" "$y" > "$R/yaml.diff"
  local DM=15872M HD=""
  local MM=$(( $(mib "$HEAP") + $(mib "$DM") + 8192 ))
  [ "$(mib "$HEAP")" -ge 8192 ] && [ "$ROLE" = V ] && HD="-XX:-HeapDumpOnOutOfMemoryError"
  echo "label=$L role=$ROLE ip=$IP arm=$ARM heap=$HEAP direct=auto scopeMemoryMax=${MM}M data=$DATA extra='$EXTRA $HD' start=$(date -u +%FT%TZ)" > "$R/run.meta"
  sha256sum "$BUILD"/build/apache-cassandra-*.jar >> "$R/run.meta" 2>&1
  ( cd "$R" && CASSANDRA_CONF=$R/conf CASSANDRA_LOG_DIR=$R/logs MAX_HEAP_SIZE=$HEAP CASSANDRA_HEAPDUMP_DIR=$R \
    JVM_EXTRA_OPTS="-XX:NativeMemoryTracking=summary -Xlog:gc*,gc+humongous=debug,safepoint:file=$R/gc.log:time,uptime,level,tags:filecount=20,filesize=50m $EXTRA $HD" \
    setsid nohup systemd-run --user --scope --unit="v2-$L-$ROLE-$(date +%s)" -p MemoryMax=${MM}M -p MemorySwapMax=0 \
      "$BUILD/bin/cassandra" -f < /dev/null > "$R/stdout.log" 2>&1 & ) > /dev/null 2>&1 < /dev/null
  local i p=""; for i in $(seq 1 30); do sleep 1; p=$(pid "$L"); [ -n "$p" ] && break; done
  [ -z "$p" ] && { log "no java pid for $L"; return 1; }
  echo "$p" > "$R/cass.pid"
  sed -n 's/^0:://p' /proc/"$p"/cgroup > "$R/cgroup.path"
  log "started $L-$ROLE pid $p cgroup $(cat "$R/cgroup.path")"
}

ready(){
  local L=$1 i R; R=$(rd "$L")
  for i in $(seq 1 90); do
    if grep -q "Starting listening for CQL clients" "$R/logs/system.log" 2>/dev/null; then
      log "ready $L"
      ps -o args= -p "$(pid "$L")" | tr ' ' '\n' | grep -E '^-Xm[sx]|MaxDirect|NativeMemory|HeapDump|UseG1|G1HeapRegion|mutation_repair|Xlog' | tr '\n' ' ' | tee -a "$R/run.meta"; echo | tee -a "$R/run.meta"
      ( setsid nohup java -Xmx64m -cp "$ROOT/cls" V2Sampler "$R/samples.csv" "$R/sampler.stop" 1000 > "$R/sampler.out" 2>&1 < /dev/null & echo $! > "$R/sampler.pid" ) > /dev/null 2>&1 < /dev/null
      return 0
    fi
    [ "$(alive "$L")" = DEAD ] && { log "died during start"; return 1; }
    sleep 2
  done
  log "not ready in 180 s"; return 1
}

events(){ local R cg; R=$(rd "$1"); cg=/sys/fs/cgroup$(cat "$R/cgroup.path" 2>/dev/null); [ -f "$cg/memory.events" ] && cat "$cg/memory.events" | tee "$R/memory.events"; }

stop(){
  local L=$1 R p sp; R=$(rd "$L"); p=$(pid "$L"); sp=$(cat "$R/sampler.pid" 2>/dev/null)
  events "$L" > /dev/null
  touch "$R/sampler.stop"; sleep 2
  [ -n "$sp" ] && kill "$sp" 2>/dev/null
  if [ -n "$p" ] && kill -0 "$p" 2>/dev/null; then
    timeout 180 $NT drain > "$R/drain.out" 2>&1
    kill "$p"; for i in $(seq 1 60); do kill -0 "$p" 2>/dev/null || break; sleep 1; done
    kill -0 "$p" 2>/dev/null && kill -9 "$p"
  fi
  log "stopped $L"
}

alive(){ local p; p=$(cat "$(rd "$1")/cass.pid" 2>/dev/null); if [ -n "$p" ] && kill -0 "$p" 2>/dev/null; then echo ALIVE; else echo DEAD; fi; }

cmd=$1; shift
case $cmd in
  start) start "$@";; ready) ready "$@";; stop) stop "$@";; alive) alive "$@";; pid) pid "$@";; events) events "$@";;
  *) echo "unknown $cmd"; exit 2;;
esac
