#!/usr/bin/env bash
# Range-delete 64K confirm run: node controller (pc82, 2026-12-12). One single-node Cassandra 5.0.9 at a time, official
# binary distribution (sha256/sha512 checked against Apache's), one fresh full copy per arm; data and commit log in the
# shipped default places inside the copy ($HOME/data); default heap (MAX_HEAP_SIZE etc. unset).
#   ctl.sh gen <arm> <CASSANDRA_4|UPGRADING|NONE>   fresh copy, yaml: PasswordAuthenticator + CassandraAuthorizer (+ mode)
#   ctl.sh mode <arm> <mode>                        change storage_compatibility_mode only (recovery test)
#   ctl.sh start <arm> <tag>                        bin/cassandra -f; JVM exit code -> ev/exit-<tag>; logs -> logs-<tag>/
#   ctl.sh ready <arm> <tag> [secs]                 prints READY or EXITED <code> or TIMEOUT
#   ctl.sh stop <arm> <tag>                         SIGTERM, wait for exit, print exit code
#   ctl.sh pid
set -uo pipefail
B=/mydata/jingsong-oom/range-delete; DIST=$B/dist/apache-cassandra-5.0.9
A(){ echo "$B/arms/$1"; }
log(){ echo "[$(date -u '+%F %T UTC')] $*"; }
pid(){ pgrep -f 'java.*org.apache.cassandra.service.CassandraDaemon' | head -1; }
setmode(){ sed -i "s|^storage_compatibility_mode: .*$|storage_compatibility_mode: $2|" "$1/conf/cassandra.yaml"; }
case $1 in
  gen)
    a=$(A "$2"); mkdir -p "$B/arms"; rm -rf "$a"; cp -a "$DIST" "$a"; mkdir -p "$a/ev"
    sed -i -e 's|^authenticator: AllowAllAuthenticator$|authenticator: PasswordAuthenticator|' \
           -e 's|^authorizer: AllowAllAuthorizer$|authorizer: CassandraAuthorizer|' "$a/conf/cassandra.yaml"
    setmode "$a" "$3"
    diff "$DIST/conf/cassandra.yaml" "$a/conf/cassandra.yaml" > "$a/ev/yaml.diff"
    for f in cassandra-env.sh jvm-server.options jvm11-server.options logback.xml; do cmp -s "$DIST/conf/$f" "$a/conf/$f" || echo "DIFF $f"; done
    log "gen $2 mode $3"; cat "$a/ev/yaml.diff";;
  mode)
    a=$(A "$2"); setmode "$a" "$3"; diff "$DIST/conf/cassandra.yaml" "$a/conf/cassandra.yaml" > "$a/ev/yaml-$3.diff"; log "mode $2 -> $3"; cat "$a/ev/yaml-$3.diff";;
  start)
    a=$(A "$2"); t=$3
    [ -n "$(pid)" ] && { log "REFUSE: a CassandraDaemon is running"; exit 1; }
    rm -f "$a/ev/exit-$t"; mkdir -p "$a/logs-$t"
    ( cd "$a" && ulimit -n 100000 2>/dev/null; export CASSANDRA_LOG_DIR="$a/logs-$t"
      setsid nohup bash -c "TZ=UTC bin/cassandra -f > '$a/ev/stdout-$t.log' 2>&1; echo \$? > '$a/ev/exit-$t'" < /dev/null > /dev/null 2>&1 & )
    sleep 3; log "start $2 $t pid $(pid)";;
  ready)
    a=$(A "$2"); t=$3; n=${4:-300}
    for i in $(seq 1 "$n"); do
      [ -f "$a/ev/exit-$t" ] && { sleep 1; echo "EXITED $(cat "$a/ev/exit-$t")"; exit 0; }
      grep -q "Starting listening for CQL clients" "$a/logs-$t/system.log" 2>/dev/null && { echo READY; exit 0; }
      sleep 1
    done; echo TIMEOUT;;
  stop)
    a=$(A "$2"); t=$3; p=$(pid); [ -z "$p" ] && { echo "no pid"; exit 0; }
    kill "$p"; for i in $(seq 1 120); do [ -f "$a/ev/exit-$t" ] && break; sleep 1; done
    sleep 1; log "stop $2 $t exit $(cat "$a/ev/exit-$t" 2>/dev/null || echo none)";;
  pid) pid;;
esac
