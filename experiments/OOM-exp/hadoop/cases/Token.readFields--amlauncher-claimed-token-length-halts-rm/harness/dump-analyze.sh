#!/bin/bash
# U3 heap-dump analysis with JDK 8 jhat: histogram (top 10 by size, and total of all objects in the dump, which
# includes unreachable objects: the OOM dump is taken without a GC), every byte[] of length >= 1 MiB (the refused claim
# never exists), Credentials/Token instance counts. Usage: dump-analyze.sh <dump> <out> [port]
D=$1; OUT=$2; P=${3:-7431}
J8=/usr/lib/jvm/java-8-openjdk-amd64
echo "dump $(basename $D) size $(stat -c %s $D) sha256 $(sha256sum $D | cut -c1-16)" >> $OUT
nice $J8/bin/jhat -J-Xmx8g -port $P $D > $OUT.jhat.log 2>&1 &
JP=$!
for i in $(seq 600); do curl -sf http://localhost:$P/ >/dev/null && break; kill -0 $JP 2>/dev/null || break; sleep 2; done
curl -s "http://localhost:$P/histo/" | python3 -I -c '
import re,sys
rows=re.findall(r"class ([^<]+)</a>\s*</td>\s*<td>\s*(\d+)\s*</td>\s*<td>\s*(\d+)", sys.stdin.read())
rows=[(c,int(n),int(b)) for c,n,b in rows]; rows.sort(key=lambda r:-r[2])
print("--- histogram: %d classes, %d objects, %d bytes in dump (live + unreachable)" % (len(rows), sum(r[1] for r in rows), sum(r[2] for r in rows)))
for c,n,b in rows[:10]: print("  %-60s %10d %12d" % (c,n,b))' >> $OUT
q() { curl -s --data-urlencode "query=$1" -G http://localhost:$P/oql/ | python3 -I -c '
import re,sys,html
t=html.unescape(re.sub(r"<[^>]*>"," ",sys.stdin.read())); t=t.split("OQL Help",1)[-1]
print(" ".join(t.split())[:1500])'; }
echo "--- OQL byte[] length >= 1 MiB (lengths; empty = none):" >> $OUT
q "select a.length from [B a where a.length >= 1048576" >> $OUT
echo "--- OQL count Credentials / Token instances:" >> $OUT
q "select count(heap.objects('org.apache.hadoop.security.Credentials', false))" >> $OUT
q "select count(heap.objects('org.apache.hadoop.security.token.Token', false))" >> $OUT
kill $JP 2>/dev/null; wait $JP 2>/dev/null
exit 0
