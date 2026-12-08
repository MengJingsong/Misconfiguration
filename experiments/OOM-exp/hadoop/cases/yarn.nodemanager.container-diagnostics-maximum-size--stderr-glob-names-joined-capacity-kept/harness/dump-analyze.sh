#!/bin/bash
# B13 heap-dump analysis with JDK 8 jhat (case file §2.6 "U, retained"): histogram top 14; per ContainerImpl the
# diagnostics StringBuilder count (K) and value.length (U, characters); every char[] >= 1 M characters with its referrer
# classes; counts of the glob's per-entry objects. Usage: dump-analyze.sh <dump> <out> [port]
D=$1; OUT=$2; P=${3:-7437}
J8=/usr/lib/jvm/java-8-openjdk-amd64
echo "dump $(basename $D) size $(stat -c %s $D) sha256 $(sha256sum $D | cut -c1-16)" >> $OUT
nice $J8/bin/jhat -J-Xmx40g -port $P $D > $OUT.jhat.log 2>&1 &
JP=$!
for i in $(seq 900); do curl -sf http://localhost:$P/ >/dev/null && break; kill -0 $JP 2>/dev/null || break; sleep 2; done
curl -s "http://localhost:$P/histo/" | python3 -I -c '
import re,sys
rows=re.findall(r"class ([^<]+)</a>\s*</td>\s*<td>\s*(\d+)\s*</td>\s*<td>\s*(\d+)", sys.stdin.read())
rows=[(c,int(n),int(b)) for c,n,b in rows]; rows.sort(key=lambda r:-r[2])
print("--- histogram: %d classes, %d objects, %d bytes in dump" % (len(rows), sum(r[1] for r in rows), sum(r[2] for r in rows)))
for c,n,b in rows[:14]: print("  %-75s %10d %12d" % (c,n,b))' >> $OUT
q() { curl -s --max-time 1800 --data-urlencode "query=$1" -G http://localhost:$P/oql/ | python3 -I -c '
import re,sys,html
t=html.unescape(re.sub(r"<[^>]*>"," ",sys.stdin.read())); t=t.split("OQL Help",1)[-1]
print(" ".join(t.split())[:4000])'; }
echo "--- OQL ContainerImpl [diagnostics.count (K), diagnostics.value.length (capacity, chars), exitCode]:" >> $OUT
q "select [x.diagnostics.count, x.diagnostics.value.length, x.exitCode] from org.apache.hadoop.yarn.server.nodemanager.containermanager.container.ContainerImpl x" >> $OUT
echo "--- OQL char[] >= 1,000,000 characters: length <- referrer classes:" >> $OUT
q "select map(heap.objects('[C', false, 'it.length >= 1000000'), function(a) { return a.length + ' <- ' + toArray(map(referrers(a), 'classof(it).name')).join(','); })" >> $OUT
echo "--- OQL counts: RawLocalFileSystem\$DeprecatedRawLocalFileStatus, fs.Path, FileStatus[] >= 1000:" >> $OUT
q "select count(heap.objects('org.apache.hadoop.fs.RawLocalFileSystem\$DeprecatedRawLocalFileStatus', false))" >> $OUT
q "select count(heap.objects('org.apache.hadoop.fs.Path', false))" >> $OUT
q "select map(heap.objects('[Lorg.apache.hadoop.fs.FileStatus;', false, 'it.length >= 1000'), 'it.length')" >> $OUT
kill $JP 2>/dev/null; wait $JP 2>/dev/null
exit 0
