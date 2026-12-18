#!/usr/bin/env bash
# A11 B10: hprof-histo.py known answer on a real JDK 11 dump (B10-r2: run on pc89). usage: kat-hprof.sh <dir>
set -u
D=${1:?}; H=$(cd "$(dirname "$0")" && pwd); mkdir -p $D; cd $D
# B10-r2 on pc89: PATH javac and jcmd are JDK 8, java is JDK 11 (a JRE): KAHprof is compiled for Java 8, runs on JDK 11,
# and is dumped by the JDK 8 jcmd (which attaches to a JDK 11 JVM), so the dump is a JDK 11 hprof as at a real OOM.
javac -d . $H/KAHprof.java
java -Xmx512m -XX:+UseG1GC -cp . KAHprof 60000 > ka.out & P=$!
for i in $(seq 1 30); do grep -q READY ka.out 2>/dev/null && break; sleep 0.5; done
rm -f ka.hprof; jcmd $P GC.heap_dump $D/ka.hprof > /dev/null; kill $P; wait $P 2>/dev/null
python3 $H/hprof-histo.py ka.hprof --value-len 125000 --top 5 > ka-histo.txt; echo "rc=$?"
grep -E 'byte\[125000\] count' ka-histo.txt
if grep -q 'byte\[125000\] count 300 ' ka-histo.txt; then echo "PASS full dump: 300"; else echo "FAIL full dump"; fi
head -c 300000 ka.hprof > trunc.hprof
python3 $H/hprof-histo.py trunc.hprof --value-len 125000 > trunc-histo.txt 2>&1; echo "truncated rc=$?"
grep -E 'byte\[125000\] count' trunc-histo.txt || tail -2 trunc-histo.txt
if grep -q 'byte\[125000\] count 300 ' trunc-histo.txt; then echo "FAIL truncated gave the full answer"; else echo "PASS truncated: not the full answer (a dump is used only after 'Heap dump file created')"; fi
rm -f ka.hprof trunc.hprof *.class
