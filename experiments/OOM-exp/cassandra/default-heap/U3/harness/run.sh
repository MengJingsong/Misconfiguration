#!/usr/bin/env bash
# One measured U3 run, A11 default heap. Adapted from stage 2's run-r.sh (harness/stage2-orig/run-r.sh). Changes:
#  - sources the A11 lib.sh (lock check, heap "unset" = env -u MAX_HEAP_SIZE -u HEAP_NEWSIZE -u MAX_DIRECT_MEMORY_SIZE,
#    VM.flags, OOM-banner poller, dump wait <= 1,800 s)
#  - golden source dir as an argument (golden | shake); window -> CAP from the first client (frozen 3,600 s for D-T/D-C)
#  - measure-lib jvm.py snapshot at ready (before the 10 s settle; idle node) and jvm.py proc at the cap if alive
#  - at the cap, survivors only (no OOM banner seen): GC.class_histogram (stage 2's O4) with timeout 900 s (was 120 s)
#  - after the run: analyze.py (stage 2), a2.py (stage 2, with the cap as window), verdict.py (A11) -> logs/
# usage: bash run.sh <run-id> <heap|unset> <guard> <table> <set|blob|rows> <c> <golden|shake> <cap-s> [extra-yaml|-]
set -uo pipefail
RUNID=$1; HEAP=$2; GUARD=$3; TABLE=$4; MODE=$5; CC=$6; GOLD=$7; WIN=$8; XY=${9:--}
source /mydata/jingsong-oom/a11-U3/harness/lib.sh
RUN=$R/runs/$RUNID; N=$RUN/node; L=$RUN/logs
[ -e "$RUN" ] && { echo "run dir exists: $RUN"; exit 2; }
mkdir -p "$N"/{data,commitlog,hints,saved_caches,cdc_raw,conf} "$L/clients"
preflight
note "RUN $RUNID heap=$HEAP guard=$GUARD table=$TABLE mode=$MODE c=$CC golden=$GOLD extra=$XY window=$WIN start_epoch=$(date +%s)"
( cd "$H" && sha256sum *.sh *.py ) > "$L/harness-sha256.txt"
cp -R "$C/conf/." "$N/conf/"
[ "$XY" = - ] && XY=""
write_yaml "$N" "$XY"
cp -a "$R/$GOLD/data/." "$N/data/"
ulimit -n 100000
finish() {
  [ -n "${RDPID:-}" ] && kill -- -"$RDPID" 2>/dev/null; pkill -P "${RDPID:-0}" 2>/dev/null
  stop_node
  for f in "$L"/*.hprof; do [ -e "$f" ] && note "HPROF $f $(stat -c %s "$f") birth=$(stat -c %W "$f") mtime=$(stat -c %Y "$f")"; done
  rm -rf "$N/data" "$N/commitlog" "$N/hints" "$N/saved_caches" "$N/cdc_raw"
  note "END end_epoch=$(date +%s) daemons_left=$(my_daemons | wc -l)"
  python3 -I "$H/analyze.py" "$L" > "$L/analysis.txt" 2>&1
  python3 -I "$H/a2.py" "$L/analysis.txt" "$WIN" >> "$L/analysis.txt" 2>&1
  python3 -I "$H/verdict.py" run "$L" "$WIN" > "$L/verdict.json" 2> "$L/verdict.err"
}
trap finish EXIT
start_node "$N" "$HEAP" "$GUARD" "a11u3-$RUNID"
snapshot_base
start_tpstats
sleep 10
note "CLIENTS start epoch=$(date +%s.%N) table=$TABLE mode=$MODE c=$CC"
( setsid python3 -I "$H/u3client.py" readers "$TABLE" "$MODE" "$CC" "$WIN" "$L/clients/r" > "$L/readers.out" 2>&1 ) &
sleep 0.5
RDPID=$(pgrep -f "u3client.py readers $TABLE $MODE $CC $WIN $L/clients/r" | head -1)
T0=$(date +%s); OUTCOME=survived
while :; do
  sleep 1
  if ! kill -0 "$DPID" 2>/dev/null; then OUTCOME=died; note "DAEMON DIED at epoch=$(date +%s.%N) t=$(( $(date +%s) - T0 ))s"; break; fi
  [ $(( $(date +%s) - T0 )) -ge "$WIN" ] && break
  [ -e "$R/STOP" ] && { note "STOP file seen at t=$(( $(date +%s) - T0 ))s"; break; }
done
# stop clients
for p in $(pgrep -f "u3client.py readers $TABLE $MODE $CC $WIN $L/clients/r"); do kill "$p" 2>/dev/null; done
sleep 1
for p in $(pgrep -f "u3client.py readers $TABLE $MODE $CC $WIN $L/clients/r"); do kill -9 "$p" 2>/dev/null; done
note "CLIENTS stopped epoch=$(date +%s.%N)"
[ -e "$L/oomseen.txt" ] && note "OOMSEEN $(cat "$L/oomseen.txt")"
if [ $OUTCOME = survived ] && [ ! -e "$L/oomseen.txt" ]; then
  timeout 120 python3 -I "$LIB/jvm.py" proc "$DPID" > "$L/proc-cap.json" 2>&1
  timeout 900 jcmd "$DPID" GC.class_histogram > "$L/histo-end.txt" 2>&1
  note "HISTO end | $(grep -E '^Total' "$L/histo-end.txt") | cells $(grep -E 'org\.apache\.cassandra\.db\.rows\.ArrayCell$' "$L/histo-end.txt" | awk '{print $2, $3}')"
else
  sleep 5
fi
note "OOMKILL $(tail -1 "$L/memory.txt")"
note "STDOUT-OOM $(grep -c 'OutOfMemoryError' "$L/node.out") | $(grep -m3 -E 'OutOfMemoryError|Dumping heap|Heap dump file created|kill -9' "$L/node.out" | tr '\n' ' ' | cut -c1-400)"
grep -n -E '^(ERROR|WARN)' "$L/system.log" | cut -c1-300 > "$L/error-warn.txt"
note "SYSLOG ERROR=$(grep -c ':ERROR' "$L/error-warn.txt") WARN=$(grep -c ':WARN' "$L/error-warn.txt") first_error=$(grep -m1 ':ERROR' "$L/error-warn.txt" | cut -c1-250)"
note "OUTCOME-RAW $OUTCOME"
