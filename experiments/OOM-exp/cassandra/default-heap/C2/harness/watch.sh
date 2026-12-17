#!/usr/bin/env bash
# OOM watcher (A11 C2): polls system.log and stdout.log every 0.3 s; at the first OutOfMemoryError /
# OutOfDirectMemoryError line (JVM-arguments lines excluded) writes oom-detect.txt (epoch ms + the line), then takes
# jcmd GC.class_histogram -> hist-at-oom.txt and VM.native_memory summary -> nmt-at-oom.txt (JDK 8 jcmd), once.
P=$1 R=$2; JCMD=/usr/lib/jvm/java-8-openjdk-amd64/bin/jcmd
while kill -0 "$P" 2>/dev/null && [ ! -e "$R/sampler.stop" ]; do
  l=$(grep -h -m1 -E "OutOfDirectMemoryError|java.lang.OutOfMemoryError" "$R/logs/system.log" "$R/stdout.log" 2>/dev/null | grep -v -E "JVM Arguments|CompileCommand|OnOutOfMemoryError|HeapDumpOnOutOfMemoryError" | head -1)
  if [ -n "$l" ]; then
    echo "$(date +%s%3N) $l" > "$R/oom-detect.txt"
    timeout 60 $JCMD "$P" GC.class_histogram > "$R/hist-at-oom.txt" 2>&1; echo "hist done $(date +%s%3N) rc=$?" >> "$R/oom-detect.txt"
    timeout 30 $JCMD "$P" VM.native_memory summary > "$R/nmt-at-oom.txt" 2>&1; echo "nmt done $(date +%s%3N) rc=$?" >> "$R/oom-detect.txt"
    exit 0
  fi
  sleep 0.3
done
