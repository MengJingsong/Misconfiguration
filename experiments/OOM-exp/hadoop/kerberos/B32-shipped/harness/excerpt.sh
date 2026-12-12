#!/bin/bash
# B32 Kerberos arm: small per-run excerpts into $OUT/<run>/ (full logs and dumps stay on pc72 under /mydata/jingsong-oom/kerberos-shipped/B32/runs/<run>/)
R=$1; OUT=$2; mkdir -p $OUT
cp $R/run.log $R/endpoint.txt $R/vmflags.txt $R/cmdline.txt $R/env.txt $R/getconf.txt $R/conf-diff.txt $R/start-hdfs.log $OUT/ 2>/dev/null
cp $R/att.jsonl $R/att.out $R/att-cmdline.txt $R/att-environ.txt $R/atk-classes.txt $R/dump-analysis.txt $R/heapinfo-end.txt $R/nnlive.log $R/fds.log $OUT/ 2>/dev/null
cp $R/logs/SecurityAuth-*.audit $OUT/ 2>/dev/null
for f in $R/histo-*.txt; do [ -e $f ] && head -25 $f > $OUT/$(basename $f); done
[ -e $R/jstack-A-end.txt ] && { grep -c 'doSaslHandshake' $R/jstack-A-end.txt > $OUT/jstack-A-end-summary.txt;
  grep -B2 -A22 -m2 'readRawBytesSlowPathRemainingChunks' $R/jstack-A-end.txt >> $OUT/jstack-A-end-summary.txt; }
grep -E 'Full GC|Heap|PSYoungGen|ParOldGen|object space|Metaspace' $R/gc.log 2>/dev/null | tail -40 > $OUT/gc-tail.txt
head -3 $R/jstat.log > $OUT/jstat-excerpt.txt; tail -15 $R/jstat.log >> $OUT/jstat-excerpt.txt
cut -c1-220 $R/probe.log | head -20 > $OUT/probe-head.txt; cut -c1-220 $R/probe.log | tail -60 > $OUT/probe-tail.txt
head -5 $R/probe.err | cut -c1-300 > $OUT/probe-err-head.txt
head -45 $R/sampler.log > $OUT/sampler-head.txt; tail -30 $R/sampler.log > $OUT/sampler-tail.txt
L=$(ls $R/logs/hadoop-*-datanode-*.log 2>/dev/null)
[ -n "$L" ] && { grep -n -E 'Login successful|OutOfMemoryError|DataNode is out of memory|Ending block pool|Exiting Datanode|SHUTDOWN_MSG|Failed to read expected SASL|Block token verification failed|SocketTimeoutException' $L | cut -c1-300 | head -120 > $OUT/dn-log-markers.txt
  grep -m1 -B1 -A24 '^java.lang.OutOfMemoryError' $L | cut -c1-250 > $OUT/dn-first-oom.txt; }
true
