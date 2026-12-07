#!/bin/bash
# B8: copy small logs of one run from pc91 into the case folder's logs/<run>/ (no dumps, no daemon logs in full).
# Usage (on pc91): excerpt.sh <run> <case logs dir>
R=/mydata/jingsong-oom/B8/runs/$1; D=$2/$1
mkdir -p $D
for f in run.log endpoint.txt dump-analysis.txt deleted-dumps.txt getconf.txt env.txt vmflags.txt cmdline.txt conf-diff.txt \
         submit.log netty-workers.txt state; do [ -s $R/$f ] && cp $R/$f $D/; done
[ -e $D/state ] && sed -i 's/^secret=.*/secret=<redacted>/' $D/state
for f in $R/histo-*.txt; do [ -e $f ] && head -25 $f > $D/$(basename $f); done
grep -v '^S ' $R/attacker.log > $D/attacker-events.txt 2>/dev/null
grep '^S ' $R/attacker.log | awk 'NR % 5 == 1' > $D/attacker-every5s.txt 2>/dev/null
awk 'NR % 10 == 1' $R/sampler.log > $D/sampler-every10s.txt 2>/dev/null
awk 'NR % 5 == 1' $R/jstat.log > $D/jstat-every5s.txt 2>/dev/null
grep -v ' nm 200 ' $R/probe.log | head -200 > $D/probe-non200-and-rm.txt 2>/dev/null
grep -E 'Full GC' $R/nm-gc.log | tail -15 > $D/gc-fullgc-tail.txt 2>/dev/null
for v in 1 2; do [ -e $R/victim$v.log ] && grep -E 'Job job_|completed|failed|Shuffled Maps|Failed Shuffles|Error|Exception' $R/victim$v.log | head -20 > $D/victim$v-excerpt.txt; done
grep -n -E 'OutOfMemoryError|FATAL|Halting|Error Reading IndexFile|Shuffle error|B8-I1|B8-I2|IndexCache created' $R/logs/nm.log | cut -c1-400 | head -60 > $D/nm-markers.txt 2>/dev/null
