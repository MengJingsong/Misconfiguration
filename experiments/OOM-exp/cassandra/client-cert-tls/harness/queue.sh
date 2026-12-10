#!/usr/bin/env bash
# Runs the frozen order (README design §5) one lifetime at a time; stops if $ROOT/STOP appears (preflight/start failure).
H=$(cd "$(dirname "$0")" && pwd); ROOT=/mydata/jingsong-oom/client-cert-tls
rm -f $ROOT/STOP
while read -r name c a; do
  [ -z "$name" ] && continue
  [ -e $ROOT/STOP ] && { echo "$(date -u +%FT%TZ) STOP present, queue halted before $name"; break; }
  echo "$(date -u +%FT%TZ) start $name"
  "$H/arm.sh" "$name" "$c" "$a"
  echo "$(date -u +%FT%TZ) end $name"
done <<'Q'
U2-CN-1 u2 cn
U2-NC-1 u2 nc
U2-CN-2 u2 cn
U2-NC-2 u2 nc
U2-CN-3 u2 cn
U2-NC-3 u2 nc
B13-NC-1 b13 nc
B13-CN-1 b13 cn
B13-NC-2 b13 nc
B13-CN-2 b13 cn
B13-NC-3 b13 nc
B13-CN-3 b13 cn
Q
echo "$(date -u +%FT%TZ) QUEUE DONE"
