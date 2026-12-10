#!/usr/bin/env bash
# Run arms from a queue file, one per line: name|kind|xmx|dump|vextra|build  (stops on /mydata/jingsong-oom/a17-B19/STOP)
#   queue.sh <queuefile>   -> log /mydata/jingsong-oom/a17-B19/runs/queue.log
Q=$1; H=/mydata/jingsong-oom/a17-B19/h
while IFS='|' read -r name kind xmx dump vextra build; do
  [ -z "$name" ] && continue; [[ "$name" == \#* ]] && continue
  [ -e /mydata/jingsong-oom/a17-B19/STOP ] && { echo "STOP file present, queue halted before $name"; break; }
  echo "$(TZ=America/New_York date +%T) START $name"
  bash "$H/arm.sh" "$name" "$kind" "$xmx" "$dump" "$vextra" "${build:-/mydata/jingsong-oom/a17-B19/dist}"
  echo "$(TZ=America/New_York date +%T) END $name"
done < "$Q"
echo "$(TZ=America/New_York date +%T) QUEUE_DONE $Q"
