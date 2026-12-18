#!/usr/bin/env bash
# A11 R12: excerpt.sh <run-id> <T|C> — verdict.json + small text excerpts into $R/excerpts/ (copied to the work folder).
W=/mydata/jingsong-oom/a11-R12; H=$W/harness; RID=$1; ARM=$2; R=$W/runs/$RID; E=$R/excerpts
mkdir -p $E
python3 -I $H/verdict.py run $R $ARM 2325 > $R/verdict.json 2> $E/verdict.err
cp $R/verdict.json $E/
for f in driver.txt DONE summary.txt vm-flags.txt vm-cmdline.txt montask.txt drains.txt ksrv.txt dumpwatch.txt jvmpy-proc-start.json jvmpy-proc-end.json dump-oome-thread.txt dump-holders.txt dump-owners.txt dumpan.log mon-meta.txt client.err; do [ -e $R/$f ] && cp $R/$f $E/; done
cut -c1-300 $R/debug-excerpt.txt | head -400 > $E/debug-excerpt.txt
awk 'NR%10==1 || /^#/' $R/client.txt > $E/client-every10s.txt
cp $R/threads.txt $E/threads.txt
awk 'NR%5==1' $R/heapinfo.txt | cut -c1-400 > $E/heapinfo-every10s.txt
grep -n -E '^java.lang.OutOfMemoryError|Dumping heap|Heap dump file created|^# -XX:OnOutOfMemoryError|^#   Executing|Force heap space|OutOfMemory error letting' $R/stdout.txt | cut -c1-300 | head -40 > $E/oom-stdout.txt
grep -h -A12 '^ERROR' $R/system.log 2>/dev/null | cut -c1-300 | head -300 > $E/system-log-errors.txt
G=$( (ls $R/gcarch/[0-9]*-gc.log.* 2>/dev/null; echo $R/gc.log) )
cat $G 2>/dev/null | grep -E 'Pause (Full|Remark|Cleanup)|To-space exhausted|Pause Young' | cut -c1-220 > $E/gc-pauses.txt
cat $G 2>/dev/null | grep -E 'Humongous regions:' | cut -c1-160 > $E/gc-humongous.txt
tail -300 $R/gc.log | cut -c1-220 > $E/gc-tail300.txt
awk '{print $1, $2, $4}' $R/completions.txt | awk 'NR%20==1' > $E/completions-every20.txt
du -sh $E
