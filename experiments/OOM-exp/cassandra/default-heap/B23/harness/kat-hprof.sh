#!/usr/bin/env bash
# B23 A17: known-answer check of stage 2's hprofhist.py on a real JDK 11 heap dump (kat-src/), and on a truncated copy; then delete.
#   kat-hprof.sh <scratch dir>   expects 'StorageProxy$7: 1000' and 'byte[] 64,000-64,500 B: 2000 arrays, 122.3 MiB'
S=$1; H=$(cd "$(dirname "$0")" && pwd); rm -rf $S; mkdir -p $S; cd $S
/usr/lib/jvm/java-8-openjdk-amd64/bin/javac -nowarn -source 8 -target 8 -d . "$H/kat-src/org/apache/cassandra/service/StorageProxy\$7.java" $H/kat-src/KAHprof.java
/usr/lib/jvm/java-11-openjdk-amd64/bin/java -Xmx512m -XX:+UseG1GC -XX:G1HeapRegionSize=16m -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$S/ka.hprof -cp . KAHprof > run.log 2>&1
echo "java rc=$? $(grep -m1 OutOfMemoryError run.log)"
python3 -I $H/hprofhist.py $S/ka.hprof 10 > hist.txt 2>&1; echo "hprofhist rc=$?"
grep -E '^byte\[\] 64,000|StorageProxy\$7|^total shallow' hist.txt
grep -q 'org.apache.cassandra.service.StorageProxy\$7: 1000$' hist.txt && echo "PASS StorageProxy\$7 = 1000" || echo "FAIL StorageProxy\$7"
grep -q 'byte\[\] 64,000-64,500 B: 2000 arrays, 122.3 MiB' hist.txt && echo "PASS 2000 x 64 KB byte[] = 122.3 MiB" || echo "FAIL 64 KB bucket"
head -c 300000 $S/ka.hprof > $S/trunc.hprof
python3 -I $H/hprofhist.py $S/trunc.hprof 10 > hist-trunc.txt 2>&1; r=$?
echo "truncated: rc=$r; $(grep -E '^byte\[\] 64,000' hist-trunc.txt)"
{ [ $r != 0 ] || ! grep -q "2000 arrays, 122.3 MiB" hist-trunc.txt; } && echo "PASS truncated dump does not give the full answer" || echo "FAIL truncated"
rm -f $S/ka.hprof $S/trunc.hprof
