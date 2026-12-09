#!/bin/bash
# U32 heap-dump analysis with JDK 8 jhat + OQL (adapted from C5): 4 KiB chunk count, chunk lists and their GC roots,
# DataXceiver thread names, unknown-field objects, any byte[] >= 1 MiB (O9). Usage: dump-analyze.sh <dump> <out> [port]
D=$1; OUT=$2; P=${3:-7406}
J8=/usr/lib/jvm/java-8-openjdk-amd64
{ echo "dump $D size $(stat -c %s $D) sha256 $(sha256sum $D | cut -c1-16)"; } > $OUT
# amendment A3: UF OOM dumps (~70 M objects) are too large for jhat; count them with the streaming parser instead
case "$D" in */runs/UF-*/java_pid*.hprof)
  python3 $(dirname $0)/hprof-count.py $D | sed -e 's/^byte\[4096\] /byte[4096] /' >> $OUT
  echo "LiteralByteString $(grep -o 'LiteralByteString [0-9]*' $OUT | head -1 | cut -d' ' -f2)" >> $OUT
  exit 0;;
esac
$J8/bin/jhat -J-Xmx48g -port $P $D > $OUT.jhat.log 2>&1 &
JP=$!
for i in $(seq 900); do curl -sf http://localhost:$P/ >/dev/null && break; sleep 2; done
q() { curl -s --data-urlencode "query=$1" -G http://localhost:$P/oql/ | sed -e 's/<[^>]*>/ /g' | tr -s ' \n' | head -c 2000000; echo; }
num() { q "$1" | grep -oE '[0-9]+(\.[0-9]+)?' | tail -1; }
echo "byte[4096] $(num "select count(heap.objects('[B', false), 'it.length == 4096')")" >> $OUT
echo "big byte[] (>= 1 MiB) by length: $(q "select a.length from [B a where a.length >= 1048576" | tr ' ' '\n' | grep -E '^[0-9]+$' | sort -n | uniq -c | tr '\n' ' ')" >> $OUT
echo "LiteralByteString $(num "select count(heap.objects('org.apache.hadoop.thirdparty.protobuf.ByteString\$LiteralByteString', false))")" >> $OUT
echo "UnknownFieldSet\$Field $(num "select count(heap.objects('org.apache.hadoop.thirdparty.protobuf.UnknownFieldSet\$Field', false))")" >> $OUT
echo "byte[1] $(num "select count(heap.objects('[B', false), 'it.length == 1')")" >> $OUT
echo "ArrayLists size>=1000: count $(num "select count(heap.objects('java.util.ArrayList', false), 'it.size >= 1000')") sum-of-sizes $(num "select sum(map(filter(heap.objects('java.util.ArrayList', false), 'it.size >= 1000'), 'it.size'))")" >> $OUT
echo "--- ArrayLists with size >= 1000: id size first-element-class" >> $OUT
q "select objectid(l) + '|' + l.size + '|' + (l.elementData[0] == null ? 'null' : classof(l.elementData[0]).name) from java.util.ArrayList l where l.size >= 1000" \
  | tr ' ' '\n' | grep '^0x.*|' > $OUT.lists
cat $OUT.lists >> $OUT
echo "--- Object[] with length >= 200 whose first element is a byte[4096] or a LiteralByteString (chunk-list backing arrays; the ArrayList itself may be scalar-replaced by C2): id length non-null" >> $OUT
q "select objectid(o) + '|' + o.length + '|' + count(o, 'it != null') from [Ljava.lang.Object; o where o.length >= 200 && o[0] != null && ((classof(o[0]).name == '[B' && o[0].length == 4096) || classof(o[0]).name.indexOf('LiteralByteString') >= 0)" \
  | tr ' ' '\n' | grep '^0x.*|' > $OUT.arrs
echo "count $(grep -c . $OUT.arrs) sum-non-null $(awk -F'|' '{s+=$3} END{print s+0}' $OUT.arrs)" >> $OUT
echo "--- referrer class of each such Object[] (ArrayList = list object present; none = only a stack root)" >> $OUT
for id in $(cut -d'|' -f1 $OUT.arrs); do
  rc=$(q "select map(referrers(o), 'classof(it).name') from [Ljava.lang.Object; o where objectid(o) == '$id'" | grep -oE '[a-z][A-Za-z0-9_.$]+\.[A-Z][A-Za-z0-9_$]*' | sort -u | tr '\n' ' ')
  echo "$id referrers: ${rc:-none}" >> $OUT
done
cat $OUT.lists | cut -d'|' -f1 > $OUT.ids
for id in $(cut -d'|' -f1 $OUT.arrs); do echo $id >> $OUT.ids; done
echo "--- roots of the lists and of the backing arrays (jhat /roots/)" >> $OUT
for id in $(head -400 $OUT.ids); do
  r=$(curl -s "http://localhost:$P/roots/$id" | sed -e 's/<[^>]*>/ /g' | tr -s ' \n' ' ' | grep -oE '(Java Local|JNI Local|Java Static|Native Stack|Thread Block|Busy Monitor|System Class|JNI Global|Unknown)[^-]{0,200}' | head -1)
  tid=$(echo "$r" | grep -oE '@0x[0-9a-f]+' | head -1 | tr -d '@')
  tn=""; [ -n "$tid" ] && tn=$(q "select t.name.toString() from instanceof java.lang.Thread t where objectid(t) == '$tid'" | grep -oE '(DataXceiver|[A-Za-z]).*' | grep -v -E 'Object Query|OQL|All Classes|select ' | head -1)
  if [ -z "$r" ] && [ "${RAWN:-0}" -lt 2 ]; then RAWN=$(( ${RAWN:-0} + 1 ));
    r="(raw roots page: $(curl -s "http://localhost:$P/roots/$id" | sed -e 's/<[^>]*>/ /g' | tr -s ' \n' ' ' | cut -c1-600))"; fi
  echo "$id root: $r thread: $tn" >> $OUT
done
echo "--- live DataXceiver thread names (count by name pattern)" >> $OUT
q "select t.name.toString() from instanceof java.lang.Thread t where t.name != null && /DataXceiver/.test(t.name.toString())" \
  | grep -oE 'DataXceiver for client [^[]*\[[^]]*\]' | sed -E 's#/[0-9.]+:[0-9]+#/<ip:port>#; s#DFSClient_[A-Za-z0-9_-]+#DFSClient_<id>#' | sort | uniq -c >> $OUT
echo "--- histogram (top by size)" >> $OUT
curl -s "http://localhost:$P/histo/" | sed -e 's/<[^>]*>/ /g' | grep -E '^ *(class )?\S' | tr -s ' ' | head -30 >> $OUT
kill $JP; wait $JP 2>/dev/null
rm -f $OUT.lists $OUT.arrs $OUT.ids
