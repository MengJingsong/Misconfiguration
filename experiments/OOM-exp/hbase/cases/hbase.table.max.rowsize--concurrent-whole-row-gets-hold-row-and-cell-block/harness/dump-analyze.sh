#!/bin/bash
# C7 heap-dump analysis (adapted from hbase:B6; JDK 8 jhat, offline): stacks stored in the dump (hprof-stacks.py), class
# histogram (top 25 by bytes), used heap, and OQL for the claimed holders: ~10 MB byte[] (HFile block arrays, D1), the
# distinct block arrays referenced by result cells (SizeCachedNoTagsKeyValue) and by the LRU cache (LruCachedBlock),
# 66,560-byte byte[] (heap cell-block buffers, D2), ByteBufferListOutputStream buffer counts, threads.
# Usage: dump-analyze.sh <dump> <out> [port]
D=$1; OUT=$2; P=${3:-7467}
J8=/usr/lib/jvm/java-8-openjdk-amd64
echo "dump $D size $(stat -c %s $D) sha256 $(sha256sum $D | cut -c1-16)" > $OUT
T0=$(date +%s)
python3 $(dirname $0)/hprof-stacks.py $D > $OUT.stacks 2>&1
echo "--- stacks (hprof-stacks.py; MATCH = read path / cell-block build / CallRunner)" >> $OUT; grep -A70 MATCH $OUT.stacks | head -260 >> $OUT
nice $J8/bin/jhat -J-Xmx24g -port $P $D > $OUT.jhat.log 2>&1 &
JP=$!
for i in $(seq 1800); do curl -sf http://localhost:$P/ >/dev/null && break; kill -0 $JP 2>/dev/null || break; sleep 2; done
echo "jhat ready after $(( $(date +%s) - T0 )) s" >> $OUT
q() { echo "### $1" >> $OUT; curl -s --max-time 3600 --data-urlencode "query=$1" -G http://localhost:$P/oql/ | sed -e 's/<[^>]*>/ /g' -e 's/&quot;/"/g' -e 's/&gt;/>/g' -e 's/&lt;/</g' | tr -s ' \n' | head -c 6000 >> $OUT; echo >> $OUT; }
echo "--- histogram (top 25 by size; class count bytes)" >> $OUT
curl -s "http://localhost:$P/histo/" | sed -e 's/<[^>]*>/ /g' | tr -s ' ' | grep -E '[0-9]+ [0-9]+ *$' | sort -k3 -n -r > $OUT.histo
head -25 $OUT.histo >> $OUT
echo "--- used heap in dump (sum of histogram bytes): $(awk '{s+=$(NF)} END {print s}' $OUT.histo)" >> $OUT
q "select count(heap.objects('[B', false, 'it.length > 10000000 && it.length < 10010000'))"
q "select sum(heap.objects('[B', false, 'it.length > 10000000 && it.length < 10010000'), 'it.length')"
q "select count(heap.objects('[B', false, 'it.length == 66560'))"
q "select count(heap.objects('java.nio.HeapByteBuffer', false, 'it.capacity == 66560'))"
q "select count(heap.objects('java.nio.DirectByteBuffer', false, 'it.capacity == 66560'))"
q "select count(heap.objects('org.apache.hadoop.hbase.KeyValue', true))"
q "select length(unique(toArray(map(heap.objects('org.apache.hadoop.hbase.KeyValue', true, 'it.bytes.length > 10000000'), 'it.bytes')), 'objectid(it)'))"
q "select count(heap.objects('org.apache.hadoop.hbase.io.hfile.LruCachedBlock', false))"
q "select sum(heap.objects('org.apache.hadoop.hbase.io.hfile.LruCachedBlock', false), 'it.size')"
q "select count(heap.objects('org.apache.hadoop.hbase.io.hfile.HFileBlock', true))"
q "select map(heap.objects('org.apache.hadoop.hbase.io.ByteBufferListOutputStream', true), '{ allBufs: it.allBufs.size, flipped: it.lastBufFlipped }')"
q "select count(heap.objects('org.apache.hadoop.hbase.ipc.NettyServerCall', false))"
q "select map(heap.objects('org.apache.hadoop.hbase.ipc.NettyServerCall', false), '{ id: it.id, cellBlockStream: (it.cellBlockStream != null) }')"
q "select { id: objectid(t), name: (function(a){ var s = ''; if (a == null) return s; for (var i = 0; i < a.length; i++) s += a[i]; return s; })(t.name) } from java.lang.Thread t"
echo "analysis done after $(( $(date +%s) - T0 )) s" >> $OUT
kill $JP; wait $JP 2>/dev/null
