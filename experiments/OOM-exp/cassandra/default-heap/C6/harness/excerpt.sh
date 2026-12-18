#!/usr/bin/env bash
# C6 A11: copy small per-lifetime excerpts from the node's logs/<label>/ to an excerpt folder (run on the node).
# usage: excerpt.sh <label> <outdir>
set -u
L=/mydata/jingsong-oom/a11-C6/logs/$1; O=$2; mkdir -p $O
for f in summary.json session.log jvm-cmdline.txt vmflags.txt launch-env-budget-vars.txt yaml.diff env.diff memory.events \
         jvmpy-snapshot.json gcpause.log sampler.csv client.csv rss.csv schema.csv scan-oom.json scan-end.json; do
  [ -f $L/$f ] && cp $L/$f $O/
done
[ -f $L/acks.csv ] && gzip -c $L/acks.csv > $O/acks.csv.gz
for h in $L/hist-*-2.txt $L/hist-stall.txt; do [ -f $h ] && head -45 $h > $O/$(basename $h .txt)-head45.txt; done
[ -f $L/stdout.txt ] && grep -E 'OutOfMemoryError: |Dumping heap|Heap dump file|kill -9|Killed|VM limit' $L/stdout.txt > $O/stdout-oom.txt
[ -f $L/system.log ] && grep -E '^(ERROR|WARN)' $L/system.log | head -200 > $O/system-log-error-warn-head200.txt
ls $L/gc.log* > /dev/null 2>&1 && ls -la $L/gc.log* > $O/gc-log-files.txt
du -sh $O | cut -f1
