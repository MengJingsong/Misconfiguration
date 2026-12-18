#!/usr/bin/env bash
# U8 A11 (default heap) victim controller (pc99, local). Adapted from stage 2's victim-ctl.sh (harness/stage2-orig/)
# by way of A17 U17's controller (same default-budget mechanics). Changes vs stage 2 (DESIGN.md §2-§3):
#  - ROOT /mydata/jingsong-oom/a11-U8; scope unit a11u8-<label>; refuses to start unless /mydata/s4/NODE-LOCK/owner
#    names "jingsong-a11 U8"
#  - heap "default": MAX_HEAP_SIZE, HEAP_NEWSIZE, MAX_DIRECT_MEMORY_SIZE are UNSET, so conf/cassandra-env.sh resolves the
#    shipped G1 values (min(1/2 RAM, 31,744 MiB) and half of it as direct); any other value is passed as stage 2 did
#    (instcheck only, not a counted arm)
#  - scope MemoryMax = heap + 15,872 + 8,192 MiB (stage 2's rule), isolation only, must never fire
#  - heap dump on OOM kept as shipped (HeapDumpOnOutOfMemoryError, as stage 2's verified T arm at 2 GiB); stage 2's B
#    arms (> 2 GiB) appended -XX:-HeapDumpOnOutOfMemoryError, this design does not
#  - jcmd = pc99's JDK 11 jcmd (full JDK); VM.flags saved at ready
#  - pid(): from cass.pid first (pgrep only at start)
#  - threads: NTR threads in VectorType.toJSONString (renders in flight) and in VectorType$*.split, every call; the last
#    answered Thread.print kept whole (threads-last.txt)
#  - hist: optional "-all" (no forced GC)
#  - no arm I (no patch)
#   victim-ctl.sh start <label> A <heap|default>
#   victim-ctl.sh ready|read <label> [tag]|hist <label> <tag> [-all]|threads <label> <tag>|stop|alive|oom|pid <label>
set -uo pipefail
ROOT=/mydata/jingsong-oom/a11-U8
H=$ROOT/harness
BUILD=$ROOT/tree
JCMD=/usr/lib/jvm/java-11-openjdk-amd64/bin/jcmd
NT="$BUILD/bin/nodetool -h 127.0.0.1"
log(){ echo "[$(TZ=America/New_York date '+%F %T %Z')] $*"; }
rd(){ echo "$ROOT/runs/$1"; }
pid(){ local p; p=$(cat "$(rd "$1")/cass.pid" 2>/dev/null); [ -n "$p" ] && { echo "$p"; return; }; pgrep -f "Dcassandra.logdir=$(rd "$1")/logs " | head -1; }
mib(){ local v=$1; case $v in *G) echo $(( ${v%G} * 1024 ));; *M) echo "${v%M}";; default) echo 31744;; esac; }

start(){
  local L=$1 ARM=$2 HEAP=$3 R; R=$(rd "$L")
  if pgrep -f 'java.*CassandraDaemon' >/dev/null; then log "REFUSE: a CassandraDaemon is already running"; pgrep -af 'java.*CassandraDaemon' | cut -c1-150; return 1; fi
  grep -q "^jingsong-a11 U8 " /mydata/s4/NODE-LOCK/owner 2>/dev/null || { log "REFUSE: node lock does not name U8"; return 1; }
  rm -rf "$ROOT/node" "$R"; mkdir -p "$R/logs" "$ROOT/node"/{data,commitlog,hints,saved_caches,cdc_raw}
  cp -r "$ROOT/conf-pristine" "$R/conf"
  local y=$R/conf/cassandra.yaml
  sed -i \
    -e "s|^# data_file_directories:|data_file_directories:|" \
    -e "s|^#     - /var/lib/cassandra/data|    - $ROOT/node/data|" \
    -e "s|^# commitlog_directory: /var/lib/cassandra/commitlog|commitlog_directory: $ROOT/node/commitlog|" \
    -e "s|^# hints_directory: /var/lib/cassandra/hints|hints_directory: $ROOT/node/hints|" \
    -e "s|^# saved_caches_directory: /var/lib/cassandra/saved_caches|saved_caches_directory: $ROOT/node/saved_caches|" \
    -e "s|^# cdc_raw_directory: /var/lib/cassandra/cdc_raw|cdc_raw_directory: $ROOT/node/cdc_raw|" \
    "$y"
  [ "$ARM" = A ] || { log "bad arm $ARM"; return 1; }
  diff "$ROOT/conf-pristine/cassandra.yaml" "$y" > "$R/yaml.diff"
  local MM=$(( $(mib "$HEAP") + 15872 + 8192 ))
  local XO="-Xlog:gc*=info:file=$R/gc.log:time,uptime,level,tags:filecount=5,filesize=20m -Xlog:class+load=info:file=$R/classload.log"
  echo "label=$L arm=$ARM heap=$HEAP scopeMemoryMax=${MM}M start=$(date -u +%FT%TZ) host=$(hostname -s) arch=$(uname -m) nproc=$(nproc)" > "$R/run.meta"
  sha256sum "$BUILD"/build/apache-cassandra-*.jar >> "$R/run.meta" 2>&1
  if [ "$HEAP" = default ]; then
    echo "env: MAX_HEAP_SIZE=<unset> HEAP_NEWSIZE=<unset> MAX_DIRECT_MEMORY_SIZE=<unset>" >> "$R/run.meta"
    ( cd "$R" && env -u MAX_HEAP_SIZE -u HEAP_NEWSIZE -u MAX_DIRECT_MEMORY_SIZE \
      CASSANDRA_CONF=$R/conf CASSANDRA_LOG_DIR=$R/logs CASSANDRA_HEAPDUMP_DIR=$R JVM_EXTRA_OPTS="$XO" \
      setsid nohup systemd-run --user --scope --unit="a11u8-$L-$(date +%s)" -p MemoryMax=${MM}M -p MemorySwapMax=0 \
        "$BUILD/bin/cassandra" -f < /dev/null > "$R/stdout.log" 2>&1 & )
  else
    echo "env: MAX_HEAP_SIZE=$HEAP (not a counted arm)" >> "$R/run.meta"
    ( cd "$R" && env -u HEAP_NEWSIZE -u MAX_DIRECT_MEMORY_SIZE MAX_HEAP_SIZE=$HEAP \
      CASSANDRA_CONF=$R/conf CASSANDRA_LOG_DIR=$R/logs CASSANDRA_HEAPDUMP_DIR=$R JVM_EXTRA_OPTS="$XO" \
      setsid nohup systemd-run --user --scope --unit="a11u8-$L-$(date +%s)" -p MemoryMax=${MM}M -p MemorySwapMax=0 \
        "$BUILD/bin/cassandra" -f < /dev/null > "$R/stdout.log" 2>&1 & )
  fi
  local i p=""; for i in $(seq 1 20); do sleep 1; p=$(pgrep -f "Dcassandra.logdir=$R/logs " | head -1); [ -n "$p" ] && break; done
  [ -z "$p" ] && { log "no java pid for $L"; return 1; }
  echo "$p" > "$R/cass.pid"
  sed -n 's/^0:://p' /proc/"$p"/cgroup > "$R/cgroup.path"
  log "started $L pid $p cgroup $(cat "$R/cgroup.path")"
}

ready(){
  local L=$1 i R; R=$(rd "$L")
  for i in $(seq 1 120); do
    if grep -q "Starting listening for CQL clients" "$R/logs/system.log" 2>/dev/null; then
      log "ready $L"
      ps -o args= -p "$(pid "$L")" | tr ' ' '\n' | grep -E '^-Xm[sx]|MaxDirect|HeapDump|OnOutOfMemory|UseG1|G1HeapRegion|G1NewSize|MaxGCPause|InitiatingHeap|AlwaysPreTouch' | tr '\n' ' ' | tee -a "$R/run.meta"; echo | tee -a "$R/run.meta"
      timeout 60 $JCMD "$(pid "$L")" VM.flags > "$R/vm.flags" 2>&1
      tr ' ' '\n' < "$R/vm.flags" | grep -E 'MaxHeapSize|MaxDirectMemorySize|ParallelGCThreads|ConcGCThreads|G1HeapRegionSize|UseG1GC|HeapDumpOnOutOfMemoryError' | tr '\n' ' ' | tee -a "$R/run.meta"; echo | tee -a "$R/run.meta"
      ( setsid nohup java -Xmx64m -cp "$ROOT/cls" C2Sampler "$R/samples.csv" "$R/sampler.stop" 1000 > "$R/sampler.out" 2>&1 < /dev/null & echo $! > "$R/sampler.pid" )
      return 0
    fi
    [ "$(alive "$L")" = DEAD ] && { log "died during start"; return 1; }
    sleep 2
  done
  log "not ready in 240 s"; return 1
}

read_(){
  local L=$1 T=$2 R p; R=$(rd "$L"); p=$(pid "$L")
  local rss ra; rss=$(awk '/VmRSS/{print $2}' /proc/"$p"/status 2>/dev/null); ra=$(awk '/RssAnon/{print $2}' /proc/"$p"/status 2>/dev/null)
  local cg=/sys/fs/cgroup$(cat "$R/cgroup.path" 2>/dev/null) mc ok
  mc=$(cat "$cg/memory.current" 2>/dev/null); ok=$(awk '/^oom_kill /{print $2}' "$cg/memory.events" 2>/dev/null)
  [ -f "$cg/memory.events" ] && cat "$cg/memory.events" > "$R/memory.events.last"
  local last; last=$(grep -v ERR "$R/samples.csv" 2>/dev/null | tail -1)
  echo "$(date -u +%s),$T,rssKB=${rss:-NA},rssAnonKB=${ra:-NA},scopeCurB=${mc:-NA},scopeOomKill=${ok:-NA},$last" | tee -a "$R/readings.csv"
}

hist(){ local a=(); [ -n "${3:-}" ] && a=("$3"); timeout 180 $JCMD "$(pid "$1")" GC.class_histogram "${a[@]}" > "$(rd "$1")/histo-$2.txt" 2>&1; }

# NTR threads whose stack is in VectorType.toJSONString (= JSON renders in flight) and, of those, in a split
threads(){
  local L=$1 T=$2 R; R=$(rd "$L")
  timeout 30 $JCMD "$(pid "$L")" Thread.print > "$R/threads-last.tmp" 2>/dev/null
  grep -q '^"' "$R/threads-last.tmp" && { echo "# $T $(date +%s)" > "$R/threads-last.txt"; cat "$R/threads-last.tmp" >> "$R/threads-last.txt"; }
  awk -v t="$T" -v ts="$(date +%s)" '
    function fin() { if (n) { tot++; if (hit) h++; if (sp) s++ } }
    /^"/ { fin(); n = ($0 ~ /Native-Transport-Requests/); hit = 0; sp = 0; next }
    n && /org\.apache\.cassandra\.db\.marshal\.VectorType\.toJSONString/ { hit = 1 }
    n && /org\.apache\.cassandra\.db\.marshal\.VectorType\$[A-Za-z]*Serializer\.split/ { sp = 1 }
    END { fin(); printf "%s,%s,ntr=%d,in_render=%d,in_split=%d\n", t, ts, tot+0, h+0, s+0 }' "$R/threads-last.tmp" | tee -a "$R/threads.csv"
}

stop(){
  local L=$1 R p sp; R=$(rd "$L"); p=$(pid "$L"); sp=$(cat "$R/sampler.pid" 2>/dev/null)
  touch "$R/sampler.stop"; sleep 2
  [ -n "$sp" ] && kill "$sp" 2>/dev/null
  if [ -n "$p" ] && kill -0 "$p" 2>/dev/null; then
    timeout 120 $NT drain > "$R/drain.out" 2>&1
    kill "$p"; for i in $(seq 1 60); do kill -0 "$p" 2>/dev/null || break; sleep 1; done
    kill -0 "$p" 2>/dev/null && kill -9 "$p"
  fi
  for i in $(seq 1 30); do kill -0 "$p" 2>/dev/null || break; sleep 1; done
  log "stopped $L"
}

alive(){ local p; p=$(cat "$(rd "$1")/cass.pid" 2>/dev/null); if [ -n "$p" ] && kill -0 "$p" 2>/dev/null && ! grep -q '^State:.*Z' /proc/"$p"/status 2>/dev/null; then echo ALIVE; else echo DEAD; fi; }

oom(){
  local R; R=$(rd "$1")
  grep -h -m3 -B1 -A14 -F -e "java.lang.OutOfMemoryError: " -e "OutOfDirectMemoryError" "$R/logs/system.log" "$R/stdout.log" 2>/dev/null | head -60
  ls -la "$R" | grep -i "hprof\|hs_err" || true
  python3 "$H/gcwin.py" "$R"
}

cmd=$1; shift
case $cmd in
  start) start "$@";; ready) ready "$@";; read) read_ "$@";; hist) hist "$@";; threads) threads "$@";;
  stop) stop "$@";; alive) alive "$@";; oom) oom "$@";; pid) pid "$@";;
  *) echo "unknown $cmd"; exit 2;;
esac
