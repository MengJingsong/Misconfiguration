# U3 A11 harness library (sourced). Adapted from stage 2's lib.sh + resume-lib.sh (harness/stage2-orig/). Changes:
#  - R = /mydata/jingsong-oom/a11-U3 on pc75; CASSANDRA_HOME = the run copy $R/cassandra (never the base)
#  - lock check: refuses unless /mydata/s4/NODE-LOCK/owner starts with "jingsong-a11 U3"
#  - start_node heap "unset" runs bin/cassandra under env -u MAX_HEAP_SIZE -u HEAP_NEWSIZE -u MAX_DIRECT_MEMORY_SIZE
#    (stage 2 only omitted MAX_HEAP_SIZE); after ready it records jcmd VM.flags / VM.command_line (budget gate) and a
#    measure-lib jvm.py snapshot (baseline, before any client; forces GCs on the idle node)
#  - an OOM-banner poller (1 s): first epoch at which node.out/system.log carries "java.lang.OutOfMemoryError" -> oomseen.txt
#  - stop_node keeps stage 2's D7 dump wait (resume-lib.sh), with the wait raised from 900 s to 1,800 s for a 31 GiB dump
#  - setsid'ed node and samplers; unit names a11u3-<run>
R=/mydata/jingsong-oom/a11-U3; C=$R/cassandra; H=$R/harness; LIB=$R/measure-lib
export CASSANDRA_HOME=$C
DPAT='org.apache.cassandra.service.Cassandra''Daemon'
log()  { echo "[$(date '+%F %T') $(date +%s%3N)] $*" | tee -a "$L/commands.log"; }
note() { echo "$*" >> "$L/summary-raw.txt"; log "$*"; }
die()  { note "STOP: $*"; exit 1; }
NT() { (cd "$C" && timeout 30 bin/nodetool "$@"); }
my_daemons() { for p in $(pgrep -f "$DPAT"); do [ "$(readlink /proc/$p/cwd 2>/dev/null)" = "$C" ] && echo $p; done; }

preflight() {
  grep -q '^jingsong-a11 U3' /mydata/s4/NODE-LOCK/owner 2>/dev/null || die "lock does not name jingsong-a11 U3"
  [ -n "$(pgrep -f "$DPAT")" ] && die "a Cassandra daemon is already running: $(pgrep -af "$DPAT" | cut -c1-200)"
  for p in 7000 7199 9042; do ss -ltn | grep -q ":$p " && die "port $p busy"; done
  local free; free=$(df -BG --output=avail /mydata | tail -1 | tr -dc 0-9)
  [ "$free" -ge 80 ] || die "/mydata free ${free}G < 80G"
  note "PREFLIGHT ok lock='$(head -c 120 /mydata/s4/NODE-LOCK/owner)' free=${free}G affinity=$(taskset -pc $$ | awk -F': ' '{print $2}')"
}

# write_yaml <node dir> [extra yaml file]   (stage 2, unchanged)
write_yaml() {
  local N=$1 X=${2:-}; local Y=$N/conf/cassandra.yaml
  cp "$C/conf/cassandra.yaml" "$Y"
  { echo; echo "# U3 overrides (directories only)"
    echo "data_file_directories:"; echo "    - $N/data"
    echo "commitlog_directory: $N/commitlog"; echo "hints_directory: $N/hints"
    echo "saved_caches_directory: $N/saved_caches"; echo "cdc_raw_directory: $N/cdc_raw"
    if [ -n "$X" ]; then echo "# U3 arm extra ($X)"; cat "$X"; fi; } >> "$Y"
  diff "$C/conf/cassandra.yaml" "$Y" > "$L/yaml-diff.txt"
}

# start_node <node dir> <heap|unset> <guard> <unit>
start_node() {
  local N=$1 HEAP=$2 GUARD=$3 UNIT=$4
  local HEAPENV="-u MAX_HEAP_SIZE"; [ "$HEAP" != unset ] && HEAPENV="MAX_HEAP_SIZE=$HEAP"
  log "+ systemd-run --user --scope -p MemoryMax=$GUARD -p MemorySwapMax=0 --unit=$UNIT env -u HEAP_NEWSIZE -u MAX_DIRECT_MEMORY_SIZE $HEAPENV bin/cassandra -f"
  echo "env: heap=$HEAP ($HEAPENV) HEAP_NEWSIZE=<unset> MAX_DIRECT_MEMORY_SIZE=<unset> guard=$GUARD" > "$L/run.meta"
  ( cd "$C" && exec setsid systemd-run --user --scope -p MemoryMax=$GUARD -p MemorySwapMax=0 --unit="$UNIT" \
      env -u HEAP_NEWSIZE -u MAX_DIRECT_MEMORY_SIZE $HEAPENV CASSANDRA_CONF="$N/conf" CASSANDRA_LOG_DIR="$L" CASSANDRA_HEAPDUMP_DIR="$L" \
      JVM_EXTRA_OPTS="-Xlog:gc:file=$L/gc-pauses.log:time,uptime:filecount=0" bin/cassandra -f ) > "$L/node.out" 2>&1 < /dev/null &
  NPID=$!
  local ok=0
  for i in $(seq 1 180); do
    kill -0 "$NPID" 2>/dev/null || die "node died during start"
    if NT status 2>/dev/null | grep -q '^UN ' && [ "$(NT statusbinary 2>/dev/null)" = running ]; then ok=1; break; fi
    sleep 2
  done
  [ $ok = 1 ] || die "node not UN/running within 360 s"
  DPID=$(my_daemons | head -1)
  CG=/sys/fs/cgroup$(cut -d: -f3 /proc/$DPID/cgroup)
  note "NODE up daemon_pid=$DPID cgroup=$CG memory.max=$(cat $CG/memory.max) swap.max=$(cat $CG/memory.swap.max) affinity=$(taskset -pc $DPID | awk -F': ' '{print $2}')"
  note "JVMARGS $(grep -m1 -o 'JVM Arguments: .*' "$L/system.log" | grep -o -E -- '-Xm[sx][0-9]+[GMgm]|-Xmn[0-9]+[GMgm]|-XX:MaxDirectMemorySize=[0-9]+[GMgm]?|-XX:\+UseG1GC|-XX:G1HeapRegionSize=[0-9a-z]+|-XX:\+HeapDumpOnOutOfMemoryError' | tr '\n' ' ')"
  jcmd "$DPID" VM.flags > "$L/vm-flags.txt" 2>&1
  jcmd "$DPID" VM.command_line > "$L/vm-cmdline.txt" 2>&1
  note "VMFLAGS $(tr ' ' '\n' < "$L/vm-flags.txt" | grep -E '^-XX:(MaxHeapSize|MaxDirectMemorySize|ParallelGCThreads|ConcGCThreads|\+UseG1GC|G1HeapRegionSize|\+HeapDumpOnOutOfMemoryError)' | tr '\n' ' ')"
  ( while kill -0 "$DPID" 2>/dev/null; do echo "$(date +%s%3N) $(cat $CG/memory.current 2>/dev/null) $(grep oom_kill $CG/memory.events 2>/dev/null | awk '{print $2}') $(grep RssAnon /proc/$DPID/status 2>/dev/null | awk '{print $2}')"; sleep 1; done
    echo "$(date +%s%3N) end $(grep oom_kill $CG/memory.events 2>/dev/null | awk '{print $2}')" ) > "$L/memory.txt" 2>/dev/null &
  MSPID=$!
  ( while kill -0 "$DPID" 2>/dev/null; do
      if grep -q -F 'java.lang.OutOfMemoryError' "$L/node.out" "$L/system.log" 2>/dev/null; then
        echo "$(date +%s.%N) $(grep -h -m1 -F 'java.lang.OutOfMemoryError' "$L/node.out" "$L/system.log" 2>/dev/null | head -1 | cut -c1-200)" > "$L/oomseen.txt"; break; fi
      sleep 1; done ) &
  OBPID=$!
}

snapshot_base() {
  timeout 300 python3 -I "$LIB/jvm.py" snapshot "$DPID" > "$L/snapshot-ready.json" 2>&1
  note "SNAPSHOT ready $(python3 -I -c "import json,sys;d=json.load(open(sys.argv[1]));h=d.get('heap') or {};p=d.get('proc') or {};print('live_heap_B=%s RssAnon_B=%s direct=%s' % (h.get('live_bytes','?'), p.get('RssAnon','?'), json.dumps(d.get('direct'))[:200]))" "$L/snapshot-ready.json" 2>&1 | tail -1)"
}

start_tpstats() {
  ( while kill -0 "$DPID" 2>/dev/null; do echo "=== $(date +%s%3N)"; NT tpstats 2>&1 | grep -E '^(ReadStage|Native-Transport-Requests|READ_REQ|RANGE_SLICE) '; sleep 5; done ) > "$L/tpstats.txt" 2>&1 &
  TPPID=$!
}

stop_node() {
  [ -z "${NPID:-}" ] && return
  # stage 2 D7: wait for a HeapDumpOnOutOfMemoryError dump to finish before stopdaemon/kill (here <= 1,800 s)
  if [ -n "${L:-}" ] && grep -q '^Dumping heap to' "$L/node.out" 2>/dev/null; then
    local i=0
    while ! grep -q 'Heap dump file created' "$L/node.out" && [ $i -lt 1800 ]; do
      kill -0 "${DPID:-0}" 2>/dev/null || break; sleep 2; i=$((i+2)); done
    log "dump wait ${i}s: $(grep -m1 'Heap dump file created' "$L/node.out")"
  fi
  if kill -0 "$NPID" 2>/dev/null && [ -n "$DPID" ] && kill -0 "$DPID" 2>/dev/null; then
    log "stopping node (stopdaemon)"
    NT stopdaemon >> "$L/commands.log" 2>&1 &
    for i in $(seq 1 90); do kill -0 "$DPID" 2>/dev/null || break; sleep 1; done
    if kill -0 "$DPID" 2>/dev/null; then log "alive after 90 s: kill $DPID"; kill "$DPID"; sleep 10; kill -9 "$DPID" 2>/dev/null; fi
  fi
  for i in $(seq 1 20); do kill -0 "$NPID" 2>/dev/null || break; sleep 1; done
  local left; left=$(my_daemons)
  [ -n "$left" ] && { log "WARNING: daemon still running ($left): kill -9"; kill -9 $left; sleep 2; }
  [ -n "$(my_daemons)" ] && log "WARNING: daemon still running" || log "no Cassandra daemon left"
  sleep 2; kill "${MSPID:-}" "${TPPID:-}" "${OBPID:-}" 2>/dev/null
  pkill -f "bin/nodetool" -u "$USER" 2>/dev/null
  NPID=""
}
