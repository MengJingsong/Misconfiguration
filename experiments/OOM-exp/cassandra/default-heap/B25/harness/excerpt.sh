#!/usr/bin/env bash
# A17 B25 packaging (not analysis): small text excerpts of one lifetime for the repository copy. Run on the node.
# usage: excerpt.sh <label> <outdir>
set -u
L=/mydata/jingsong-oom/a17-B25/logs/$1; O=$2; mkdir -p "$O"
for f in summary.json vmflags.txt jvm-cmdline.txt launch-env-budget-vars.txt yaml.diff jvmpy-snapshot.json memory.events \
         reach-oom.json scan-oom.json reach-end.json scan-end.json sampler.csv; do
  [ -e "$L/$f" ] && cp "$L/$f" "$O/"
done
[ -e "$L/stdout.txt" ] && grep -E "OutOfMemoryError|Dumping heap|Heap dump file|kill -9|Killed" "$L/stdout.txt" | grep -v "JVM Arguments" > "$O/stdout-oom.txt"
[ -e "$L/nt-s0.txt" ] && cp "$L/nt-s0.txt" "$O/"
last=$(ls "$L"/nt-s*.txt 2>/dev/null | sed 's/.*nt-s\([0-9]*\).txt/\1/' | sort -n | tail -1); [ -n "$last" ] && cp "$L/nt-s$last.txt" "$O/nt-s$last-last.txt"
for h in "$L"/hist-end-2.txt; do [ -e "$h" ] && head -40 "$h" > "$O/hist-end-2-top40.txt"; done
cat "$L"/gc.log* 2>/dev/null | grep -E "GC\([0-9]+\) Pause" | sort | tail -200 > "$O/gc-pauses-last200.txt"
[ -e "$L/rawgen.csv" ] && { head -5 "$L/rawgen.csv"; echo ...; tail -30 "$L/rawgen.csv"; } > "$O/rawgen-head-tail.csv"
grep -E "^ERROR|OutOfMemory" "$L/system.log" 2>/dev/null | head -20 > "$O/system-log-errors.txt"
grep -E "Enqueuing flush of b25|Completed flushing.*b25" "$L/system.log" 2>/dev/null | tail -20 > "$O/flushes-last20.txt"
grep -F "\"label\": \"$1\"" /mydata/jingsong-oom/a17-B25/logs/analyze.jsonl > "$O/analysis.json" 2>/dev/null
du -sh "$O"
