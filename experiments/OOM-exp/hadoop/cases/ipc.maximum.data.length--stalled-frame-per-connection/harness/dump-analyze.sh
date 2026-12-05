#!/bin/bash
# C1 heap-dump analysis with JDK 8 jhat: histogram top, count of 128 MiB byte[] and who holds them.
D=$1; OUT=$2; P=${3:-7401}
J8=/usr/lib/jvm/java-8-openjdk-amd64
{ echo "dump $D size $(stat -c %s $D) sha256 $(sha256sum $D | cut -c1-16)"; } > $OUT
$J8/bin/jhat -J-Xmx24g -port $P $D > $OUT.jhat.log 2>&1 &
JP=$!
for i in $(seq 600); do curl -sf http://localhost:$P/ >/dev/null && break; sleep 2; done
q() { curl -s --data-urlencode "query=$1" -G http://localhost:$P/oql/ | sed -e 's/<[^>]*>/ /g' | tr -s ' \n' | head -c 3000; echo; }
echo "--- histogram (top 8 by size)" >> $OUT
curl -s "http://localhost:$P/histo/" | sed -e 's/<[^>]*>/ /g' | grep -E '^ *(class )?\S' | tr -s ' ' | head -40 >> $OUT
echo "--- count of byte[] with length 134217728" >> $OUT
q "select count(heap.objects('[B', false, 'it.length == 134217728'))" >> $OUT
echo "--- byte[] length >= 1 MiB (count by length)" >> $OUT
q "select a.length from [B a where a.length >= 1048576" | tr ' ' '\n' | grep -E '^[0-9]+$' | sort | uniq -c >> $OUT
echo "--- referrer classes of the 128 MiB arrays" >> $OUT
q "select map(referrers(a), 'classof(it).name') from [B a where a.length == 134217728" | tr ' ' '\n' | grep -E '^[a-z].*\.' | sort | uniq -c >> $OUT
echo "--- referrer classes of those HeapByteBuffers" >> $OUT
q "select map(referrers(b), 'classof(it).name') from java.nio.HeapByteBuffer b where b.capacity == 134217728" | tr ' ' '\n' | grep -E '^[a-z].*\.' | sort | uniq -c >> $OUT
kill $JP; wait $JP 2>/dev/null
