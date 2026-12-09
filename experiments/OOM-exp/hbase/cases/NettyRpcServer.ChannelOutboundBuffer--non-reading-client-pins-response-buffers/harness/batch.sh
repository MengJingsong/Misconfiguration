#!/usr/bin/env bash
# U5 stage 2 sequential driver, ON pc89. Usage: batch.sh <spec file>  (lines: "<run-name> <arm>"; '#' comments)
# Skips runs whose folder exists (resume after an interruption). Stops before the next run when $U/STOP exists.
# CA reads its frame count from $U/CA_N (written by the agent from T-2G-1's dump, §2.8 k1); the driver waits for it.
U=/mydata/jingsong-oom-hbase/U5
echo $$ > $U/DRIVER.pid
while read -r name arm; do
  [ -z "$name" ] && continue; case $name in \#*) continue;; esac
  [ -e "$U/STOP" ] && { echo "[$(date '+%F %T')] STOP file: batch ends before $name"; break; }
  [ -e "$U/runs/$name" ] && { echo "[$(date '+%F %T')] skip $name (exists)"; continue; }
  if [ "$arm" = CA ]; then
    while [ ! -s "$U/CA_N" ] && [ ! -e "$U/STOP" ]; do sleep 10; done
    [ -e "$U/STOP" ] && break
    export CA_N=$(cat $U/CA_N)
  fi
  echo "[$(date '+%F %T')] BEGIN $name $arm"
  bash $U/harness/run.sh "$name" "$arm" > "$U/runs-console-$name.log" 2>&1
  echo "[$(date '+%F %T')] END $name rc=$? $(tail -c 2000 $U/runs/$name/summary.txt 2>/dev/null | tail -1 | python3 -c 'import json,sys
try:
  d=json.loads(sys.stdin.read()); print("endpoint=%s exit_s=%s oom=%s calls=%s probe=%s" % (d.get("endpoint_m", d.get("endpoint_b")), d.get("exit_s_after_first_frame"), d.get("oom_out"), d.get("histo_max_calls"), d.get("probe")))
except Exception as e: print("no summary", e)')"
done < "$1"
echo "[$(date '+%F %T')] BATCH DONE"
rm -f $U/DRIVER.pid
