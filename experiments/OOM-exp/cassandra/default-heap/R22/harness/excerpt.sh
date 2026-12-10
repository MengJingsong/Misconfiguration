#!/bin/bash
# R22 A17: small excerpts of one run into /mydata/jingsong-oom/a17-R22/excerpts/<label>/ (copied to the work folder run/<label>/);
# full logs stay in /mydata/jingsong-oom/a17-R22/<label>/. From stage 2's excerpt.sh (paths; + verdict.json, rss/tmpfs, jvm.py proc, dump scan).
#   excerpt.sh <label> <arm T|C>
B=/mydata/jingsong-oom/a17-R22; R=$B/$1; H=$(dirname "$(readlink -f "$0")"); O=$B/excerpts/$1; rm -rf "$O"; mkdir -p "$O"
for f in driver.log settings.json fill.json hot.json blob0.json blob1.json blob2.json conf.diff flushes.txt oom-grep.txt poll.err vmflags.txt cmdline.txt jvmpy-proc-W0.json jvmpy-proc-Wend.json hung-threads.txt; do [ -f "$R/logs/$f" ] && cp "$R/logs/$f" "$O/"; done
cp "$R/DONE" "$O/DONE.txt" 2>/dev/null
python3 -I "$H/analyze.py" "$R" > "$O/analysis.json"
python3 -I "$H/verdict.py" run "$R" "$2" "$O/analysis.json" > "$O/verdict.json"
head -1 "$R/logs/poll.log" > "$O/poll-every10s.txt"; awk 'NR>1 && NR%10==0' "$R/logs/poll.log" >> "$O/poll-every10s.txt"
echo "# last 30 poll rows" >> "$O/poll-every10s.txt"; tail -30 "$R/logs/poll.log" >> "$O/poll-every10s.txt"
for c in hot blob0 blob1 blob2; do [ -f "$R/logs/$c.csv" ] && { head -1 "$R/logs/$c.csv"; awk 'NR>1 && NR%10==0' "$R/logs/$c.csv"; tail -3 "$R/logs/$c.csv"; } > "$O/$c-every10s.csv"; done
for f in rss shm; do { awk 'NR%10==0' "$R/logs/$f.log"; tail -3 "$R/logs/$f.log"; } > "$O/$f-every10s.txt" 2>/dev/null; done
grep -hE '\[gc *\] GC\(' "$R"/logs/gc.log* 2>/dev/null | grep -E 'Pause' > /tmp/r22a-$$.txt
{ echo "# pause lines: total $(wc -l < /tmp/r22a-$$.txt); first 5, every 200th, last 40 (full: $R/logs/gc.log*)"; head -5 /tmp/r22a-$$.txt; awk 'NR%200==0' /tmp/r22a-$$.txt; tail -40 /tmp/r22a-$$.txt; } > "$O/gc-excerpt.txt"
grep -h 'Humongous regions' "$R"/logs/gc.log* 2>/dev/null | tail -20 > "$O/gc-humongous-last20.txt"
rm -f /tmp/r22a-$$.txt
for h in "$R"/hist/*.txt; do [ -f "$h" ] || continue; case "$h" in *hprof*) cp "$h" "$O/";; *) { head -25 "$h"; grep -E 'Mutation |PartitionUpdate |StorageProxy\$' "$h"; grep '^Total' "$h"; } > "$O/hist-$(basename "$h")";; esac; done
grep -nF -B3 -A40 'java.lang.OutOfMemoryError' "$R/logs/system.log" 2>/dev/null | head -120 > "$O/oom-system-log.txt"
grep -nF -B2 -A60 'java.lang.OutOfMemoryError' "$R/logs/stdout.txt" 2>/dev/null | grep -v 'CompileCommand\|JVM Arguments' | head -140 > "$O/oom-stdout.txt"
find "$O" -size 0 -delete
du -sh "$O"
