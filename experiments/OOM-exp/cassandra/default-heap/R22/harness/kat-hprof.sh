#!/usr/bin/env bash
# R22 A17: known-answer check of hprofhist.py on a real JDK 11 heap dump (KAHprof.java), and on a truncated copy; then delete.
#   kat-hprof.sh <scratch dir>   expects 'byte[] >= 12,000,000 B: 20 arrays, 240.0 MiB' and an int[] >= 1 M-element count of 26..30 (6 held + G1 fillers)
S=$1; H=$(cd "$(dirname "$0")" && pwd); rm -rf $S; mkdir -p $S; cd $S
/usr/lib/jvm/java-8-openjdk-amd64/bin/javac -nowarn -source 8 -target 8 -d . $H/KAHprof.java
taskset -c 4-5 /usr/lib/jvm/java-11-openjdk-amd64/bin/java -Xmx512m -XX:+UseG1GC -XX:G1HeapRegionSize=16m -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$S/ka.hprof -cp . KAHprof > run.log 2>&1
echo "java rc=$? $(grep -m1 OutOfMemoryError run.log)"
python3 -I $H/hprofhist.py $S/ka.hprof 10 > hist.txt 2>&1; echo "hprofhist rc=$?"
grep -E "^byte\[\] >=|^int\[\] >=" hist.txt
grep -q "byte\[\] >= 12,000,000 B: 20 arrays, 240.0 MiB" hist.txt && echo "PASS 20 x 12 MiB byte[]" || echo "FAIL byte[] bucket"
n=$(grep -o "int\[\] >= 1,000,000 elements: [0-9]*" hist.txt | grep -o "[0-9]*$")
# expected: the 6 held int[1.5M] + one G1 filler int[] (~1,048,572 elements) in the 4 MiB tail of each of the 20 humongous 12 MiB regions = 26,
# plus at most a few other G1 fillers (region/PLAB retirement) -> 26..30
[ "$n" -ge 26 ] && [ "$n" -le 30 ] && echo "PASS int[] bucket $n in 26..30 (6 held + 20 humongous-tail fillers + other fillers)" || echo "FAIL int[] bucket $n"
head -c 300000 $S/ka.hprof > $S/trunc.hprof
python3 -I $H/hprofhist.py $S/trunc.hprof 10 > hist-trunc.txt 2>&1; r=$?
echo "truncated: rc=$r; $(grep -E '^byte\[\] >=' hist-trunc.txt)"
{ [ $r != 0 ] || ! grep -q "20 arrays, 240.0 MiB" hist-trunc.txt; } && echo "PASS truncated dump does not give the full answer" || echo "FAIL truncated"
rm -f $S/ka.hprof $S/trunc.hprof
