#!/bin/bash
# B6 heap-dump analysis (JDK 8 jhat, offline): class histogram (top 25 by bytes), used heap, and OQL counts for the
# claimed holder: 66,560-byte HeapByteBuffers / byte[] (cell-block buffers), ByteBufferListOutputStream.allBufs sizes,
# the stored 1 MiB cell, Results and RegionScannerImpls (D4). Usage: dump-analyze.sh <dump> <out> [port]
D=$1; OUT=$2; P=${3:-7466}
J8=/usr/lib/jvm/java-8-openjdk-amd64
echo "dump $D size $(stat -c %s $D) sha256 $(sha256sum $D | cut -c1-16)" > $OUT
T0=$(date +%s)
python3 $(dirname $0)/hprof-stacks.py $D > $OUT.stacks 2>&1
echo "--- stacks (hprof-stacks.py; MATCH = inside the cell-block build / CallRunner)" >> $OUT; grep -A60 MATCH $OUT.stacks | head -150 >> $OUT
nice $J8/bin/jhat -J-Xmx24g -port $P $D > $OUT.jhat.log 2>&1 &
JP=$!
for i in $(seq 1800); do curl -sf http://localhost:$P/ >/dev/null && break; kill -0 $JP 2>/dev/null || break; sleep 2; done
echo "jhat ready after $(( $(date +%s) - T0 )) s" >> $OUT
q() { echo "### $1" >> $OUT; curl -s --max-time 3600 --data-urlencode "query=$1" -G http://localhost:$P/oql/ | sed -e 's/<[^>]*>/ /g' -e 's/&quot;/"/g' -e 's/&gt;/>/g' -e 's/&lt;/</g' | tr -s ' \n' | head -c 6000 >> $OUT; echo >> $OUT; }
echo "--- histogram (top 25 by size; class count bytes)" >> $OUT
curl -s "http://localhost:$P/histo/" | sed -e 's/<[^>]*>/ /g' | tr -s ' ' | grep -E '[0-9]+ [0-9]+ *$' | sort -k3 -n -r > $OUT.histo
head -25 $OUT.histo >> $OUT
echo "--- used heap in dump (sum of histogram bytes): $(awk '{s+=$(NF)} END {print s}' $OUT.histo)" >> $OUT
q "select count(heap.objects('java.nio.HeapByteBuffer', false, 'it.capacity == 66560'))"
q "select count(heap.objects('java.nio.DirectByteBuffer', false, 'it.capacity == 66560'))"
q "select count(heap.objects('[B', false, 'it.length == 66560'))"
q "select sum(heap.objects('[B', false, 'it.length == 66560'), 'it.length')"
q "select map(heap.objects('org.apache.hadoop.hbase.io.ByteBufferListOutputStream', false), '{ allBufs: it.allBufs.size, closed: it.lastBufFlipped }')"
q "select count(heap.objects('[B', false, 'it.length > 1048576 && it.length < 1049000'))"
q "select count(heap.objects('org.apache.hadoop.hbase.client.Result', false))"
q "select count(heap.objects('org.apache.hadoop.hbase.regionserver.RegionScannerImpl', false))"
q "select map(heap.objects('org.apache.hadoop.hbase.ipc.NettyServerCall', false), '{ id: it.id, cellBlockStream: (it.cellBlockStream != null), retryImm: it.retryImmediatelySupported }')"
q "select { id: objectid(t), name: (function(a){ var s = ''; if (a == null) return s; for (var i = 0; i < a.length; i++) s += a[i]; return s; })(t.name) } from java.lang.Thread t"
echo "analysis done after $(( $(date +%s) - T0 )) s" >> $OUT
kill $JP; wait $JP 2>/dev/null
