#!/usr/bin/env bash
# U7 A11 series (new; replaces stage 2's series.sh): runs each "<rid> <CAP> <HOLD> <step> [<step> ...]" line of the list
# file in order with run.sh <rid> base auto <steps>; refuses unless the node lock names U7; no run starts at or after
# the cut-off CUT (HHMM America/New_York, default 0330 next morning: start + ~5 h) or once runs/SERIES-STOP exists.
W=/mydata/jingsong-oom/a11-U7; H=$W/harness; LIST=$1; LOG=$W/runs/series-$(basename $LIST).log
CUT=${CUT:-0330}
while read -r line; do
  [ -z "$line" ] && continue; case "$line" in \#*) continue;; esac
  set -- $line; rid=$1; cap=$2; hold=$3; shift 3
  grep -q "^jingsong-a11 U7" /mydata/s4/NODE-LOCK/owner || { echo "$(date +%FT%T) REFUSE lock" >> $LOG; break; }
  now=$(TZ=America/New_York date +%H%M)
  if [ "$now" -ge "$CUT" ] && [ "$now" -lt 1200 ]; then echo "$(date +%FT%T) SKIP $rid (ET $now >= $CUT)" >> $LOG; continue; fi
  [ -e $W/runs/SERIES-STOP ] && { echo "$(date +%FT%T) SKIP $rid (SERIES-STOP)" >> $LOG; continue; }
  echo "$(date +%FT%T) START $rid CAP=$cap HOLD=$hold $*" >> $LOG
  CAP=$cap HOLD=$hold bash $H/run.sh "$rid" base auto "$@"
  echo "$(date +%FT%T) END $rid $(python3 -I -c "import json,sys;d=json.load(open(sys.argv[1]));print(d['endpoint'],d['t_endpoint_s'])" $W/runs/$rid/verdict.json 2>&1)" >> $LOG
done < $LIST
echo "$(date +%FT%T) SERIES DONE" >> $LOG
