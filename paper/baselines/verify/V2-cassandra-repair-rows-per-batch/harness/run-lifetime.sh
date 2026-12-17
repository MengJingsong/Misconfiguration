#!/usr/bin/env bash
# V2 lifetime (controller; runs on the session machine, outside every Cassandra scope; talks to V = pc72, P = pc75 by ssh).
#   run-lifetime.sh <label> <arm A|I|B> <heap 2G|4G|8G> <table> <alterVia V|P|none>
# Steps (case.md §2 "Lifetime"): 1) refuse if V runs, disk line, V from template; 2) start V at the arm's heap/options,
# wait UN x2 + one schema version; 3) the arm's ALTER (cqlsh's single host = coordinator); 4) DESCRIBE on V and P,
# system_schema.tables on V; 5) nodetool repair -full v2 <table> on V; 6) poll until the repair ends or V dies
# (bounded: 20 min, 40 min at 8G); 7) if V lives: tablestats, drain, stop. Small files go to ~/bl1-verify/V2/logs/<label>/.
set -uo pipefail
L=$1 ARM=$2 HEAP=$3 T=$4 VIA=$5
V=pc72; P=pc75; VIP=10.10.1.3; PIP=10.10.1.4
ROOT=/mydata/bl1-verify/V2; H=$ROOT/harness; R=$ROOT/$L-V
LOG=$HOME/bl1-verify/V2/logs/$L; mkdir -p "$LOG"
NT="$ROOT/tree/bin/nodetool -h 127.0.0.1"; C=$ROOT/tree/bin/cqlsh
log(){ echo "[$(TZ=America/New_York date '+%F %T %Z')] $*" | tee -a "$LOG/lifetime.txt"; }
LIMIT=1200; [ "$HEAP" = 8G ] && LIMIT=2400

if ssh -n $V "pgrep -f 'java.*CassandraDaemon'" > /dev/null; then log "REFUSE: a CassandraDaemon runs on V"; exit 1; fi
log "lifetime $L arm=$ARM heap=$HEAP table=$T alterVia=$VIA; V disk: $(ssh -n $V df -h /mydata | tail -1)"
ssh -n $V "$H/node-ctl.sh start $L V $HEAP $ARM template && $H/node-ctl.sh ready $L" 2>&1 | tee -a "$LOG/lifetime.txt"
T0=$(date +%s)
for i in $(seq 1 60); do
  s=$(ssh -n $V "$NT status 2>/dev/null | grep -c '^UN'; $NT describecluster 2>/dev/null | sed -n '/Schema versions/,/^\$/p' | grep -c '\['" | tr '\n' ' ')
  set -- $s; [ "${1:-0}" = 2 ] && [ "${2:-0}" = 1 ] && break; sleep 2
done
log "ring: UN=${1:-?} schemaVersions=${2:-?} after $(( $(date +%s) - T0 )) s"

case $VIA in
  V) log "ALTER v2.$T WITH cdc = true through V: $(ssh -n $P "$C $VIP --request-timeout=60 -e 'ALTER TABLE v2.$T WITH cdc = true'; echo rc=\$?")";;
  P) log "ALTER v2.$T WITH cdc = true through P: $(ssh -n $P "$C $PIP --request-timeout=60 -e 'ALTER TABLE v2.$T WITH cdc = true'; echo rc=\$?")";;
  none) log "no ALTER";;
esac
sleep 5
# (2026-12-17, after CAL-8G-r8) wait up to 60 s for the ALTER to show on its coordinator before reading the flag
if [ "$VIA" != none ]; then CO=$VIP; [ "$VIA" = P ] && CO=$PIP
  for i in $(seq 1 12); do ssh -n $P "$C $CO -e 'DESCRIBE TABLE v2.$T'" | grep -q 'cdc = true' && break; sleep 5; done; fi
log "DESCRIBE v2.$T on V: $(ssh -n $P "$C $VIP -e 'DESCRIBE TABLE v2.$T'" | grep -o 'cdc = [a-z]*'); on P: $(ssh -n $P "$C $PIP -e 'DESCRIBE TABLE v2.$T'" | grep -o 'cdc = [a-z]*')"
log "system_schema.tables.cdc on V for $T: $(ssh -n $P "$C $VIP -e \"SELECT cdc FROM system_schema.tables WHERE keyspace_name='v2' AND table_name='$T'\"" | sed -n 4p | tr -d ' ')"
log "schema versions: $(ssh -n $V "$NT describecluster | sed -n '/Schema versions/,/^\$/p'" | grep '\[' | tr -s '\t ' ' ')"

# monitor on V: every 5 s netstats (bytes received), RssAnon, scope memory.current, memory.events copy
ssh -n $V "cat > $R/mon.sh <<'EOF'
R=\$1; NT=\"$NT\"; p=\$(cat \$R/cass.pid); cg=/sys/fs/cgroup\$(cat \$R/cgroup.path)
while kill -0 \$p 2>/dev/null && [ ! -f \$R/mon.stop ]; do
  echo \"=== \$(date -u +%FT%T.%3NZ) rssAnonKB=\$(awk '/RssAnon/{print \$2}' /proc/\$p/status 2>/dev/null) scopeCur=\$(cat \$cg/memory.current 2>/dev/null)\"
  cat \$cg/memory.events > \$R/memory.events.last 2>/dev/null
  timeout 4 \$NT netstats 2>/dev/null | grep -E 'Receiving|Sending|Repair|bytes' | head -6
  sleep 5
done
EOF
setsid nohup bash $R/mon.sh $R > $R/mon.txt 2>&1 < /dev/null &"

log "repair start"
TR=$(date +%s)
ssh -n $V "setsid nohup bash -c '$NT repair -full v2 $T > $R/repair.out 2>&1; echo \$? > $R/repair.rc' > /dev/null 2>&1 < /dev/null &"
END=""
while :; do
  sleep 5
  st=$(ssh -n $V "[ -f $R/repair.rc ] && echo RC=\$(cat $R/repair.rc); $H/node-ctl.sh alive $L")
  case $st in *RC=*) END="repair ended ($(echo "$st" | grep -o 'RC=[0-9]*')), V $(echo "$st" | tail -1)"; break;; esac
  case $st in *DEAD*) sleep 5; END="V DEAD"; break;; esac
  [ $(( $(date +%s) - TR )) -ge $LIMIT ] && { END="LIMIT reached"; break; }
done
log "end: $END after $(( $(date +%s) - TR )) s from repair start"
# if an OOM was logged, wait (<= 5 min) for the heap dump and the JVM exit before reading anything
sleep 10
if ssh -n $V "grep -qF 'java.lang.OutOfMemoryError' $R/logs/system.log $R/stdout.log 2>/dev/null"; then
  for i in $(seq 1 60); do [ "$(ssh -n $V "$H/node-ctl.sh alive $L")" = DEAD ] && break; sleep 5; done
  log "OOM logged; V $(ssh -n $V "$H/node-ctl.sh alive $L")"
fi
if [ "$(ssh -n $V "$H/node-ctl.sh alive $L")" = ALIVE ]; then
  ssh -n $V "$NT tablestats v2.$T" > "$LOG/tablestats.txt" 2>&1
  log "V alive: $(grep -E 'SSTable count|Space used \(live\)|Local write count|Number of partitions' "$LOG/tablestats.txt" | tr -s '\t ' ' ' | tr '\n' ';')"
  ssh -n $V "touch $R/mon.stop; $H/node-ctl.sh stop $L" | tee -a "$LOG/lifetime.txt"
else
  ssh -n $V "touch $R/mon.stop; $H/node-ctl.sh stop $L" > /dev/null
fi
# summaries
ssh -n $V "cd $R; echo '--- repair.out tail'; tail -4 repair.out | cut -c1-300; echo '--- memory.events.last'; cat memory.events.last 2>/dev/null;
  echo '--- first OOM'; grep -h -m1 -F -B2 -A25 'java.lang.OutOfMemoryError' logs/system.log stdout.log 2>/dev/null | head -60 | cut -c1-250;
  echo '--- MutationExceededMaxSize'; grep -c 'MutationExceededMaxSizeException' logs/system.log; grep -m1 'Rejected an oversized' logs/system.log | cut -c1-250;
  echo '--- Received lines for $T'; grep 'Received [0-9]* sstables' logs/debug.log | grep -c '/$T-';
  echo '--- stream lines'; grep -E 'Prepare completed|is complete|is failed|Finished receiving|Session with' logs/debug.log | grep -v 'system_' | cut -c1-230 | tail -8;
  echo '--- hprof/hs_err'; ls -l *.hprof hs_err* 2>/dev/null;
  echo '--- samples: peak heap MiB, last oversized, last wc_$T'; awk -F, -v t=$T 'NR==1{for(i=1;i<=NF;i++) if(\$i==\"wc_\" t) c=i; next} \$2+0>m{m=\$2} {o=\$6; w=\$c} END{printf \"peakHeapMiB=%.0f oversized=%s wc=%s\n\", m/1048576, o, w}' samples.csv;
  echo '--- exit'; tail -3 stdout.log | cut -c1-200" > "$LOG/summary.txt" 2>&1
cat "$LOG/summary.txt" | tee -a "$LOG/lifetime.txt" > /dev/null
scp -q $V:"$R/{run.meta,yaml.diff,samples.csv,mon.txt,repair.out,memory.events.last}" "$LOG/" 2>/dev/null
ssh -n $V "cd $R; grep -E 'java.lang.OutOfMemoryError|Rejected an oversized|StreamReceiveTask|Stream #' logs/system.log | head -40 | cut -c1-300" > "$LOG/system-excerpt.txt" 2>&1
log "done $L"
