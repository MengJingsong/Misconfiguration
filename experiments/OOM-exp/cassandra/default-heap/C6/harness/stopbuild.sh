#!/usr/bin/env bash
# C6 A11: stop the template build B-T27000 once its client has logged table <last> (DESIGN.md §4 rule), then finish the
# template with run.py buildfinish. The build's run.py and client are stopped (SIGSTOP at once, then SIGTERM); the node keeps
# running for buildfinish. usage: stopbuild.sh <last-index> <out-template>   (launched detached, logs to stdout)
set -u
R=/mydata/jingsong-oom/a11-C6; L=$R/logs/B-T27000; last=$1; out=$2
export C6_RUNDIR=/dev/shm/c6a11-build
until grep -q ",$last," $L/schema.csv 2>/dev/null; do sleep 0.1; done
cl=$(pgrep -u "$USER" -f "client.py 127.0.9.1 schema" | tr '\n' ' '); rp=$(pgrep -u "$USER" -f "run.py build B-T27000" | tr '\n' ' ')
kill -STOP $cl $rp 2>/dev/null
echo "$(date +%s%3N) saw table $last; stopped client [$cl] run.py [$rp]"
kill -TERM $rp $cl 2>/dev/null; kill -CONT $rp $cl 2>/dev/null
sleep 2
for p in $(pgrep -u "$USER" -f "tail -n \+1 -F --sleep-interval=0.2 /dev/shm/c6a11-build"); do kill $p; done
python3 -I $R/h/run.py buildfinish B-T27000-finish $out
echo "$(date +%s%3N) buildfinish rc=$?"
