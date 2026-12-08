#!/bin/bash
# U31: small excerpts of one run for the repository (no file over 100 KB). Usage: excerpt.sh <run> <dest dir>
R=/mydata/jingsong-oom/U31/runs/$1; D=$2; mkdir -p $D
for f in run.log summary.txt getconf.txt vmflags.txt env.txt endpoint.txt gcstw.txt conf-diff.txt jars.sha ipc-debug.txt oom-first.txt; do
  [ -e $R/$f ] && head -c 95000 $R/$f > $D/$f; done
for f in $R/oome-*.txt $R/paths-*.txt; do [ -e $f ] && head -c 95000 $f > $D/$(basename $f); done
for f in $R/histo-*.txt; do head -25 $f > $D/$(basename $f .txt)-top.txt; done
for f in $R/cmd/*.jsonl; do b=$(basename $f .jsonl); n=$(wc -l < $f)
  if [ $(stat -c %s $f) -lt 90000 ]; then cp $f $D/attack-$b.jsonl
  else { head -40 $f; echo "... ($n lines; summary/pause/cap/error lines and every 100th connection below)"; awk 'NR>40 && (/"ev":"(progress|pause|stop|cap|capdone|close_begin|closed|end|keepalive_start|conn_error)"/ || NR%100==0)' $f | grep -v keepalive_pass | head -c 60000; echo; tail -5 $f; } > $D/attack-$b.jsonl; fi
  [ -s $R/cmd/$b.err ] && head -c 20000 $R/cmd/$b.err > $D/attack-$b.err; done
awk 'NR%5==1' $R/sampler.log | head -c 90000 > $D/sampler-every5s.log
awk '$3!="OK" || NR%10==1' $R/probe.log | head -c 90000 > $D/probe-errors-and-every10s.log
grep -E 'Full GC' $R/gc.log | tail -60 | cut -c1-300 > $D/gc-fullgc-tail.log
[ -e $R/ss-c.txt ] && head -c 60000 $R/ss-c.txt > $D/ss-c.txt
[ -e $R/threads-endpoint.txt ] && grep -E '^"' $R/threads-endpoint.txt | cut -c1-160 | head -c 30000 > $D/threads-endpoint-names.txt
du -sh $D
