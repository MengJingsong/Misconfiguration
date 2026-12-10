#!/usr/bin/env bash
# Known-answer check of hprofhist.py and hprof_oome_thread.py on a real JDK 11 heap dump (KAHprof.java), then delete it.
#   kat-hprof.sh <scratch dir>   (expects: '==D(32MiB): 12 arrays 384.0 MiB'; OOME thread trace through KAHprof.kaAllocate)
S=$1; H=$(cd "$(dirname "$0")" && pwd); rm -rf $S; mkdir -p $S; cd $S
javac -nowarn -source 8 -target 8 -d . $H/KAHprof.java
taskset -c 6-7 java -Xmx512m -XX:+UseG1GC -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$S/ka.hprof -cp . KAHprof > run.log 2>&1
echo "java rc=$? $(grep -m1 OutOfMemoryError run.log)"
python3 -I $H/hprofhist.py $S/ka.hprof 10 > hist.txt 2>&1; python3 -I $H/hprof_oome_thread.py $S/ka.hprof 6 > thread.txt 2>&1
grep "B19 byte\[\]" hist.txt; cat thread.txt
d=$(grep -c "==D(32MiB):       12 arrays     384.0 MiB" hist.txt); t=$(grep -c "KAHprof.kaAllocate" thread.txt)
[ "$d" = 1 ] && echo "PASS hprofhist ==D bucket 12 arrays 384.0 MiB" || echo "FAIL hprofhist ==D"
[ "$t" -ge 1 ] && echo "PASS hprof_oome_thread KAHprof.kaAllocate on the OOME thread" || echo "FAIL hprof_oome_thread"
head -c 300000 $S/ka.hprof > $S/trunc.hprof   # malformed: truncated dump
python3 -I $H/hprofhist.py $S/trunc.hprof 10 > hist-trunc.txt 2>&1; r1=$?; python3 -I $H/hprof_oome_thread.py $S/trunc.hprof 6 > thread-trunc.txt 2>&1; r2=$?
echo "truncated dump: hprofhist rc=$r1 ($(tail -1 hist-trunc.txt | cut -c1-80)); hprof_oome_thread rc=$r2 ($(tail -1 thread-trunc.txt | cut -c1-80))"
{ [ $r1 != 0 ] || ! grep -q "==D(32MiB):       12" hist-trunc.txt; } && echo "PASS truncated dump does not reproduce the full answer (error exit or partial)" || echo "FAIL truncated dump"
rm -f $S/ka.hprof $S/trunc.hprof
