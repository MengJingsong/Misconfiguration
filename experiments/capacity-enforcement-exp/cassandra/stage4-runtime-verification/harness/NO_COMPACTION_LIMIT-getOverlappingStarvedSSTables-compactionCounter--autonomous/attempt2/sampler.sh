#!/bin/bash
# B3d/AM4 sampler: du every 10 s; tablestats + heap every 30 s. Args: outfile
W=/mydata/jingsong-cass-s4/o235-c2/cassandra; C=/mydata/jingsong-cass-s4/o235-c2/cluster
i=0
while true; do
  ts=$(date +%s%3N); du=$(du -sb $C/data/keyspace1 2>/dev/null | cut -f1)
  if [ $((i % 3)) -eq 0 ]; then
    st=$(timeout 25 $W/bin/nodetool tablestats keyspace1.standard1 2>/dev/null)
    live=$(echo "$st" | awk -F': ' '/Space used \(live\)/{print $2; exit}')
    lv=$(echo "$st" | awk -F': ' '/SSTables in each level/{print $2; exit}' | tr ',' ';')
    lb=$(echo "$st" | awk -F': ' '/SSTable bytes in each level/{print $2; exit}' | tr ',' ';')
    heap=$(timeout 25 $W/bin/nodetool info 2>/dev/null | awk -F': ' '/Heap Memory/{print $2; exit}')
    echo "$ts,$du,$live,$lv,$lb,$heap"
  else
    echo "$ts,$du,,,,"
  fi
  i=$((i+1)); sleep 10
done
