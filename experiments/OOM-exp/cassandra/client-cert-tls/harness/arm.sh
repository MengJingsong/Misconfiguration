#!/usr/bin/env bash
# One counted lifetime: fresh node (shipped distribution + TLS/auth yaml, template data with role `probe`), checks,
# samplers, probe, 30-s baseline, attacker, window, collection, stop, cleanup.
#   arm.sh <run-name> <b13|u2> <cn|nc>
# cn = CERT-NOROLE (attacker cert, no role), nc = NOCERT (no client certificate). Parameters per README design §5.
set -uo pipefail
H=$(cd "$(dirname "$0")" && pwd)
NAME=$1 CASE=$2 ARM=$3
ROOT=/mydata/jingsong-oom/client-cert-tls; NODE=$ROOT/node; PKI=$ROOT/pki; R=$ROOT/runs/$NAME; SUM=$ROOT/runs/summary.txt
export CASSANDRA_HOME=$ROOT/base/apache-cassandra-5.0.9
mkdir -p "$ROOT/runs"; rm -rf "$R"; mkdir -p "$R"
now(){ date +%s%3N; }
ev(){ echo "$(now) $*" >> "$R/events.txt"; }
pre_fail(){ echo "$NAME: PREFLIGHT FAIL $1" | tee -a "$SUM"; touch "$ROOT/STOP"; exit 1; }
pgrep -f CassandraDaemon >/dev/null && pre_fail "another CassandraDaemon running"
free_kb=$(df -k --output=avail /mydata | tail -1); [ "$free_kb" -ge $((100*1024*1024)) ] || pre_fail "/mydata free ${free_kb}KB < 100GiB"
mav=$(awk '/^MemAvailable:/{print $2}' /proc/meminfo); [ "$mav" -ge $((150*1024*1024)) ] || pre_fail "MemAvailable ${mav}KB < 150GiB"
[ -d $ROOT/tmpl/data ] || pre_fail "no template"
case "$CASE-$ARM" in
  b13-cn) CAP=4650; CLI=(python3 "$H/b13_tls_client.py" --ca $PKI/ca.pem --cert $PKI/attacker.pem --key $PKI/attacker.key
                       --conns 16 --per-conn 18600000 --per-wave 6000 --period 1 --duration 4650 --stop-file "$R/stop.flag") ;;
  b13-nc) CAP=620;  CLI=(python3 "$H/b13_tls_client.py" --ca $PKI/ca.pem --nocert-loop
                       --conns 16 --per-wave 6000 --period 1 --duration 600 --stop-file "$R/stop.flag") ;;
  u2-cn)  CAP=1800; CLI=(python3 "$H/u2_tls_client.py" $PKI/ca.pem $PKI/attacker.pem $PKI/attacker.key 127.0.0.1 9042 1120 16777207 10 60) ;;
  u2-nc)  CAP=1800; CLI=(python3 "$H/u2_tls_client.py" $PKI/ca.pem - - 127.0.0.1 9042 1120 16777207 10 60) ;;
  *) echo "bad case/arm"; exit 2 ;;
esac
if [ "${SHAKE:-0}" = 1 ]; then   # pre-freeze harness shakedown only (not counted): same paths, tiny load
  case "$CASE-$ARM" in
    b13-cn) CAP=40; CLI=(python3 "$H/b13_tls_client.py" --ca $PKI/ca.pem --cert $PKI/attacker.pem --key $PKI/attacker.key
                       --conns 16 --per-conn 100000 --per-wave 600 --period 1 --duration 20 --stop-file "$R/stop.flag") ;;
    b13-nc) CAP=40; CLI=(python3 "$H/b13_tls_client.py" --ca $PKI/ca.pem --nocert-loop --conns 16 --per-wave 6000 --period 1 --duration 15 --stop-file "$R/stop.flag") ;;
    u2-cn)  CAP=120; CLI=(python3 "$H/u2_tls_client.py" $PKI/ca.pem $PKI/attacker.pem $PKI/attacker.key 127.0.0.1 9042 8 16777207 10 15) ;;
    u2-nc)  CAP=120; CLI=(python3 "$H/u2_tls_client.py" $PKI/ca.pem - - 127.0.0.1 9042 30 16777207 10 15) ;;
  esac
fi
echo "name=$NAME case=$CASE arm=$ARM cap_s=$CAP client: ${CLI[*]}" > "$R/args.txt"
ev "preflight ok free_kb=$free_kb memavail_kb=$mav loadavg=$(cut -d' ' -f1-3 /proc/loadavg)"
"$H/ctl.sh" gen > "$R/ctl.log" 2>&1 || { echo "$NAME: GEN FAIL" | tee -a "$SUM"; exit 1; }
cp -a $ROOT/tmpl/data/. $NODE/data/
"$H/ctl.sh" start >> "$R/ctl.log" 2>&1
up=0; for _ in $(seq 120); do grep -q "Starting listening for CQL clients" $NODE/logs/system.log 2>/dev/null && { up=1; break; }; sleep 2; done
VPID=$("$H/ctl.sh" pid); CG=$("$H/ctl.sh" cg)
if [ $up != 1 ] || [ -z "$VPID" ]; then echo "$NAME: START FAIL" | tee -a "$SUM"; "$H/ctl.sh" stop; touch "$ROOT/STOP"; exit 1; fi
ev "listening vpid=$VPID cg=$CG"
grep -m1 "Starting listening for CQL clients" $NODE/logs/system.log > "$R/V-listening.txt"
cp $NODE/yaml.diff "$R/V-yaml.diff"; cp $NODE/env.diff "$R/V-env.diff"; cp $NODE/logs/launch-env.txt "$R/V-launch-env.txt" 2>/dev/null
jcmd $VPID VM.flags 2>/dev/null | tr ' ' '\n' | grep -E "MaxHeapSize|MaxDirectMemorySize|UseG1GC|HeapDumpOnOutOfMemoryError|AlwaysPreTouch" > "$R/V-flags.txt"
tr '\0' '\n' < /proc/$VPID/cmdline | grep -E "OnOutOfMemoryError|HeapDump|^-Xm[sx]|MaxDirect" > "$R/V-cmdline-oom.txt"
grep -o "[^ ]*netty_tcnative[^ ]*" /proc/$VPID/maps | sort -u > "$R/V-tcnative-loaded.txt"
echo "cores=$(nproc) mem_total_kb=$(awk '/MemTotal/{print $2}' /proc/meminfo) kernel=$(uname -r) java=$(java -version 2>&1 | head -1)" > "$R/V-node.txt"
python3 "$H/checks.py" "$PKI" 127.0.0.1 9042 > "$R/V-checks.txt" 2>&1
ev "checks done"
STOPF=$R/stop.flag
java -cp "$H" TlsSample 7199 1000 "$R" > "$R/sampler.err" 2>&1 & SMP=$!
( echo "epoch_ms,rss_anon_kb,mem_current,oom_kill"
  while kill -0 $VPID 2>/dev/null; do
    echo "$(now),$(awk '/^RssAnon:/{print $2}' /proc/$VPID/status 2>/dev/null),$(cat $CG/memory.current 2>/dev/null),$(awk '/^oom_kill /{print $2}' $CG/memory.events 2>/dev/null)"; sleep 1
  done ) > "$R/cg.csv" 2>/dev/null & CGP=$!
( echo "epoch_ms,srv_conns,srv_sendq_sum,srv_recvq_sum"
  while kill -0 $VPID 2>/dev/null; do
    echo "$(now),$(ss -tnH state established '( sport = :9042 )' 2>/dev/null | awk '{n++; r+=$1; s+=$2} END {printf "%d,%d,%d", n, s, r}')"; sleep 2
  done ) > "$R/ss.csv" 2>/dev/null & SSP=$!
python3 "$H/probe.py" 127.0.0.1 9042 $PKI/ca.pem $PKI/probe.pem $PKI/probe.key probe "$(cat $PKI/probe-password)" "$STOPF" 1 5 > "$R/probe.csv" 2> "$R/probe.err" & PRP=$!
ev "baseline start"; sleep 30
( ulimit -n 100000; exec "${CLI[@]}" ) > "$R/client.out" 2> "$R/client.err" & LDP=$!
ATT=$(now); ev "ATTACK_START"
END=$(( ATT + CAP*1000 )); oom=0; dead=0; cdone=0
while [ "$(now)" -lt "$END" ]; do
  if [ $oom = 0 ] && [ "$(cat $NODE/logs/system.log $NODE/logs/launch.log 2>/dev/null | grep -vE "JVM Arguments|CompileCommand|Classpath" | grep -cE "OutOfMemoryError|OutOfDirectMemoryError")" -gt 0 ]; then
    oom=1; ev "OOM line seen"
    timeout 120 jcmd $VPID GC.class_histogram > "$R/hist-at-oom.txt" 2>&1 &
    ss -tmn '( sport = :9042 )' > "$R/ss-at-oom.txt" 2>&1
    N=$(( $(now) + 1200000 )); [ $N -lt $END ] && END=$N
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
ss -tmn '( sport = :9042 )' > "$R/ss-at-end.txt" 2>&1
touch "$STOPF"; sleep 3
kill $LDP $PRP 2>/dev/null; sleep 1; kill -9 $LDP $PRP 2>/dev/null; wait $LDP $PRP 2>/dev/null
kill $SMP 2>/dev/null; wait $SMP 2>/dev/null
if kill -0 $VPID 2>/dev/null; then st=alive; else st=DEAD; fi
ev "V state at window end: $st"
"$H/ctl.sh" stop > "$R/stop.log" 2>&1
kill $CGP $SSP 2>/dev/null; wait $CGP $SSP 2>/dev/null
mkdir -p "$R/V-logs"; cp -p $NODE/logs/system.log $NODE/logs/launch.log "$R/V-logs/" 2>/dev/null
cp -p $NODE/logs/debug.log "$R/V-logs/" 2>/dev/null; cp -p $NODE/logs/gc.log* "$R/V-logs/" 2>/dev/null; cp -p $NODE/logs/hs_err* "$R/V-logs/" 2>/dev/null
find $NODE -name "*.hprof" -printf "%s %p\n" > "$R/hprof.txt" 2>/dev/null
find $NODE -name "*.hprof" -delete 2>/dev/null
grep -vE "JVM Arguments|CompileCommand|Classpath" "$R/V-logs/system.log" | grep -m1 -B5 -A60 -E "OutOfMemoryError|OutOfDirectMemoryError" > "$R/first-oom.txt" 2>/dev/null
[ -s "$R/first-oom.txt" ] || grep -vE "JVM Arguments|CompileCommand" "$R/V-logs/launch.log" | grep -m1 -B5 -A60 -E "OutOfMemoryError|OutOfDirectMemoryError" > "$R/first-oom.txt" 2>/dev/null
grep -iE "SSLHandshake|certificate|handshake" "$R/V-logs/debug.log" | head -5 > "$R/tls-log-lines-head.txt" 2>/dev/null
grep -ciE "SSLHandshake|certificate_required|CERTIFICATE_REQUIRED|PEER_DID_NOT_RETURN_A_CERTIFICATE" "$R/V-logs/debug.log" > "$R/tls-log-lines-count.txt" 2>/dev/null
line=$(python3 "$H/summarize.py" "$R" 2>&1 | tail -1)
line="$NAME case=$CASE arm=$ARM V=$st | $line"
echo "$line" > "$R/outcome.txt"; echo "$line" >> "$SUM"; echo "$line"
gzip -f "$R"/V-logs/debug.log "$R"/V-logs/gc.log* "$R/samples.csv" 2>/dev/null
rm -rf $NODE/data $NODE/logs/*.hprof
