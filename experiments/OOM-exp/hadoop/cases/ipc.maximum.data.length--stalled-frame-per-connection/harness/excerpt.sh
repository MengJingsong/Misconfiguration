#!/bin/bash
# C1: small per-run excerpts into $OUT/<run>/ (full logs stay on pc99 under /mydata/jingsong-oom/C1/runs/<run>/)
R=$1; OUT=$2; mkdir -p $OUT
cp $R/run.log $R/endpoint.txt $R/vmflags.txt $R/cmdline.txt $R/env.txt $R/getconf.txt $R/conf-diff.txt $OUT/ 2>/dev/null
cp $R/stall.jsonl $R/stall-a.jsonl $R/stall-b.jsonl $R/dump-analysis.txt $OUT/ 2>/dev/null
for f in $R/histo-*.txt; do [ -e $f ] && head -25 $f > $OUT/$(basename $f); done
grep -E 'Full GC|Heap|PSYoungGen|ParOldGen|eden|from|to |object space|Metaspace|class space' $R/gc.log | tail -40 > $OUT/gc-tail.txt
head -3 $R/jstat.log > $OUT/jstat-excerpt.txt; tail -15 $R/jstat.log >> $OUT/jstat-excerpt.txt
cut -c1-200 $R/probe.log | tail -60 > $OUT/probe-tail.txt
tail -60 $R/sampler.log > $OUT/sampler-tail.txt
