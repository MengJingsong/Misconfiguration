#!/bin/bash
# R22 A17: run the listed runs one after another (one Cassandra node at a time). From stage 2's seq.sh; paths changed,
# the stage-2 clock limit (06:45) replaced by this session's: no run starts after DEADLINE (epoch, arg 1) or with a STOP file.
# usage: bash seq.sh <deadline_epoch> "<label> <heap> <arm> [wmax]" ...
H=$(dirname "$(readlink -f "$0")"); B=/mydata/jingsong-oom/a17-R22; S=$B/seq.log
DL=$1; shift
for spec in "$@"; do
  [ -f $B/STOP ] && { echo "$(TZ=America/New_York date +%T) STOP file, not starting $spec" >> $S; break; }
  [ "$(date +%s)" -ge "$DL" ] && { echo "$(TZ=America/New_York date +%T) past deadline, not starting $spec" >> $S; break; }
  echo "$(TZ=America/New_York date +%T) start $spec" >> $S
  bash "$H/run.sh" $spec
  echo "$(TZ=America/New_York date +%T) end $spec: $(cat $B/${spec%% *}/DONE 2>/dev/null)" >> $S
  sleep 5
done
echo "$(TZ=America/New_York date +%T) seq done" >> $S
