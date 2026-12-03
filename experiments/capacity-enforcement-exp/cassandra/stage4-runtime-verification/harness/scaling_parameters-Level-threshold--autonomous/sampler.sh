#!/bin/bash
# B3d sampler: ts,count,live,du,pending  (appends to $2)
KS=$1; OUT=$2; RUN=/mydata/jingsong-cass-s4/o237/run; NT=$RUN/src/bin/nodetool
while true; do
  ts=$(date +%s)
  st=$($NT tablestats $KS.standard1 2>/dev/null)
  cnt=$(echo "$st" | awk -F: '$1~/^[ \t]*SSTable count$/{gsub(/ /,"",$2);print $2}')
  live=$(echo "$st" | awk -F: '/Space used \(live\)/{gsub(/ /,"",$2);print $2}')
  du=$(du -sb $RUN/data/$KS 2>/dev/null | cut -f1)
  pend=$($NT compactionstats 2>/dev/null | awk '/pending tasks/{print $3}')
  echo "$ts,$cnt,$live,$du,$pend"
  sleep 5
done >> $OUT
