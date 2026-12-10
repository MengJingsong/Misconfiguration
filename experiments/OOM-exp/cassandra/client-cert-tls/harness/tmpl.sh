#!/usr/bin/env bash
# Smoke lifetime (not counted) + data template: fresh node with the TLS/auth yaml, wait for CQL, create role `probe`
# as the default superuser over TLS (admin cert), run checks.py P0-P8, a 30-s probe.py smoke, then nodetool drain,
# stop, and keep $ROOT/tmpl/data (system_auth with roles cassandra + probe). Output in $ROOT/runs/SMOKE/.
set -uo pipefail
H=$(cd "$(dirname "$0")" && pwd)
ROOT=/mydata/jingsong-oom/client-cert-tls; NODE=$ROOT/node; PKI=$ROOT/pki; R=$ROOT/runs/SMOKE
rm -rf "$R"; mkdir -p "$R"
"$H/ctl.sh" gen > "$R/ctl.log" 2>&1 || { cat "$R/ctl.log"; exit 1; }
"$H/ctl.sh" start >> "$R/ctl.log" 2>&1
up=0; for _ in $(seq 120); do grep -q "Starting listening for CQL clients" $NODE/logs/system.log 2>/dev/null && { up=1; break; }; sleep 2; done
[ $up = 1 ] || { echo START FAIL; "$H/ctl.sh" stop; exit 1; }
grep -m1 "Starting listening for CQL clients" $NODE/logs/system.log > "$R/listening.txt"
grep -iE -m5 "openssl|tcnative|SslProvider|ssl context" $NODE/logs/system.log $NODE/logs/debug.log > "$R/ssl-provider-lines.txt" 2>/dev/null
cp $NODE/yaml.diff $NODE/env.diff "$R/"
VPID=$("$H/ctl.sh" pid); jcmd $VPID VM.flags | tr ' ' '\n' | grep -E "MaxHeapSize|MaxDirectMemorySize|UseG1GC|HeapDumpOnOutOfMemoryError|AlwaysPreTouch" > "$R/V-flags.txt"
tr '\0' '\n' < /proc/$VPID/cmdline | grep -E "OnOutOfMemoryError|HeapDump|Xm[sx]|MaxDirect" > "$R/V-cmdline-oom.txt"
python3 "$H/checks.py" "$PKI" 127.0.0.1 9042 admin-setup > "$R/checks.txt" 2>&1
timeout 30 python3 "$H/probe.py" 127.0.0.1 9042 $PKI/ca.pem $PKI/probe.pem $PKI/probe.key probe "$(cat $PKI/probe-password)" "$R/nostop" 1 5 > "$R/probe-smoke.csv" 2>"$R/probe-smoke.err"
"$NODE/bin/nodetool" drain > "$R/drain.txt" 2>&1
"$H/ctl.sh" stop >> "$R/ctl.log" 2>&1
rm -rf $ROOT/tmpl; mkdir -p $ROOT/tmpl; cp -a $NODE/data $ROOT/tmpl/data
cp $NODE/logs/system.log "$R/system.log"
du -sh $ROOT/tmpl/data > "$R/tmpl-size.txt"
cat "$R/listening.txt" "$R/V-flags.txt" "$R/checks.txt"; awk -F, 'NR>1{n++; if($2=="ok")k++} END{print "probe smoke ok " k "/" n}' "$R/probe-smoke.csv"
