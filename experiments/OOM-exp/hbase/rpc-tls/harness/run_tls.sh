#!/bin/bash
# U12 RPC-TLS: one run from a clean start (README "Design" §4-§5). Adapted from the case harness run.sh (sha256
# a579abab…, heap-form path only, budget X fixed); TLS settings, the per-lifetime checks, the victim's own TLS conf and
# the TLS attacker are the additions. Runs from the node copy made by queue.sh:
#   $B/code/rpc-tls/harness (this folder), $B/code/case/harness (the case harness, unchanged), $B/code/kerberos (the kit)
# Env: RUN (e.g. S-C-1, or PILOT-...)  ARM (S-NC | S-C | P-PT | C-SC)
set -u
B=/mydata/jingsong-oom/hbase-u12-tls
RUN=${RUN:?RUN}; ARM=${ARM:?ARM}
R=$B/runs/$RUN
HS=$(cd "$(dirname "$0")" && pwd)
CH=$(cd "$HS/../../case/harness" && pwd)
KIT=$(cd "$HS/../../kerberos" && pwd)
PKI=$B/pki
export KR=$B/kit RD=$R HB=$R/hbase
export RS_HEAP=2g RS_OFFHEAP=8g          # budget X of the case (heap form)
case "$ARM" in S-NC|S-C|C-SC) MODE=STRICT ;; P-PT) MODE=SHIPPED ;; *) echo "ARM?"; exit 2 ;; esac
. "$KIT/kit-env.sh"
FQDN=$(hostname -f)
[ -e "$R" ] && { echo "run dir $R exists"; exit 2; }
mkdir -p "$R/out" "$R/s" "$R/dump"
ms() { date +%s%3N; }
note() { echo "$(ms) $(date -u +%T) $*" | tee -a "$R/run.log"; }
note "RUN=$RUN ARM=$ARM MODE=$MODE budget X (RS_HEAP=$RS_HEAP RS_OFFHEAP=$RS_OFFHEAP) host=$FQDN"
alive "$KDC_PID" || { note "ABORT: KDC not running (start-kdc.sh)"; exit 1; }
if pgrep -u "$USER" -f 'proc_(zookeeper|master|regionserver)' >/dev/null || ss -ltn | grep -qE ':(2181|160[0-3][0-9]) '; then
  note "ABORT: HBase JVM or port already up"; exit 1; fi
[ -s "$PKI/pw" ] || { note "ABORT: no PKI at $PKI (mkcerts.sh)"; exit 1; }
PW=$(cat "$PKI/pw")
SRC=/mydata/jingsong-s4-hbase/hbase-2.6.7
cp -a "$SRC" "$HB"
note "hbase-server jar sha256 $(sha256sum "$HB/lib/hbase-server-2.6.7.jar" | cut -c1-16)"
# ---- TLS settings (README §3): everything else as the kit; client.auth.mode left unset (code default NEED)
P() { printf '  <property>\n    <name>%s</name>\n    <value>%s</value>\n  </property>\n' "$1" "$2"; }
TLSX=$( {
  echo "  <!-- U12 RPC-TLS run (experiments/OOM-exp/hbase/rpc-tls/README.md), MODE=$MODE -->"
  P hbase.server.netty.tls.enabled true
  P hbase.client.netty.tls.enabled true
  P hbase.rpc.tls.keystore.location "$PKI/server.p12"
  P hbase.rpc.tls.keystore.type PKCS12
  P hbase.rpc.tls.keystore.password "$PW"
  P hbase.rpc.tls.truststore.location "$PKI/trust.jks"
  P hbase.rpc.tls.truststore.type JKS
  P hbase.rpc.tls.truststore.password "$PW"
  [ "$MODE" = STRICT ] && P hbase.server.netty.tls.supportplaintext false
} )
export EXTRA_SITE_XML="$TLSX"
mkdir -p "$R/logs"
GCF="-XX:NativeMemoryTracking=summary -Xloggc:$R/logs/rs-gc-%p.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime"
GCF="$GCF -XX:+UnlockDiagnosticVMOptions -XX:+LogVMOutput -XX:LogFile=$R/logs/rs-vm-pid%p.log"   # case A1 (c)
export RS_OPTS="$GCF" RS_WRAP="systemd-run --user --scope -q -p MemorySwapMax=0 --unit=u12tls-rs-$RUN-$$ --"
FRESH=1 "$KIT/start-hbase.sh" > "$R/out/start-hbase.txt" 2>&1 || { note "ABORT: start-hbase failed: $(tail -3 "$R/out/start-hbase.txt")"; HBASE_ONLY=1 "$KIT/stop-all.sh" >> "$R/run.log" 2>&1; exit 1; }
note "$(grep 'HBase up' "$R/out/start-hbase.txt")"
sed "s#$PW#<pw>#g" "$R/conf-diff.txt" > "$R/out/conf-diff.txt"
RSPID=$(cat "$RS_PID")
RSLOG=$R/logs/hbase-$USER-regionserver-$(hostname).log
cat /proc/$RSPID/cgroup > "$R/out/rs-cgroup.txt"
# ---- the victim's client conf: the run's conf with the victim's own certificate
rm -rf "$R/vconf"; cp -r "$R/conf" "$R/vconf"; sed -i "s#$PKI/server.p12#$PKI/victim.p12#" "$R/vconf/hbase-site.xml"
VCP="$R/vconf:$HB/lib/*:$HB/lib/client-facing-thirdparty/*:$KR/classes"
CP="$(kitcp)"; LOGP=-Dlog4j2.configurationFile=$CH/log4j2-quiet.properties
mkdir -p "$KR/classes"
javac -nowarn -d "$KR/classes" -cp "$CP" "$CH/U12Control.java" "$HS/TlsInfo.java" || { note "ABORT: javac"; exit 1; }
java -cp "$CP" TlsInfo > "$R/out/V-tlsinfo.txt" 2>&1; note "TLSINFO $(tail -1 "$R/out/V-tlsinfo.txt")"
# ---- per-lifetime TLS/auth checks (README §7)
python3 -I "$HS/checks.py" --mode "$MODE" --host "$FQDN" --pki "$PKI" > "$R/out/V-checks.txt" 2>&1
note "CHECKS $(tail -1 "$R/out/V-checks.txt")"
# ---- victim setup (admin hbase with the server cert; victim with its own cert), resolved values
java -Xmx512m $KRBOPT $LOGP -cp "$CP" U12Control setup "$(princ hbase)" "$(princ victim)" "$KEYTAB" > "$R/out/setup.log" 2>&1
note "setup: $(grep -E 'READY|FAILED' "$R/out/setup.log")"
grep -q READY "$R/out/setup.log" || note "INVALID-RUN: victim setup failed"
jcmd $RSPID VM.flags > "$R/out/rs-vmflags.txt" 2>&1
ps -o args= -p $RSPID > "$R/out/rs-cmdline.txt"
curl -s -m 10 "http://$FQDN:16030/conf" | sed "s#$PW#<pw>#g" > "$R/out/rs-conf.xml"
note "FLAGS $(tr ' ' '\n' < "$R/out/rs-vmflags.txt" | grep -E 'UseConcMarkSweepGC|MaxHeapSize|MaxDirectMemorySize' | tr '\n' ' ')"
grep -q 'OnOutOfMemoryError=kill -9 %p' "$R/out/rs-cmdline.txt" && note "CMDLINE has OnOutOfMemoryError=kill -9 %p"
for k in hbase.security.authentication hbase.security.authorization hbase.ipc.server.fallback-to-simple-auth-allowed \
         hbase.server.netty.tls.enabled hbase.server.netty.tls.supportplaintext hbase.server.netty.tls.client.auth.mode \
         hbase.server.netty.tls.verify.client.hostname hbase.client.netty.tls.enabled hbase.rpc.tls.protocol \
         hbase.rpc.tls.enabledProtocols hbase.rpc.tls.useOpenSsl hbase.ipc.max.request.size hbase.rpc.server.impl \
         hbase.netty.rpcserver.allocator hbase.rpc.protection; do
  python3 -I -c 'import sys,xml.etree.ElementTree as E; r=E.parse(sys.argv[1]).getroot(); k=sys.argv[2]; v=[p.find("value").text for p in r.findall("property") if p.find("name").text==k]; print(k+"="+(str(v[0]) if v else "(unset)"))' "$R/out/rs-conf.xml" $k
done > "$R/out/resolved-conf.txt" 2>&1
note "CONF $(tr '\n' ' ' < "$R/out/resolved-conf.txt")"
D=$(tr ' ' '\n' < "$R/out/rs-vmflags.txt" | sed -n 's/^-XX:MaxDirectMemorySize=//p')
BN=$(curl -s -m 5 "http://$FQDN:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC" | python3 -I -c 'import json,sys; print(json.load(sys.stdin)["beans"][0]["nettyDirectMemoryUsage"])')
note "D=$D BN=$BN"
# ---- samplers and victim client (Kerberos victim + its own certificate)
setsid python3 -I "$CH/u12_sampler.py" "$R/s" $RSPID "$FQDN" > "$R/out/sampler.out" 2>&1 < /dev/null &
SP=$!
setsid java -Xmx768m $KRBOPT $LOGP -cp "$VCP" U12Control probe "$(princ victim)" "$KEYTAB" "$R/out/control.csv" "$R/s/STOP-PROBE" 7200 > "$R/out/control.stdout" 2>&1 < /dev/null &
PP=$!
T_B=$(ms); note "victim started; baseline window B (60 s) from T_B=$T_B"
sleep 60
# ---- attacker (no Kerberos credential; README §4)
TC="--ca $PKI/u12-test-ca.pem --sni $FQDN"
case "$ARM" in
  S-NC) AARGS="--mode complete --auth 81 --k 1 --tls nocert $TC --attempts 60 --attempt-period 2" ;;
  S-C)  AARGS="--mode complete --auth 81 --k 1 --tls cert $TC --cert $PKI/attacker.pem --key $PKI/attacker.key" ;;
  P-PT) AARGS="--mode complete --auth 81 --k 1 --tls none" ;;
  C-SC) AARGS="--mode complete --auth 81 --decl 268435456 --repeat 8 --tls cert $TC --cert $PKI/attacker.pem --key $PKI/attacker.key" ;;
esac
ATO=1500
LOGL_A=$(wc -l < "$RSLOG")
T_A=$(ms); note "attacker start T_A=$T_A (RS log line $LOGL_A) args: $AARGS (timeout ${ATO}s)"
timeout $ATO python3 -I -u "$HS/u12_tls_attacker.py" --host "$FQDN" --port 16020 $AARGS --ladder-max 1400 --wait 60 \
  --log "$R/out/attacker.tsv" > "$R/out/attacker.stdout" 2>&1 &
AP=$!
RS_EXIT=""; NST=0
while kill -0 $AP 2>/dev/null; do
  if [ -z "$RS_EXIT" ] && ! kill -0 $RSPID 2>/dev/null; then RS_EXIT=$(ms); note "RS PROCESS GONE"; fi
  if [ $NST = 0 ] && grep -q 'stalled-at-decl-1' "$R/out/attacker.tsv" 2>/dev/null; then NST=1
    note "first connection stalled at DECL-1"
    jcmd $RSPID VM.native_memory summary.diff scale=MB > "$R/out/nmt-diff-stalled.txt" 2>&1; fi
  sleep 0.5
done
wait $AP; AEXIT=$?
T_C=$(ms); note "attacker ended (exit $AEXIT); recovery window R (60 s) from T_C=$T_C"
for i in $(seq 120); do
  if [ -z "$RS_EXIT" ] && ! kill -0 $RSPID 2>/dev/null; then RS_EXIT=$(ms); note "RS PROCESS GONE"; fi
  sleep 0.5
done
kill -0 $RSPID 2>/dev/null && RSUP=1 || RSUP=0
note "R end; RS alive=$RSUP"
curl -s -m 10 "http://$FQDN:16010/jmx?qry=Hadoop:service=HBase,name=Master,sub=Server" > "$R/out/master-server-end.json"
touch "$R/s/STOP-PROBE" "$R/s/STOP"
sleep 4; kill $PP $SP 2>/dev/null
echo "RUN=$RUN ARM=$ARM KIND=complete BUDGET=X MODE=$MODE BUILD=base T_B=$T_B T_A=$T_A T_H= T_C=$T_C RS_EXIT=${RS_EXIT:-none} RS_UP_AT_END=$RSUP D=$D BN=$BN LOGL_A=$LOGL_A AEXIT=$AEXIT" > "$R/out/times.txt"
# ---- endpoint extraction (inputs of the case's frozen analyze.py)
RSOUT=$(ls "$R"/logs/hbase-$USER-regionserver-*.out | head -1)
cp "$RSOUT" "$R/out/rs.out" 2>/dev/null
grep -n -E 'OutOfDirectMemoryError|OutOfMemoryError|TooLongFrameException|Error when doing SASL handshade|Auth failed for|ABORTING|FATAL|SSLHandshakeException|NotSslRecordException|SSLException|DecoderException' "$RSLOG" | cut -c1-600 > "$R/out/rs-log-hits.txt"
for f in "$R"/logs/rs-vm-pid*.log; do [ -f "$f" ] && grep -E 'java\.lang\.OutOfMemoryError|Executing /bin/sh' "$f" | sed "s#^#$(basename "$f"): #" | cut -c1-600; done > "$R/out/rs-vm-hits.txt"
cat "$R/out/rs-vm-hits.txt" >> "$R/out/rs-log-hits.txt"
tail -n +$((LOGL_A + 1)) "$RSLOG" | grep -E 'WARN|ERROR|FATAL' | cut -c1-400 | head -60 > "$R/out/rs-warn-error-after-TA-head.txt"
python3 -I "$CH/analyze.py" --run "$R" > "$R/out/analysis.json" 2> "$R/out/analysis.err"
python3 -I "$HS/classify.py" "$R" > "$R/out/readings.json" 2> "$R/out/classify.err"
note "ANALYSIS $(python3 -I -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["endpoint"], "|", d["label"])' "$R/out/analysis.json" 2>&1)"
note "OUTCOME $(python3 -I -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["outcome"], "|", d["why"])' "$R/out/readings.json" 2>&1)"
# ---- stop everything this run started (the KDC is kept for the next run)
HBASE_ONLY=1 "$KIT/stop-all.sh" >> "$R/run.log" 2>&1
systemctl --user stop "u12tls-rs-$RUN-$$.scope" 2>/dev/null
pkill -f "u12_sampler.py $R/s" 2>/dev/null; pkill -f "U12Control probe" 2>/dev/null; pkill -f u12_tls_attacker.py 2>/dev/null
sleep 2
LEFT=$(pgrep -u "$USER" -af 'Dproc_(zookeeper|master|regionserver)|U12Control|u12_tls_attacker|u12_sampler'); [ -n "$LEFT" ] && note "WARNING: processes left: $LEFT"
ss -ltn | grep -E ':(2181|160[0-3][0-9]) ' && note "WARNING: ports left"
rm -rf "${R:?}/hbase" "${R:?}/tmp" "${R:?}/conf" "${R:?}/vconf" "${R:?}/conf-diff.txt"
find "$R/dump" -name '*.hprof' -delete 2>/dev/null
note "run done; folder $(du -sh "$R" | cut -f1)"
