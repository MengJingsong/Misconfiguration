#!/bin/bash
# C1-shipped: small per-run excerpts into $OUT/<run>/ (full logs stay on pc72 under /mydata/jingsong-oom/kerberos-shipped/C1/runs/<run>/); copy of the 2 GiB arm's excerpt.sh
R=$1; OUT=$2; mkdir -p $OUT
cp $R/run.log $R/endpoint.txt $R/vmflags.txt $R/cmdline.txt $R/env.txt $R/getconf.txt $R/conf-diff.txt $R/start-hdfs.log $OUT/ 2>/dev/null
cp $R/stall.jsonl $R/dump-analysis.txt $R/jmx-pre-attack.json $R/jmx-end.json $OUT/ 2>/dev/null
cp $R/logs/SecurityAuth-*.audit $OUT/ 2>/dev/null
for f in $R/histo-*.txt; do [ -e $f ] && head -25 $f > $OUT/$(basename $f); done
grep -E 'Full GC|Heap|PSYoungGen|ParOldGen|eden|from|to |object space|Metaspace|class space' $R/gc.log | tail -40 > $OUT/gc-tail.txt
head -3 $R/jstat.log > $OUT/jstat-excerpt.txt; tail -15 $R/jstat.log >> $OUT/jstat-excerpt.txt
cut -c1-200 $R/probe.log | tail -60 > $OUT/probe-tail.txt
head -5 $R/probe.err | cut -c1-300 > $OUT/probe-err-head.txt
tail -60 $R/sampler.log > $OUT/sampler-tail.txt
L=$(ls $R/logs/hadoop-*-namenode-*.log 2>/dev/null)
[ -n "$L" ] && grep -E 'readAndProcess from client|Bug in read selector|Exiting with status|SHUTDOWN_MSG|Login successful|OutOfMemoryError' $L | cut -c1-400 | head -80 > $OUT/nn-log-markers.txt
