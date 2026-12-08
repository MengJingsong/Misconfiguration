#!/bin/bash
# U32: small per-run excerpts into $2/<run>/ (full logs stay on pc91 under /mydata/jingsong-oom/U32/runs/<run>/ until trimmed)
R=$1; OUT=$2/$(basename $1); mkdir -p $OUT
cp $R/run.log $R/endpoint.txt $R/vmflags.txt $R/cmdline.txt $R/env.txt $R/getconf.txt $R/conf-diff.txt $R/heapinfo-*.txt $R/dn-classpath-hdfs.txt $OUT/ 2>/dev/null
for f in $R/dump-analysis-*.txt; do [ -e $f ] && cp $f $OUT/; done
for f in $R/histo-*.txt; do [ -e $f ] && head -25 $f > $OUT/$(basename $f) && grep Total $f >> $OUT/$(basename $f); done
for f in $R/att*.jsonl; do [ -e $f ] && grep -v '"ev":"trickle"' $f | head -300 > $OUT/$(basename $f); done
for f in $R/att*.out $R/jstack-*.txt; do [ -e $f ] && head -c 20000 $f > $OUT/$(basename $f); done
L=$(ls $R/logs/hadoop-*-datanode-*.log 2>/dev/null)
[ -n "$L" ] && grep -n -m3 -B3 -A30 'OutOfMemoryError' $L | cut -c1-300 > $OUT/datanode-first-ooms.txt
[ -n "$L" ] && grep -n -E 'DataXceiver error processing|Likely the client|Ending block pool|Exiting Datanode|DataNode is out of memory|exceeds cap|U32-I1' $L | cut -c1-300 | head -60 > $OUT/datanode-markers.txt
grep -E 'Full GC' $R/gc.log | tail -15 | cut -c1-240 > $OUT/gc-fullgc-tail.txt
head -2 $R/jstat.log > $OUT/jstat-excerpt.txt; tail -8 $R/jstat.log >> $OUT/jstat-excerpt.txt
cut -c1-200 $R/probe.log | awk 'NR%5==1' > $OUT/probe-every5th.txt; grep -v ' OK ' $R/probe.log | cut -c1-250 | head -40 > $OUT/probe-failures.txt
awk 'NR%10==1' $R/sampler.log > $OUT/sampler-every10s.txt
cp $R/nnlive.log $OUT/ 2>/dev/null
