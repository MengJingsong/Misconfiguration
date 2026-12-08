#!/bin/bash
# B13 stage 2 (amendment A1 tail cut, 19:50): drop i3t7-1 if T7S-4G has not ended by 20:55.
B=/mydata/jingsong-oom/B13
until grep -q "end t7s4g-1" $B/batch.log; do
  if [ "$(date +%H%M)" -ge 2055 ]; then sed -i 's/^i3t7-1 /# dropped (cap, 20:55): i3t7-1 /' $B/harness/spec-main.txt; echo "$(date +%T) i3t7-1 dropped" >> $B/gate.log; exit 0; fi
  sleep 2
done
echo "$(date +%T) t7s4g-1 ended in time; i3t7-1 kept" >> $B/gate.log
