#!/bin/bash
# U11 heap-dump analysis with JDK 8 jhat: histogram (top 10; an OOM dump includes unreachable objects), every char[]
# of length >= 1,000,000 (lengths), what refers to them (String / StringBuilder), what refers to those big Strings and
# StringBuilders, which events and BoundedAppenders hold them, RMAppImpl count. Usage: dump-analyze.sh <dump> <out> [port]
D=$1; OUT=$2; P=${3:-7432}
J8=/usr/lib/jvm/java-8-openjdk-amd64
SZ=$(stat -c %s "$D"); XM=$(( SZ / 1073741824 * 3 + 6 ))
echo "dump $(basename "$D") size $SZ sha256 $(sha256sum "$D" | cut -c1-16)" >> $OUT
nice $J8/bin/jhat -J-Xmx${XM}g -port $P "$D" > $OUT.jhat.log 2>&1 &
JP=$!
for i in $(seq 900); do curl -sf http://localhost:$P/ >/dev/null && break; kill -0 $JP 2>/dev/null || break; sleep 2; done
curl -s "http://localhost:$P/histo/" | python3 -I -c '
import re,sys
rows=re.findall(r"class ([^<]+)</a>\s*</td>\s*<td>\s*(\d+)\s*</td>\s*<td>\s*(\d+)", sys.stdin.read())
rows=[(c,int(n),int(b)) for c,n,b in rows]; rows.sort(key=lambda r:-r[2])
print("--- histogram: %d classes, %d objects, %d bytes in dump (live + unreachable)" % (len(rows), sum(r[1] for r in rows), sum(r[2] for r in rows)))
for c,n,b in rows[:10]: print("  %-60s %10d %12d" % (c,n,b))' >> $OUT
q() { echo "--- OQL: $1" >> $OUT; curl -s --data-urlencode "query=$1" -G http://localhost:$P/oql/ | python3 -I -c '
import re,sys,html
t=html.unescape(re.sub(r"<[^>]*>"," ",sys.stdin.read())); t=t.split("OQL Help",1)[-1]
print(" ".join(t.split())[:4000])' >> $OUT; }
q "select a.length from [C a where a.length >= 1000000"
q "select map(referrers(a), 'classof(it).name') from [C a where a.length >= 1000000"
q "select [s.value.length, map(referrers(s), 'classof(it).name')] from java.lang.String s where s.value != null && s.value.length >= 1000000"
q "select [s.value.length, s.count, map(referrers(s), 'classof(it).name')] from java.lang.StringBuilder s where s.value != null && s.value.length >= 1000000"
q "select [classof(e).name, map(referrers(e), 'classof(it).name')] from instanceof org.apache.hadoop.yarn.server.resourcemanager.rmapp.RMAppEvent e where e.diagnosticMsg != null && e.diagnosticMsg.value.length >= 1000000"
q "select [classof(e).name, map(referrers(e), 'classof(it).name')] from instanceof org.apache.hadoop.yarn.server.resourcemanager.rmapp.attempt.RMAppAttemptEvent e where e.diagnosticMsg != null && e.diagnosticMsg.value.length >= 1000000"
q "select [classof(b).name, map(referrers(b), 'classof(it).name')] from org.apache.hadoop.yarn.util.BoundedAppender b where b.messages.value.length >= 1000000"
q "select count(heap.objects('org.apache.hadoop.yarn.server.resourcemanager.rmapp.RMAppImpl', false))"
kill $JP 2>/dev/null; wait $JP 2>/dev/null
exit 0
