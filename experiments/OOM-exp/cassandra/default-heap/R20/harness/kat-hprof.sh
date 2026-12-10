#!/usr/bin/env bash
# A17 R20 (new, 2026-12-10): known answers for the stage-2 dump scripts on a real JDK 11 dump (KAHprof.java), plus a
# truncated copy (malformed input). Usage: kat-hprof.sh <work dir>   (on pc34; leaves only kat-hprof.txt in <work dir>)
set -u
H=$(cd "$(dirname "$0")" && pwd); D=$1; mkdir -p $D/kat; cd $D/kat
JH=/usr/lib/jvm/java-11-openjdk-amd64
$JH/bin/javac -d . $H/KAHprof.java
$JH/bin/java -Xmx256m -Xms256m -XX:+UseG1GC -XX:G1HeapRegionSize=16m -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$D/kat/ka.hprof -cp . KAHprof > java.out 2>&1
echo "java rc=$?"
grep -m2 -E "OutOfMemoryError|Heap dump file created" java.out
python3 -I $H/hprof-histo.py ka.hprof --len-range 47 54 --top 8 > histo.txt 2>&1; echo "histo rc=$?"
python3 -I $H/hprof_oome_thread.py ka.hprof 6 > oome.txt 2>&1; echo "oome rc=$?"
head -c 300000 ka.hprof > trunc.hprof
python3 -I $H/hprof-histo.py trunc.hprof --len-range 47 54 --top 3 > histo-trunc.txt 2>&1; echo "histo(truncated) rc=$?"
python3 -I $H/hprof_oome_thread.py trunc.hprof 6 > oome-trunc.txt 2>&1; echo "oome(truncated) rc=$?"
bl=$(grep -o "^byte\[47..54\] count [0-9]*" histo.txt | awk '{print $3}')
nodes=$(grep -o "^class java.util.LinkedList\$Node count [0-9]*" histo.txt | awk '{print $4}')
echo "byte[47..54] count $bl (expected 200,000 .. 200,500: the held messages + a few JDK strings)"
echo "LinkedList\$Node count $nodes (expected 200,000 + BIG's nodes (<= 16) .. 200,020)"
grep -q "KAHprof.trigger" oome.txt && echo "oome thread: KAHprof.trigger found (expected)" || echo "oome thread: KAHprof.trigger NOT found"
echo "--- histo.txt"; cat histo.txt; echo "--- oome.txt"; cat oome.txt; echo "--- histo-trunc.txt"; cat histo-trunc.txt; echo "--- oome-trunc.txt"; cat oome-trunc.txt
P=0
[ -n "$bl" ] && [ "$bl" -ge 200000 ] && [ "$bl" -le 200500 ] && P=$((P+1))
[ -n "$nodes" ] && [ "$nodes" -ge 200000 ] && [ "$nodes" -le 200020 ] && P=$((P+1))
grep -q "KAHprof.trigger" oome.txt && P=$((P+1))
tb=$(grep -o "^byte\[47..54\] count [0-9]*" histo-trunc.txt | awk '{print $3}')
# truncated input: must not report the full answer (either an error or a count below 200,000)
{ [ -z "$tb" ] || [ "$tb" -lt 200000 ]; } && P=$((P+1))
echo "KAT-HPROF $P/4"
cd $D && rm -rf $D/kat
