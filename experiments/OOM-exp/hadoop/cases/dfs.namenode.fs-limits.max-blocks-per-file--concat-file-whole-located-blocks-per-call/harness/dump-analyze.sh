#!/bin/bash
# B9 heap-dump analysis (JDK 8 jhat OQL; adapted from U6): class histogram (top by size), used heap, D1 objects
# (LocatedBlock, DatanodeInfoWithStorage, LocatedBlockProto, DatanodeInfoProto), large lists of LocatedBlock /
# LocatedBlockProto (one per in-flight whole-file call) with their roots, response-sized byte[] (> 50 MB).
# Usage: dump-analyze.sh <dump> <out> [port]. Deletes nothing (the batch driver deletes the dump).
D=$1; OUT=$2; P=${3:-7499}
J8=/usr/lib/jvm/java-8-openjdk-amd64
echo "dump $D size $(stat -c %s $D) sha256 $(sha256sum $D | cut -c1-16)" > $OUT
# amendment A2: jhat skipped when /mydata/jingsong-oom/B9/SKIP-JHAT exists (only size and sha256 recorded)
[ -e /mydata/jingsong-oom/B9/SKIP-JHAT ] && { echo "jhat skipped (amendment A2)" >> $OUT; exit 0; }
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
for c in org.apache.hadoop.hdfs.protocol.LocatedBlock org.apache.hadoop.hdfs.protocol.DatanodeInfoWithStorage \
  'org.apache.hadoop.hdfs.protocol.proto.HdfsProtos$LocatedBlockProto' 'org.apache.hadoop.hdfs.protocol.proto.HdfsProtos$DatanodeInfoProto' \
  org.apache.hadoop.hdfs.protocol.LocatedBlocks 'org.apache.hadoop.hdfs.protocol.proto.HdfsProtos$LocatedBlocksProto'; do
  echo "count $c: $(grep -F " $c " $OUT.histo | head -1)" >> $OUT; done
q "select { size: a.size, root: toHtml(root(a)) } from java.util.ArrayList a where a.size > 20000 && a.elementData[0] != null && classof(a.elementData[0]).name == 'org.apache.hadoop.hdfs.protocol.LocatedBlock'"
q "select { size: a.size, root: toHtml(root(a)) } from java.util.ArrayList a where a.size > 20000 && a.elementData[0] != null && classof(a.elementData[0]).name == 'org.apache.hadoop.hdfs.protocol.proto.HdfsProtos\$LocatedBlockProto'"
q "select { len: b.length, root: toHtml(root(b)) } from [B b where b.length > 50000000"
echo "analysis done after $(( $(date +%s) - T0 )) s" >> $OUT
kill $JP; wait $JP 2>/dev/null
