#!/bin/bash
# B10 heap-dump analysis with JDK 8 jhat (§2.6 "U, retained" / V5): histogram top 10 (an OOM dump includes unreachable
# objects), every byte[] > 1 MB with its length, IndexCache K (totalMemoryUsed), C, cache size and queue count, and the
# referrer chain (4 levels) of each byte[] > 100 MB. Usage: dump-analyze.sh <dump> <out> [port]
D=$1; OUT=$2; P=${3:-7433}
J8=/usr/lib/jvm/java-8-openjdk-amd64
echo "=== dump $(basename $D) size $(stat -c %s $D) sha256 $(sha256sum $D | cut -c1-16)" >> $OUT
nice $J8/bin/jhat -J-Xmx24g -port $P $D > $OUT.jhat-$P.log 2>&1 &
JP=$!
for i in $(seq 900); do curl -sf http://localhost:$P/ >/dev/null && break; kill -0 $JP 2>/dev/null || break; sleep 2; done
curl -s "http://localhost:$P/histo/" | python3 -I -c '
import re,sys
rows=re.findall(r"class ([^<]+)</a>\s*</td>\s*<td>\s*(\d+)\s*</td>\s*<td>\s*(\d+)", sys.stdin.read())
rows=[(c,int(n),int(b)) for c,n,b in rows]; rows.sort(key=lambda r:-r[2])
print("--- histogram: %d classes, %d objects, %d bytes in dump" % (len(rows), sum(r[1] for r in rows), sum(r[2] for r in rows)))
for c,n,b in rows[:10]: print("  %-70s %10d %12d" % (c,n,b))' >> $OUT
q() { curl -s --max-time 1800 --data-urlencode "query=$1" -G http://localhost:$P/oql/ | python3 -I -c '
import re,sys,html
t=html.unescape(re.sub(r"<[^>]*>"," ",sys.stdin.read())); t=t.split("OQL Help",1)[-1]
print(" ".join(t.split())[:4000])'; }
echo "--- byte[] longer than 1,000,000 (lengths):" >> $OUT
q "select a.length from [B a where a.length > 1000000" >> $OUT
echo "--- IndexCache [totalMemoryUsed (K), totalMemoryAllowed (C), cache.baseCount, queue.count]:" >> $OUT
q "select [x.totalMemoryUsed.value, x.totalMemoryAllowed, x.cache.baseCount, x.queue.count.value] from org.apache.hadoop.mapred.IndexCache x" >> $OUT
echo "--- holders of large buffers: referrers of each HeapByteBuffer whose array > 100 MB, and of their SpillRecords:" >> $OUT
q "select toArray(map(referrers(b), 'classof(it).name')).join(',') from java.nio.HeapByteBuffer b where b.hb != null && b.hb.length > 100000000" >> $OUT
q "select toArray(map(referrers(s), 'classof(it).name')).join(',') from org.apache.hadoop.mapred.SpillRecord s where s.buf != null && s.buf.hb.length > 100000000" >> $OUT
q "select toArray(map(referrers(i), 'classof(it).name')).join(',') from org.apache.hadoop.mapred.IndexCache\$IndexInformation i where i.mapSpillRecord != null && i.mapSpillRecord.buf.hb.length > 100000000" >> $OUT
kill $JP 2>/dev/null; wait $JP 2>/dev/null
exit 0
