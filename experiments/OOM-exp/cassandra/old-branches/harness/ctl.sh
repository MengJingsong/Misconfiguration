#!/usr/bin/env bash
# old-branches single-node controller (pc34). Node = a fresh full copy of the official binary distribution of $VER in
# $NODE (data, commitlog, logs and heap dumps go to its shipped default places under $NODE). Shipped cassandra-env.sh,
# jvm*.options, logback.xml byte-identical; MAX_HEAP_SIZE / HEAP_NEWSIZE / JVM_EXTRA_OPTS unset (cassandra-env.sh resolves
# the heap; MaxDirectMemorySize is not set by the shipped files, so the JVM default applies).
# cassandra.yaml = shipped + exactly: authenticator: PasswordAuthenticator, authorizer: CassandraAuthorizer.
# JDK: 4.0.21 -> /usr/lib/jvm/java-8-openjdk-amd64, 4.1.12 -> /usr/lib/jvm/java-11-openjdk-amd64 (JAVA_HOME).
# Safety scope (non-binding): sudo systemd-run --scope MemoryMax=200G MemorySwapMax=0.
#   VER=<4.0.21|4.1.12> ctl.sh gen | start | stop | pid | cg
set -uo pipefail
VER=${VER:?VER unset}
ROOT=/mydata/jingsong-oom/old-branches
BASE=$ROOT/base/apache-cassandra-$VER
NODE=$ROOT/node
case "$VER" in
  4.0.*) JH=/usr/lib/jvm/java-8-openjdk-amd64 ;;
  4.1.*) JH=/usr/lib/jvm/java-11-openjdk-amd64 ;;
  *) echo "bad VER" >&2; exit 2 ;;
esac
log(){ echo "[$(date -u '+%FT%TZ')] $*"; }
gen(){
  rm -rf "$NODE"; cp -a "$BASE" "$NODE" || return 1
  python3 - "$NODE/conf/cassandra.yaml" <<'PY' || return 1
import sys
p = sys.argv[1]; s = open(p).read()
for a, b in [('authenticator: AllowAllAuthenticator\n', 'authenticator: PasswordAuthenticator\n'),
             ('authorizer: AllowAllAuthorizer\n', 'authorizer: CassandraAuthorizer\n')]:
    assert s.count(a) == 1, a
    s = s.replace(a, b)
open(p, 'w').write(s)
PY
  diff "$BASE/conf/cassandra.yaml" "$NODE/conf/cassandra.yaml" > "$NODE/yaml.diff"
  { for f in cassandra-env.sh jvm-server.options jvm8-server.options jvm11-server.options logback.xml; do
      cmp -s "$BASE/conf/$f" "$NODE/conf/$f" && echo "$f identical to shipped" || echo "$f DIFFERS"; done; } > "$NODE/env.diff"
  [ "$(grep -c '^[<>]' "$NODE/yaml.diff")" -eq 4 ] || { log "GEN FAIL: unexpected yaml diff"; cat "$NODE/yaml.diff"; return 1; }
  return 0
}
start(){
  cat > "$NODE/launch.sh" <<EOS
#!/usr/bin/env bash
ulimit -n 100000
cd "$NODE"
export TZ=UTC CASSANDRA_HOME="$NODE" JAVA_HOME="$JH" PATH="$JH/bin:\$PATH"
unset MAX_HEAP_SIZE HEAP_NEWSIZE MAX_DIRECT_MEMORY_SIZE JVM_EXTRA_OPTS JVM_OPTS CASSANDRA_CONF CASSANDRA_LOG_DIR CASSANDRA_HEAPDUMP_DIR LOCAL_JMX
mkdir -p "$NODE/logs"
env | grep -E '^(MAX_HEAP_SIZE|HEAP_NEWSIZE|MAX_DIRECT_MEMORY_SIZE|JVM_EXTRA_OPTS|JVM_OPTS|CASSANDRA_|JAVA_HOME|TZ)=' > "$NODE/logs/launch-env.txt"
exec "$NODE/bin/cassandra" -f -p "$NODE/cass.pid"
EOS
  chmod +x "$NODE/launch.sh"; mkdir -p "$NODE/logs"
  local unit="obr-$(date +%s)"; echo "$unit" > "$NODE/unit"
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
  jh) echo "$JH" ;;
  *) echo "usage: VER=.. $0 gen|start|stop|pid|cg|jh" >&2; exit 2 ;;
esac
