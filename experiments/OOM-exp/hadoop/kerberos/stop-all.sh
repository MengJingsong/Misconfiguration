#!/usr/bin/env bash
# Stop the kit: DataNode, NameNode, then the KDC, by recorded PID (TERM, then KILL after 30 s).
# Then verify that no java process of this kit (command line naming $KR or MiniKdc) is left. Exit 1 if one is.
set -euo pipefail
. "$(dirname "$0")/kit-env.sh"
stop() { # name pidfile
  if alive "$2"; then
    local p; p=$(cat "$2"); kill "$p"
    for i in $(seq 30); do kill -0 "$p" 2>/dev/null || break; sleep 1; done
    kill -0 "$p" 2>/dev/null && { kill -9 "$p"; sleep 1; echo "$(ts) $1 pid $p killed (-9)"; } || echo "$(ts) $1 pid $p stopped"
  else echo "$(ts) $1 not running"; fi
  rm -f "$2"
}
stop DataNode "$DN_PID"
stop NameNode "$NN_PID"
stop KDC "$KDC_PID"
rm -f "$KR"/ccache/* 2>/dev/null || true
LEFT=$(pgrep -u "$(id -u)" -a -x java | grep -E -- "$KR|MiniKdc" || true)   # processes named java only
if [ -n "$LEFT" ]; then echo "LEFT RUNNING:"; echo "$LEFT"; exit 1; fi
echo "$(ts) nothing of the kit left: no java process naming $KR or MiniKdc; listening on 8020/9866/9867/9865/9871: $(ss -ltn | grep -cE ':(8020|9866|9867|9865|9871) ' || true)"
