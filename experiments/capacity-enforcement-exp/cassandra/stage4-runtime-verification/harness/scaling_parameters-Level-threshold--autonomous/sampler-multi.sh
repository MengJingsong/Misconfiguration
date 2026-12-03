#!/bin/bash
# B3d sampler for several keyspaces with one tablestats call: ts,ks,count,live,du,pending
OUT=$1; shift; RUN=/mydata/jingsong-cass-s4/o237/run; NT=$RUN/src/bin/nodetool
while true; do
  ts=$(date +%s); args=""; for k in "$@"; do args="$args $k.standard1"; done
  st=$($NT tablestats $args 2>/dev/null)
  pend=$($NT compactionstats 2>/dev/null | awk '/pending tasks/{print $3}')
  for k in "$@"; do
    blk=$(echo "$st" | awk -v k="$k" '/^Keyspace ?:/{gsub(/ /,"");split($0,a,":");cur=a[2]} cur==k')
    cnt=$(echo "$blk" | awk -F: '$1~/^[ \t]*SSTable count$/{gsub(/ /,"",$2);print $2}')
    live=$(echo "$blk" | awk -F: '/Space used \(live\)/{gsub(/ /,"",$2);print $2}')
    du=$(du -sb $RUN/data/$k 2>/dev/null | cut -f1)
    echo "$ts,$k,$cnt,$live,$du,$pend"
  done
  sleep 5
done >> $OUT
