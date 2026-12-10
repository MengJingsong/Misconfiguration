#!/usr/bin/env bash
# A17 U18 (2026-12-10): known-answer run of hprof_oome_thread.py and hprofhist.py on a real JDK 11 dump (KAHprof.java),
# shipped-like flags (G1, 16 MiB regions, HeapDumpOnOutOfMemoryError); plus a truncated copy. Usage: kat-hprof.sh <scratch dir>
H=$(cd $(dirname $0); pwd); S=$1; rm -rf $S; mkdir -p $S; cd $S
java -Xms512m -Xmx512m -XX:+UseG1GC -XX:G1HeapRegionSize=16m -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$S/ka.hprof $H/KAHprof.java > ka-stdout.txt 2>&1
echo "java rc=$? (expected 0: the OOM kills only the kat-trigger thread)"; grep -E "OutOfMemoryError|Heap dump file created" ka-stdout.txt
python3 -I $H/hprof_oome_thread.py ka.hprof 6
python3 -I $H/hprofhist.py ka.hprof 5 | grep -E "total shallow|>=1MiB"
head -c 300000 ka.hprof > trunc.hprof
echo "--- truncated copy (300 kB):"; python3 -I $H/hprof_oome_thread.py trunc.hprof 6; echo "rc=$?"
python3 -I $H/hprofhist.py trunc.hprof 5 2>&1 | grep -E "total shallow|>=1MiB|Error|error" | head -5; echo "rc=$?"
rm -f ka.hprof trunc.hprof
