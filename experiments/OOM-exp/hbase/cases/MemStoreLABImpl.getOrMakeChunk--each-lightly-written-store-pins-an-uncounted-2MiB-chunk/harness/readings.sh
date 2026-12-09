#!/bin/bash
# hbase:S8 readings (design §2.5/§2.6): class histogram (OnheapChunk, [B, Total) + one JMX scrape + VmRSS.
# Usage: readings.sh <rs-pid> <out-prefix>   (writes <prefix>.histo, <prefix>.jmx.json; prints one summary line)
P=$1; O=$2
t0=$(date +%s%3N)
jcmd $P GC.class_histogram > $O.histo 2>&1
t1=$(date +%s%3N)
curl -s -m 10 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server' > $O.jmx.json
rss=$(awk '/^VmRSS/{print $2}' /proc/$P/status 2>/dev/null)
chunks=$(awk '$4=="org.apache.hadoop.hbase.regionserver.OnheapChunk"{print $2}' $O.histo); chunks=${chunks:-0}
bb=$(awk '$4=="[B"{print $2" "$3}' $O.histo)
tot=$(awk '$1=="Total"{print $2" "$3}' $O.histo)
k=$(python3 -c 'import json,sys
try:
  b=json.load(open(sys.argv[1]))["beans"][0]; print(b.get("memStoreHeapSize"), b.get("memStoreSize"), b.get("memStoreOffHeapSize"), b.get("regionCount"), b.get("storeCount"), b.get("flushQueueLength"))
except Exception as e: print("jmx-err", type(e).__name__)' $O.jmx.json)
echo "READ t=$t0 histoMs=$((t1-t0)) OnheapChunk=$chunks byteArr(n,bytes)=[$bb] total(n,bytes)=[$tot] rssKB=$rss jmx(memStoreHeap,memStore,offHeap,regions,stores,flushQ)=[$k]"
