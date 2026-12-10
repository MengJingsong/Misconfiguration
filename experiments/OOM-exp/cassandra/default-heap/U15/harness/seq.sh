#!/bin/bash
# A17 U15 (paths; cutoff 05:00 New York instead of 13:15). U15: run the listed runs one after another (one measured node at a time). usage: bash seq.sh "<label> <heap> <arm> [wmax]" ...
# Does not start a run if /mydata/jingsong-oom/a17-U15/STOP exists or the New York clock is at/after 05:00 (A17 DESIGN §9).
H=$(dirname "$(readlink -f "$0")"); S=/mydata/jingsong-oom/a17-U15/seq.log
for spec in "$@"; do
  [ -f /mydata/jingsong-oom/a17-U15/STOP ] && { echo "$(TZ=America/New_York date +%T) STOP file, not starting $spec" >> $S; break; }
  hm=$(TZ=America/New_York date +%H%M); [ "$hm" -ge 500 ] && [ "$hm" -lt 1200 ] && { echo "$(TZ=America/New_York date +%T) past 05:00, not starting $spec" >> $S; break; }
  echo "$(TZ=America/New_York date +%T) start $spec" >> $S
  bash "$H/run.sh" $spec
  echo "$(TZ=America/New_York date +%T) end $spec: $(cat /mydata/jingsong-oom/a17-U15/runs/${spec%% *}/DONE 2>/dev/null)" >> $S
  sleep 5
done
echo "$(TZ=America/New_York date +%T) seq done" >> $S
