#!/usr/bin/env bash
# A17 B13: run arms from a queue file, one per line: the arm.sh arguments. Stops on $ROOT/STOP.
# Refuses to start an arm after the cutoff (2026-12-10 04:30 America/New_York: ~5 h after start, leaves time to stop and write).
H=$(cd "$(dirname "$0")" && pwd); ROOT=/mydata/jingsong-oom/a17-B13
CUTOFF=$(TZ=America/New_York date -d '2026-12-10 04:30' +%s)
mkdir -p $ROOT/runs
while read -r name rest; do
  [ -z "$name" ] && continue; case $name in \#*) continue ;; esac
  [ -f $ROOT/STOP ] && { echo "STOP file, skipping $name"; continue; }
  [ "$(date +%s)" -ge "$CUTOFF" ] && { echo "cutoff passed, skipping $name"; continue; }
  echo "$(TZ=America/New_York date +%T) start $name"
  "$H/arm.sh" "$name" $rest > $ROOT/runs/$name.out 2>&1 < /dev/null
  echo "$(TZ=America/New_York date +%T) end $name: $(tail -1 $ROOT/runs/$name.out)"
done < "$1"
echo "QUEUE DONE $(TZ=America/New_York date +%T)"
