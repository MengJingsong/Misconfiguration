#!/bin/bash
# B8 heap-dump analysis with JDK 8 jhat (§2.6 "U, holder"): histogram top 12 (dump totals include unreachable objects
# when the dump is the OOM dump), count of char[] of length L (= variant keys held), IndexCache fields K
# (totalMemoryUsed), C (totalMemoryAllowed) and the CHM baseCount, IndexInformation count, and the live path to GC roots
# of key_0 (the first variant key). Usage: dump-analyze.sh <dump> <out> <L> [port]
D=$1; OUT=$2; L=${3:-4000}; P=${4:-7433}
J8=/usr/lib/jvm/java-8-openjdk-amd64
echo "dump $(basename $D) size $(stat -c %s $D) sha256 $(sha256sum $D | cut -c1-16)" >> $OUT
nice $J8/bin/jhat -J-Xmx24g -port $P $D > $OUT.jhat.log 2>&1 &
JP=$!
for i in $(seq 900); do curl -sf http://localhost:$P/ >/dev/null && break; kill -0 $JP 2>/dev/null || break; sleep 2; done
curl -s "http://localhost:$P/histo/" | python3 -I -c '
import re,sys
rows=re.findall(r"class ([^<]+)</a>\s*</td>\s*<td>\s*(\d+)\s*</td>\s*<td>\s*(\d+)", sys.stdin.read())
rows=[(c,int(n),int(b)) for c,n,b in rows]; rows.sort(key=lambda r:-r[2])
print("--- histogram: %d classes, %d objects, %d bytes in dump" % (len(rows), sum(r[1] for r in rows), sum(r[2] for r in rows)))
for c,n,b in rows[:12]: print("  %-70s %10d %12d" % (c,n,b))' >> $OUT
q() { curl -s --max-time 1800 --data-urlencode "query=$1" -G http://localhost:$P/oql/ | python3 -I -c '
import re,sys,html
t=html.unescape(re.sub(r"<[^>]*>"," ",sys.stdin.read())); t=t.split("OQL Help",1)[-1]
print(" ".join(t.split())[:3000])'; }
echo "--- OQL count char[] length == $L:" >> $OUT
q "select count(heap.objects('[C', false, 'it.length == $L'))" >> $OUT
echo "--- OQL count IndexCache\$IndexInformation / SpillRecord:" >> $OUT
q "select count(heap.objects('org.apache.hadoop.mapred.IndexCache\$IndexInformation', false))" >> $OUT
q "select count(heap.objects('org.apache.hadoop.mapred.SpillRecord', false))" >> $OUT
echo "--- OQL IndexCache [totalMemoryUsed (K), totalMemoryAllowed (C), cache.baseCount, queue.count]:" >> $OUT
q "select [x.totalMemoryUsed.value, x.totalMemoryAllowed, x.cache.baseCount, x.queue.count.value] from org.apache.hadoop.mapred.IndexCache x" >> $OUT
echo "--- OQL referrers of key_0 (L = $L) and their referrers (live paths fail on large dumps, amendments N5):" >> $OUT
Z=$(python3 -c "print('/'*40)")
q "select map(referrers(s), function(r) { return classof(r).name + ' FROM ' + toArray(map(referrers(r), 'classof(it).name')).join(','); }) from java.lang.String s where s.value != null && s.value.length == $L && s.toString().substring(38, 78) == '$Z'" >> $OUT
kill $JP 2>/dev/null; wait $JP 2>/dev/null
exit 0
