#!/bin/bash
# B23 A17: run the listed runs one after another (one cluster at a time), excerpt each. usage: bash seq.sh "<label> <heap> <arm> <N>" ...
# Does not start a run if /mydata/jingsong-oom/a17-B23/STOP exists.
B=/mydata/jingsong-oom/a17-B23; S=$B/seq.log
for spec in "$@"; do
  [ -f $B/STOP ] && { echo "$(TZ=America/New_York date +%T) STOP file, not starting $spec" >> $S; break; }
  echo "$(TZ=America/New_York date +%T) start $spec" >> $S
  bash $B/harness/run.sh $spec
  set -- $spec; L=$1; A=$3
  echo "$(TZ=America/New_York date +%T) end $spec: $(cat $B/$L/DONE 2>/dev/null)" >> $S
  bash $B/harness/excerpt.sh $L $A >> $S 2>&1
  sleep 5
done
echo "$(TZ=America/New_York date +%T) seq done" >> $S
