#!/bin/bash
# usage: sampler.sh <cassandra_home> <pid> <outfile>
H=$1; PID=$2; OUT=$3; i=0
echo -e "epoch\tnmt_other_committed_kb\trss_kb\tnet_used\tnet_overflow\tnio_direct_used" > $OUT
while kill -0 $PID 2>/dev/null; do
  nmt=$(jcmd $PID VM.native_memory summary 2>/dev/null | grep -A1 -- '- *Other' | grep -o 'committed=[0-9]*KB' | head -1 | tr -dc 0-9)
  rss=$(ps -o rss= -p $PID | tr -d ' ')
  if (( i % 5 == 0 )); then
    nu=$($H/bin/nodetool -h 127.0.0.1 sjk mx -mg -b 'org.apache.cassandra.metrics:type=BufferPool,scope=networking,name=UsedSize' -f Value 2>/dev/null | tail -1)
    no=$($H/bin/nodetool -h 127.0.0.1 sjk mx -mg -b 'org.apache.cassandra.metrics:type=BufferPool,scope=networking,name=OverflowSize' -f Value 2>/dev/null | tail -1)
    nd=$($H/bin/nodetool -h 127.0.0.1 sjk mx -mg -b 'java.nio:type=BufferPool,name=direct' -f MemoryUsed 2>/dev/null | tail -1)
  else nu=; no=; nd=; fi
  echo -e "$(date +%s)\t$nmt\t$rss\t$nu\t$no\t$nd" >> $OUT
  i=$((i+1)); sleep 1
done
