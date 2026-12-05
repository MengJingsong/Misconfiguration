#!/bin/bash
# U2 heap-dump analysis with JDK 8 jhat OQL: big char[] (> 1M chars), their referrers, and the threads whose
# ThreadLocalMap holds a StringBuilder with a big array. Usage: dump-analyze.sh <dump> <out> [port]
D=$1; OUT=$2; P=${3:-7411}
J8=/usr/lib/jvm/java-8-openjdk-amd64
echo "dump $D size $(stat -c %s $D) sha256 $(sha256sum $D | cut -c1-16)" > $OUT
nice $J8/bin/jhat -J-Xmx24g -port $P $D > $OUT.jhat.log 2>&1 &
JP=$!
for i in $(seq 900); do curl -sf http://localhost:$P/ >/dev/null && break; kill -0 $JP 2>/dev/null || break; sleep 2; done
q() { curl -s --data-urlencode "query=$1" -G http://localhost:$P/oql/ | sed -e 's/<[^>]*>/ /g' -e 's/&quot;/"/g' | tr -s ' \n' | head -c 6000; echo; }
echo "--- histogram (top by size)" >> $OUT
curl -s "http://localhost:$P/histo/" | sed -e 's/<[^>]*>/ /g' | tr -s ' ' | grep -E '[0-9]+ [0-9]+ *$' | sort -k3 -n -r | head -12 >> $OUT
echo "--- char[] longer than 1M chars: lengths" >> $OUT
q "select c.length from [C c where c.length > 1000000" | tr ' ' '\n' | grep -E '^[0-9]+$' | sort -n | uniq -c >> $OUT
echo "--- referrer classes of those char[]" >> $OUT
q "select map(referrers(c), 'classof(it).name') from [C c where c.length > 1000000" | tr ' ' '\n' | grep -E '^[a-z].*\.' | sort | uniq -c >> $OUT
echo "--- threads whose ThreadLocalMap holds a StringBuilder (capacity in chars)" >> $OUT
q "select { thread: t.name.toString(), sb: map(filter(t.threadLocals.table, 'it != null && it.value != null && classof(it.value).name == \"java.lang.StringBuilder\"'), 'it.value.value.length') } from instanceof java.lang.Thread t where t.threadLocals != null" | tr '}' '\n' | grep -E 'IPC|sb' | grep -v 'sb: \[ *\]' >> $OUT
kill $JP; wait $JP 2>/dev/null
