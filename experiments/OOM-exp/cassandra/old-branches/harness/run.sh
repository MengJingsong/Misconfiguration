#!/usr/bin/env bash
# One lifetime (old-branches): fresh distribution copy of $VER + 2-line auth yaml, start, record flags/diffs/checks,
# samplers + victim probe, 30-s baseline, attacker, window, collection, stop, cleanup.
#   VER=<4.0.21|4.1.12> run.sh <run-name> <u2|u2ctl|b9|pilot>
# Parameters per README design §4-§5. PILOT is not counted (sizing + harness shakedown).
set -uo pipefail
H=$(cd "$(dirname "$0")" && pwd)
NAME=$1 KIND=$2; VER=${VER:?VER unset}; export VER
ROOT=/mydata/jingsong-oom/old-branches; NODE=$ROOT/node; R=$ROOT/runs/$VER/$NAME; SUM=$ROOT/runs/summary.txt
JH=$("$H/ctl.sh" jh); export PATH="$JH/bin:$PATH"
# Connection counts (frozen in the design, §4): ceil(1.5 x D / frame) with D the pilot-resolved direct limit, cap 1,120.
case "$VER" in
  4.0.21) U2K=${U2K_OVERRIDE:-749}; B9N=${B9N_OVERRIDE:-749} ;;
  4.1.12) U2K=${U2K_OVERRIDE:-749}; B9N=${B9N_OVERRIDE:-749} ;;
esac
mkdir -p "$ROOT/runs/$VER"; rm -rf "$R"; mkdir -p "$R"
now(){ date +%s%3N; }
ev(){ echo "$(now) $*" >> "$R/events.txt"; }
pre_fail(){ echo "$VER/$NAME: PREFLIGHT FAIL $1" | tee -a "$SUM"; touch "$ROOT/STOP"; exit 1; }
pgrep -f CassandraDaemon >/dev/null && pre_fail "another CassandraDaemon running"
pgrep -f "prelogin_stall_client|v4_frames_client" >/dev/null && pre_fail "a client is still running"
free_kb=$(df -k --output=avail /mydata | tail -1); [ "$free_kb" -ge $((100*1024*1024)) ] || pre_fail "/mydata free ${free_kb}KB < 100GiB"
mav=$(awk '/^MemAvailable:/{print $2}' /proc/meminfo); [ "$mav" -ge $((150*1024*1024)) ] || pre_fail "MemAvailable ${mav}KB < 150GiB"
case "$KIND" in
  u2)    CAP=900; CLI=(python3 "$H/prelogin_stall_client.py" partial 127.0.0.1 9042 "$U2K" 16777207 10 60) ;;
  u2ctl) CAP=300; CLI=(python3 "$H/prelogin_stall_client.py" partial 127.0.0.1 9042 50 16777207 10 60) ;;
  b9)    CAP=900; CLI=(python3 "$H/v4_frames_client.py" half --mode exec --conns "$B9N" --per-src 8 --senders 32 --hold 120 --host 127.0.0.1 --out "$R") ;;
  pilot) CAP=200; CLI=(bash -c "python3 '$H/v4_frames_client.py' probe --host 127.0.0.1 --out '$R'; echo ==== U2-shake; python3 '$H/prelogin_stall_client.py' partial 127.0.0.1 9042 8 16777207 10 15; echo ==== B9-shake; python3 '$H/v4_frames_client.py' half --mode exec --conns 8 --per-src 8 --senders 8 --hold 20 --complete --host 127.0.0.1 --out '$R'") ;;
  *) echo "bad kind"; exit 2 ;;
esac
[[ "${CLI[*]}" == *__* ]] && pre_fail "connection counts not frozen yet"
echo "name=$NAME ver=$VER kind=$KIND cap_s=$CAP jdk=$JH client: ${CLI[*]}" > "$R/args.txt"
ev "preflight ok free_kb=$free_kb memavail_kb=$mav loadavg=$(cut -d' ' -f1-3 /proc/loadavg)"
"$H/ctl.sh" gen > "$R/ctl.log" 2>&1 || { echo "$VER/$NAME: GEN FAIL" | tee -a "$SUM"; exit 1; }
"$H/ctl.sh" start >> "$R/ctl.log" 2>&1
up=0; for _ in $(seq 120); do grep -q "Starting listening for CQL clients" $NODE/logs/system.log 2>/dev/null && { up=1; break; }; sleep 2; done
VPID=$("$H/ctl.sh" pid); CG=$("$H/ctl.sh" cg)
if [ $up != 1 ] || [ -z "$VPID" ]; then echo "$VER/$NAME: START FAIL" | tee -a "$SUM"; cp -p $NODE/logs/system.log $NODE/logs/launch.log "$R/" 2>/dev/null; "$H/ctl.sh" stop; touch "$ROOT/STOP"; exit 1; fi
ev "listening vpid=$VPID cg=$CG"
grep -m1 "Starting listening for CQL clients" $NODE/logs/system.log > "$R/V-listening.txt"
cp $NODE/yaml.diff "$R/V-yaml.diff"; cp $NODE/env.diff "$R/V-env.diff"; cp $NODE/logs/launch-env.txt "$R/V-launch-env.txt" 2>/dev/null
jcmd $VPID VM.flags > "$R/V-vmflags-raw.txt" 2>&1
jcmd $VPID VM.flags -all 2>/dev/null | grep -E "\b(MaxHeapSize|MaxNewSize|NewSize|MaxDirectMemorySize|UseG1GC|UseConcMarkSweepGC|HeapDumpOnOutOfMemoryError|AlwaysPreTouch|SurvivorRatio)\b" > "$R/V-flags.txt"
tr '\0' '\n' < /proc/$VPID/cmdline | grep -E "OnOutOfMemoryError|HeapDump|^-Xm[sxn]|MaxDirect|maxOrder|io.netty|Use.*GC" > "$R/V-cmdline-oom.txt"
tr '\0' '\n' < /proc/$VPID/cmdline > "$R/V-cmdline-full.txt"
jcmd $VPID VM.version > "$R/V-jvm-version.txt" 2>&1
grep -m1 "Node configuration" $NODE/logs/system.log | grep -oE "(^|[ ;[])(native_transport_[a-z_]*|client_error_reporting_exclusions|authenticator|authorizer|role_manager)=[^;]*" | sed -E "s/^[ ;[]//" > "$R/V-config.txt"
echo "cores=$(nproc) mem_total_kb=$(awk '/MemTotal/{print $2}' /proc/meminfo) kernel=$(uname -r)" > "$R/V-node.txt"
# wait for the default superuser (created by the shipped PasswordAuthenticator setup after a delay), then the checks
for i in $(seq 40); do python3 "$H/v4_preauth_probe.py" 127.0.0.1 9042 --user cassandra --password cassandra > "$R/V-checks.txt" 2>&1; grep -q "P6 .*AUTH_SUCCESS" "$R/V-checks.txt" && break; sleep 3; done
ev "checks done login_ok=$(grep -c 'P6 .*AUTH_SUCCESS' $R/V-checks.txt)"
STOPF=$R/stop.flag
java -cp "$ROOT/harness-bin" Sample 7199 1000 "$R" > "$R/sampler.err" 2>&1 & SMP=$!
( echo "epoch_ms,rss_anon_kb,mem_current,oom_kill"
  while kill -0 $VPID 2>/dev/null; do
    echo "$(now),$(awk '/^RssAnon:/{print $2}' /proc/$VPID/status 2>/dev/null),$(cat $CG/memory.current 2>/dev/null),$(awk '/^oom_kill /{print $2}' $CG/memory.events 2>/dev/null)"; sleep 1
  done ) > "$R/cg.csv" 2>/dev/null & CGP=$!
( echo "epoch_ms,srv_conns,srv_sendq_sum,srv_recvq_sum"
  while kill -0 $VPID 2>/dev/null; do
    echo "$(now),$(ss -tnH state established '( sport = :9042 )' 2>/dev/null | awk '{n++; r+=$1; s+=$2} END {printf "%d,%d,%d", n, s, r}')"; sleep 2
  done ) > "$R/ss.csv" 2>/dev/null & SSP=$!
python3 "$H/probe.py" 127.0.0.1 9042 "$STOPF" 1 5 > "$R/probe.csv" 2> "$R/probe.err" & PRP=$!
ev "baseline start"; sleep 30
( ulimit -n 100000; exec "${CLI[@]}" ) > "$R/client.out" 2> "$R/client.err" & LDP=$!
ATT=$(now); ev "ATTACK_START"
END=$(( ATT + CAP*1000 )); oom=0; dead=0; cdone=0
while [ "$(now)" -lt "$END" ]; do
  if [ $oom = 0 ] && [ "$(cat $NODE/logs/system.log $NODE/logs/launch.log 2>/dev/null | grep -vE "JVM Arguments|CompileCommand|CompilerOracle|Classpath|OnOutOfMemoryError" | grep -cE "OutOfMemoryError|OutOfDirectMemoryError")" -gt 0 ]; then
    oom=1; ev "OOM line seen"
    ss -tmn '( sport = :9042 )' > "$R/ss-at-oom.txt" 2>&1
    N=$(( $(now) + 600000 )); [ $N -lt $END ] && END=$N
  fi
  if [ $dead = 0 ] && ! kill -0 $VPID 2>/dev/null; then
    dead=1; ev "V process gone"; N=$(( $(now) + 30000 )); [ $N -lt $END ] && END=$N
  fi
  if [ $cdone = 0 ] && ! kill -0 $LDP 2>/dev/null; then
    cdone=1; ev "client exited"
    if [ $oom = 0 ]; then N=$(( $(now) + 15000 )); [ $N -lt $END ] && END=$N; fi
  fi
  sleep 1
done
ev "window end oom=$oom dead=$dead client_done=$cdone"
touch "$STOPF"; sleep 3
pkill -P $LDP 2>/dev/null; kill $LDP $PRP 2>/dev/null; sleep 1; pkill -9 -P $LDP 2>/dev/null; kill -9 $LDP $PRP 2>/dev/null; wait $LDP $PRP 2>/dev/null
kill $SMP 2>/dev/null; wait $SMP 2>/dev/null
if kill -0 $VPID 2>/dev/null; then st=alive; else st=DEAD; fi
ev "V state at window end: $st"
"$H/ctl.sh" stop > "$R/stop.log" 2>&1
kill $CGP $SSP 2>/dev/null; wait $CGP $SSP 2>/dev/null
mkdir -p "$R/V-logs"; cp -p $NODE/logs/system.log $NODE/logs/launch.log "$R/V-logs/" 2>/dev/null
cp -p $NODE/logs/debug.log "$R/V-logs/" 2>/dev/null; cp -p $NODE/logs/gc.log* "$R/V-logs/" 2>/dev/null; cp -p $NODE/hs_err* $NODE/logs/hs_err* "$R/V-logs/" 2>/dev/null
find $NODE -name "*.hprof" -printf "%s %p\n" > "$R/hprof.txt" 2>/dev/null
find $NODE -name "*.hprof" -delete 2>/dev/null
# Amendment A1: first-OOM excerpt from the console appender (launch.log, complete); system.log rolls over and is partial
grep -m1 -B3 -A40 -E "OutOfMemoryError|OutOfDirectMemoryError" <(grep -vE "JVM Arguments|CompileCommand|CompilerOracle|Classpath|OnOutOfMemoryError=" "$R/V-logs/launch.log") > "$R/first-oom.txt" 2>/dev/null
grep -nE "Force heap space|kill -9|Executing|^java.lang.OutOfMemoryError|Dumping heap|Heap dump file created|JVMStabilityInspector" "$R/V-logs/launch.log" | grep -v "JVM Arguments\|CompilerOracle" | head -20 > "$R/launch-oom-lines.txt" 2>/dev/null
ls -la $NODE/logs/ > "$R/node-logs-ls.txt" 2>/dev/null
line=$(python3 "$H/summarize.py" "$R" "$KIND" 2>&1 | tail -1)
line="$VER/$NAME kind=$KIND V=$st | $line"
echo "$line" > "$R/outcome.txt"; echo "$line" >> "$SUM"; echo "$line"
gzip -f "$R"/V-logs/debug.log "$R"/V-logs/gc.log* "$R/samples.csv" 2>/dev/null; gzip -1 -f "$R"/V-logs/launch.log "$R"/V-logs/system.log 2>/dev/null
rm -rf $NODE
