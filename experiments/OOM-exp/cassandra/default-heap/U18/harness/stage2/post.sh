#!/usr/bin/env bash
# U18 post-processing of one run dir (2026-12-07): dump -> OOM-thread stack + histogram, size, sha256 prefix, then delete
# the dump; JFR (the JFR.dump copy if present) -> allocation events >= 1 MiB (JfrAlloc), size, then delete the .jfr files; GC-log excerpt around the end.
R=$1; H=/mydata/s4/u18/harness
for f in $R/*.hprof; do [ -e "$f" ] || continue
  echo "dump $(basename $f) size=$(stat -c %s $f) sha256=$(sha256sum $f | cut -c1-16)" >> $R/post.txt
  python3 -I $H/hprof_oome_thread.py "$f" 12 > $R/oome-thread.txt 2>&1
  python3 -I $H/hprofhist.py "$f" 20 > $R/hprofhist.txt 2>&1
  rm -f "$f"; done
J=$R/u18-dump.jfr; [ -s $J ] || J=$R/u18.jfr
if [ -s $J ]; then
  echo "jfr $(basename $J) size=$(stat -c %s $J)" >> $R/post.txt
  java $H/JfrAlloc.java $J 1048576 > $R/jfr-alloc.txt 2>&1
fi
rm -f $R/u18.jfr $R/u18-dump.jfr
G=$R/logs/gc.log
[ -f $G ] && grep -E "Pause (Full|Young)|Humongous|To-space|OutOfMemory" $G | tail -25 > $R/gc-tail.txt
grep -E "unexpected exception caught while deserializing|EOFException|U18 diagnostic|OutOfMemory|JVMStabilityInspector|messaging connection established" $R/logs/system.log 2>/dev/null | head -20 > $R/system-excerpt.txt
grep -n -A12 "unexpected exception caught while deserializing" $R/logs/system.log 2>/dev/null | head -30 > $R/system-stack.txt
grep -n -E "OutOfMemoryError|Dumping heap|Heap dump file|kill -9|Terminating due to" $R/stdout.log > $R/stdout-oom.txt 2>/dev/null
rm -rf $R/logs/debug.log* 2>/dev/null
echo POST_DONE >> $R/post.txt
