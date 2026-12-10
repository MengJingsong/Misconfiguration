#!/usr/bin/env bash
# Stop the kit: RegionServer, HMaster, ZooKeeper (by PID: TERM, KILL after 30 s), then the KDC.
# HBASE_ONLY=1 stops the three HBase daemons and keeps the KDC (keys and ticket caches stay valid).
# Verifies that no kit JVM and no listener on 2181/16000-16039 or the KDC port is left; exit 1 otherwise.
set -uo pipefail
. "$(dirname "$0")/kit-env.sh"
stop() { # name pidfile
  if alive "$2"; then
    local p; p=$(cat "$2"); kill "$p"
    for i in $(seq 30); do kill -0 "$p" 2>/dev/null || break; sleep 1; done
    if kill -0 "$p" 2>/dev/null; then kill -9 "$p"; sleep 1; echo "$(ts) $1 pid $p killed (-9)"; else echo "$(ts) $1 pid $p stopped"; fi
  else echo "$(ts) $1 not running"; fi
  rm -f "$2"
}
stop RegionServer "$RS_PID"; stop HMaster "$M_PID"; stop ZooKeeper "$ZK_PID"
if [ "${HBASE_ONLY:-0}" = 1 ]; then
  sleep 1; LIS=$(ss -ltn | grep -E ":(2181|160[0-3][0-9]) " || true)
  [ -n "$LIS" ] && { echo "listener left: $LIS"; exit 1; }; echo "$(ts) HBase daemons stopped; KDC kept"; exit 0
fi
stop KDC "$KDC_PID"
rm -f "$KR"/ccache/* 2>/dev/null
sleep 1
P=$(cat "$KR/kdc/port" 2>/dev/null || echo 0)
LEFT=$(pgrep -u "$(id -u)" -af 'proc_(zookeeper|master|regionserver)|MiniKdc|U12Control|KitClient|u12_attacker|u12_sampler' || true)
LIS=$(ss -ltn | grep -E ":(2181|160[0-3][0-9]|$P) " || true)
if [ -n "$LEFT$LIS" ]; then echo "LEFT RUNNING:"; echo "$LEFT"; echo "$LIS"; exit 1; fi
echo "$(ts) nothing of the kit left: no HBase/ZooKeeper/MiniKdc JVM, no listener on 2181, 16000-16039 or KDC port $P"
