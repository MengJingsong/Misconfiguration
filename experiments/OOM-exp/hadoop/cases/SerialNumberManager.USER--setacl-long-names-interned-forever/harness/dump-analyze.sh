#!/bin/bash
# U4 heap-dump analysis with JDK 8 jhat OQL (design §2.6 "U, holder").
# Usage: dump-analyze.sh <dump> <out> [name length, default 786432] [jhat heap, default 24g] [port]
D=$1; OUT=$2; LQ=${3:-786432}; XM=${4:-24g}; P=${5:-7412}
J8=/usr/lib/jvm/java-8-openjdk-amd64
echo "dump $(basename $D) size $(stat -c %s $D) sha256 $(sha256sum $D | cut -c1-16)" > $OUT
nice $J8/bin/jhat -J-Xmx$XM -port $P $D > $OUT.jhat.log 2>&1 &
JP=$!
for i in $(seq 1800); do curl -sf http://localhost:$P/ >/dev/null && break; kill -0 $JP 2>/dev/null || break; sleep 2; done
curl -s "http://localhost:$P/histo/" | python3 -I -c '
import re,sys
rows=re.findall(r"class ([^<]+)</a>\s*</td>\s*<td>\s*(\d+)\s*</td>\s*<td>\s*(\d+)", sys.stdin.read())
rows=[(c,int(n),int(b)) for c,n,b in rows]; rows.sort(key=lambda r:-r[2])
print("--- histogram: %d classes, %d objects, %d bytes in dump (live + unreachable)" % (len(rows), sum(r[1] for r in rows), sum(r[2] for r in rows)))
for c,n,b in rows[:12]: print("  %-60s %10d %12d" % (c,n,b))' >> $OUT
q() { curl -s -m 7200 --data-urlencode "query=$1" -G http://localhost:$P/oql/ | python3 -I -c '
import re,sys,html
t=html.unescape(re.sub(r"<[^>]*>"," ",sys.stdin.read())); t=t.split("OQL Help",1)[-1]
print(" ".join(t.split())[:'${2:-3000}'])'; }
echo "--- count of char[$LQ]:" >> $OUT
q "select count(heap.objects('[C', false, 'it.length == $LQ'))" >> $OUT
echo "--- char[] longer than 100000 (lengths):" >> $OUT
q "select c.length from [C c where c.length > 100000" 400000 | tr ' ' '\n' | grep -E '^[0-9]+$' | sort -n | uniq -c >> $OUT
echo "--- byte[] of 1 MiB or more (lengths):" >> $OUT
q "select b.length from [B b where b.length >= 1048576" 20000 | tr ' ' '\n' | grep -E '^[0-9]+$' | sort -n | uniq -c >> $OUT
echo "--- SerialNumberManager tables (t2i/i2t baseCount, next serial):" >> $OUT
q "select { n: s.name.toString(), t2i: s.serialMap.t2i.baseCount, i2t: s.serialMap.i2t.baseCount, cur: s.serialMap.current.value } from org.apache.hadoop.hdfs.server.namenode.SerialNumberManager s" >> $OUT
echo "--- names of length $LQ reachable from SerialNumberManager.USER (i2t and t2i bins walked):" >> $OUT
q "select (function(s){ var r=''; var tabs=[['i2t', s.serialMap.i2t.table, 'val'], ['t2i', s.serialMap.t2i.table, 'key']]; for (var k=0;k<2;k++){ var t=tabs[k][1]; var c=0, all=0; for (var i=0;i<t.length;i++){ var n=t[i]; while (n!=null){ all++; var v=n[tabs[k][2]]; if (v!=null && v.value!=null && v.value.length==$LQ) c++; n=n.next; } } r+=tabs[k][0]+': '+c+' of '+all+' entries; '; } return r; })(s) from org.apache.hadoop.hdfs.server.namenode.SerialNumberManager s where s.name.toString() == 'USER'" >> $OUT
if [ "$LQ" -gt 100000 ]; then
  echo "--- referrer classes of char[$LQ]:" >> $OUT
  q "select map(referrers(c), 'classof(it).name') from [C c where c.length == $LQ" 400000 | tr ' ,[]' '\n' | grep -E '^[a-z].*\.' | sort | uniq -c >> $OUT
  echo "--- referrer classes of the Strings holding them:" >> $OUT
  q "select map(referrers(s), 'classof(it).name') from java.lang.String s where s.value != null && s.value.length == $LQ" 400000 | tr ' ,[]' '\n' | grep -E '^[a-z].*\.' | sort | uniq -c >> $OUT
fi
echo "--- EditsDoubleBuffer TxnBuffer array lengths:" >> $OUT
q "select { cur: e.bufCurrent.buffer.buf.length, ready: e.bufReady.buffer.buf.length } from org.apache.hadoop.hdfs.server.namenode.EditsDoubleBuffer e" >> $OUT
kill $JP 2>/dev/null; wait $JP 2>/dev/null
echo "--- done $(date +%H:%M:%S)" >> $OUT
exit 0
