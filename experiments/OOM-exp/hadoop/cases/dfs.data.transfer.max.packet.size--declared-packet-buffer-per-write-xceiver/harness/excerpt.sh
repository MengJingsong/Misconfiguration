#!/bin/bash
# C5: small per-run excerpts into $OUT/<run>/ (full logs stay on pc82 under /mydata/jingsong-oom/C5/runs/<run>/ until trimmed)
R=$1; OUT=$2/$(basename $1); mkdir -p $OUT
cp $R/run.log $R/endpoint.txt $R/vmflags.txt $R/cmdline.txt $R/env.txt $R/getconf.txt $R/conf-diff.txt $R/heapinfo-*.txt $OUT/ 2>/dev/null
for f in $R/dump-analysis-*.txt; do [ -e $f ] && grep -v '^ *$' $f | grep -v 'Object Query\|OQL\|All Classes' > $OUT/$(basename $f); done
for f in $R/histo-*.txt; do [ -e $f ] && head -25 $f > $OUT/$(basename $f) && grep Total $f >> $OUT/$(basename $f); done
for f in $R/stall*.jsonl $R/writers.jsonl; do [ -e $f ] && grep -v '"ev":"trickle"\|"ev":"lease"' $f | head -400 > $OUT/$(basename $f); done
L=$(ls $R/logs/hadoop-*-datanode-*.log 2>/dev/null)
[ -n "$L" ] && grep -n -m3 -B3 -A16 'OutOfMemoryError' $L | cut -c1-300 > $OUT/datanode-first-ooms.txt
[ -n "$L" ] && grep -n -E 'Incorrect value for packet|SocketTimeoutException: 60000|exceeds the limit of concurrent|Ending block pool|Exiting Datanode|DataNode is out of memory' $L | cut -c1-300 | head -30 > $OUT/datanode-markers.txt
grep -E 'Full GC' $R/gc.log | tail -12 | cut -c1-240 > $OUT/gc-fullgc-tail.txt
head -2 $R/jstat.log > $OUT/jstat-excerpt.txt; tail -8 $R/jstat.log >> $OUT/jstat-excerpt.txt
cut -c1-200 $R/probe.log | awk 'NR%5==1' > $OUT/probe-every5th.txt; grep -v ' OK ' $R/probe.log | cut -c1-250 | head -40 > $OUT/probe-failures.txt
awk 'NR%10==1' $R/sampler.log > $OUT/sampler-every10s.txt
cp $R/nnlive.log $R/df.log $R/fds.log $OUT/ 2>/dev/null
