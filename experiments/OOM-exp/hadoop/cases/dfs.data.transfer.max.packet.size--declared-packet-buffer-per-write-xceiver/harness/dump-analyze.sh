#!/bin/bash
# C5 heap-dump analysis with JDK 8 jhat (as C1): count of large byte[] by length, and the holder chain
# byte[] <- HeapByteBuffer <- PacketReceiver <- BlockReceiver. Usage: dump-analyze.sh <dump> <out> [port]
D=$1; OUT=$2; P=${3:-7405}
J8=/usr/lib/jvm/java-8-openjdk-amd64
{ echo "dump $D size $(stat -c %s $D) sha256 $(sha256sum $D | cut -c1-16)"; } > $OUT
$J8/bin/jhat -J-Xmx48g -port $P $D > $OUT.jhat.log 2>&1 &
JP=$!
for i in $(seq 900); do curl -sf http://localhost:$P/ >/dev/null && break; sleep 2; done
q() { curl -s --data-urlencode "query=$1" -G http://localhost:$P/oql/ | sed -e 's/<[^>]*>/ /g' | tr -s ' \n' | head -c 4000000; echo; }
echo "--- histogram (top by size)" >> $OUT
curl -s "http://localhost:$P/histo/" | sed -e 's/<[^>]*>/ /g' | grep -E '^ *(class )?\S' | tr -s ' ' | head -40 >> $OUT
echo "--- byte[] length >= 1 MiB (count by length)" >> $OUT
q "select a.length from [B a where a.length >= 1048576" | tr ' ' '\n' | grep -E '^[0-9]+$' | sort | uniq -c >> $OUT
echo "--- referrer classes of byte[] >= 16000000" >> $OUT
q "select map(referrers(a), 'classof(it).name') from [B a where a.length >= 16000000" | tr ' ' '\n' | sed 's/,$//' | grep -E '^[a-z].*\.' | sort | uniq -c >> $OUT
echo "--- referrer classes of HeapByteBuffers with capacity >= 16000000" >> $OUT
q "select map(referrers(b), 'classof(it).name') from java.nio.HeapByteBuffer b where b.capacity >= 16000000" | tr ' ' '\n' | sed 's/,$//' | grep -E '^[a-z].*\.' | sort | uniq -c >> $OUT
echo "--- referrer classes of PacketReceivers holding such a buffer" >> $OUT
q "select map(referrers(p), 'classof(it).name') from org.apache.hadoop.hdfs.protocol.datatransfer.PacketReceiver p where p.curPacketBuf != null && p.curPacketBuf.capacity >= 16000000" | tr ' ' '\n' | sed 's/,$//' | grep -E '^[a-z].*\.' | sort | uniq -c >> $OUT
echo "--- referrer classes of BlockReceivers" >> $OUT
q "select map(referrers(b), 'classof(it).name') from org.apache.hadoop.hdfs.server.datanode.BlockReceiver b" | tr ' ' '\n' | sed 's/,$//' | grep -E '^[a-z].*\.' | sort | uniq -c >> $OUT
echo "--- referrer classes of DataXceivers" >> $OUT
q "select map(referrers(x), 'classof(it).name') from org.apache.hadoop.hdfs.server.datanode.DataXceiver x" | tr ' ' '\n' | sed 's/,$//' | grep -E '^[a-z].*\.' | sort | uniq -c >> $OUT
echo "--- referrer classes of Daemon threads whose runnable is a DataXceiver (and their state)" >> $OUT
q "select map(referrers(t), 'classof(it).name') from org.apache.hadoop.util.Daemon t where t.runnable != null && classof(t.runnable).name == 'org.apache.hadoop.hdfs.server.datanode.DataXceiver'" | tr ' ' '\n' | sed 's/,$//' | grep -E '^[a-z].*\.' | sort | uniq -c >> $OUT
echo "threadStatus of those Daemons (0 = terminated-or-new, else alive):" >> $OUT
q "select t.threadStatus from org.apache.hadoop.util.Daemon t where t.runnable != null && classof(t.runnable).name == 'org.apache.hadoop.hdfs.server.datanode.DataXceiver'" | tr ' ' '\n' | grep -E '^[0-9]+$' | sort | uniq -c >> $OUT
echo "--- count of replicas in pipeline" >> $OUT
echo "LocalReplicaInPipeline $(q "select count(heap.objects('org.apache.hadoop.hdfs.server.datanode.LocalReplicaInPipeline', true))" | grep -oE '[0-9]+\.[0-9]+' | tail -1)" >> $OUT
echo "--- count of BlockReceiver, PacketResponder, DataXceiver objects" >> $OUT
for c in org.apache.hadoop.hdfs.server.datanode.BlockReceiver 'org.apache.hadoop.hdfs.server.datanode.BlockReceiver$PacketResponder' org.apache.hadoop.hdfs.server.datanode.DataXceiver; do
  echo "$c $(q "select count(heap.objects('$c', false))" | grep -oE '[0-9]+\.[0-9]+' | tail -1)" >> $OUT; done
kill $JP; wait $JP 2>/dev/null
