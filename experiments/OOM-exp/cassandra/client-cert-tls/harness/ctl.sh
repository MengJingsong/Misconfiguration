#!/usr/bin/env bash
# client-cert-tls single-node controller (pc26). Node = a fresh full copy of the official 5.0.9 binary distribution in
# $NODE (data, commitlog, logs and heap dumps go to its shipped default places under $NODE). Shipped cassandra-env.sh and
# jvm*.options byte-identical; heap/direct NOT set (cassandra-env.sh resolves them). cassandra.yaml = shipped + exactly:
#   authenticator: PasswordAuthenticator, authorizer: CassandraAuthorizer (as the B13/U2 3-b confirms), and the
#   client_encryption_options block: enabled true, keystore/keystore_password, require_client_auth true,
#   truststore/truststore_password (optional unset -> false when enabled; protocol, store_type, ciphers shipped).
# Safety scope (non-binding): sudo systemd-run --scope MemoryMax=200G MemorySwapMax=0 (pc26 251 GiB, no user linger).
#   ctl.sh gen | start | stop | pid | cg
set -uo pipefail
ROOT=/mydata/jingsong-oom/client-cert-tls
BASE=$ROOT/base/apache-cassandra-5.0.9
NODE=$ROOT/node; PKI=$ROOT/pki
log(){ echo "[$(date -u '+%FT%TZ')] $*"; }
gen(){
  rm -rf "$NODE"; cp -a "$BASE" "$NODE" || return 1
  SP=$(cat "$PKI/storepass") python3 - "$NODE/conf/cassandra.yaml" "$PKI" <<'EOF' || return 1
import os, sys
p, pki = sys.argv[1], sys.argv[2]; sp = os.environ['SP']
s = open(p).read()
rep = [('authenticator: AllowAllAuthenticator\n', 'authenticator: PasswordAuthenticator\n'),
       ('authorizer: AllowAllAuthorizer\n', 'authorizer: CassandraAuthorizer\n')]
i = s.index('client_encryption_options:\n')
j = s.index('\n# internode_compression', i)
blk = s[i:j]
b2 = blk.replace('  enabled: false\n', '  enabled: true\n', 1) \
        .replace('  keystore: conf/.keystore\n', '  keystore: %s/keystore.jks\n' % pki, 1) \
        .replace('  #keystore_password: cassandra\n', '  keystore_password: %s\n' % sp, 1) \
        .replace('  require_client_auth: false\n', '  require_client_auth: true\n', 1) \
        .replace('  # truststore: conf/.truststore\n', '  truststore: %s/truststore.jks\n' % pki, 1) \
        .replace('  # truststore_password: cassandra\n', '  truststore_password: %s\n' % sp, 1)
assert b2.count('\n') == blk.count('\n') and b2 != blk
s = s[:i] + b2 + s[j:]
for a, b in rep:  # after the block splice (offsets i, j refer to the unmodified text)
    assert s.count(a) == 1, a
    s = s.replace(a, b)
open(p, 'w').write(s)
EOF
  diff <(grep -vE '^\s*#|^\s*$' "$BASE/conf/cassandra.yaml") <(grep -vE '^\s*#|^\s*$' "$NODE/conf/cassandra.yaml") \
     | sed "s/password: .*/password: <redacted>/" > "$NODE/yaml.diff"
  { for f in cassandra-env.sh jvm-server.options jvm11-server.options jvm17-server.options logback.xml; do
      cmp -s "$BASE/conf/$f" "$NODE/conf/$f" && echo "$f identical to shipped" || echo "$f DIFFERS"; done; } > "$NODE/env.diff"
  [ "$(grep -c '^[<>]' "$NODE/yaml.diff")" -eq 13 ] || { log "GEN FAIL: unexpected yaml diff"; cat "$NODE/yaml.diff"; return 1; }
  return 0
}
start(){
  cat > "$NODE/launch.sh" <<EOS
#!/usr/bin/env bash
ulimit -n 100000
cd "$NODE"
export TZ=UTC CASSANDRA_HOME="$NODE"
unset MAX_HEAP_SIZE HEAP_NEWSIZE MAX_DIRECT_MEMORY_SIZE JVM_EXTRA_OPTS CASSANDRA_CONF CASSANDRA_LOG_DIR CASSANDRA_HEAPDUMP_DIR
mkdir -p "$NODE/logs"
env | grep -E '^(MAX_HEAP_SIZE|HEAP_NEWSIZE|MAX_DIRECT_MEMORY_SIZE|JVM_EXTRA_OPTS|CASSANDRA_|TZ)=' > "$NODE/logs/launch-env.txt"
exec "$NODE/bin/cassandra" -f -p "$NODE/cass.pid"
EOS
  chmod +x "$NODE/launch.sh"; mkdir -p "$NODE/logs"
  local unit="cct-$(date +%s)"; echo "$unit" > "$NODE/unit"
  ( setsid nohup sudo -n systemd-run --scope --quiet --unit="$unit" --uid="$(id -u)" --gid="$(id -g)" \
      -p MemoryMax=200G -p MemorySwapMax=0 "$NODE/launch.sh" < /dev/null > "$NODE/logs/launch.log" 2>&1 & )
  local p=""; for _ in $(seq 30); do sleep 1; p=$(pidof_v); [ -n "$p" ] && break; done
  local cg=/sys/fs/cgroup$(cut -d: -f3 /proc/$p/cgroup 2>/dev/null)
  log "launched pid=$p unit=$unit memory.max=$(cat $cg/memory.max 2>/dev/null) swap.max=$(cat $cg/memory.swap.max 2>/dev/null)"
}
pidof_v(){ local p; p=$(cat "$NODE/cass.pid" 2>/dev/null); { [ -n "$p" ] && kill -0 "$p" 2>/dev/null; } || p=$(pgrep -u "$(id -u)" -f "CassandraDaemon" | head -1); echo "$p"; }
stop(){
  local p u; p=$(pidof_v); u=$(cat "$NODE/unit" 2>/dev/null)
  if [ -n "$p" ]; then kill "$p" 2>/dev/null; for _ in $(seq 60); do kill -0 "$p" 2>/dev/null || break; sleep 1; done; kill -9 "$p" 2>/dev/null; fi
  pkill -9 -u "$(id -u)" -f "CassandraDaemon" 2>/dev/null
  [ -n "$u" ] && sudo -n systemctl stop "$u.scope" 2>/dev/null
  log "stopped (${p:-none})"
}
case "${1:-}" in
  gen) gen ;;
  start) start ;;
  stop) stop; true ;;
  pid) pidof_v ;;
  cg) p=$(pidof_v); [ -n "$p" ] && echo "/sys/fs/cgroup$(cut -d: -f3 /proc/$p/cgroup 2>/dev/null)" ;;
  *) echo "usage: $0 gen|start|stop|pid|cg" >&2; exit 2 ;;
esac
