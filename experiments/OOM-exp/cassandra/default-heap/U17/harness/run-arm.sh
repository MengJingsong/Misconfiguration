#!/usr/bin/env bash
# U17 A17: one clean lifetime on pc89 (victim + client on the same node, loopback). Adapted from stage 2's run-arm.sh
# (diff vs harness/stage2-orig/run-arm.sh). Changes, all frozen in DESIGN.md §3:
#  - ROOT /mydata/jingsong-oom/a17-U17; heap "default" (victim-ctl.sh leaves MAX_HEAP_SIZE etc. unset)
#  - budget gate: the run is INVALID (outcome "INVALID budget") unless VM.flags show MaxHeapSize=33285996544 and
#    MaxDirectMemorySize=16642998272 (only when heap=default)
#  - time-bounded load: the client gets R rounds (R = 1000000 in the counted arms, so rounds never end the load);
#    stop at victim death or CAP s (default 2400) from the first request; the stage-2 watch rule is kept
#  - OOM banner time: 2 s poll of stdout.log with grep -F 'java.lang.OutOfMemoryError' (fixed string)
#  - histograms (no forced GC, -all) when JMX heap used first exceeds 85 %, then every 300 s while alive, and one at
#    the cap if alive ("near failure", V5); Thread.print count every 10 s as stage 2
#  - measure-lib jvm.py proc at load start and at the stop (if alive)
#  - mark1200: victim state at first request + 1,200 s (the sibling B23 cap) recorded for the report
#  - no dump parsing (dumps off above 2 GiB, as stage 2's B arms)
#   run-arm.sh <label> <A> <heap|default> <VEC|HEX|WB> <N> <R> [D=6500000]   env CAP=<s>
set -uo pipefail
L=$1 ARM=$2 HEAP=$3 PAY=$4 N=$5 RR=$6 D=${7:-6500000}
CAP=${CAP:-2400}
ROOT=/mydata/jingsong-oom/a17-U17; H=$ROOT/harness; R=$ROOT/runs/$L; O=$ROOT/out/$L
LIB=$ROOT/measure-lib
V="bash $H/victim-ctl.sh"
log(){ echo "[$(TZ=America/New_York date '+%F %T %Z')] $*"; }
CLS='[B [C [Ljava.lang.Object; java.lang.String java.nio.HeapByteBuffer org.antlr.runtime.CommonToken org.apache.cassandra.cql3.Constants$Literal org.apache.cassandra.cql3.Constants$Value'
hsum(){ awk -v cls="$CLS" 'BEGIN{n=split(cls,a," "); for(i=1;i<=n;i++) want[a[i]]=1} ($4 in want){printf "%s=%s/%s;", $4, $2, $3} $1=="Total"{printf "Total=%s/%s", $2, $3}' "$1"; }
log "ARM $L arm=$ARM heap=$HEAP payload=$PAY N=$N R=$RR D=$D CAP=$CAP"
ok=0
for try in 1 2; do
  $V start "$L" "$ARM" "$HEAP" || exit 1
  if $V ready "$L"; then ok=1; break; fi
  log "invalid start (try $try)"; $V stop "$L"; [ -d "$R" ] && mv "$R" "$R.badstart$try"
done
[ $ok = 1 ] || { mkdir -p "$O"; echo "INVALID not-ready" > "$O/outcome"; exit 1; }
HEAPB=$(tr ' ' '\n' < "$R/vm.flags" | sed -n 's/^-XX:MaxHeapSize=//p')
DIRB=$(tr ' ' '\n' < "$R/vm.flags" | sed -n 's/^-XX:MaxDirectMemorySize=//p')
log "VM.flags MaxHeapSize=$HEAPB MaxDirectMemorySize=$DIRB"
if [ "$HEAP" = default ] && { [ "$HEAPB" != 33285996544 ] || [ "$DIRB" != 16642998272 ]; }; then echo "INVALID budget heap=$HEAPB direct=$DIRB" > "$R/outcome"; fi
[ -z "$HEAPB" ] && HEAPB=0
if [ ! -f "$R/outcome" ]; then
python3 -I "$H/u17client.py" --ddl "$D" > "$R/ddl.out" 2>&1; cat "$R/ddl.out"
grep -q "ddl ok" "$R/ddl.out" || echo "INVALID ddl" > "$R/outcome"
fi
if [ ! -f "$R/outcome" ]; then
sleep 30
$V read "$L" base | cut -c1-240
VP=$($V pid "$L")
python3 -I "$LIB/jvm.py" proc "$VP" > "$R/proc-start.json" 2>&1
( cd "$R" && setsid nohup python3 -I "$H/u17client.py" --payload "$PAY" --d "$D" --n "$N" --rounds "$RR" --out "$R" > client.out 2> client.err < /dev/null & )
sleep 1; CP=$(pgrep -f "u17client.py --payload $PAY --d $D --n $N --rounds $RR --out $R" | head -1); echo "$CP" > "$R/client.pid"
t0=$(date +%s); echo "$t0" > "$R/load.t0"
log "client pid $CP; load start $t0"
dead=0; lastread=-10; lastthr=-10; big=0; lasthist=0; banner=0; m1200=0
while true; do
  el=$(( $(date +%s) - t0 ))
  if [ $banner = 0 ] && grep -q -F 'java.lang.OutOfMemoryError' "$R/stdout.log" 2>/dev/null; then banner=1; echo "$el $(date +%s)" > "$R/oom.banner"; log "OOM banner at +${el}s"; fi
  if [ "$($V alive "$L")" != ALIVE ]; then log "VICTIM DEAD at +${el}s"; dead=1; echo "$el $(date +%s)" > "$R/death"; break; fi
  if [ $m1200 = 0 ] && [ $el -ge 1200 ]; then m1200=1; echo "alive_at_1200 el=$el" > "$R/mark1200"; fi
  if ! kill -0 "$CP" 2>/dev/null && [ ! -f "$R/watch.flag" ]; then log "client ended ($(grep -o 'down=[a-z]*' "$R/client.csv" 2>/dev/null)); watching victim to the cap"; touch "$R/watch.flag"; fi
  [ $el -ge $CAP ] && { log "$CAP s cap"; break; }
  if [ $(( el - lastthr )) -ge 10 ]; then $V threads "$L" "t+$el" > /dev/null; lastthr=$el; fi
  if [ $(( el - lastread )) -ge 10 ]; then $V read "$L" "t+$el" | cut -c1-200; lastread=$el; fi
  if [ "$HEAPB" -gt 2147483648 ]; then
    if [ $big = 0 ]; then
      hu=$(grep -v ERR "$R/samples.csv" 2>/dev/null | tail -1 | cut -d, -f2)
      if [ -n "$hu" ] && [ "$hu" -gt 0 ] 2>/dev/null && [ $(( hu * 100 / HEAPB )) -ge 85 ]; then
        big=1; lasthist=$el; log "heap used $hu >= 85 %: GC.class_histogram -all"; $V hist "$L" at85 -all
        echo "hist,at85,$(date +%s%3N),el=$el,$(hsum "$R/histo-at85.txt")" | tee -a "$R/histsum.csv" | cut -c1-200
      fi
    elif [ $(( el - lasthist )) -ge 300 ]; then
      lasthist=$el; log "periodic histogram at +${el}s"; $V hist "$L" "p$el" -all
      echo "hist,p$el,$(date +%s%3N),el=$el,$(hsum "$R/histo-p$el.txt")" | tee -a "$R/histsum.csv" | cut -c1-200
    fi
  fi
  sleep 2
done
if [ $dead = 0 ] && [ "$($V alive "$L")" = ALIVE ]; then
  log "alive at stop: final histogram"; $V hist "$L" "end" -all
  echo "hist,end,$(date +%s%3N),el=$el,$(hsum "$R/histo-end.txt")" | tee -a "$R/histsum.csv" | cut -c1-200
  python3 -I "$LIB/jvm.py" proc "$VP" > "$R/proc-end.json" 2>&1
  $V read "$L" end | cut -c1-200
fi
for i in $(seq 1 30); do kill -0 "$CP" 2>/dev/null || break; sleep 1; done
kill "$CP" 2>/dev/null; sleep 1; kill -9 "$CP" 2>/dev/null
grep SUMMARY "$R/client.csv"; tail -3 "$R/client.err"
fi
log "OOM/GC check"; $V oom "$L" > "$R/oom-check.txt" 2>&1; head -40 "$R/oom-check.txt"
$V stop "$L"
el=${el:-0}
oomtype=$(grep -h -o -m1 -F "java.lang.OutOfMemoryError: Java heap space" "$R/logs/system.log" "$R/stdout.log" 2>/dev/null | head -1)
[ -z "$oomtype" ] && oomtype=$(grep -h -o -m1 "java\.lang\.OutOfMemoryError: [A-Za-z ]*" "$R/logs/system.log" "$R/stdout.log" 2>/dev/null | head -1)
done_n=$(grep -cE '^[0-9]+,[0-9]+,[0-9]+,[0-9]+,[0-9]+,0x08,' "$R/client.csv" 2>/dev/null)
err_n=$(grep -cE '^[0-9]+,[0-9]+,[0-9]+,[0-9]+,[0-9]+,(0x00|io_error|connect_error),' "$R/client.csv" 2>/dev/null)
codes=$(grep -E '^[0-9]+,[0-9]+,' "$R/client.csv" 2>/dev/null | cut -d, -f6,7 | sort | uniq -c | tr '\n' ' ')
if [ -f "$R/outcome" ]; then :
elif [ "${dead:-0}" = 1 ] && [ -n "$oomtype" ]; then echo "OOM type=\"$oomtype\" at+${el}s completed=$done_n errors=$err_n codes=[$codes]" > "$R/outcome"
elif [ "${dead:-0}" = 1 ]; then echo "DEAD-noOOM at+${el}s completed=$done_n (scope: $(tr '\n' ' ' < $R/memory.events.last 2>/dev/null))" > "$R/outcome"
elif [ "${err_n:-0}" -gt 0 ]; then echo "ALIVE-noOOM (requests failed) completed=$done_n errors=$err_n codes=[$codes] wall=${el}s" > "$R/outcome"
else echo "SURVIVED completed=$done_n errors=$err_n codes=[$codes] wall=${el}s" > "$R/outcome"; fi
cat "$R/outcome"
mkdir -p "$O"; rm -f "$O"/*
cp "$R"/{readings.csv,yaml.diff,run.meta,vm.flags,outcome,oom-check.txt,ddl.out,histsum.csv,threads.csv,load.t0,oom.banner,death,mark1200,proc-start.json,proc-end.json,drain.out} "$O"/ 2>/dev/null
cp "$R/memory.events.last" "$O/memory.events" 2>/dev/null
# client CSV: header, every non-timeout line (first 2,000) and the timeout count, SUMMARY; full file stays on the node
{ head -2 "$R/client.csv"; grep -E '^[0-9]' "$R/client.csv" | grep -v ',timeout,' | head -2000; echo "# timeout lines: $(grep -c ',timeout,' "$R/client.csv")"; grep SUMMARY "$R/client.csv"; } > "$O/client-excerpt.csv" 2>/dev/null
awk 'NR==1 || NR%10==0' "$R/samples.csv" > "$O/samples-every10s.csv" 2>/dev/null
tail -20 "$R/client.err" > "$O/client.err.tail" 2>/dev/null; [ -s "$O/client.err.tail" ] || rm -f "$O/client.err.tail"
grep -h -m3 -B2 -A30 -F 'java.lang.OutOfMemoryError: ' "$R/logs/system.log" "$R/stdout.log" 2>/dev/null | head -150 > "$O/oom-excerpt.txt"; [ -s "$O/oom-excerpt.txt" ] || rm -f "$O/oom-excerpt.txt"
grep -h -F 'Requested array size exceeds VM limit' "$R/logs/system.log" "$R/stdout.log" 2>/dev/null | head -5 > "$O/vmlimit.txt"; [ -s "$O/vmlimit.txt" ] || rm -f "$O/vmlimit.txt"
grep -h 'transport.messages.QueryMessage ' "$R/classload.log" 2>/dev/null | head -3 > "$O/classload-querymessage.txt"
grep -h -E 'Pause (Full|Young|Remark).*ms$' "$R"/gc.log* 2>/dev/null | tail -40 > "$O/gc-pauses-tail.txt"
grep -h -E 'Pause Full.*ms$' "$R"/gc.log* 2>/dev/null > "$R/gc-full.txt"; awk 'NR%20==1' "$R/gc-full.txt" > "$O/gc-full-every20.txt"
python3 "$H/gcwin.py" "$R" > "$O/gcwin.txt" 2>&1
python3 -I "$H/gctrend.py" "$R" > "$O/gctrend.txt" 2>&1
grep -i -m12 'exception\|error\|too big\|Dropped\|timeout' "$R/logs/system.log" 2>/dev/null | grep -v 'OutOfMemoryError: ' | cut -c1-400 > "$O/system-errors.txt"; [ -s "$O/system-errors.txt" ] || rm -f "$O/system-errors.txt"
for f in "$R"/histo-*.txt; do [ -f "$f" ] && head -45 "$f" > "$O/$(basename "$f" .txt).top45.txt"; done
[ -f "$R/threads-last.txt" ] && { head -1 "$R/threads-last.txt"; awk '/^"/{p=($0 ~ /Native-Transport-Requests/); c=0} p && c<40 {print; c++}' "$R/threads-last.txt" | head -400; } > "$O/threads-last-ntr.txt"
ls -la "$R" | grep -i 'hprof\|hs_err' > "$O/hprof.ls" || rm -f "$O/hprof.ls"
rm -f "$R"/*.hprof
python3 -I "$H/verdict.py" run "$O" > "$O/verdict.json" 2>&1; cat "$O/verdict.json"
rm -rf "$ROOT/node"
log "END $L $(cat "$R/outcome")"
