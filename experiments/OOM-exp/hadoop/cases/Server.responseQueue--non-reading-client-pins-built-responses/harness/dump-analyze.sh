#!/bin/bash
# U6 heap-dump analysis (JDK 8 jhat OQL): per-connection responseQueue sizes, RpcCalls holding rpcResponse/rv,
# response-sized byte[] (300-340 kB), 255-byte path arrays, HdfsFileStatusProto count, class histogram (top by size)
# and the used heap. Usage: dump-analyze.sh <dump> <out> [port]. Deletes nothing (the batch driver deletes the dump).
D=$1; OUT=$2; P=${3:-7466}
J8=/usr/lib/jvm/java-8-openjdk-amd64
echo "dump $D size $(stat -c %s $D) sha256 $(sha256sum $D | cut -c1-16)" > $OUT
T0=$(date +%s)
nice $J8/bin/jhat -J-Xmx64g -port $P $D > $OUT.jhat.log 2>&1 &
JP=$!
for i in $(seq 1800); do curl -sf http://localhost:$P/ >/dev/null && break; kill -0 $JP 2>/dev/null || break; sleep 2; done
echo "jhat ready after $(( $(date +%s) - T0 )) s" >> $OUT
q() { echo "### $1" >> $OUT; curl -s --max-time 3600 --data-urlencode "query=$1" -G http://localhost:$P/oql/ | sed -e 's/<[^>]*>/ /g' -e 's/&quot;/"/g' -e 's/&gt;/>/g' -e 's/&lt;/</g' | tr -s ' \n' | head -c 8000 >> $OUT; echo >> $OUT; }
echo "--- histogram (top 25 by size; class count bytes)" >> $OUT
curl -s "http://localhost:$P/histo/" | sed -e 's/<[^>]*>/ /g' | tr -s ' ' | grep -E '[0-9]+ [0-9]+ *$' | sort -k3 -n -r > $OUT.histo
head -25 $OUT.histo >> $OUT
echo "--- used heap in dump (sum of histogram bytes): $(awk '{s+=$(NF)} END {print s}' $OUT.histo)" >> $OUT
q "select { q: c.responseQueue.size, rpc: c.rpcCount.value, user: (c.user != null ? c.user.toString() : null), proto: (c.protocolName != null ? c.protocolName.toString() : null) } from org.apache.hadoop.ipc.Server\$Connection c"
q "select count(heap.objects('org.apache.hadoop.ipc.Server\$RpcCall', false))"
q "select count(heap.objects('org.apache.hadoop.ipc.Server\$RpcCall', false, 'it.rpcResponse != null'))"
q "select count(heap.objects('org.apache.hadoop.ipc.Server\$RpcCall', false, 'it.rpcResponse != null && it.rv != null'))"
q "select count(heap.objects('[B', false, 'it.length > 300000 && it.length < 340000'))"
q "select sum(heap.objects('[B', false, 'it.length > 300000 && it.length < 340000'), 'it.length')"
q "select unique(map(heap.objects('[B', false, 'it.length > 300000 && it.length < 340000'), 'it.length'))"
q "select count(heap.objects('[B', false, 'it.length == 255'))"
q "select count(heap.objects('org.apache.hadoop.hdfs.protocol.proto.HdfsProtos\$HdfsFileStatusProto', false))"
q "select count(heap.objects('org.apache.hadoop.hdfs.protocol.proto.ClientNamenodeProtocolProtos\$GetListingResponseProto', false))"
echo "analysis done after $(( $(date +%s) - T0 )) s" >> $OUT
kill $JP; wait $JP 2>/dev/null
