#!/bin/bash
# B23 A17 (from stage 2's excerpt.sh; paths, + verdict.json, dumpfile/mem/shm logs, vmflags): small excerpts of one run into
# /mydata/jingsong-oom/a17-B23/excerpts/<label>/ (copied to the work folder run/<label>/). usage: bash excerpt.sh <label> <arm T|C>
B=/mydata/jingsong-oom/a17-B23; R=$B/$1; H=$(dirname "$(readlink -f "$0")"); O=$B/excerpts/$1; rm -rf $O; mkdir -p $O
cp $R/logs/driver.log $R/logs/oom-grep.txt $R/logs/n1-vmflags.txt $R/logs/jvmpy-proc-*.json $R/logs/status-*.txt $R/logs/poll1.err $O/ 2>/dev/null
cp $R/DONE $O/DONE.txt 2>/dev/null
[ -f $R/logs/hprofhist.txt ] && cp $R/logs/hprofhist.txt $O/
cp $R/n1/logs/conf.diff $O/n1-conf.diff 2>/dev/null
grep -o -- '-Xm[sx][^ ]*\|-XX:MaxDirectMemorySize=[^ ]*\|-XX:+Use[A-Za-z0-9]*GC\|-XX:OnOutOfMemoryError=[^ ]* [^ ]* [^ ]*\|-XX:HeapDumpPath=[^ ]*' $R/logs/n1-cmdline.txt > $O/n1-cmdline-excerpt.txt 2>/dev/null
{ head -1 $R/logs/poll1.log; awk 'NR>1 && NR%5==0' $R/logs/poll1.log; tail -5 $R/logs/poll1.log; } > $O/poll1-every5s.log
{ head -1 $R/logs/poll2.log; awk 'NR>1 && NR%30==0' $R/logs/poll2.log; tail -3 $R/logs/poll2.log; } > $O/poll2-every30s.log
awk 'NR%5==1' $R/logs/hints-rss.log > $O/hints-rss-every5s.log
for f in shm mem dumpfile; do cp $R/logs/$f.log $O/ 2>/dev/null; done
grep -hF -B4 -A12 'java.lang.OutOfMemoryError' $R/n1/logs/stdout.txt 2>/dev/null | grep -v 'JVM Arguments' | head -60 > $O/n1-oom-context.txt
grep -nF -B3 -A30 'java.lang.OutOfMemoryError' $R/n1/logs/system.log 2>/dev/null | head -80 > $O/n1-oom-system-log.txt
grep -E 'GCInspector' $R/n1/logs/system.log | tail -8 > $O/n1-gcinspector-tail.txt
tail -22 $R/logs/stress-stdout.txt > $O/stress-tail.txt
cat $R/n1/logs/gc.log* 2>/dev/null | grep -c 'Pause Full' > $O/n1-fullgc-count.txt
cat $R/n1/logs/gc.log* 2>/dev/null | grep -E '\[gc *\] GC\(.*Pause' | sort > /tmp/b23a-$$.txt
{ echo "# n1 pause lines: total $(wc -l < /tmp/b23a-$$.txt); first 5, every 100th, last 30 (full: $R/n1/logs/gc.log*)"; head -5 /tmp/b23a-$$.txt; awk 'NR%100==0' /tmp/b23a-$$.txt; tail -30 /tmp/b23a-$$.txt; } > $O/n1-gc-excerpt.txt; rm -f /tmp/b23a-$$.txt
python3 -I $H/summary.py $R > $O/summary.txt
python3 -I $H/verdict.py run $R $2 > $O/verdict.json
find $O -size 0 -delete
du -sh $O
