#!/bin/bash
# hbase:B4 stage-2 chain: Cal (16 M, 134 M; 1 M ran by hand), then batch A, then batch B. Log: B4/batch.log.
B=/mydata/jingsong-oom-hbase/B4
for n in 16000000 134000000; do
  r=CAL-$((n/1000000))M; [ -e $B/runs/$r ] || { echo "$(date) cal $r"; bash $B/harness/cal.sh $r $n > /dev/null 2>&1; }
done
[ -e $B/STOP ] && exit 0
bash $B/harness/batch.sh $B/harness/spec-a.txt
[ -e $B/STOP ] && exit 0
bash $B/harness/batch.sh $B/harness/spec-b.txt
