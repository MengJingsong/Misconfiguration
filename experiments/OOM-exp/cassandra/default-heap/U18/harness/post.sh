#!/usr/bin/env bash
# A17 U18 post-processing of one run dir (from stage 2's post.sh; changes: paths, dump completeness recorded, dump
# analysed only when HotSpot printed 'Heap dump file created', GC summary of the whole log via gcsum.py).
R=$1; H=/mydata/jingsong-oom/a17-U18/harness
for f in $R/*.hprof; do [ -e "$f" ] || continue
  echo "dump $(basename $f) size=$(stat -c %s $f) sha256=$(sha256sum $f | cut -c1-16) complete=$(grep -c 'Heap dump file created' $R/stdout.log)" >> $R/post.txt
  if grep -q 'Heap dump file created' $R/stdout.log; then
    python3 -I $H/hprof_oome_thread.py "$f" 12 > $R/oome-thread.txt 2>&1
    python3 -I $H/hprofhist.py "$f" 20 > $R/hprofhist.txt 2>&1
  fi
  rm -f "$f"; done
J=$R/u18-dump.jfr; [ -s $J ] || J=$R/u18.jfr
if [ -s $J ]; then
  echo "jfr $(basename $J) size=$(stat -c %s $J)" >> $R/post.txt
  java $H/JfrAlloc.java $J 1048576 > $R/jfr-alloc.txt 2>&1
fi
rm -f $R/u18.jfr $R/u18-dump.jfr
G=$R/logs/gc.log
[ -f $G ] && grep -E "Pause (Full|Young)|Humongous regions|To-space|OutOfMemory|ReportJavaOutOfMemory" $G | tail -40 > $R/gc-tail.txt
[ -f $G ] && grep -E "Pause Full" $G > $R/gc-full.txt
[ -f $G ] && python3 -I $H/gcsum.py $G > $R/gcsum.txt 2>&1
grep -E "unexpected exception caught while deserializing|EOFException|OutOfMemory|JVMStabilityInspector|messaging connection established" $R/logs/system.log 2>/dev/null | head -60 > $R/system-excerpt.txt
grep -n -A12 "unexpected exception caught while deserializing" $R/logs/system.log 2>/dev/null | head -30 > $R/system-stack.txt
grep "unexpected exception caught while deserializing" $R/logs/system.log 2>/dev/null | grep -o -E "Messaging-EventLoop-[0-9]+-[0-9]+" | sort | uniq -c > $R/eof-threads.txt
grep -n -E "OutOfMemoryError|Dumping heap|Heap dump file|kill -9|Terminating due to" $R/stdout.log | grep -v -E "JVM Arguments|CompileCommand|OnOutOfMemoryError=" > $R/stdout-oom.txt 2>/dev/null
rm -rf $R/logs/debug.log* 2>/dev/null
echo POST_DONE >> $R/post.txt
