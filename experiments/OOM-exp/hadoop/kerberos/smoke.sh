#!/usr/bin/env bash
# Smoke test of the running kit (start-kdc.sh + start-hdfs.sh first). Output: $KR/smoke/smoke-<time>.log
#  (a) victim (TGT from keytab, JDK Kinit) can mkdir/put/get/delete
#  (b) the same with no ticket is refused
#  (c) a client forcing hadoop.security.authentication=simple is refused by the NameNode
#  (d) DataNode log: block tokens on (params from NN), SASL data-transfer handshake required
#  (e) BlockTokenCheck: writes without a valid block token are refused at the DataNode
set -euo pipefail
. "$(dirname "$0")/kit-env.sh"
alive "$KDC_PID" && alive "$NN_PID" && alive "$DN_PID" || { echo "kit not running" >&2; exit 1; }
mkdir -p "$KR/smoke" "$KR/classes"
LOG=$KR/smoke/smoke-$(date +%Y%m%d-%H%M%S).log
exec > >(tee "$LOG") 2>&1
RES=()
res() { RES+=("$1 $2"); echo "$(ts) RESULT $1 $2"; }
DNLOG=$(ls "$RD"/logs/hadoop-*-datanode-*.log)
DN0=$(wc -l < "$DNLOG")   # (d) counts only lines this smoke run caused, plus the startup lines
echo "$(ts) smoke start; java $("$J8/bin/java" -version 2>&1 | head -1); KDC port $(cat "$KR/kdc/port")"

echo "== (a) victim with a TGT from the keytab"
export KRB5CCNAME=$("$KIT/kinit-as.sh" victim)
grep '^TGT' "$KRB5CCNAME.log" | sed 's/^/  /'
head -c 3000000 /dev/urandom > "$KR/smoke/payload"
ok=1
hdfs dfs -mkdir -p /user/victim/smoke || ok=0
hdfs dfs -put -f "$KR/smoke/payload" /user/victim/smoke/payload || ok=0
hdfs dfs -ls /user/victim/smoke || ok=0
rm -f "$KR/smoke/payload.back"; hdfs dfs -get /user/victim/smoke/payload "$KR/smoke/payload.back" || ok=0
cmp "$KR/smoke/payload" "$KR/smoke/payload.back" && echo "  get == put (3000000 bytes)" || ok=0
hdfs dfs -rm -r -skipTrash /user/victim/smoke || ok=0
res a "$([ $ok = 1 ] && echo PASS || echo FAIL)"

echo "== (b) same command without a ticket"
export KRB5CCNAME=FILE:$KR/ccache/none-$$
if out=$(hdfs dfs -mkdir -p /user/victim/smoke-noticket 2>&1); then res b "FAIL (accepted)"; else
  echo "$out" | grep -m3 -E 'Exception|authenticate|GSS' | cut -c1-400; res b PASS; fi
unset KRB5CCNAME

echo "== (c) client forcing simple auth (HADOOP_USER_NAME=victim, -D hadoop.security.authentication=simple)"
if out=$(KRB5CCNAME=FILE:$KR/ccache/none-$$ HADOOP_USER_NAME=victim \
         hdfs dfs -D hadoop.security.authentication=simple -mkdir -p /user/victim/smoke-simple 2>&1); then
  res c "FAIL (accepted)"; else echo "$out" | grep -m3 -E 'SIMPLE|Exception' | cut -c1-400
  echo "$out" | grep -q 'SIMPLE authentication is not enabled' && res c PASS || res c "FAIL (other error)"; fi

echo "== (e) BlockTokenCheck as alice (raw DataTransferProtocol, stock client classes)"
"$J8/bin/javac" -nowarn -d "$KR/classes" -cp "$(hadoop classpath)" "$KIT/BlockTokenCheck.java" 2>&1 | grep -v '^Note:' || true
if "$J8/bin/java" $HADOOP_OPTS -cp "$KR/classes:$HADOOP_CONF_DIR:$(hadoop classpath)" \
     -Dlog4j.configuration=file:"$HADOOP_CONF_DIR/log4j.properties" -Dhadoop.root.logger=WARN,console \
     BlockTokenCheck "$(princ alice)" "$KEYTAB"; then res e PASS; else res e FAIL; fi
sleep 2

echo "== (d) DataNode log ($DNLOG)"
echo "  getconf: dfs.data.transfer.protection=$(hdfs getconf -confKey dfs.data.transfer.protection)" \
     "dfs.block.access.token.enable=$(hdfs getconf -confKey dfs.block.access.token.enable)" \
     "dfs.datanode.address=$(hdfs getconf -confKey dfs.datanode.address)" \
     "dfs.http.policy=$(hdfs getconf -confKey dfs.http.policy)"
grep -m2 -E 'Login successful for user|logged in as' "$DNLOG" | cut -c1-300 || true
grep -m1 'Block token params received from NN' "$DNLOG" | cut -c1-300 || true
NEWL=$(tail -n +"$((DN0 + 1))" "$DNLOG")
echo "$NEWL" | grep -m1 'Failed to read expected SASL data transfer protection handshake' | cut -c1-300 || true
echo "$NEWL" | grep -m2 'Block token verification failed' | cut -c1-400 || true
d1=$(grep -c 'Block token params received from NN' "$DNLOG" || true)
d2=$(echo "$NEWL" | grep -c 'Failed to read expected SASL data transfer protection handshake' || true)
[ "$d1" -ge 1 ] && [ "$d2" -ge 1 ] && res d PASS || res d "FAIL (block-token lines $d1, SASL-refusal lines $d2)"

echo "== info: raw socket to NameNode IPC 8020 before authentication (no credentials; 1 MiB frame length)"
python3 -I - "$FQDN" <<'PY' || true
import socket, struct, sys
for name, auth in (("authProtocol NONE(0x00)", 0x00), ("authProtocol SASL(0xDF)", 0xDF)):
    s = socket.create_connection((sys.argv[1], 8020)); s.settimeout(3)
    s.sendall(b"hrpc" + bytes([9, 0, auth]) + struct.pack(">i", 1048576))
    try:
        d = s.recv(4096); more = s.recv(4096) if d else b""
        print("  %s: server replied %d bytes then %s: %r" % (name, len(d), "EOF" if not more else "more", d[-70:]))
    except socket.timeout:
        print("  %s: no reply in 3 s, connection held open with the declared frame pending" % name)
    s.close()
PY
echo "== JMX over HTTPS without credentials (for harness samplers)"
curl -sk -m 3 "$DNJMX?qry=Hadoop:service=DataNode,name=DataNodeInfo" | grep -m1 -o '"XceiverCount" : [0-9]*' | sed 's/^/  DN /' || true
curl -sk -m 3 "$NNJMX?qry=Hadoop:service=NameNode,name=FSNamesystemState" | grep -m1 -o '"NumLiveDataNodes" : [0-9]*' | sed 's/^/  NN /' || true
rm -f "$KR/smoke/payload" "$KR/smoke/payload.back"
echo "$(ts) smoke end: ${RES[*]}"
echo "log: $LOG"
