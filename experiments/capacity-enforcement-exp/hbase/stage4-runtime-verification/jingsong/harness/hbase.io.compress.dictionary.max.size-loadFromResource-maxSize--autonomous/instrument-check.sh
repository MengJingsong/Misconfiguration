#!/usr/bin/env bash
# Instrument check before the freeze (order 21): known-answer run of the histogram parse and HprofScan.py.
# Runs ON the node. A JDK 8 JVM (-Xmx1g, CMS as the HBase daemon) keeps byte[50331648] and byte[9000000] live and drops
# a second byte[50331648]; expected: EXACT_COUNT=1, BIG contains 9000000:1 and 50331648:1, [B bytes >= 59331680.
set -uo pipefail
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64; export PATH=$JAVA_HOME/bin:$PATH
B=/mydata/jingsong-s4-hbase/hbase.io.compress.dictionary.max.size-loadFromResource-maxSize-run1
K=$B/instrument-check; mkdir -p $K; cd $K
exec > >(tee -a $K/instrument-check.log) 2>&1
echo "=== instrument-check $(date '+%F %T %Z')"
cp $B/harness/KnownAnswer.java . && javac KnownAnswer.java || exit 2
java -Xmx1g -XX:+UseConcMarkSweepGC -cp . KnownAnswer 60000 > ka.out 2>&1 &
KP=$!
for i in $(seq 1 30); do grep -q READY ka.out && break; sleep 0.5; done
$JAVA_HOME/bin/jcmd $KP GC.class_histogram > hist.txt
echo "HIST [B bytes=$(awk '$4=="[B"{print $3}' hist.txt)"; grep -E '^ *(num|Total)' hist.txt
$JAVA_HOME/bin/jcmd $KP GC.heap_dump $K/ka.hprof
python3 -I $B/harness/HprofScan.py $K/ka.hprof 50331648 4194304
kill $KP; wait $KP 2>/dev/null
rm -f $K/ka.hprof
echo "java left: $(ps -eo user,pid,comm | awk '$3=="java"' | wc -l)"
