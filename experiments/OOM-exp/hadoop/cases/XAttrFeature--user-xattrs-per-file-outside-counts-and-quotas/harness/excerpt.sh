#!/bin/bash
# C7: small per-run excerpts into $2/<run>/ (full logs stay on pc82 under /mydata/jingsong-oom/C7/runs/<run>/)
R=$1; OUT=$2/$(basename $1); mkdir -p $OUT
cp $R/run.log $R/endpoint.txt $R/vmflags.txt $R/env.txt $R/getconf.txt $R/conf-diff.txt $R/k-end.txt $R/oev-sum.txt \
   $R/edits-size.txt $R/setup.txt $R/save.log $R/attack-*.json $R/marks.log $OUT/ 2>/dev/null
for f in $R/cmdline-*.txt; do [ -e $f ] && cut -c1-2000 $f > $OUT/$(basename $f); done
for f in $R/dump-analysis-*.txt; do case $f in *.jhat.log) continue;; esac; grep -v '^ *$' $f | head -120 > $OUT/$(basename $f); done
for f in $R/histo-*.txt; do [ -e $f ] && head -25 $f > $OUT/$(basename $f) && grep -E 'Total|XAttr|INodeFile|SnapshotCopy|FileDiff' $f >> $OUT/$(basename $f); done
for f in $R/attack-*.err; do [ -e $f ] && grep -v NativeCodeLoader $f | awk 'NR%6==1 || /FIRST BAD|Exception/' | head -150 | cut -c1-300 > $OUT/$(basename $f); done
for f in $R/calls-*.csv; do [ -e $f ] && { head -3 $f; grep -v ',OK$' $f | head -60; } | cut -c1-300 > $OUT/$(basename $f .csv)-nonok.txt; done
L=$(ls $R/logs/hadoop-*-namenode-*.log 2>/dev/null)
[ -n "$L" ] && grep -n -m6 -B2 -A14 'OutOfMemoryError' $L | cut -c1-300 > $OUT/namenode-first-ooms.txt
[ -n "$L" ] && grep -n -E 'Exception while edit logging|Could not sync|RedundancyMonitor thread received|Bug in read selector|Exiting with status|STARTUP_MSG: Starting|Leaving safe mode|Loaded image|Edits file .* loaded|Save namespace|NameNodeRetryCache|Exceeded the configured number|budget exceeded|xattrs are disabled|Quota|Snapshot|GC overhead' $L | cut -c1-300 | head -60 > $OUT/namenode-markers.txt
O=$(ls $R/logs/hadoop-*-namenode-*.out 2>/dev/null); [ -n "$O" ] && grep -i -E 'Exception|Error|Dump' $O | head -40 > $OUT/namenode-out.txt
for g in $R/gc*.log; do grep -E 'Full GC' $g | tail -8 | cut -c1-240 > $OUT/$(basename $g .log)-fullgc-tail.txt; done
for j in $R/jstat-*.log; do [ -e $j ] && { head -2 $j; tail -5 $j; } > $OUT/$(basename $j .log)-excerpt.txt; done
cut -c1-200 $R/probe.log | awk 'NR%15==1' > $OUT/probe-every15th.txt; grep -v ' OK ' $R/probe.log | cut -c1-250 | head -40 > $OUT/probe-failures.txt
awk 'NR%15==1' $R/sampler.log > $OUT/sampler-every15s.txt
