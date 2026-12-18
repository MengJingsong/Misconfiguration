#!/usr/bin/env bash
# A11 R12 sequence: run the frozen arms one at a time; after each D-T run analyse (and delete) its dump before the next start.
# STOP file honoured; no new start after the deadline (epoch, arg 1). Log: $W/seq.log
W=/mydata/jingsong-oom/a11-R12; H=$W/harness; DEADLINE=$1; shift
for spec in "$@"; do
  set -- $spec; RID=$1
  if [ "$(date +%s)" -ge "$DEADLINE" ]; then echo "$(date +%FT%T) deadline; not starting: $spec" >> $W/seq.log; continue; fi
  if [ -e $W/STOP ]; then echo "$(date +%FT%T) STOP; not starting: $spec" >> $W/seq.log; continue; fi
  echo "$(date +%FT%T) start: $spec" >> $W/seq.log
  bash $H/run.sh $spec
  echo "$(date +%FT%T) end: $RID $(grep ' END ' $W/runs/$RID/driver.txt | tail -1 | cut -d' ' -f3- | cut -c1-200)" >> $W/seq.log
  bash $H/dumpan.sh $RID
  echo "$(date +%FT%T) dumpan done: $RID" >> $W/seq.log
done
echo "$(date +%FT%T) seq done" >> $W/seq.log
