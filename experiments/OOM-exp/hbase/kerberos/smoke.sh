#!/usr/bin/env bash
# Smoke test of the running kit (start-kdc.sh, start-hbase.sh first). No large frames, no memory readings.
# (a) hbase (superuser, kinit'd) creates table kitsmoke and grants RW to victim; (b) victim (kinit'd) Put/Get;
# (c) alice (kinit'd, no grant) Put -> AccessDeniedException; (d) a client with SIMPLE auth is refused;
# (e) raw sockets without credentials: preamble with auth 81 (GSSAPI) / 82 (DIGEST) + one 16-byte junk SASL frame
#     -> SASL error reply and close; auth 80 (SIMPLE) -> refused at the preamble; (f) RS log lines for (e).
set -uo pipefail
. "$(dirname "$0")/kit-env.sh"
mkdir -p "$KR/smoke"; LOG=$KR/smoke/smoke-$(date -u +%Y%m%d-%H%M%S).log
exec > >(tee -a "$LOG") 2>&1
echo "== $(ts) smoke on $FQDN, KDC port $(cat "$KR/kdc/port"), RS pid $(cat "$RS_PID")"
javac -nowarn -d "$KR/classes" -cp "$(kitcp)" "$KIT/KitClient.java" || exit 1
LOGP="-Dlog4j2.configurationFile=$HB/conf/log4j2.properties -Dhbase.root.logger=WARN,console"
run() { java -Xmx512m $KRBOPT $LOGP -cp "$(kitcp)" KitClient "$@" 2>&1 | grep -E '^(LOGIN|SETUP|PUTGET|FAILED|SIMPLE|CONNECTED|unknown)' ; }
echo "-- (a) setup as hbase"; KRB5CCNAME=$("$KIT/kinit-as.sh" hbase) run setup kitsmoke victim
echo "-- (b) victim put/get"; KRB5CCNAME=$("$KIT/kinit-as.sh" victim) run putget kitsmoke
echo "-- (b2) victim put/get again (second connection)"; KRB5CCNAME=$(cc victim) run putget kitsmoke
echo "-- (c) alice (no grant) put/get"; KRB5CCNAME=$("$KIT/kinit-as.sh" alice) run putget kitsmoke
echo "-- (c2) no ticket at all (KRB5CCNAME -> missing file)"; KRB5CCNAME=$KR/ccache/none run putget kitsmoke
echo "-- (d) SIMPLE client as victim"; run simple kitsmoke victim
T0=$(date -u +%Y-%m-%dT%H:%M:%S)
echo "-- (e) raw sockets, no credentials"
for au in 81 82; do python3 -I "$KIT/raw_sasl_probe.py" --host "$FQDN" --auth $au --token-len 16 --wait 5; done
python3 -I "$KIT/raw_sasl_probe.py" --host "$FQDN" --auth 80 --token-len 0 --wait 5
python3 -I "$KIT/raw_sasl_probe.py" --host "$FQDN" --auth 81 --token-len 0 --wait 3
sleep 1
echo "-- (f) RS log since $T0 (SASL / auth lines)"
grep -h -E "SASL|Sasl|sasl|Authentication is required|AUTH_FAILED|authentication" "$RD"/logs/hbase-*-regionserver-*.log | awk -v t="$T0" '$1 >= t' | cut -c1-330 | head -20
grep -h -E "Auth|auth" "$RD"/logs/SecurityAuth.audit 2>/dev/null | tail -5 | cut -c1-250
echo "-- RS still up: $(kill -0 "$(cat "$RS_PID")" 2>/dev/null && echo yes || echo NO); authenticationFailures: $(curl -s -m 5 "http://$FQDN:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC" | python3 -c 'import json,sys; b=json.load(sys.stdin)["beans"][0]; print({k:b[k] for k in b if k.startswith("authentication")})')"
echo "== $(ts) smoke done; log $LOG"
