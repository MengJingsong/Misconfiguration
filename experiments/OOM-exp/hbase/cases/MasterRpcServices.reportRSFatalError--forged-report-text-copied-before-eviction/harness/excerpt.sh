#!/bin/bash
# hbase:B2: small per-run excerpts for the repo (logs/<run>/), built on the node into $B/excerpts/.
# Usage: excerpt.sh <run> [...]
B=/mydata/jingsong-oom-hbase/B2
for RUN in "$@"; do
  R=$B/runs/$RUN; X=$B/excerpts/$RUN; mkdir -p $X
  MP=$(grep -o 'master=[0-9]*' $R/run.log | head -1 | cut -d= -f2)
  cp $R/run.log $R/endpoint.txt $X/ 2>/dev/null
  cp $R/master-vmflags.txt $R/conf-diff.txt $R/server-jar.sha $X/ 2>/dev/null
  for f in $R/attacker-*.log; do grep -E '^(MASTER|RPCCLIENT|WARMUP|GO|CALL|WAVE|STOP|DONE)' $f > $X/$(basename $f); done
  grep 'master.MasterRpcServices: ' $R/logs/hbase-*-master-*.log | sed -E 's/^(.{150}).*(.{40})$/\1 … \2/' > $X/warn-lines.txt
  G=$R/logs/gc-master-pid$MP.log; [ -f $G ] && { grep -E 'Full GC|concurrent mode failure|promotion failed' $G | tail -40 | cut -c1-300 > $X/gc-master-tail.txt; grep -c 'concurrent mode failure' $G > $X/gc-cmf-count.txt; }
  V=$R/logs/master-vm-pid$MP.log; [ -f $V ] && grep -E '^#|Dumping heap|Heap dump file' $V | sed 's/&quot;/"/g' > $X/vm-output-oom.txt
  grep -h -E 'Killed|OutOfMemory' $R/logs/hbase-*-master-*.out > $X/master-out-lines.txt 2>/dev/null
  awk -F'\t' 'NR==1 || ($2 != "NA" && $2+0 > 0) || $4+0 > 0' $R/k-poll.tsv > $X/k-poll-nonzero.tsv 2>/dev/null
  awk 'NR==1 || NR % 50 == 2' $R/jstat.log > $X/jstat-5s.log 2>/dev/null
  cp $R/live-heap-*.json $X/ 2>/dev/null
  for f in hprof-analysis.txt hprof-deleted.txt census-table.txt; do [ -f $R/$f ] && cp $R/$f $X/; done
  [ -f $R/master-dump.txt ] && awk '/^Recent regionserver aborts:/{f=1} /^Logs/{f=0} f' $R/master-dump.txt | cut -c1-300 > $X/dump-rs-aborts.txt
  awk '{print $1, $2, $3}' $R/probe.log | awk '$2=="OK"||$2=="ERR"' > $X/probe-short.txt 2>/dev/null
  python3 $B/harness/summarize.py $R > $X/summary.json
done
