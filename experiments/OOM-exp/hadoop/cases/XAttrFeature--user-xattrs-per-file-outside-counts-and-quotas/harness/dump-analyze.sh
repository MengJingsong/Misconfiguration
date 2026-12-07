#!/bin/bash
# C7 heap-dump analysis with JDK 8 jhat + OQL (design §2.6 "U, holder"): count of byte[16381] (the xattr values),
# referrer-class histograms up the holder chain (byte[] <- XAttr <- Object[] <- RegularImmutableList <- XAttrFeature
# <- Feature[] / SnapshotCopy <- INodeFile), instance counts, one path to the GC roots. Usage: dump-analyze.sh <dump> <out> [port]
D=$1; OUT=$2; P=${3:-7417}; VL=${VL:-16381}
J8=/usr/lib/jvm/java-8-openjdk-amd64
echo "dump $D size $(stat -c %s $D) sha256 $(sha256sum $D | cut -c1-16)" > $OUT
nice $J8/bin/jhat -J-Xmx48g -port $P $D > $OUT.jhat.log 2>&1 &
JP=$!
for i in $(seq 1800); do curl -sf http://localhost:$P/ >/dev/null && break; kill -0 $JP 2>/dev/null || break; sleep 2; done
q() { curl -s --max-time 3600 --data-urlencode "query=$1" -G http://localhost:$P/oql/ | sed -e 's/<[^>]*>/ /g' -e 's/&quot;/"/g' -e 's/&lt;/</g' -e 's/&gt;/>/g' | grep -v -E 'Object Query|All Classes|OQL Help|select|^ *$' | tr -s ' \n' | head -c 8000; echo; }
RH="function(e){var m={};var n=0;while(e.hasMoreElements()){var b=e.nextElement();n++;var r=referrers(b);while(r.hasMoreElements()){var c=classof(r.nextElement()).name;m[c]=(m[c]||0)+1;}}var s='n='+n;for(var k in m)s+=' | '+k+' = '+m[k];return s;}"
echo "--- histogram (top 15 by size)" >> $OUT
curl -s "http://localhost:$P/histo/" | python3 -I -c 'import re,sys; t=re.sub(r"<[^>]*>"," ",sys.stdin.read()); r=re.findall(r"class (\S+)\s+(\d+)\s+(\d+)",t); r.sort(key=lambda x:-int(x[2])); [print(c,n,b) for c,n,b in r[:15]]' >> $OUT
echo "--- byte[$VL] count" >> $OUT
q "select count(heap.objects('[B', false, 'it.length == $VL'))" >> $OUT
echo "--- byte[] by length (lengths >= 1024, count)" >> $OUT
q "select (function(){var m={};var e=heap.objects('[B',false,'it.length >= 1024');while(e.hasMoreElements()){var l=e.nextElement().length;m[l]=(m[l]||0)+1;}var s='';for(var k in m)s+=' '+k+':'+m[k];return s;})()" >> $OUT
echo "--- referrers of byte[$VL]" >> $OUT
q "select ($RH)(heap.objects('[B', false, 'it.length == $VL'))" >> $OUT
echo "--- referrers of org.apache.hadoop.fs.XAttr" >> $OUT
q "select ($RH)(heap.objects('org.apache.hadoop.fs.XAttr', false))" >> $OUT
echo "--- referrers of the Object[] that hold an XAttr" >> $OUT
q "select ($RH)(heap.objects('[Ljava.lang.Object;', false, 'it.length > 0 && it[0] != null && classof(it[0]).name == \"org.apache.hadoop.fs.XAttr\"'))" >> $OUT
echo "--- referrers of org.apache.hadoop.hdfs.server.namenode.XAttrFeature" >> $OUT
q "select ($RH)(heap.objects('org.apache.hadoop.hdfs.server.namenode.XAttrFeature', false))" >> $OUT
echo "--- referrers of Feature[] that hold an XAttrFeature" >> $OUT
q "select ($RH)(heap.objects('[Lorg.apache.hadoop.hdfs.server.namenode.INode\$Feature;', false, 'it.length > 0 && (function(a){for(var i=0;i<a.length;i++) if(a[i]!=null && classof(a[i]).name == \"org.apache.hadoop.hdfs.server.namenode.XAttrFeature\") return true; return false;})(it)'))" >> $OUT
echo "--- instance counts" >> $OUT
for c in org.apache.hadoop.fs.XAttr org.apache.hadoop.hdfs.server.namenode.XAttrFeature org.apache.hadoop.hdfs.server.namenode.INodeFile \
  org.apache.hadoop.hdfs.server.namenode.INodeDirectory org.apache.hadoop.hdfs.server.namenode.INodeFileAttributes\$SnapshotCopy \
  org.apache.hadoop.hdfs.server.namenode.snapshot.FileDiff org.apache.hadoop.thirdparty.com.google.common.collect.RegularImmutableList; do
  echo "$c $(q "select count(heap.objects('$c', false))")" >> $OUT; done
echo "--- one byte[$VL]: path to GC roots (jhat /roots/)" >> $OUT
ID=$(q "select objectid(heap.objects('[B', false, 'it.length == $VL').nextElement())" | grep -o '0x[0-9a-f]\+' | head -1)
echo "objectid $ID" >> $OUT
[ -n "$ID" ] && curl -s --max-time 1800 "http://localhost:$P/roots/$ID" | sed -e 's/<[^>]*>/ /g' -e 's/&lt;/</g' -e 's/&gt;/>/g' | tr -s ' \n' | head -c 5000 >> $OUT
echo >> $OUT
kill $JP; wait $JP 2>/dev/null
