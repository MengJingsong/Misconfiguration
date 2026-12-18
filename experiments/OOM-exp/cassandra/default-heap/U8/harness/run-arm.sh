#!/usr/bin/env bash
# U8 A11 (default heap): one clean lifetime on pc99 (victim + client on the same node, loopback). Adapted from stage 2's
# run-arm.sh (harness/stage2-orig/run-arm.sh) by way of A17 U17's run-arm.sh. Changes, all frozen in DESIGN.md §3/§5:
#  - ROOT /mydata/jingsong-oom/a11-U8; heap "default" (victim-ctl.sh leaves MAX_HEAP_SIZE etc. unset)
#  - budget gate: outcome "INVALID budget" unless VM.flags show MaxHeapSize=33285996544 and
#    MaxDirectMemorySize=16642998272 (only when heap=default)
#  - time-bounded load: R = 1000000 rounds in the counted arms (never reached); stop at victim death or CAP s
#    (default 1800) from the first request; stage 2's watch rule kept (client gone while the victim lives -> keep
#    watching to the cap or death)
#  - after an OOM banner the harness takes no more jcmd readings and waits (up to 2,400 s) for the shipped heap dump and
#    the shipped kill -9; the dump's thread stacks are read with stage 2's hprofstacks.py, its size recorded, then it
#    is deleted (no full-dump histogram: V5's histogram is the last jcmd one before the banner)
#  - baseline: one GC.class_histogram (live, forced GC) after the 30 s idle and before the client
#  - histograms in flight: GC.class_histogram -all (no forced GC) when JMX heap used first >= 85 %, then every 120 s
#    while alive and no banner, and one at the cap if alive
#  - Thread.print every 10 s: NTR threads in VectorType.toJSONString / split (victim-ctl.sh threads)
#  - measure-lib jvm.py proc at load start and at the stop (if alive); OOM banner poll every 2 s (fixed string)
#   run-arm.sh <label> A <heap|default> <json|plain> <N> <R> [D=16000000]   env CAP=<s>
set -uo pipefail
L=$1 ARM=$2 HEAP=$3 MODE=$4 N=$5 RR=$6 D=${7:-16000000}
CAP=${CAP:-1800}
ROOT=/mydata/jingsong-oom/a11-U8; H=$ROOT/harness; R=$ROOT/runs/$L; O=$ROOT/out/$L
LIB=$ROOT/measure-lib
J=$ROOT/tree/build/lib/jars
CCP="$ROOT/cls:$J/cassandra-driver-core-3.12.1-shaded.jar:$J/guava-32.0.1-jre.jar:$J/metrics-core-4.2.28.jar:$ROOT/tree/lib/*"
V="bash $H/victim-ctl.sh"
log(){ echo "[$(TZ=America/New_York date '+%F %T %Z')] $*"; }
CLS='[B [Ljava.lang.Object; java.nio.HeapByteBuffer java.lang.String'
hsum(){ awk -v cls="$CLS" 'BEGIN{n=split(cls,a," "); for(i=1;i<=n;i++) want[a[i]]=1} ($4 in want){printf "%s=%s/%s;", $4, $2, $3} $1=="Total"{printf "Total=%s/%s", $2, $3}' "$1"; }
log "ARM $L arm=$ARM heap=$HEAP mode=$MODE N=$N R=$RR D=$D CAP=$CAP"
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
  java -Xmx1g -cp "$CCP" U8Client load 127.0.0.1 $D > "$R/load.out" 2>&1; tail -2 "$R/load.out"
  timeout 300 $ROOT/tree/bin/nodetool -h 127.0.0.1 flush u8 >> "$R/load.out" 2>&1; log "flushed"
  java -Xmx1g -cp "$CCP" U8Client verify 127.0.0.1 >> "$R/load.out" 2>&1; tail -1 "$R/load.out"
  grep -q "verify len=$D" "$R/load.out" || { log "verify failed"; echo "INVALID load/verify" > "$R/outcome"; }
fi
dead=0; banner=0; el=0
if [ ! -f "$R/outcome" ]; then
sleep 30
$V read "$L" base | cut -c1-240
$V hist "$L" base; echo "hist,base,$(date +%s%3N),el=-1,$(hsum "$R/histo-base.txt")" | tee -a "$R/histsum.csv" | cut -c1-200
VP=$($V pid "$L")
python3 -I "$LIB/jvm.py" proc "$VP" > "$R/proc-start.json" 2>&1
( cd "$R" && setsid nohup java -Xmx8g -XX:MaxDirectMemorySize=8g -cp "$CCP" U8Client run 127.0.0.1 "$MODE" "$N" "$RR" > client.csv 2> client.err < /dev/null & )
sleep 1; CP=$(pgrep -f "U8Client run 127.0.0.1 $MODE $N $RR" | head -1); echo "$CP" > "$R/client.pid"
t0=$(date +%s); echo "$t0" > "$R/load.t0"
log "client pid $CP; load start $t0"
lastread=-10; lastthr=-10; big=0; lasthist=0; m600=0; m1200=0
while true; do
  el=$(( $(date +%s) - t0 ))
  if [ $banner = 0 ] && grep -q -F 'java.lang.OutOfMemoryError' "$R/stdout.log" 2>/dev/null; then banner=1; echo "$el $(date +%s)" > "$R/oom.banner"; log "OOM banner at +${el}s"; fi
  if [ "$($V alive "$L")" != ALIVE ]; then log "VICTIM DEAD at +${el}s"; dead=1; echo "$el $(date +%s)" > "$R/death"; break; fi
  if [ $m600 = 0 ] && [ $el -ge 600 ]; then m600=1; echo "alive_at_600 el=$el banner=$banner" > "$R/mark600"; fi
  if [ $m1200 = 0 ] && [ $el -ge 1200 ]; then m1200=1; echo "alive_at_1200 el=$el banner=$banner" > "$R/mark1200"; fi
  if ! kill -0 "$CP" 2>/dev/null && [ ! -f "$R/watch.flag" ]; then log "client ended ($(grep -o 'down=[a-z]*' "$R/client.csv" 2>/dev/null)); watching victim to the cap"; touch "$R/watch.flag"; fi
  if [ $banner = 1 ]; then
    # OOM thrown: the shipped heap dump is being written, then the shipped kill -9; only wait for death
    [ $el -ge $(( CAP + 2400 )) ] && { log "banner but alive at cap+2400 s"; break; }
    sleep 2; continue
  fi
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
    elif [ $(( el - lasthist )) -ge 120 ]; then
      lasthist=$el; log "periodic histogram at +${el}s"; $V hist "$L" "p$el" -all
      echo "hist,p$el,$(date +%s%3N),el=$el,$(hsum "$R/histo-p$el.txt")" | tee -a "$R/histsum.csv" | cut -c1-200
    fi
  fi
  sleep 2
done
if [ $dead = 0 ] && [ $banner = 0 ] && [ "$($V alive "$L")" = ALIVE ]; then
  log "alive at stop: final histogram"; $V hist "$L" "end" -all
  echo "hist,end,$(date +%s%3N),el=$el,$(hsum "$R/histo-end.txt")" | tee -a "$R/histsum.csv" | cut -c1-200
  $V threads "$L" "end" > /dev/null
  python3 -I "$LIB/jvm.py" proc "$VP" > "$R/proc-end.json" 2>&1
  $V read "$L" end | cut -c1-200
fi
for i in $(seq 1 30); do kill -0 "$CP" 2>/dev/null || break; sleep 1; done
kill "$CP" 2>/dev/null; sleep 1; kill -9 "$CP" 2>/dev/null
grep SUMMARY "$R/client.csv"; tail -3 "$R/client.err"
fi
log "OOM/GC check"; $V oom "$L" > "$R/oom-check.txt" 2>&1; head -40 "$R/oom-check.txt"
$V stop "$L"
oomtype=$(grep -h -o -m1 -F "java.lang.OutOfMemoryError: Java heap space" "$R/logs/system.log" "$R/stdout.log" 2>/dev/null | head -1)
[ -z "$oomtype" ] && oomtype=$(grep -h -o -m1 "java\.lang\.OutOfMemoryError: [A-Za-z ]*" "$R/logs/system.log" "$R/stdout.log" 2>/dev/null | head -1)
done_n=$(grep -cE '^[0-9]{13},[0-9]{13},[0-9]+,[0-9]+,[0-9]+,$' "$R/client.csv" 2>/dev/null)
err_n=$(grep -cE '^[0-9]{13},[0-9]{13},[0-9]+,[0-9]+,-?[0-9]+,.+' "$R/client.csv" 2>/dev/null)
lens=$(grep -E '^[0-9]{13},' "$R/client.csv" 2>/dev/null | cut -d, -f5 | sort | uniq -c | tr '\n' ' ')
if [ -f "$R/outcome" ]; then :
elif [ $dead = 1 ] && [ -n "$oomtype" ]; then echo "OOM type=\"$oomtype\" at+${el}s completed=$done_n errors=$err_n lens=[$lens]" > "$R/outcome"
elif [ $dead = 1 ]; then echo "DEAD-noOOM at+${el}s completed=$done_n (scope: $(tr '\n' ' ' < $R/memory.events.last 2>/dev/null))" > "$R/outcome"
elif [ "${err_n:-0}" -gt 0 ]; then echo "ALIVE-noOOM (requests failed) completed=$done_n errors=$err_n lens=[$lens] wall=${el}s" > "$R/outcome"
else echo "SURVIVED completed=$done_n errors=$err_n lens=[$lens] wall=${el}s" > "$R/outcome"; fi
cat "$R/outcome"
mkdir -p "$O"; rm -f "$O"/*
cp "$R"/{readings.csv,yaml.diff,run.meta,vm.flags,outcome,oom-check.txt,load.out,histsum.csv,threads.csv,load.t0,oom.banner,death,mark600,mark1200,proc-start.json,proc-end.json,drain.out} "$O"/ 2>/dev/null
cp "$R/memory.events.last" "$O/memory.events" 2>/dev/null
{ grep -E '^(start_ms|[0-9]{13},|SUMMARY)' "$R/client.csv" | head -2000; echo "# client lines: $(grep -cE '^[0-9]{13},' "$R/client.csv" 2>/dev/null) completed=$done_n errors=$err_n"; grep SUMMARY "$R/client.csv"; } > "$O/client-excerpt.csv" 2>/dev/null
awk 'NR==1 || NR%10==0' "$R/samples.csv" > "$O/samples-every10s.csv" 2>/dev/null
tail -20 "$R/client.err" > "$O/client.err.tail" 2>/dev/null; [ -s "$O/client.err.tail" ] || rm -f "$O/client.err.tail"
grep -h -m3 -B2 -A30 -F 'java.lang.OutOfMemoryError: ' "$R/logs/system.log" "$R/stdout.log" 2>/dev/null | grep -v '^CompileCommand' | head -150 > "$O/oom-excerpt.txt"; [ -s "$O/oom-excerpt.txt" ] || rm -f "$O/oom-excerpt.txt"
grep -h -F 'Requested array size exceeds VM limit' "$R/logs/system.log" "$R/stdout.log" 2>/dev/null | head -5 > "$O/vmlimit.txt"; [ -s "$O/vmlimit.txt" ] || rm -f "$O/vmlimit.txt"
grep -h 'db.marshal.VectorType ' "$R/classload.log" 2>/dev/null | head -3 > "$O/classload-vectortype.txt"
grep -h -E 'Pause (Full|Young|Remark).*ms$' "$R"/gc.log* 2>/dev/null | tail -40 > "$O/gc-pauses-tail.txt"
grep -h -E 'Pause Full.*ms$' "$R"/gc.log* 2>/dev/null > "$R/gc-full.txt"; awk 'NR%5==1' "$R/gc-full.txt" > "$O/gc-full-every5.txt"
python3 "$H/gcwin.py" "$R" > "$O/gcwin.txt" 2>&1
python3 -I "$H/gctrend.py" "$R" > "$O/gctrend.txt" 2>&1
grep -i -m12 'exception\|error\|too big\|Dropped\|timeout' "$R/logs/system.log" 2>/dev/null | grep -v 'OutOfMemoryError: ' | cut -c1-400 > "$O/system-errors.txt"; [ -s "$O/system-errors.txt" ] || rm -f "$O/system-errors.txt"
for f in "$R"/histo-*.txt; do [ -f "$f" ] && head -45 "$f" > "$O/$(basename "$f" .txt).top45.txt"; done
[ -f "$R/threads-last.txt" ] && { head -1 "$R/threads-last.txt"; awk '/^"/{p=($0 ~ /Native-Transport-Requests/); c=0} p && c<30 {print; c++}' "$R/threads-last.txt" | head -600; } > "$O/threads-last-ntr.txt"
ls -la "$R" | grep -i 'hprof\|hs_err' > "$O/hprof.ls" || rm -f "$O/hprof.ls"
for hp in "$R"/*.hprof; do
  [ -f "$hp" ] || continue
  log "dump $(stat -c %s "$hp") B: thread stacks"
  timeout 1800 python3 -I "$H/hprofstacks.py" "$hp" VectorType > "$O/hprofstacks.txt" 2>&1
  timeout 600 python3 -I "$H/hprofstacks.py" "$hp" OutOfMemoryError > "$O/hprofstacks-oom.txt" 2>&1
  echo "$(basename "$hp") $(stat -c %s "$hp") deleted $(date -u +%FT%TZ)" >> "$O/hprof.deleted"; rm -f "$hp"
done
python3 -I "$H/verdict.py" run "$O" > "$O/verdict.json" 2>&1; cat "$O/verdict.json"
rm -rf "$ROOT/node"
log "END $L $(cat "$R/outcome")"
